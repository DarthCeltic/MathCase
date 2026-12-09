import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mathcase.connect import finite_claims, projection

_SPEC = importlib.util.spec_from_file_location(
    "oeis_sweep", Path(__file__).resolve().parents[1] / "scripts" / "oeis_bfile_sweep.py",
)
sweep = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(sweep)


def fibonacci_bfile(count=31):
    terms = [0, 1]
    while len(terms) < count:
        terms.append(terms[-1] + terms[-2])
    return "# synthetic test data\n" + "".join(f"{n} {value}\n" for n, value in enumerate(terms))


def hofstadter_bfile(last=300):
    q = {1: 1, 2: 1}
    for n in range(3, last + 1):
        q[n] = q[n - q[n - 1]] + q[n - q[n - 2]]
    return "".join(f"{n} {q[n]}\n" for n in range(1, last + 1))


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, limit=-1):
        return self.body if limit < 0 else self.body[:limit]


class BFileTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.root = Path(self.dir.name)
        self.cache = self.root / "cache"
        self.cache.mkdir()
        (self.cache / "b000045.txt").write_text(fibonacci_bfile(), encoding="ascii")
        patcher = patch.dict(os.environ, {finite_claims.CACHE_ENV: str(self.cache)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_claim_over_a_saved_b_file_names_the_file_and_says_it_is_evidence_only(self):
        claim = "oeis(45, n) == oeis(45, n-1) + oeis(45, n-2)"
        data = finite_claims.check_finite("finite_claim", "n in range(2, 31)", claim)["data"]
        self.assertEqual(data["verdict"], "FINITE_TRUE")
        digest = hashlib.sha256((self.cache / "b000045.txt").read_bytes()).hexdigest()
        self.assertEqual(data["receipt"]["data"], [{"sequence": "A000045", "bfile_sha256": digest, "first_n": 0, "last_n": 30}])
        self.assertIn("not a proof", data["not_checked"])
        self.assertEqual(finite_claims.replay(copy.deepcopy(data["receipt"]))["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_a_receipt_without_data_is_unchanged_by_the_data_feature(self):
        data = finite_claims.check_finite("finite_claim", "n in range(0, 40)", "(n*n + n + 41) % 2 == 1")["data"]
        self.assertNotIn("data", data["receipt"])
        self.assertNotIn("b-file", data["not_checked"])

    def test_a_changed_or_missing_file_cannot_replay_the_receipt(self):
        receipt = finite_claims.check_finite("finite_claim", "n in range(2, 31)", "oeis(45, n) >= oeis(45, n-1)")["data"]["receipt"]
        path = self.cache / "b000045.txt"
        path.write_text(path.read_text(encoding="ascii").replace("30 832040", "30 832041"), encoding="ascii")
        with self.assertRaises(projection.ConnectRefusal) as caught:
            finite_claims.replay(copy.deepcopy(receipt))
        self.assertEqual(caught.exception.code, "FINITE_RECEIPT_MISMATCH")
        path.unlink()
        with self.assertRaises(projection.ConnectRefusal) as caught:
            finite_claims.replay(copy.deepcopy(receipt))
        self.assertEqual(caught.exception.code, "FINITE_DATA_UNAVAILABLE")

    def test_out_of_range_unknown_and_unconfigured_data_are_refused(self):
        def code(claim, domain="n in range(0, 3)"):
            try:
                finite_claims.check_finite("finite_claim", domain, claim)
            except projection.ConnectRefusal as exc:
                return exc.code
        self.assertEqual(code("oeis(45, n + 100) > 0"), "FINITE_DATA_RANGE")
        self.assertEqual(code("oeis(999, n) > 0"), "FINITE_DATA_UNAVAILABLE")
        self.assertEqual(code("oeis(0, n) > 0"), "FINITE_DATA_UNAVAILABLE")
        self.assertEqual(code("oeis(45) > 0"), "FINITE_TYPE_ERROR")
        with patch.dict(os.environ, {finite_claims.CACHE_ENV: ""}):
            self.assertEqual(code("oeis(45, n) >= 0"), "FINITE_DATA_UNAVAILABLE")

    def test_the_erdos_422_preset_checks_the_side_conditions_over_the_whole_file(self):
        (self.cache / "b005185.txt").write_text(hofstadter_bfile(), encoding="ascii")
        out = self.root / "receipt.json"
        shown = io.StringIO()
        with patch("urllib.request.urlopen", side_effect=AssertionError("checking must not use the network")), \
                contextlib.redirect_stdout(shown):
            code = sweep.main(["check", "--cache", str(self.cache), "--preset", "erdos-422", "--out", str(out)])
        self.assertEqual(code, 0, shown.getvalue())
        self.assertIn("FINITE_TRUE", shown.getvalue())
        self.assertIn("not a proof", shown.getvalue())
        receipt = json.loads(out.read_text())
        self.assertEqual(receipt["domain_points"], 298)
        self.assertEqual(receipt["data"][0]["last_n"], 300)

    def test_a_wrong_sequence_is_caught_as_a_counterexample(self):
        (self.cache / "b005185.txt").write_text(hofstadter_bfile().replace("10 6\n", "10 7\n"), encoding="ascii")
        with contextlib.redirect_stdout(io.StringIO()):
            code = sweep.main(["check", "--cache", str(self.cache), "--preset", "erdos-422"])
        self.assertEqual(code, 2)

    def test_the_preset_also_checks_the_two_starting_terms_it_states(self):
        (self.cache / "b005185.txt").write_text(hofstadter_bfile().replace("2 1\n", "2 2\n", 1), encoding="ascii")
        shown = io.StringIO()
        with contextlib.redirect_stdout(shown):
            code = sweep.main(["check", "--cache", str(self.cache), "--preset", "erdos-422"])
        self.assertEqual(code, 2, shown.getvalue())
        self.assertIn("FINITE_FALSE", shown.getvalue())

    def test_a_long_b_file_is_usable_for_its_small_terms_and_refused_only_where_a_huge_term_is_read(self):
        (self.cache / "b000045.txt").write_text(fibonacci_bfile(1001), encoding="ascii")
        data = finite_claims.check_finite("finite_claim", "n in range(2, 60)", "oeis(45, n) == oeis(45, n-1) + oeis(45, n-2)")["data"]
        self.assertEqual(data["verdict"], "FINITE_TRUE")
        self.assertEqual(data["receipt"]["data"][0]["last_n"], 1000)
        with self.assertRaises(projection.ConnectRefusal) as caught:
            finite_claims.check_finite("finite_claim", "n in range(990, 1000)", "oeis(45, n) > 0")
        self.assertEqual(caught.exception.code, "FINITE_ARITHMETIC_LIMIT")

    def test_links_reads_the_erdos_files_of_a_snapshot(self):
        folder = self.root / "snap" / "FormalConjectures" / "ErdosProblems"
        folder.mkdir(parents=True)
        (folder / "422.lean").write_text("- [OEIS A005185](https://oeis.org/A005185)\n", encoding="utf-8")
        (folder / "852.lean").write_text("oeis.org/A001223 and oeis.org/A053597\n", encoding="utf-8")
        (folder / "notes.txt").write_text("oeis.org/A000001", encoding="utf-8")
        self.assertEqual(sweep.links(self.root / "snap"), [(422, 5185), (852, 1223), (852, 53597)])

    def test_fetching_is_throttled_cached_hashed_and_bounded(self):
        body = fibonacci_bfile(12).encode("ascii")
        seen, naps = [], []

        def opener(request, timeout):
            seen.append(request.full_url)
            return FakeResponse(body)

        cache = self.root / "fetched"
        records = sweep.fetch_all([5185, 45, 5185], cache, 5.0, opener=opener, sleep=naps.append)
        self.assertEqual(seen, ["https://oeis.org/A000045/b000045.txt", "https://oeis.org/A005185/b005185.txt"])
        self.assertEqual(naps, [5.0])
        self.assertEqual(records[0]["sha256"], hashlib.sha256(body).hexdigest())
        manifest = json.loads((cache / "manifest.json").read_text())
        self.assertEqual(sorted(manifest), ["A000045", "A005185"])
        self.assertEqual(sweep.fetch_all([45, 5185], cache, 5.0, opener=opener, sleep=naps.append), [])
        self.assertEqual(len(seen), 2)
        for numbers, delay in (([45], 0.5), (list(range(1, 60)), 5.0)):
            with self.assertRaises(projection.ConnectRefusal) as caught:
                sweep.fetch_all(numbers, self.root / "other", delay, opener=opener, sleep=naps.append)
            self.assertEqual(caught.exception.code, "OEIS_THROTTLE")
        too_big = lambda request, timeout: FakeResponse(b"x" * (sweep.MAX_BYTES + 1))
        with self.assertRaises(projection.ConnectRefusal) as caught:
            sweep.fetch_bfile(7, self.root / "big", too_big)
        self.assertEqual(caught.exception.code, "OEIS_FETCH_TOO_LARGE")


if __name__ == "__main__":
    unittest.main()
