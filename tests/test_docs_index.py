import hashlib
import re
import subprocess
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
        for name in (
            "scoreboard-20261204-v2-arithmetic-historical.json",
            "scoreboard-20261204-v2-arithmetic-historical.md",
        ):
            old = f"docs/{name}"
            current = ROOT / "docs" / "history" / name
            self.assertTrue(current.is_file(), name)
            revisions = subprocess.run(
                ["git", "rev-list", "--all", "--", old],
                cwd=ROOT,
                check=True,
                capture_output=True,
                encoding="utf-8",
            ).stdout.splitlines()
            revision = next(
                revision
                for revision in revisions
                if subprocess.run(
                    ["git", "cat-file", "-e", f"{revision}:{old}"],
                    cwd=ROOT,
                    check=False,
                    capture_output=True,
                    encoding="utf-8",
                ).returncode == 0
            )
            result = subprocess.run(
                ["git", "show", f"{revision}:{old}"],
                cwd=ROOT,
                check=True,
                capture_output=True,
                encoding="utf-8",
            )
            old_bytes = result.stdout.encode("utf-8")
            self.assertEqual(hashlib.sha256(old_bytes).digest(), hashlib.sha256(current.read_bytes()).digest(), name)
