"""The generated package registry is complete and safe to use for discovery."""

from __future__ import annotations

import subprocess
import sys
import unittest

from mathcase.connect import catalog, registry


class CaseRegistryTests(unittest.TestCase):
    def test_production_package_counts_and_orphans_are_bound(self):
        summary = registry.summary()
        self.assertEqual(summary["packages"], 79)
        self.assertEqual(summary["cataloged"], 47)
        self.assertEqual(summary["indexed"], 50)
        self.assertEqual(summary["runner_wired"], 25)
        self.assertEqual(summary["runnable"], 25)
        self.assertEqual(summary["orphaned"], 0)
        self.assertEqual(registry.entries(status="orphaned"), [])

    def test_pointers_are_inside_the_checkout(self):
        root = registry.PROJECT_ROOT
        for row in registry.entries():
            with self.subTest(package=row["id"]):
                self.assertTrue((root / row["path"]).is_dir())
                pointers = row["pointers"]
                if pointers["readme"]:
                    self.assertTrue((root / pointers["readme"]).is_file())
                for pointer in pointers["entrypoints"] + pointers["inputs"] + pointers["receipts"]:
                    self.assertTrue((root / pointer).is_file(), pointer)
                receipt_format = pointers["receipt_format"]
                self.assertIn(receipt_format["kind"], {"package-native", "package-native-undisclosed"})
                self.assertIsInstance(receipt_format["extensions"], list)
                self.assertTrue(receipt_format["verification"])

    def test_generator_is_deterministic_at_the_pinned_revision(self):
        result = subprocess.run(
            [sys.executable, "-B", "scripts/build_case_registry.py", "--check"],
            cwd=registry.PROJECT_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS_CASE_REGISTRY 79 packages", result.stdout)

    def test_live_connector_exposes_registry_metadata_without_changing_wire_cases(self):
        result = catalog.find_case()
        self.assertEqual(result["data"]["registry"]["packages"], 79)
        evidence = catalog.get_evidence("kit-order")
        self.assertEqual(evidence["data"]["registry"]["kind"], "connector-only")
        self.assertEqual(evidence["data"]["case_id"], "kit-order")

