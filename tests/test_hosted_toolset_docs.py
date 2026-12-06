from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class HostedToolsetDocsTests(unittest.TestCase):
    def test_current_docs_describe_the_released_extended_boundary(self):
        hosted = (ROOT / "docs" / "hosted-mcp.md").read_text(encoding="utf-8")
        bundle = (ROOT / "docs" / "mathcase-mcp-fractions.md").read_text(encoding="utf-8")
        self.assertIn("source `extended` profile exposes 11 hosted MCP tools", hosted)
        self.assertIn("guided-session tools remain source-stdio only", hosted)
        self.assertIn("eleven-tool `extended` surface", bundle)
        self.assertNotIn("exposes twelve hosted MCP tools", hosted)
        self.assertNotIn("hosted service](hosted-mcp.md) currently exposes its twelve-tool", bundle)


if __name__ == "__main__":
    unittest.main()
