import hashlib
import http.client
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mathcase.connect import catalog, recorded_lean, research_evidence


class ResearchEvidenceAndWorkerTests(unittest.TestCase):
    def test_named_paley_discovery_respects_explicit_ramsey_parameters(self):
        for prompt in ("Ramsey Paley R(6,6) graph", "Ramsey Paley R(6, 6) graph", "Ramsey Paley graph"):
            with self.subTest(prompt=prompt):
                self.assertEqual(
                    [row["case_id"] for row in research_evidence.find_case(prompt)["data"]["matches"]],
                    ["ramsey-r66-paley101-v1"],
                )
                self.assertEqual(
                    [row["case_id"] for row in catalog.find_case(prompt)["data"]["matches"]],
                    ["ramsey-r66-paley101-v1"],
                )
        for prompt in ("Ramsey Paley R(7,7) graph", "Ramsey Paley R(5,5) graph", "Ramsey Paley R(6,60) graph",
                       "ramsey-r66-paley101-v1 R(7,7)", "Ramsey Paley R(6,6) and R(7,7)"):
            with self.subTest(prompt=prompt):
                self.assertEqual(research_evidence.find_case(prompt)["data"]["matches"], [])
                self.assertEqual(catalog.find_case(prompt)["data"]["matches"], [])

    def test_formal_index_pin_and_fixture_are_bounded_and_offline(self):
        pin = research_evidence.formal_index_pin()
        self.assertEqual(pin["revision"], "8edf4b349ed4476820f1a7a5e1d73efe135ebf5a")
        self.assertEqual(set(pin["files"]), {"works.jsonl.gz", "mathcase.jsonl", "axioms.jsonl", "SOURCES.json"})
        rows = [json.loads(line) for line in research_evidence.FORMAL_INDEX_FIXTURE.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(rows), 8)
        self.assertEqual(len({row["id"] for row in rows}), 8)
        upstream = [row for row in rows if row["id"].startswith("formal-papers:")]
        self.assertTrue(all(row.get("replayed_by_mathcase") is False for row in upstream))

    def test_formal_index_status_is_fetched_only_when_every_pinned_file_matches(self):
        payloads = {
            "SOURCES.json": json.dumps({"counts": {"upstream_works": 3, "note": "text", "flag": True}}).encode(),
            "a.jsonl": b"first",
            "b.jsonl": b"second",
            "c.jsonl": b"third",
        }
        expected = {name: hashlib.sha256(data).hexdigest() for name, data in payloads.items()}
        with tempfile.TemporaryDirectory() as temp, patch.object(research_evidence, "FORMAL_INDEX_FILES", expected):
            directory = Path(temp)
            # Nothing on disk yet: not fetched, and the revision is still reported.
            self.assertEqual(
                research_evidence.formal_index_status(directory),
                {"status": "not-fetched", "revision": research_evidence.FORMAL_INDEX_REVISION},
            )
            for name, data in payloads.items():
                (directory / name).write_bytes(data)
            self.assertEqual(
                research_evidence.formal_index_status(directory),
                {"status": "fetched", "revision": research_evidence.FORMAL_INDEX_REVISION, "counts": {"upstream_works": 3}},
            )
            # One flipped byte in any file, or one missing file, is not-fetched.
            for name in payloads:
                with self.subTest(flipped=name):
                    original = (directory / name).read_bytes()
                    (directory / name).write_bytes(bytes([original[0] ^ 1]) + original[1:])
                    self.assertEqual(research_evidence.formal_index_status(directory)["status"], "not-fetched")
                    (directory / name).write_bytes(original)
                with self.subTest(missing=name):
                    (directory / name).rename(directory / (name + ".moved"))
                    self.assertEqual(research_evidence.formal_index_status(directory)["status"], "not-fetched")
                    (directory / (name + ".moved")).rename(directory / name)
            self.assertEqual(research_evidence.formal_index_status(directory)["status"], "fetched")
        # Without an index at the hosted path the service answers as it always has.
        self.assertEqual(research_evidence.formal_index_status(Path("no-such-formal-index"))["status"], "not-fetched")

    def test_formal_index_fetch_refuses_mismatch_without_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp) / "index"
            with patch.object(research_evidence, "FORMAL_INDEX_FILES", {"SOURCES.json": hashlib.sha256(b"right").hexdigest()}):
                class WrongResponse:
                    def __enter__(self):
                        return self
                    def __exit__(self, *_):
                        return False
                    def read(self):
                        return b"wrong"

                with self.assertRaisesRegex(Exception, "FORMAL_INDEX_DIGEST_MISMATCH"):
                    research_evidence.fetch_formal_index(destination, opener=lambda *_args, **_kwargs: WrongResponse())
            self.assertFalse(destination.exists())

    def test_formal_index_fetch_commits_all_files_after_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp) / "index"
            payloads = {"a.json": b"a", "b.json": b"b"}
            expected = {name: hashlib.sha256(data).hexdigest() for name, data in payloads.items()}

            class Response:
                def __init__(self, data):
                    self.data = data
                def __enter__(self):
                    return self
                def __exit__(self, *_):
                    return False
                def read(self):
                    return self.data

            with patch.object(research_evidence, "FORMAL_INDEX_FILES", expected):
                result = research_evidence.fetch_formal_index(
                    destination,
                    opener=lambda url, **_kwargs: Response(payloads[Path(url).name]),
                )
            self.assertEqual(set(result["files"]), set(payloads))
            self.assertEqual({path.name for path in destination.iterdir()}, set(payloads))
            self.assertEqual((destination / "a.json").read_bytes(), b"a")

    def test_formal_index_fetch_refuses_incomplete_read_without_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp) / "index"

            class IncompleteResponse:
                def __enter__(self):
                    return self
                def __exit__(self, *_):
                    return False
                def read(self):
                    raise http.client.IncompleteRead(b"")

            with self.assertRaisesRegex(Exception, "FORMAL_INDEX_FETCH_FAILED"):
                research_evidence.fetch_formal_index(
                    destination,
                    opener=lambda *_args, **_kwargs: IncompleteResponse(),
                )
            self.assertFalse(destination.exists())
    def test_empty_catalog_lists_all_ported_ids(self):
        rows = catalog.find_case()["data"]["matches"]
        ids = {row["case_id"] for row in rows}
        self.assertTrue({
            "ising-fixed-eight-by-eight-cut-counts",
            "diagonal-quadratic-modular-descent",
            "odd-sum-parity",
            "r0b-nat-add-assoc-v1",
            "ramsey-r66-paley101-v1",
            "prime-sqrt2-source-replay-v1",
            "ising-fixed-density-log-concavity-v1",
        } <= ids)
        self.assertEqual(len(rows), 18)

    def test_named_research_handoffs_keep_their_boundaries(self):
        for prompt, case_id in (
            ("Find the saved proof of the known Ramsey bound R(6,6) >= 102.", "ramsey-r66-paley101-v1"),
            ("Who constructed the 101-vertex graph used in the known lower bound R(6,6) >= 102, and what source can I inspect?", "ramsey-r66-paley101-v1"),
            ("Is sqrt(2) rational?", "prime-sqrt2-source-replay-v1"),
            ("Show saved fixed-density Ising log-concavity checks.", "ising-fixed-density-log-concavity-v1"),
        ):
            with self.subTest(prompt=prompt):
                first = catalog.find_case(prompt)["data"]["matches"][0]
                self.assertEqual(first["case_id"], case_id)
                if case_id == "prime-sqrt2-source-replay-v1":
                    self.assertEqual(first["tool"], "mathcase_get_evidence")
                    evidence = catalog.get_evidence(case_id)["data"]
                    self.assertEqual(evidence["availability"], "package-replay")
                    self.assertFalse(evidence["live_checker"])
                else:
                    self.assertEqual(first["tool"], "mathcase_check_case")
                    self.assertIn(first["availability"], {"live", "package-replay"})

        r55 = catalog.find_case("What is R(5,5)?")["data"]
        self.assertEqual([row["case_id"] for row in r55["matches"]], ["ramsey-r55-lean-v1"])
        self.assertEqual(r55["question_routing"]["status"], "MATCHING_RECORDS_ONLY")

    def test_allowlist_and_package_records_are_distinct(self):
        rows = research_evidence._records()
        self.assertEqual(set(rows), research_evidence.ALLOWED_IDS)
        for case_id in rows:
            direct = research_evidence.get_evidence(case_id)["data"]
            self.assertEqual(direct["availability"], "package-replay")
            self.assertEqual(direct["checker_status"], "NOT_EXECUTED_BY_HOSTED_SERVICE")
            self.assertEqual(direct["fresh_compilation_status"], "NOT_RUN")
            self.assertEqual(direct["lean_status"], "NOT_RUN_ON_HOST")
            self.assertTrue(direct["replay_command"])

    def test_r0b_control_error_and_fresh_worker_are_verified_before_exposure(self):
        evidence = recorded_lean.get_evidence()["data"]
        controls = evidence["verified_controls"]
        broken = controls["broken_control"]
        self.assertEqual(controls["saved_trace_replay"], "PASS_SAVED_R0B_TEACHING_TRACE")
        self.assertEqual(broken["changed_line"], 17)
        self.assertEqual((broken["replaces"], broken["replacement"]), ("rw [ih]", "rfl"))
        self.assertEqual(broken["error_line"], 17)
        self.assertIn("rfl", broken["raw_diagnostic"])
        worker = controls["fresh_local_worker"]
        self.assertEqual(worker["status"], "FRESH_WORKER_PASS_LOCAL_OFFLINE")
        self.assertEqual(worker["host_execution_status"], "NOT_RUN_ON_HOST")
        self.assertEqual(worker["exit_code"], 0)
        self.assertEqual(worker["worker_limits"]["process_memory_bytes"], 512 * 1024 * 1024)
        self.assertTrue(controls["worker_source_url"].endswith("R0bRewrite.lean"))


if __name__ == "__main__":
    unittest.main()

