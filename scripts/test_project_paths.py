#!/usr/bin/env python3
"""Tests for project-path containment with a relocated data/local link."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

try:
    from project_paths import (
        is_trusted_local_link,
        local_data_target,
        project_path,
        project_relative,
    )
except ModuleNotFoundError:  # imported as scripts.test_project_paths
    from scripts.project_paths import (
        is_trusted_local_link,
        local_data_target,
        project_path,
        project_relative,
    )


def make_directory_link(case: unittest.TestCase, link: Path, target: Path) -> None:
    """Create a directory symlink, or a Windows junction when symlinks need privileges."""
    try:
        link.symlink_to(target, target_is_directory=True)
        return
    except (OSError, NotImplementedError):
        pass
    if os.name == "nt":
        result = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 0:
            return
    case.skipTest("directory links and junctions are unavailable here")


class ProjectPathTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        # the checkout is named by its canonical spelling, as a real one is: a short (8.3) temporary folder
        # name is a different spelling of the same folder
        base = Path(self.temporary.name).resolve()
        self.root = base / "checkout"
        self.external = base / "relocated-local"
        self.elsewhere = base / "elsewhere"
        (self.root / "data").mkdir(parents=True)
        (self.root / "research").mkdir()
        (self.root / "research" / "note.md").write_text("note", encoding="utf-8")
        (self.external / "verification").mkdir(parents=True)
        (self.external / "verification" / "receipt.json").write_text("{}", encoding="utf-8")
        self.elsewhere.mkdir()
        (self.elsewhere / "secret.json").write_text("{}", encoding="utf-8")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_plain_checkout_paths_are_project_relative(self) -> None:
        (self.root / "data" / "local").mkdir()
        self.assertIsNone(local_data_target(self.root))
        self.assertEqual(project_relative(self.root / "research" / "note.md", self.root), "research/note.md")
        with self.assertRaisesRegex(ValueError, "outside the project"):
            project_relative(self.elsewhere / "secret.json", self.root)

    def test_relocated_data_local_keeps_its_project_spelling(self) -> None:
        make_directory_link(self, self.root / "data" / "local", self.external)
        receipt = self.root / "data" / "local" / "verification" / "receipt.json"
        self.assertEqual(project_relative(receipt, self.root), "data/local/verification/receipt.json")
        self.assertEqual(project_relative(receipt.resolve(), self.root), "data/local/verification/receipt.json")
        self.assertEqual(project_path(receipt.resolve(), self.root), receipt)
        self.assertTrue(is_trusted_local_link(self.root / "data" / "local", self.root))
        self.assertFalse(is_trusted_local_link(self.root / "data", self.root))

    def test_links_other_than_data_local_are_refused(self) -> None:
        make_directory_link(self, self.root / "data" / "local", self.external)
        make_directory_link(self, self.external / "escape", self.elsewhere)
        make_directory_link(self, self.root / "research" / "linked", self.elsewhere)
        make_directory_link(self, self.external / "alias", self.external / "verification")
        make_directory_link(self, self.root / "research" / "alias", self.root / "data")
        for path in (
            self.root / "data" / "local" / "alias" / "receipt.json",
            self.external / "alias" / "receipt.json",
            self.root / "research" / "alias" / ".." / "note.md",
            self.root / "research" / "alias" / "local" / "verification" / "receipt.json",
            self.root / "data" / "local" / "escape" / "secret.json",
            self.root / "research" / "linked" / "secret.json",
        ):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    project_relative(path, self.root)
        with self.assertRaises((OSError, ValueError)):
            project_relative(self.root / "data/local/../../../elsewhere/secret.json", self.root)
        self.assertFalse(is_trusted_local_link(self.root / "research" / "linked", self.root))


    def test_relocation_must_point_directly_to_a_plain_directory(self) -> None:
        intermediate = self.elsewhere / "intermediate"
        make_directory_link(self, intermediate, self.external)
        local = self.root / "data" / "local"
        make_directory_link(self, local, intermediate)
        self.assertFalse(is_trusted_local_link(local, self.root))
        with self.assertRaisesRegex(ValueError, "crosses a link"):
            project_relative(local / "verification" / "receipt.json", self.root)


if __name__ == "__main__":
    unittest.main()
