import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

from mathcase.connect import finite_claims

_SPEC = importlib.util.spec_from_file_location(
    "case_cli", Path(__file__).resolve().parents[1] / "scripts" / "mathcase_case_cli.py",
)
cli = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(cli)

FALSE_CLAIM = ("n in range(0, 41)", "len([d for d in range(1, n*n + n + 42) if (n*n + n + 41) % d == 0]) == 2")
TRUE_CLAIM = ("n in range(0, 40)", "(n*n + n + 41) % 2 == 1")
WORDS = ["--statement", "n squared plus n plus 41 is prime for n from 0 to 40",
         "--source-wording", "the polynomial takes only prime values", "--source-ref", "example source, version 1",
         "--found-by", "found by an exhaustive finite check"]


def run(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(argv)
    return code, json.loads(out.getvalue())


class SubmissionPackageTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        self.addCleanup(self.dir.cleanup)

    def receipt(self, claim, name="receipt.json"):
        packet = finite_claims.check_finite("finite_claim", *claim)["data"]["receipt"]
        path = self.root / name
        path.write_bytes((json.dumps(packet, indent=2) + "\n").encode("utf-8"))
        return path

    def test_a_counterexample_package_is_complete_hashed_replayable_and_marked_not_sent(self):
        receipt = self.receipt(FALSE_CLAIM)
        out = self.root / "package"
        with patch.object(socket, "socket", side_effect=AssertionError("the package builder must not touch the network")):
            code, result = run(["package", str(receipt), "--out", str(out), "--target", "erdos-problems", *WORDS])
        self.assertEqual(code, 0, result)
        self.assertIs(result["sent"], False)
        self.assertEqual(
            sorted(path.name for path in out.iterdir()),
            ["MANIFEST.json", "README.md", "counterexample.json", "found-by.md", "receipt.json", "replay.txt",
             "source-wording.md", "statement.md"],
        )
        self.assertEqual((out / "receipt.json").read_bytes(), receipt.read_bytes())
        self.assertEqual(json.loads((out / "counterexample.json").read_text()), {"n": 40})
        manifest = json.loads((out / "MANIFEST.json").read_text())
        self.assertIs(manifest["sent"], False)
        self.assertEqual(manifest["verdict"], "FINITE_FALSE")
        for name, digest in manifest["files"].items():
            self.assertEqual(hashlib.sha256((out / name).read_bytes()).hexdigest(), digest, name)
        self.assertIn("NOT sent", (out / "README.md").read_text())
        self.assertIn("replay receipt.json", (out / "replay.txt").read_text())
        code, replayed = run(["replay", str(out / "receipt.json")])
        self.assertEqual((code, replayed["data"]["verdict"]), (0, "RECEIPT_VERIFIED"))

    def test_a_target_that_needs_a_counterexample_refuses_a_claim_that_held(self):
        out = self.root / "package"
        code, result = run(["package", str(self.receipt(TRUE_CLAIM)), "--out", str(out), "--target", "erdos-problems", *WORDS])
        self.assertEqual((code, result["code"]), (1, "CLI_PACKAGE_COUNTEREXAMPLE_MISSING"))
        self.assertFalse(out.exists())

    def test_lean_targets_need_a_lean_file_and_keep_its_bytes(self):
        receipt = self.receipt(TRUE_CLAIM)
        out = self.root / "package"
        code, result = run(["package", str(receipt), "--out", str(out), "--target", "formal-conjectures", *WORDS])
        self.assertEqual((code, result["code"]), (1, "CLI_PACKAGE_LEAN_MISSING"))
        self.assertFalse(out.exists())
        lean = self.root / "Claim.lean"
        lean.write_bytes(b"theorem t : 1 + 1 = 2 := rfl\r\n")
        code, result = run(["package", str(receipt), "--out", str(out), "--target", "palomar", "--lean-file", str(lean), *WORDS])
        self.assertEqual(code, 0, result)
        self.assertEqual((out / "proof.lean").read_bytes(), lean.read_bytes())
        self.assertIn("proof.lean", json.loads((out / "MANIFEST.json").read_text())["files"])

    def test_a_receipt_that_does_not_replay_writes_nothing(self):
        path = self.receipt(FALSE_CLAIM)
        packet = json.loads(path.read_text())
        packet["points_checked"] = 5
        path.write_text(json.dumps(packet))
        out = self.root / "package"
        code, result = run(["package", str(path), "--out", str(out), "--target", "erdos-problems", *WORDS])
        self.assertEqual(code, 1)
        self.assertTrue(result["refused"])
        self.assertFalse(out.exists())

    def test_every_description_field_is_required_and_an_existing_folder_is_never_overwritten(self):
        receipt = self.receipt(FALSE_CLAIM)
        out = self.root / "package"
        for field in ("--statement", "--source-wording", "--source-ref", "--found-by"):
            with self.subTest(field=field):
                argv = ["package", str(receipt), "--out", str(out), "--target", "erdos-problems", *WORDS]
                at = argv.index(field)
                del argv[at:at + 2]
                code, result = run(argv)
                self.assertEqual((code, result["code"]), (1, "CLI_PACKAGE_FIELD_MISSING"))
                self.assertFalse(out.exists())
        out.mkdir()
        (out / "keep.txt").write_text("mine")
        code, result = run(["package", str(receipt), "--out", str(out), "--target", "erdos-problems", *WORDS])
        self.assertEqual((code, result["code"]), (1, "CLI_PACKAGE_OUT_EXISTS"))
        self.assertEqual((out / "keep.txt").read_text(), "mine")


if __name__ == "__main__":
    unittest.main()
