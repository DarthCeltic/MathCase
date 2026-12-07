import importlib.util
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("three_way_parity", ROOT / "scripts" / "three_way_parity.py")
assert SPEC and SPEC.loader
parity = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(parity)


class ThreeWayParityTests(unittest.TestCase):
    def test_unmatched_board_controls_are_explicit(self):
        self.assertEqual(len(parity.UNMATCHED_BOARD_QUESTIONS), 4)
        self.assertIn("hello", parity.UNMATCHED_BOARD_QUESTIONS)

    def test_contract_is_nonempty_and_has_stable_answer_fields(self):
        rows = parity._load_contract(ROOT / "config" / "plain_question_contract.json")
        self.assertGreaterEqual(len(rows), 30)
        self.assertTrue(all(isinstance(row["question"], str) for row in rows))

    def test_projection_keeps_declines_and_receipts_distinct(self):
        checked = parity._projection({
            "answer_sentence": "2 + 2 = 4",
            "status": "NATIVE_CHECKED",
            "receipt": {"verdict": "ARITHMETIC_TRUE", "receipt_sha256": "a" * 64},
        })
        declined = parity._projection({
            "answer_sentence": "This kind is not covered yet.",
            "status": "NEEDS_FORMALIZATION_REVIEW",
        })
        self.assertEqual(checked["verdict"], "ARITHMETIC_TRUE")
        self.assertEqual(checked["receipt_sha256"], "a" * 64)
        self.assertIsNone(declined["verdict"])
        self.assertIsNone(declined["receipt_sha256"])

    def test_compare_rejects_sentence_verdict_or_digest_drift(self):
        source = [{"question": "2 + 2?", "answer_sentence": "2 + 2 = 4", "verdict": "ARITHMETIC_TRUE", "receipt_sha256": "a" * 64}]
        same = [dict(source[0])]
        self.assertTrue(parity._compare(source, same, same)[0]["same_on_source_board_host"])
        changed = [dict(source[0], answer_sentence="2 + 2 = 5")]
        self.assertFalse(parity._compare(source, changed, same)[0]["same_on_source_board_host"])
        changed_digest = [dict(source[0], receipt_sha256="b" * 64)]
        self.assertFalse(parity._compare(source, same, changed_digest)[0]["same_on_source_board_host"])


if __name__ == "__main__":
    unittest.main()
