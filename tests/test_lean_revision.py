import copy
import json
from pathlib import Path
import unittest

from mathcase.connect import lean_revision


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "proofs" / "r0b" / "MathCaseR0b.lean").read_text(encoding="utf-8")


class LeanRevisionTests(unittest.TestCase):
    def test_case_info_freezes_target_and_helper(self):
        info = lean_revision.case_info()
        self.assertEqual(info["case_id"], "r0b-nat-add-assoc-v1")
        self.assertEqual(info["helper_lemmas"], ["Nat.add_succ"])
        self.assertIn("all natural numbers", info["target_description"])

    def test_flawed_and_corrected_attempts_return_real_lean_diagnostic(self):
        flawed = SOURCE.replace("rw [ih]", "exact ih")
        rejected = lean_revision.check_lean_revision(flawed, attempt_label="flawed-induction-step")
        self.assertEqual(rejected["status"], "target_rejected")
        self.assertIn("Type mismatch", rejected["diagnostics"])
        accepted = lean_revision.check_lean_revision(SOURCE, attempt_label="corrected-induction-step")
        self.assertEqual(accepted["status"], "target_accepted")
        self.assertEqual(accepted["helper_lemmas"], ["Nat.add_succ"])
        self.assertEqual(lean_revision.replay_lean_revision(accepted)["status"], "REPLAY_MATCH")
        self.assertEqual(lean_revision.replay_lean_revision(rejected)["status"], "REPLAY_MATCH")

    def test_changed_target_and_rehashed_receipt_are_rejected(self):
        with self.assertRaisesRegex(lean_revision.LeanRevisionError, "TARGET_MISMATCH"):
            lean_revision.check_lean_revision(SOURCE, "(n m k : Nat), (n + m) + k = n + (k + m)")
        accepted = lean_revision.check_lean_revision(SOURCE)
        altered = copy.deepcopy(accepted)
        altered["status"] = "target_rejected"
        altered["receipt_sha256"] = lean_revision._sha_value({k: v for k, v in altered.items() if k != "receipt_sha256"})
        self.assertEqual(lean_revision.replay_lean_revision(altered)["status"], "REPLAY_MISMATCH")


if __name__ == "__main__":
    unittest.main()
