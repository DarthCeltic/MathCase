"""The ordinary case readers must work with the shipped files and no owner data."""
import shutil
import tempfile
import unittest
from pathlib import Path

import serve_ui_preview as preview


class PortableNormalCaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        original = Path(__file__).resolve().parents[1]
        for relative in ("docs/portable-hero", "proofs/first-rung/evidence/prime-sqrt2-model-reuse-r2",
                         "proofs/first-rung/evidence/composite-counterexample-r1"):
            shutil.copytree(original / relative, self.root / relative)
        for relative in ("proofs/first-rung/MathCasePrimeInfiniteDescent.lean",
                         "proofs/first-rung/MathCaseSqrtTwoInfiniteDescent.lean", "scripts/hero_counterexample.py"):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original / relative, target)

    def test_normal_parent_child_and_counterexample_need_no_owner_data(self):
        parent = preview._prime_model_case_context(self.root, None)
        self.assertEqual(parent["selected_run"]["status"], "PASSED")
        self.assertEqual([item["outcome"] for item in parent["provider_attempts"]], ["REJECTED", "PASS"])
        self.assertEqual(parent["checked_counterexample"]["status"], "COUNTEREXAMPLE_CHECKED")
        child = preview._prime_child_case_context(self.root, None)
        self.assertEqual(child["selected_run"]["status"], "COMPILED_REUSE_PASS")
        self.assertIn(child["parent_reuse"]["application"], child["selected_run"]["proof"])
        self.assertEqual(child["parent_reuse"]["proof_sha256"], parent["selected_run"]["proof_sha256"])
        self.assertFalse((self.root / "data/local").exists())

    def test_changed_child_source_is_refused(self):
        path = self.root / "proofs/first-rung/MathCaseSqrtTwoInfiniteDescent.lean"
        path.write_bytes(path.read_bytes() + b"\n-- changed\n")
        with self.assertRaises(ValueError):
            preview._prime_child_case_context(self.root, None)


if __name__ == "__main__":
    unittest.main()
