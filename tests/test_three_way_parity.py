import copy
import hashlib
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


SAFE_INTEGER = 2**53 - 1


def _integers_beyond_safe(value, path=""):
    if isinstance(value, bool):
        return
    if isinstance(value, int) and abs(value) > SAFE_INTEGER:
        yield path
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _integers_beyond_safe(item, f"{path}/{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _integers_beyond_safe(item, f"{path}[{index}]")


def _digest(receipt):
    core = {key: value for key, value in receipt.items() if key != "receipt_sha256"}
    return hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()


def _limits_as_integers(receipt):
    """The earlier spelling: a limit beyond the safe range written as a plain integer, digest recomputed."""
    old = copy.deepcopy(receipt)
    changed = False
    for name, value in list(old.get("limits", {}).items()):
        if isinstance(value, str) and value.isdigit() and int(value) > SAFE_INTEGER:
            old["limits"][name] = int(value)
            changed = True
    old["receipt_sha256"] = _digest(old)
    return old if changed else None


class ReceiptLimitSpellingTests(unittest.TestCase):
    """Issue 190: one revision must write a limit one way, and receipts written the earlier way must still replay."""

    @classmethod
    def setUpClass(cls):
        from mathcase.connect import catalog
        from mathcase.connect.fraction_server import mathcase_plain_question

        cls.catalog = catalog
        rows = parity._load_contract(ROOT / "config" / "plain_question_contract.json")
        cls.receipts = []
        for row in rows:
            receipt = mathcase_plain_question(row["question"])["data"].get("receipt")
            if isinstance(receipt, dict) and receipt.get("receipt_sha256"):
                cls.receipts.append((row["question"], receipt))

    def test_no_receipt_carries_an_integer_a_browser_would_change(self):
        offenders = [(question, path) for question, receipt in self.receipts for path in _integers_beyond_safe(receipt)]
        self.assertEqual(offenders, [])

    def test_every_receipt_replays_under_both_spellings_of_its_limits(self):
        spelled = 0
        for question, receipt in self.receipts:
            self.assertEqual(self.catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED", question)
            earlier = _limits_as_integers(receipt)
            if earlier is None:
                continue
            spelled += 1
            self.assertNotEqual(earlier["receipt_sha256"], receipt["receipt_sha256"], question)
            self.assertEqual(self.catalog.replay(earlier)["data"]["verdict"], "RECEIPT_VERIFIED", question)
            tampered = dict(earlier, answer="tampered")
            with self.assertRaises(Exception, msg=question):
                self.catalog.replay(tampered)
        self.assertGreaterEqual(spelled, 28)

    def test_saved_receipts_from_the_integer_spelling_replay_in_each_family(self):
        saved = json.loads((ROOT / "tests" / "fixtures" / "receipts_integer_limits_before_issue_190.json").read_text(encoding="utf-8"))
        self.assertEqual([item["family"] for item in saved["receipts"]], ["statistics", "calculus", "exponents"])
        for item in saved["receipts"]:
            receipt = item["receipt"]
            self.assertTrue(any(isinstance(value, int) and value > SAFE_INTEGER for value in receipt["limits"].values()), item["family"])
            self.assertEqual(_digest(receipt), receipt["receipt_sha256"], item["family"])
            replayed = self.catalog.replay(receipt)["data"]
            self.assertEqual(replayed["verdict"], "RECEIPT_VERIFIED", item["family"])
            # The replay never re-hashes the saved receipt: it reports what today's engine writes, which differs.
            self.assertEqual(replayed["receipt"]["receipt_sha256"], item["current_receipt_sha256"], item["family"])
            self.assertNotEqual(replayed["receipt"]["receipt_sha256"], receipt["receipt_sha256"], item["family"])
            self.assertFalse(any(isinstance(value, int) and value > SAFE_INTEGER for value in replayed["receipt"]["limits"].values()))
            fresh = dict(self.receipts_by_question()[item["question"]])
            self.assertEqual(fresh["receipt_sha256"], item["current_receipt_sha256"], item["family"])

    def receipts_by_question(self):
        return dict(self.receipts)

    def test_replay_sample_covers_every_receipt_family(self):
        sample = parity._replay_sample([receipt for _, receipt in self.receipts])
        every = {receipt["schema"] for _, receipt in self.receipts}
        self.assertEqual({receipt["schema"] for receipt in sample}, every)
        self.assertEqual(sample[:5], [receipt for _, receipt in self.receipts][:5])
        self.assertEqual(len(sample), len({id(receipt) for receipt in sample}))


if __name__ == "__main__":
    unittest.main()
