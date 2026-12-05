import unittest

from mathcase.connect import decimal_arithmetic_v2, projection


class DecimalArithmeticV2Tests(unittest.TestCase):
    def test_exact_leading_dot_and_changed_claim(self):
        true = decimal_arithmetic_v2.check_arithmetic(".5 * 2 = 1")["data"]
        false = decimal_arithmetic_v2.check_arithmetic(".5 * 2 = 10")["data"]
        self.assertEqual(true["verdict"], "ARITHMETIC_TRUE")
        self.assertEqual(false["verdict"], "ARITHMETIC_FALSE")
        self.assertEqual(decimal_arithmetic_v2.verify_arithmetic_receipt(true["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
        changed = dict(true["receipt"], right="10")
        with self.assertRaises(projection.ConnectRefusal) as error:
            decimal_arithmetic_v2.verify_arithmetic_receipt(changed)
        self.assertEqual(error.exception.code, "ARITHMETIC_RECEIPT_MISMATCH")

    def test_legacy_receipts_are_replayed_or_classified(self):
        affected = {
            "schema": "mathcase-decimal-rational-equality-v1",
            "claim": ".5 * 2 = 1",
            "left": "10",
            "right": "1",
            "verdict": "ARITHMETIC_FALSE",
            "receipt_sha256": "eb6391e7095e35c6045b68c98bd917460fb2729293298295ec420380dd693117",
        }
        unchanged = {
            "schema": "mathcase-decimal-rational-equality-v1",
            "claim": "0.5 * 2 = 1",
            "left": "1",
            "right": "1",
            "verdict": "ARITHMETIC_TRUE",
            "receipt_sha256": "590765deeff868676c9842e4c29038ccb9123e90175aa7cd1f9b4aa39f2372d2",
        }
        unsupported = {
            "schema": "mathcase-decimal-rational-equality-v1",
            "claim": "3 = 3!",
            "left": "3",
            "right": "3",
            "verdict": "ARITHMETIC_TRUE",
            "receipt_sha256": "81d9bc7f20cf68a7d402c6516045e07d9a43440929848a9b9e50c3a2cd953e68",
        }
        self.assertEqual(decimal_arithmetic_v2.replay_legacy_receipt(affected)["data"]["verdict"], "LEGACY_RECEIPT_SUPERSEDED")
        self.assertEqual(decimal_arithmetic_v2.replay_legacy_receipt(unchanged)["data"]["verdict"], "RECEIPT_VERIFIED")
        self.assertEqual(decimal_arithmetic_v2.replay_legacy_receipt(unsupported)["data"]["verdict"], "LEGACY_RECEIPT_REVIEW_REQUIRED")
        forged = dict(unchanged, left="2")
        with self.assertRaises(projection.ConnectRefusal) as error:
            decimal_arithmetic_v2.replay_legacy_receipt(forged)
        self.assertEqual(error.exception.code, "ARITHMETIC_RECEIPT_MISMATCH")


if __name__ == "__main__":
    unittest.main()
