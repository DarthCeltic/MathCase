import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class HostedToolsetDocsTests(unittest.TestCase):
    def test_current_docs_describe_the_released_extended_boundary(self):
        hosted = (ROOT / "docs" / "hosted-mcp.md").read_text(encoding="utf-8")
        bundle = (ROOT / "docs" / "mathcase-mcp-fractions.md").read_text(encoding="utf-8")
        manifest = json.loads((ROOT / "deploy" / "mcp-bundle" / "manifest.json").read_text(encoding="utf-8"))
        version = manifest["version"]
        tool_count = len(manifest["tools"])
        bundle_readme = (ROOT / "deploy" / "mcp-bundle" / "README.md").read_text(encoding="utf-8")
        self.assertIn("source `extended` profile exposes 11 hosted MCP tools", hosted)
        self.assertIn("guided-session tools remain source-stdio only", hosted)
        self.assertIn("eleven-tool `extended` surface", bundle)
        self.assertNotIn("exposes twelve hosted MCP tools", hosted)
        self.assertNotIn("hosted service](hosted-mcp.md) currently exposes its twelve-tool", bundle)
        self.assertIn(f"bundle is `{version}` with {tool_count} tools", bundle)
        self.assertIn(f"version `{version}` lists {tool_count} tools", bundle_readme)
        self.assertNotIn("release candidate", bundle_readme.casefold())
        self.assertNotIn("after the owner publishes", bundle_readme.casefold())

    def test_bundle_docs_use_current_registry_and_release_links(self):
        bundle = (ROOT / "docs" / "mathcase-mcp-fractions.md").read_text(encoding="utf-8")
        bundle_readme = (ROOT / "deploy" / "mcp-bundle" / "README.md").read_text(encoding="utf-8")
        self.assertIn("registry.modelcontextprotocol.io/v0.1/servers/io.github.DarthCeltic%2Fmathcase-fractions/versions/latest", bundle)
        self.assertNotIn("releases/tag/mathcase-fractions-v", bundle)
        self.assertNotIn("releases/tag/mathcase-fractions-v", bundle_readme)
        self.assertIn("releases/latest", bundle)
        self.assertIn("releases/latest", bundle_readme)


if __name__ == "__main__":
    unittest.main()
