from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "deploy" / "mcp-bundle" / "build.py"
sys.path.insert(0, str(BUILD.parent))
import build as bundle_build


class McpBundleBuildTests(unittest.TestCase):
    def test_lock_checks_direct_project_pins_and_rejects_mismatch(self):
        lock = [
            "mcp==2.3.0 \\",
            "    --hash=sha256:abc",
            "z3-solver==4.15.4.0 \\",
            "    --hash=sha256:def",
        ]
        self.assertTrue(bundle_build._runtime_pins_match(["mcp==2.3.0", "z3-solver==4.15.4.0"], lock))
        self.assertFalse(bundle_build._runtime_pins_match(["mcp==2.3.0", "z3-solver==4.15.3.0"], lock))

    def test_bundle_build_checks_pins_and_writes_release_metadata(self):
        with tempfile.TemporaryDirectory(prefix="mathcase-bundle-test-") as directory:
            output = Path(directory) / "release"
            env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_CONFIG_")}
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(BUILD), str(output)],
                cwd=ROOT,
                check=False,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["tag"], "mathcase-fractions-v1.21.0")
            self.assertEqual(
                payload["revision"],
                subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, env=env,
                ).strip(),
            )
            self.assertRegex(payload["bundle_sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue((output / "mathcase-fractions.mcpb").is_file())
            self.assertTrue((output / "server.json").is_file())
            import zipfile
            with zipfile.ZipFile(output / "mathcase-fractions.mcpb") as bundle:
                names = set(bundle.namelist())
            self.assertIn("mathcase/connect/answer_printout.py", names)
            self.assertIn("mathcase/connect/answer_app.html", names)
            server = json.loads((output / "server.json").read_text(encoding="utf-8"))
            self.assertEqual(server["version"], "1.21.0")
            self.assertEqual(server["name"], "io.github.DarthCeltic/mathcase-fractions")


if __name__ == "__main__":
    unittest.main()
