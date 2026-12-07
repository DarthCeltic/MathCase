import hashlib
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class DocumentationIndexTests(unittest.TestCase):
    def test_index_has_short_start_reference_and_frozen_history(self):
        text = (ROOT / "docs" / "README.md").read_text(encoding="utf-8")
        self.assertIn("## Start here", text)
        self.assertIn("## Reference", text)
        self.assertIn("## History (frozen)", text)
        start = text.split("## Start here", 1)[1].split("## Reference", 1)[0]
        self.assertEqual(sum(1 for line in start.splitlines() if re.match(r"^\d+\. ", line)), 6)

    def test_moved_historical_pair_is_byte_exact(self):
        # SHA-256 of each file at docs/<name> on main 8ca38810, before the move.
        # Pinned here because a shallow CI checkout has no history to read.
        expected = {
            "scoreboard-20261204-v2-arithmetic-historical.json":
                "3fc710e9014aa552ebf3643b0d301ad9dc476ecfee3ad857b74be748b74be59f",
            "scoreboard-20261204-v2-arithmetic-historical.md":
                "d1fd8ce6e9f6a056bba988160eee925f56c3679d3aa5f26c63b73d3f4ccb382e",
        }
        for name, digest in expected.items():
            current = ROOT / "docs" / "history" / name
            self.assertTrue(current.is_file(), name)
            self.assertFalse((ROOT / "docs" / name).exists(), name)
            self.assertEqual(hashlib.sha256(current.read_bytes()).hexdigest(), digest, name)
