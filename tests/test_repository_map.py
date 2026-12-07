"""The repository map covers every top-level tree entry."""
from __future__ import annotations

import subprocess
import unittest
from pathlib import Path


class RepositoryMapTests(unittest.TestCase):
    def test_covers_top_level_tree(self) -> None:
        root = Path(__file__).resolve().parents[1]
        env = {key: value for key, value in __import__("os").environ.items()}
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY"):
            env.pop(key, None)
        result = subprocess.run(
            ["git", "-C", str(root), "ls-tree", "--name-only", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        entries = {line for line in result.stdout.splitlines() if line}
        map_text = (root / "docs" / "REPOSITORY-MAP.md").read_text(encoding="utf-8")
        missing = [entry for entry in sorted(entries) if f"| `{entry}` |" not in map_text]
        self.assertEqual([], missing, f"repository map missing top-level entries: {missing}")

