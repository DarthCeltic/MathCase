import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from mathcase.connect import projection, receipt_tools


class ArithmeticTests(unittest.TestCase):
    def test_exact_values_and_verdicts(self):
        for claim, left, right in [
            ("(7/12 + 5/18) * 36 = 31", "31", "31"),
            ("1/10 + 2/10 = 3/10", "3/10", "3/10"),
            ("3-5 = -2", "-2", "-2"),
            ("(7/12 + 5/18) * 36 = 32", "31", "32"),
            ("2^-3 = 1/8", "1/8", "1/8"),
            ("-2^2 = -4", "-4", "-4"),
            ("2^3^2 = 512", "512", "512"),
            ("0^0 = 1", "1", "1"),
        ]:
            with self.subTest(claim=claim):
                data = receipt_tools.check_arithmetic(claim)["data"]
                rcpt = data["receipt"]
                verdict = "ARITHMETIC_TRUE" if left == right else "ARITHMETIC_FALSE"
                self.assertEqual((rcpt["claim"], rcpt["left"], rcpt["right"]), (claim, left, right))
                self.assertEqual((data["verdict"], rcpt["verdict"]), (verdict, verdict))
                self.assertEqual(receipt_tools.verify_arithmetic_receipt(rcpt)["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_invalid_claims_have_domain_or_limit_codes(self):
        cases = {
            "1/0 = 0": "ARITHMETIC_DIVISION_BY_ZERO",
            "0^-1 = 0": "ARITHMETIC_DIVISION_BY_ZERO",
            "4^(1/2) = 2": "ARITHMETIC_NONINTEGER_EXPONENT",
            "2^101 = 0": "ARITHMETIC_LIMIT_EXCEEDED",
            "10^100 * 10 = 1": "ARITHMETIC_LIMIT_EXCEEDED",
            "+".join(["1"] * 34) + " = 34": "ARITHMETIC_LIMIT_EXCEEDED",
            "1 2 = 12": "ARITHMETIC_INPUT_INVALID",
            "1//2 = 0": "ARITHMETIC_INPUT_INVALID",
            "2**3 = 8": "ARITHMETIC_INPUT_INVALID",
            "2.4.1 = 12/5": "ARITHMETIC_INPUT_INVALID",
            "1 == 1": "ARITHMETIC_INPUT_INVALID",
            "foo() = 1": "ARITHMETIC_INPUT_INVALID",
        }
        for claim, code in cases.items():
            with self.subTest(claim=claim), self.assertRaises(projection.ConnectRefusal) as exc:
                receipt_tools.check_arithmetic(claim)
            self.assertEqual(exc.exception.code, code)

    def test_replay_rejects_semantic_damage_even_with_a_fresh_digest(self):
        receipt = receipt_tools.check_arithmetic("3-5 = -2")["data"]["receipt"]
        altered = {**receipt, "left": "8"}
        core = {key: value for key, value in altered.items() if key != "receipt_sha256"}
        canonical = json.dumps(core, separators=(",", ":"), sort_keys=True).encode()
        altered["receipt_sha256"] = hashlib.sha256(canonical).hexdigest()
        for invalid in (altered, {**receipt, "extra": True}, {"schema": receipt_tools.SCHEMA}, {}):
            with self.subTest(invalid=invalid), self.assertRaises(projection.ConnectRefusal) as exc:
                receipt_tools.verify_arithmetic_receipt(invalid)
            self.assertEqual(exc.exception.code, "ARITHMETIC_RECEIPT_MISMATCH")

    def test_standard_library_replay_exit_codes(self):
        root = Path(__file__).resolve().parents[1]
        receipt = receipt_tools.check_arithmetic("8/3 = 8/3")["data"]["receipt"]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "receipt.json"
            cmd = [sys.executable, "-S", "-B", "-m", "mathcase.connect.receipt_tools", str(path)]
            for value, expected in [(receipt, 0), ({**receipt, "right": "9/3"}, 1)]:
                path.write_text(json.dumps(value), encoding="utf-8")
                result = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
                self.assertEqual(result.returncode, expected, result.stderr)
                answer = json.loads(result.stdout)
                if expected:
                    self.assertEqual(answer["code"], "ARITHMETIC_RECEIPT_MISMATCH")
                else:
                    self.assertEqual(answer["data"]["verdict"], "RECEIPT_VERIFIED")
