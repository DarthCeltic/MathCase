import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

from mathcase.connect import coverage, fraction_server


ROOT = Path(__file__).resolve().parents[1]


class PublicDocsContractTests(unittest.TestCase):
    def test_structured_door_generator_is_current(self):
        result = subprocess.run(
            [sys.executable, "-I", "-B", "scripts/generate_structured_door.py", "--check"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS_STRUCTURED_DOOR_GENERATED", result.stdout)

    def test_readme_and_hosted_docs_match_code_versions_and_tool_counts(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        hosted = (ROOT / "docs" / "hosted-mcp.md").read_text(encoding="utf-8")
        manifest = json.loads((ROOT / "deploy" / "mcp-bundle" / "manifest.json").read_text(encoding="utf-8"))
        hosted_tools = len(fraction_server.CATALOG_TOOLS) + 3  # fraction + status + two pipeline actions, after compatibility filtering
        self.assertIn(f"| Hosted preview | {hosted_tools} |", readme)
        self.assertIn(f"exposes {hosted_tools} hosted MCP tools", hosted)
        self.assertIn(f"--expect-version {fraction_server.VERSION}", hosted)
        bundle_tool_count = len(manifest["tools"])
        self.assertIn(f"| Downloadable MCP bundle | {bundle_tool_count} |", readme)
        self.assertNotIn("Hosted preview | 8 |", readme)
        self.assertNotIn("Download 1.4.0", readme)

    def test_structured_door_is_generated_from_coverage(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        complete = (ROOT / "docs" / "structured-door.md").read_text(encoding="utf-8")
        self.assertIn("<!-- GENERATED-STRUCTURED-DOOR:START -->", readme)
        self.assertIn("<!-- GENERATED-STRUCTURED-DOOR:END -->", readme)
        self.assertIn("<!-- GENERATED-STRUCTURED-DOOR:START -->", complete)
        self.assertIn("<!-- GENERATED-STRUCTURED-DOOR:END -->", complete)
        entries = __import__("mathcase.connect.coverage", fromlist=["get_map"]).get_map()["data"]["entries"]
        summary_kinds = {
            "exact arithmetic",
            "polynomial roots",
            "symbolic polynomial calculus",
            "rational matrix sums and products",
            "descriptive statistics",
            "geometry basics",
        }
        for entry in entries:
            self.assertIn(f"| {entry['kind']} |", complete)
            self.assertIn(str(entry["examples"][0]).replace("|", "\\|"), complete)
            if entry["kind"] in summary_kinds:
                self.assertIn(f"| {entry['kind']} |", readme)
            else:
                self.assertNotIn(f"| {entry['kind']} |", readme)
        self.assertIn(f"{len(summary_kinds)} of the {len(entries)} kinds, as examples.", readme)
        self.assertNotIn("| answers |", readme)
        self.assertNotIn("| typed input |", readme)
        self.assertNotIn("| answers |", complete)
        self.assertNotIn("| typed input |", complete)

    def test_public_coverage_state_counts_are_engine_owned(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        complete = (ROOT / "docs" / "structured-door.md").read_text(encoding="utf-8")
        data = coverage.get_map()["data"]
        labels = {
            "answers": "answers in plain words",
            "checked_structured_not_plain": "checked in set form",
            "recognised_not_yet_checkable": "recognised, not yet checkable",
            "not_yet": "not yet",
        }
        for state, label in labels.items():
            line = f"{label}: {data['state_counts'][state]}"
            self.assertIn(line, readme)
            self.assertIn(line, complete)
        self.assertEqual(sum(data["state_counts"].values()), len(data["entries"]))

    def test_readme_doc_anchors_have_matching_headings(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for target, anchor in re.findall(r"\]\((docs/[^)#]+)#([^)]+)\)", readme):
            target_text = (ROOT / target).read_text(encoding="utf-8")
            headings = {
                re.sub(r"[^a-z0-9 -]", "", heading.casefold()).strip().replace(" ", "-")
                for heading in re.findall(r"^#{1,6}\s+(.+?)\s*$", target_text, re.MULTILINE)
            }
            self.assertIn(anchor.casefold(), headings, f"{target}#{anchor} has no heading")

    def test_readme_first_screen_is_plain_short_and_in_order(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        first_screen = readme.split("\n## ", 1)[0]
        visible = re.sub(r"!?(\[[^\]]*\])\([^)]*\)", r"\1", first_screen)
        words = re.findall(r"\b[\w’'-]+\b", visible)
        self.assertLessEqual(len(words), 120)
        self.assertNotIn("|", visible)
        phrases = [
            "checks math your AI gives it",
            "changed receipt is refused",
            "Try it in one minute",
            "not a general calculator or proof assistant",
        ]
        positions = [first_screen.casefold().index(phrase.casefold()) for phrase in phrases]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("Claude", first_screen)
        self.assertIn("ChatGPT", first_screen)
        self.assertIn("Gemini", first_screen)

    def test_archived_host_verifier_link_uses_rendered_heading_slug(self):
        deploy_readme = (ROOT / "deploy" / "mcp-http" / "README.md").read_text(encoding="utf-8")
        self.assertIn("../../docs/hosted-mcp.md#reproduce-the-archived-191-service-check", deploy_readme)
        self.assertNotIn("#reproduce-the-archived-1-9-1-service-check", deploy_readme)

    def test_architecture_is_factual_and_under_five_hundred_words(self):
        architecture = (ROOT / "ARCHITECTURE.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(re.findall(r"\b[\w’'-]+\b", architecture)), 500)
        for required in (
            "mathcase/connect/",
            "cmd/mathcase/",
            "pipeline.py:start_pipeline",
            "catalog.py",
            "registered_replay.py",
            "reproduction/CASE_REGISTRY.json",
            "reproduction/PACKAGE_INDEX.json",
            "question -> checker -> receipt",
            "claim -> workbench -> evidence -> registry -> checker",
            "Do not hand-edit generated files",
        ):
            self.assertIn(required, architecture)


if __name__ == "__main__":
    unittest.main()
