from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ClaimsAuditDocsTests(unittest.TestCase):
    def test_current_docs_use_checked_answer_and_current_host_profile(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        wiki = (ROOT / "docs" / "MATHCASE-WIKI.md").read_text(encoding="utf-8")
        roadmap = (ROOT / "docs" / "MATHCASE_RESEARCH_ROADMAP.md").read_text(encoding="utf-8")
        system_map = (ROOT / "docs" / "MATHCASE_SYSTEM_MAP.md").read_text(encoding="utf-8")
        self.assertIn("Every checked answer comes with a receipt", readme)
        self.assertIn("latest published bundle is [1.21.0]", readme)
        self.assertNotIn("This checkout prepares 1.21.0", readme)
        self.assertIn("Source checkout | 19", readme)
        self.assertIn("current 1.21.0 hosted profile as an eleven-tool surface", wiki)
        self.assertIn("current 1.21.0 eleven-tool surface", roadmap)
        self.assertIn("1.4.0 bundle", system_map)
        self.assertIn("historical release, not the current surface", system_map)
        self.assertNotIn("current [1.4.0", system_map)
        self.assertNotIn("main-built 1.9.5 candidate", wiki)
        self.assertNotIn("main-built twelve-tool surface", roadmap)


if __name__ == "__main__":
    unittest.main()
