"""Small contract tests for the local Go workbench/Python checker boundary."""

from __future__ import annotations

import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TwoEngineContractTests(unittest.TestCase):
    def test_registry_source_revision_and_shared_diagram_are_declared(self) -> None:
        registry = json.loads((ROOT / "reproduction" / "CASE_REGISTRY.json").read_text(encoding="utf-8"))
        self.assertEqual(registry["source_revision"], "f71be4bcf1a2849d701e5b9f4ccbcb1e386c1f76")
        self.assertIn("question -> checker -> receipt", (ROOT / "README.md").read_text(encoding="utf-8"))
        architecture = (ROOT / "ARCHITECTURE.md").read_text(encoding="utf-8")
        self.assertIn("question -> checker -> receipt", architecture)
        self.assertIn("pins the", architecture)
        self.assertIn("current release commit", architecture)

    def test_end_to_end_walk_is_provider_free_and_calls_both_surfaces(self) -> None:
        script = (ROOT / "scripts" / "end_to_end_walk.py").read_text(encoding="utf-8")
        self.assertIn("registry-validate", script)
        self.assertIn("dossier-store", script)
        self.assertIn("catalog.find_case", script)
        self.assertIn("mathcase_check_lean_revision", script)
        self.assertIn("provider_calls=0", script)

    def test_architecture_paths_exist(self) -> None:
        architecture = (ROOT / "ARCHITECTURE.md").read_text(encoding="utf-8")
        named_paths = []
        for token in re.findall(r"`([^`]+)`", architecture):
            path = token.split(":", 1)[0]
            if "/" in path and not path.startswith("http"):
                named_paths.append(path.rstrip("/"))
        self.assertTrue(named_paths)
        for path in named_paths:
            self.assertTrue((ROOT / path).exists(), path)

    def test_generated_go_command_docs_are_strict_utf8(self) -> None:
        docs = ROOT / "docs" / "GO-COMMANDS.md"
        text = docs.read_bytes().decode("utf-8", errors="strict")
        self.assertIn("V3–V7", text)
        self.assertNotIn("â€", text)
        generator = (ROOT / "scripts" / "build_go_command_list.py").read_text(encoding="utf-8")
        self.assertIn('encoding="utf-8"', generator)
        self.assertIn('errors="strict"', generator)


if __name__ == "__main__":
    unittest.main()
