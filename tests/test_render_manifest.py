"""Guard the Render blueprint against a container that never runs start-render.sh."""

from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class RenderManifestTests(unittest.TestCase):
    def test_main_host_uses_render_entrypoint_and_required_settings(self):
        text = (ROOT / "render.yaml").read_text(encoding="utf-8")
        required = {
            "runtime": r"runtime:\s*docker",
            "plan": r"plan:\s*free",
            "branch": r"branch:\s*main",
            "auto_deploy": r"autoDeployTrigger:\s*[\"']off[\"']",
            "context": r"dockerContext:\s*\.",
            "dockerfile": r"dockerfilePath:\s*\./deploy/mcp-http/Dockerfile",
            "command": r"dockerCommand:\s*/app/start-render\.sh",
            "health": r"healthCheckPath:\s*/healthz",
            "toolset": r"key:\s*MATHCASE_MCP_TOOLSET\s*\n\s*value:\s*extended",
            "debug_token": r"key:\s*MATHCASE_DEBUG_TOKEN\s*\n\s*generateValue:\s*true",
        }
        for name, pattern in required.items():
            with self.subTest(name=name):
                self.assertRegex(text, re.compile(pattern))


if __name__ == "__main__":
    unittest.main()
