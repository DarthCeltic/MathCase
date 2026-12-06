import json
from pathlib import Path
import unittest

from mathcase.connect import fraction_server


ROOT = Path(__file__).resolve().parents[1]


class PublicDocsContractTests(unittest.TestCase):
    def test_readme_and_hosted_docs_match_code_versions_and_tool_counts(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        hosted = (ROOT / "docs" / "hosted-mcp.md").read_text(encoding="utf-8")
        manifest = json.loads((ROOT / "deploy" / "mcp-bundle" / "manifest.json").read_text(encoding="utf-8"))
        hosted_tools = len(fraction_server.CATALOG_TOOLS) + 3  # fraction + status + two pipeline actions, after compatibility filtering
        self.assertIn(f"| Hosted preview | {hosted_tools} |", readme)
        self.assertIn(f"exposes {hosted_tools} hosted MCP tools", hosted)
        self.assertIn(f"--expect-version {fraction_server.VERSION}", hosted)
        self.assertIn("host reports its version", readme)
        bundle_tool_count = len(manifest["tools"])
        self.assertIn(f"| Downloadable MCP bundle | {bundle_tool_count} |", readme)
        self.assertIn("manifest is the source of its version", readme)
        self.assertNotIn("Hosted preview | 8 |", readme)
        self.assertNotIn("Download 1.4.0", readme)

    def test_structured_door_is_generated_from_coverage(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("<!-- GENERATED-STRUCTURED-DOOR:START -->", readme)
        self.assertIn("<!-- GENERATED-STRUCTURED-DOOR:END -->", readme)
        entries = __import__("mathcase.connect.coverage", fromlist=["get_map"]).get_map()["data"]["entries"]
        for entry in entries:
            self.assertIn(f"| {entry['kind']} |", readme)
            self.assertIn(str(entry["examples"][0]).replace("|", "\\|"), readme)

    def test_no_private_coordination_phrases_in_public_docs(self):
        hosted = (ROOT / "docs" / "hosted-mcp.md").read_text(encoding="utf-8")
        contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        ledger = (ROOT / "docs" / "MATHCASE-INTEGRATION-LEDGER.md").read_text(encoding="utf-8")
        self.assertNotIn("After the owner deploys", hosted)
        self.assertNotIn("posted by Codex", contributing)
        self.assertNotRegex(ledger, r"(?i)local rung|draft PR|source-only until")


if __name__ == "__main__":
    unittest.main()
