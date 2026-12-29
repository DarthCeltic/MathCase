from pathlib import Path
import re
import unittest
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[1]


class ClaimsAuditDocsTests(unittest.TestCase):
    def test_current_docs_use_checked_answer_and_current_host_profile(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        wiki = (ROOT / "docs" / "MATHCASE-WIKI.md").read_text(encoding="utf-8")
        roadmap = (ROOT / "docs" / "MATHCASE_RESEARCH_ROADMAP.md").read_text(encoding="utf-8")
        system_map = (ROOT / "docs" / "MATHCASE_SYSTEM_MAP.md").read_text(encoding="utf-8")
        self.assertIn("Every checked answer comes with a receipt", readme)
        rows = [line for line in readme.splitlines() if line.startswith("| Downloadable MCP bundle |")]
        self.assertEqual(len(rows), 1)
        latest = "https://github.com/DarthCeltic/MathCase/releases/latest"
        self.assertEqual(re.findall(r"\]\((https://[^)]+)\)", rows[0]), [
            latest + "/download/mathcase-fractions.mcpb",
            latest + "/download/SHA256SUMS",
            latest,
        ])
        self.assertNotRegex(rows[0], r"\d+\.\d+\.\d+")
        self.assertNotIn("latest published bundle is [1.21.0]", readme)
        self.assertNotIn("This checkout prepares 1.21.0", readme)
        self.assertIn("Source checkout | 16", readme)
        self.assertIn("current 1.23.0 hosted profile as an eleven-tool surface", wiki)
        self.assertIn("current 1.23.0 eleven-tool surface", roadmap)
        self.assertIn("1.4.0 bundle", system_map)
        self.assertIn("historical release, not the current surface", system_map)
        self.assertNotIn("current [1.4.0", system_map)
        self.assertNotIn("main-built 1.9.5 candidate", wiki)
        self.assertNotIn("main-built twelve-tool surface", roadmap)

    def test_public_text_names_no_individual_researchers_as_a_coverage_list(self):
        wiki = (ROOT / "docs" / "MATHCASE-WIKI.md").read_text(encoding="utf-8")
        for name in ("Bubeck", "Alp\u00f6ge", "Furman", "Tsoukalas", "Chaudhuri", "Rammal", "Moalla", "Munos"):
            self.assertNotIn(name, wiki)
        self.assertNotIn("math-people page", wiki)

    def test_llms_txt_does_not_pin_a_stale_release(self):
        text = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("mathcase-fractions/versions/latest", text)
        self.assertIn("/releases/latest", text)
        self.assertNotIn("v1.1.0", text)
        self.assertNotIn("versions/1.1.0", text)

    def test_relative_links_in_current_public_docs_resolve(self):
        pages = [
            "README.md", "CONTRIBUTING.md", "docs/RESULTS.md", "docs/VERIFICATION.md",
            "docs/CORPUS_SOURCE_POLICY.md", "docs/LOCAL_DEVELOPMENT.md", "docs/MATHCASE-SCOREBOARD.md",
        ]
        link = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
        for page in pages:
            base = (ROOT / page).parent
            text = re.sub(r"```.*?```", "", (ROOT / page).read_text(encoding="utf-8"), flags=re.S)
            for target in link.findall(text):
                if re.match(r"^([a-z][a-z0-9+.-]*:|#)", target):
                    continue
                path = unquote(target.split("#")[0].split("?")[0])
                if path:
                    with self.subTest(page=page, target=target):
                        self.assertTrue((base / path).exists(), f"{page} links to missing {target}")

    def test_records_lock_has_its_shape_and_the_readme_table_lists_exactly_its_bundles(self):
        import json
        lock = json.loads((ROOT / "records.lock.json").read_text(encoding="utf-8"))
        self.assertEqual(lock["schema"], "mathcase-records-lock-v1")
        self.assertEqual(lock["repository"], "https://github.com/DarthCeltic/MathCase-records")
        self.assertRegex(lock["commit"], r"^[0-9a-f]{40}$")
        self.assertIsNone(lock["tag"])
        self.assertTrue(lock["tag_note"])
        names = [item["name"] for item in lock["bundles"]]
        self.assertEqual(len(names), len(set(names)))
        for item in lock["bundles"]:
            self.assertEqual(item["path"], "bundles/" + item["name"])
            self.assertRegex(item["manifest_sha256"], r"^[0-9a-f]{64}$")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        section = readme.split("## Published records", 1)[1].split("\n## ", 1)[0]
        base = lock["repository"] + "/tree/" + lock["commit"] + "/bundles/"
        listed = re.findall(r"^\| \[`([^`]+)`\]\(([^)]+)\)", section, flags=re.M)
        self.assertEqual([name for name, _ in listed], names)
        for name, link in listed:
            self.assertEqual(link, base + name)


if __name__ == "__main__":
    unittest.main()
