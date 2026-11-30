import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from mathcase.connect.fraction_receipt import verify_fraction_receipt
from mathcase.connect.fractions import check_fraction


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "fraction-identity" / "fraction-157.receipt.json"
DENOMINATORS = ["40", "2094", "6575160"]


class FractionCLITests(unittest.TestCase):
    def run_cli(self, *arguments):
        optimize = ["-O"] if sys.flags.optimize else []
        result = subprocess.run(
            [sys.executable, "-B", *optimize, "-m", "mathcase.connect.fraction_cli", *map(str, arguments)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.stderr, "")
        return result.returncode, json.loads(result.stdout)

    def test_check_and_save_match_the_public_example(self):
        expected = check_fraction("157", DENOMINATORS)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "new.receipt.json"
            exit_code, result = self.run_cli("check", "157", *reversed(DENOMINATORS), "--receipt", path)
            self.assertEqual(exit_code, 0)
            self.assertEqual(result, expected)
            original = path.read_bytes()
            self.assertEqual(original, EXAMPLE.read_bytes())
            self.assertEqual(self.run_cli("verify", path), (0, expected))

            exit_code, result = self.run_cli("check", "157", *DENOMINATORS, "--receipt", path)
            self.assertEqual(exit_code, 2)
            self.assertEqual(result["code"], "FRACTION_RECEIPT_EXISTS")
            self.assertEqual(path.read_bytes(), original)

    def test_verify_authentic_receipt(self):
        expected = check_fraction("157", DENOMINATORS)
        receipt = json.loads(EXAMPLE.read_bytes())
        self.assertEqual(verify_fraction_receipt(receipt), expected)
        self.assertEqual(self.run_cli("verify", EXAMPLE), (0, expected))

    def test_false_identity_is_checked_and_its_receipt_replays(self):
        denominators = [*DENOMINATORS[:2], "6575161"]
        expected = check_fraction("157", denominators)
        self.assertEqual(expected["data"]["verdict"], "IDENTITY_FALSE")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "false.receipt.json"
            self.assertEqual(self.run_cli("check", "157", *denominators, "--receipt", path), (1, expected))
            self.assertEqual(self.run_cli("verify", path), (0, expected))

    def test_invalid_input_returns_a_failing_exit(self):
        for target, denominators in [
            ("1", DENOMINATORS),
            ("157", ["40", "40", "6575160"]),
            ("157", ["40", "2094", "6" * 81]),
        ]:
            with self.subTest(target=target, denominators=denominators):
                exit_code, result = self.run_cli("check", target, *denominators)
                self.assertEqual(exit_code, 2)
                self.assertEqual(result["code"], "FRACTION_INPUT_INVALID")

    def test_damaged_receipts_fail_even_when_digest_is_recomputed(self):
        original = json.loads(EXAMPLE.read_bytes())
        wrong_digest = {**original, "receipt_sha256": "0" * 64}
        wrong_verdict = {**original, "verdict": "IDENTITY_FALSE"}
        wrong_order = {**original, "denominators": list(reversed(DENOMINATORS))}
        for modified in (wrong_verdict, wrong_order):
            core = {key: value for key, value in modified.items() if key != "receipt_sha256"}
            modified["receipt_sha256"] = hashlib.sha256(
                json.dumps(core, separators=(",", ":")).encode("utf-8")
            ).hexdigest()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "damaged.receipt.json"
            for modified in (wrong_digest, wrong_verdict, wrong_order):
                with self.subTest(modified=modified):
                    path.write_text(json.dumps(modified), encoding="utf-8")
                    exit_code, result = self.run_cli("verify", path)
                    self.assertEqual(exit_code, 2)
                    self.assertEqual(result["code"], "FRACTION_RECEIPT_MISMATCH")

    def test_verify_rejects_malformed_and_oversized_files(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.receipt.json"
            for raw, code in [
                (b"{", "FRACTION_RECEIPT_INVALID"),
                (EXAMPLE.read_bytes().rstrip()[:-1] + b', "extra": NaN}', "FRACTION_RECEIPT_INVALID"),
                (b" " * 4097, "FRACTION_RECEIPT_TOO_LARGE"),
            ]:
                with self.subTest(code=code):
                    path.write_bytes(raw)
                    exit_code, result = self.run_cli("verify", path)
                    self.assertEqual(exit_code, 2)
                    self.assertEqual(result["code"], code)

    def test_python_verification_does_not_mutate_its_input(self):
        original = json.loads(EXAMPLE.read_bytes())
        receipt = copy.deepcopy(original)
        receipt["label"] = "My note"
        self.assertEqual(verify_fraction_receipt(receipt)["data"]["receipt"], original)
        self.assertEqual(receipt, {**original, "label": "My note"})
