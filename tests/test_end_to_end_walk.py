"""Executable contract for the item-8 local end-to-end walk."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
WALK = ROOT / "scripts" / "end_to_end_walk.py"


class EndToEndWalkTests(unittest.TestCase):
    def test_walk_runs_in_the_pinned_go_environment(self) -> None:
        go = shutil.which("go")
        if go is None:
            self.skipTest("Go is not installed on this runner")
        version = subprocess.run([go, "version"], capture_output=True, text=True, check=False)
        if "go1.27.4" not in version.stdout:
            self.skipTest("the workbench requires the pinned Go 1.27.4 environment")
        with tempfile.TemporaryDirectory(prefix="mathcase-end-to-end-test-") as work:
            env = os.environ.copy()
            env.setdefault("PYTHONPATH", str(ROOT))
            result = subprocess.run(
                [sys.executable, str(WALK), "--work-dir", work],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("END_TO_END_PASS case=r0b-nat-add-assoc-v1", result.stdout)
        self.assertIn("PASS_SAVED_R0B_TEACHING_TRACE", result.stdout)


if __name__ == "__main__":
    unittest.main()
