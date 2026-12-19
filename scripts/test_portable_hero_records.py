"""Integrity and clean-state checks for the real saved hero fallback."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest

import portable_hero_records as saved


class PortableHeroRecordsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="mathcase-portable-hero-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        source = Path(__file__).resolve().parents[1] / "docs" / "portable-hero"
        shutil.copytree(source, self.root / "docs" / "portable-hero")

    def test_clean_checkout_reopens_both_real_model_attempts_and_costs(self):
        self.assertFalse((self.root / "data").exists())
        run = saved.portable_hero_run(self.root, saved.RUN_ID)
        self.assertEqual(run["status"], "COMPLETED")
        self.assertTrue(run["solved"])
        self.assertEqual(run["provider_call_count"], 2)
        self.assertEqual(run["run_cost_entry_count"], 4)
        self.assertEqual([x["outcome"] for x in run["attempts"]], ["REJECTED", "PASS"])
        self.assertIn("Nat.Prime.dvd_of_dvd_pow", run["proof"])
        self.assertEqual(sum(x["cost_micros"] for x in run["attempts"]), 660)
        self.assertEqual(run["provider_calls_on_open"], 0)
        paths = [x["path"] for x in run["artifacts"]]
        self.assertEqual(sum(x.endswith(".request.json") for x in paths), 2)
        self.assertEqual(sum(x.endswith(".response.json") for x in paths), 2)
        self.assertEqual(sum(x.endswith(".receipt.json") for x in paths), 2)
        self.assertEqual(sum("/lean-receipts/" in x for x in paths), 3)
        self.assertFalse((self.root / "data").exists(), "Opening evidence must not restore executable owner state")

    def test_stdout_is_an_explicit_path_redacted_derivative(self):
        path = saved.RUN_PREFIX + "/stdout.txt"
        raw = saved.read_portable_artifact(self.root, path)
        self.assertEqual(raw, b"provider-solve.json\n")
        self.assertNotIn(b"C:\\Dev\\MathCase", raw)
        run = saved.portable_hero_run(self.root, saved.RUN_ID)
        self.assertTrue(run["solved"])
        manifest = json.loads((self.root / saved.MANIFEST_PATH).read_text())
        entry = next(item for item in manifest["artifacts"] if item["source_checkout_path"] == path)
        self.assertEqual(entry["derivation"]["kind"], "PORTABLE_PATH_REDACTION")
        self.assertEqual(entry["derivation"]["original_sha256"], "4bd3916a25fa2f29e06c8e2dc9b35db80b236942a3a03f6d0c2c7c819d0d644c")

    def test_source_binding_preserves_original_identity(self):
        path = "data/local/staging/problem-queue/experimental-campaign/post30-prime-divisibility-r1/source-binding.json"
        binding = json.loads(saved.read_portable_artifact(self.root, path))
        self.assertIn("PROVIDER_INPUT_ONE_EXACT_CONTEXT", binding["allowed_uses"])
        self.assertEqual(binding["exact_lean_statement"], "∀ (p n : Nat), p.Prime → p ∣ n ^ 2 → p ∣ n")
        physical = saved.portable_artifact_path(self.root, path)
        self.assertTrue(physical.is_relative_to(self.root / "docs/portable-hero/evidence"))
        self.assertEqual(physical.read_bytes(), saved.read_portable_artifact(self.root, path))

    def test_original_symlink_is_not_masked_by_packaged_copy(self):
        path = saved.RUN_PREFIX + "/problem.json"
        original = self.root / path
        original.parent.mkdir(parents=True)
        target = self.root / "linked-problem.json"
        target.write_bytes(saved.read_portable_artifact(self.root, path))
        try:
            original.symlink_to(target)
        except OSError as exc:
            self.skipTest("Host does not allow test symlinks: " + str(exc))
        with self.assertRaisesRegex(ValueError, "link or reparse"):
            saved.portable_artifact_path(self.root, path)

    def test_changed_local_original_is_never_masked_by_packaged_copy(self):
        path = saved.RUN_PREFIX + "/provider-solve.json"
        original = self.root / path
        original.parent.mkdir(parents=True)
        original.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "changed"):
            saved.portable_hero_run(self.root, saved.RUN_ID)

    def test_tampered_first_rejected_attempt_fails_whole_run(self):
        manifest = json.loads((self.root / saved.MANIFEST_PATH).read_text())
        entry = next(x for x in manifest["artifacts"] if x["source_checkout_path"].endswith("provider-call-03fc4531d62acfb94a871d921ad5bc67.response.json"))
        (self.root / saved.PACKAGE_PREFIX / entry["path"]).write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "changed"):
            saved.portable_hero_run(self.root, saved.RUN_ID)

    def test_tampered_manifest_cannot_bless_changed_payload(self):
        path = self.root / saved.MANIFEST_PATH
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "manifest changed"):
            saved.portable_hero_run(self.root, saved.RUN_ID)

    def test_existing_changed_costs_are_not_masked_by_subset(self):
        path = self.root / "data/local/verification/proofdesk-ui-dispatch-r1/cost-ledger.jsonl"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"{}\n")
        with self.assertRaisesRegex(ValueError, "costs"):
            saved.portable_hero_run(self.root, saved.RUN_ID)

    def test_arbitrary_paths_and_different_runs_are_refused(self):
        with self.assertRaises(ValueError):
            saved.read_portable_artifact(self.root, "../../secret")
        with self.assertRaises(ValueError):
            saved.portable_hero_run(self.root, saved.RUN_ID + "-different")


if __name__ == "__main__":
    unittest.main()
