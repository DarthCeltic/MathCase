import copy
import hashlib
import json
import unittest

from mathcase.connect import catalog, decimal_arithmetic, decimal_arithmetic_v2, projection


class DecimalArithmeticV2Tests(unittest.TestCase):
    def test_finite_decimals_and_signed_forms_are_exact(self):
        cases = {
            ".5 * 2 = 1": ("ARITHMETIC_TRUE", "1", "1"),
            ".5 * 2 = 10": ("ARITHMETIC_FALSE", "1", "10"),
            "-0.5 + 1 = 0.5": ("ARITHMETIC_TRUE", "1/2", "1/2"),
            "  Evaluate 10/4 = 2.5.  ": ("ARITHMETIC_TRUE", "5/2", "5/2"),
            "0.1 + 0.2 = 0.30000000000000004": ("ARITHMETIC_FALSE", "3/10", "7500000000000001/25000000000000000"),
        }
        for claim, expected in cases.items():
            with self.subTest(claim=claim):
                data = decimal_arithmetic_v2.check_arithmetic(claim)["data"]
                self.assertEqual(data["receipt"]["schema"], decimal_arithmetic_v2.SCHEMA)
                self.assertEqual(data["receipt"]["interpretation_version"], decimal_arithmetic_v2.INTERPRETATION_VERSION)
                self.assertEqual((data["verdict"], data["receipt"]["left"], data["receipt"]["right"]), expected)
                self.assertEqual(decimal_arithmetic_v2.verify_arithmetic_receipt(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
                self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_unsupported_factorial_and_recurring_notation_decline(self):
        for claim in ("3 = 3!", "6 = 3!", "1 = 0.999...", "0.999 = 0.999..."):
            with self.subTest(claim=claim), self.assertRaises(projection.ConnectRefusal) as refused:
                decimal_arithmetic_v2.check_arithmetic(claim)
            self.assertEqual(refused.exception.code, "ARITHMETIC_UNSUPPORTED_NOTATION")

    def test_legacy_affected_receipt_is_superseded_but_unaffected_receipt_replays(self):
        affected = decimal_arithmetic.check_arithmetic(".5 * 2 = 10")["data"]["receipt"]
        outcome = decimal_arithmetic_v2.verify_arithmetic_receipt(affected)["data"]
        self.assertEqual(outcome["verdict"], "LEGACY_RECEIPT_SUPERSEDED")
        self.assertEqual(outcome["corrected_check"]["left"], "1")
        self.assertEqual(outcome["corrected_check"]["verdict"], "ARITHMETIC_FALSE")
        unaffected = decimal_arithmetic.check_arithmetic("1/2 + 1/2 = 1")["data"]["receipt"]
        self.assertEqual(decimal_arithmetic_v2.verify_arithmetic_receipt(unaffected)["data"]["verdict"], "RECEIPT_VERIFIED")
        self.assertEqual(catalog.replay(affected)["data"]["verdict"], "LEGACY_RECEIPT_SUPERSEDED")

    def test_legacy_changed_receipt_is_rejected_even_with_recomputed_digest(self):
        original = decimal_arithmetic.check_arithmetic("1/2 + 1/2 = 1")["data"]["receipt"]
        altered = copy.deepcopy(original)
        altered["left"] = "2"
        with self.assertRaises(projection.ConnectRefusal) as refused:
            decimal_arithmetic_v2.verify_arithmetic_receipt(altered)
        self.assertEqual(refused.exception.code, "ARITHMETIC_RECEIPT_MISMATCH")

    def test_v2_rehashed_wrong_verdict_is_rejected(self):
        receipt = decimal_arithmetic_v2.check_arithmetic(".5 * 2 = 1")["data"]["receipt"]
        altered = copy.deepcopy(receipt)
        altered["verdict"] = "ARITHMETIC_FALSE"
        canonical = {key: value for key, value in altered.items() if key != "receipt_sha256"}
        altered["receipt_sha256"] = hashlib.sha256(
            json.dumps(canonical, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        with self.assertRaises(projection.ConnectRefusal) as refused:
            decimal_arithmetic_v2.verify_arithmetic_receipt(altered)
        self.assertEqual(refused.exception.code, "ARITHMETIC_RECEIPT_MISMATCH")

    def test_catalog_and_mcp_arithmetic_use_v2(self):
        checked = catalog.check_case("rational-arithmetic", {"claim": ".5 * 2 = 1"})["data"]
        self.assertEqual(checked["receipt"]["schema"], decimal_arithmetic_v2.SCHEMA)
        self.assertEqual(checked["verdict"], "ARITHMETIC_TRUE")


if __name__ == "__main__":
    unittest.main()
