import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ScriptsIndexTests(unittest.TestCase):
    def test_frozen_egyptian_versions_and_current_endpoint_are_listed(self):
        index = (ROOT / "scripts" / "README.md").read_text(encoding="utf-8")
        self.assertIn("The current campaign endpoint is **v9**", index)
        for version in range(2, 10):
            self.assertRegex(index, rf"\| v{version} \|", f"v{version} missing")
            for prefix in ("export", "verify", "test_verify"):
                self.assertTrue(
                    (ROOT / "scripts" / f"{prefix}_egyptian_fraction_witness_stream_v{version}.py").is_file()
                )
        self.assertTrue((ROOT / "scripts" / "search_egyptian_fraction_n1mod12_range_v10.py").is_file())
