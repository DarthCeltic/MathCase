from __future__ import annotations

import tempfile
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_text_hygiene import check_git_range, check_git_revision, check_repository, inspect_text_bytes


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    ).stdout.strip()


def commit_all(root: Path, message: str) -> str:
    git(root, "add", "--all")
    git(root, "-c", "user.name=MathCase Test", "-c", "user.email=mathcase-test@example.invalid", "commit", "--quiet", "-m", message)
    return git(root, "rev-parse", "HEAD")


class TextHygieneTests(unittest.TestCase):
    def test_accepts_lf_and_valid_mathematical_unicode(self) -> None:
        self.assertEqual(
            inspect_text_bytes("theorem.md", "Café: α ∈ [b, c] ↔ a = b ∨ a = c\n".encode()),
            [],
        )

    def test_refuses_crlf_checkout_bytes(self) -> None:
        self.assertIn("working-tree line endings must be LF (see .gitattributes)", inspect_text_bytes("x.py", b"a\r\nb\r\n"))

    def test_refuses_mixed_line_endings(self) -> None:
        errors = inspect_text_bytes("x.md", b"first\r\nsecond\n")
        self.assertIn("working-tree line endings must be LF (see .gitattributes)", errors)

    def test_refuses_invalid_utf8(self) -> None:
        self.assertTrue(any("invalid UTF-8" in error for error in inspect_text_bytes("x.py", b"\xff")))

    def test_refuses_replacement_character(self) -> None:
        errors = inspect_text_bytes("x.md", "lost \uFFFD text\n".encode("utf-8"))
        self.assertTrue(any("replacement character" in error for error in errors))

    def test_refuses_common_mojibake(self) -> None:
        errors = inspect_text_bytes("x.md", "caf\u00c3\u00a9 and \u00e2\u20ac\u2122\n".encode("utf-8"))
        self.assertTrue(any("likely mojibake" in error for error in errors))

    def test_csv_bom_remains_allowed_for_spreadsheet_compatibility(self) -> None:
        self.assertEqual(inspect_text_bytes("review.csv", b"\xef\xbb\xbfitem,value\n"), [])

    def test_non_csv_bom_is_refused(self) -> None:
        errors = inspect_text_bytes("records.json", b"\xef\xbb\xbf{}\n")
        self.assertTrue(any("BOM is not allowed" in error for error in errors))

    def test_private_coordination_documents_are_refused(self) -> None:
        for name in ("AGENTS.md", "notes/MathCase-Owner-Pickup.md", "notes/overnight-handoff.md"):
            with self.subTest(name=name):
                errors = inspect_text_bytes(name, b"Project note\n")
                self.assertIn("private coordination document path", errors)

    def test_private_conversation_markers_are_refused(self) -> None:
        marker = "<" + "codex_delegation>"
        errors = inspect_text_bytes("docs/status.md", marker.encode() + b"\n")
        self.assertIn("private conversation or agent instruction marker", errors)
        errors = inspect_text_bytes("docs/status.md", b"Owner asked an agent to push this.\n")
        self.assertIn("private conversation or agent instruction marker", errors)

    def test_program_handoff_and_product_language_remain_allowed(self) -> None:
        self.assertEqual(inspect_text_bytes("scripts/prepare_nat_case_handoff.py", b"def prepare():\n    pass\n"), [])
        self.assertEqual(inspect_text_bytes("README.md", b"MathCase checks exact Lean statements.\n"), [])

    def test_repository_declares_lf_checkout_policy(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".gitattributes").write_bytes(b"* text=auto eol=lf\n")
            subprocess.run(["git", "init", "--quiet"], cwd=root, check=True)
            self.assertEqual(check_repository(root), [])

    def test_repository_rejects_private_handoff_document(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".gitattributes").write_bytes(b"* text=auto eol=lf\n")
            (root / "overnight-handoff.md").write_bytes(b"Private notes\n")
            subprocess.run(["git", "init", "--quiet"], cwd=root, check=True)
            self.assertEqual(
                check_repository(root),
                ["overnight-handoff.md: private coordination document path"],
            )

    def test_repository_preserves_bytes_for_explicit_text_unset_paths(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".gitattributes").write_bytes(
                b"* text=auto eol=lf\nsealed/** -text !eol\n"
            )
            evidence = root / "sealed" / "record.json"
            evidence.parent.mkdir()
            evidence.write_bytes(b'{"record":true}\r\n')
            source = root / "source.py"
            source.write_bytes(b"value = 1\n")
            subprocess.run(["git", "init", "--quiet"], cwd=root, check=True)
            self.assertEqual(check_repository(root), [])

    def test_committed_revision_uses_its_own_attributes_and_preserves_sealed_crlf(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "--quiet"], cwd=root, check=True)
            (root / ".gitattributes").write_bytes(b"* text=auto eol=lf\nsealed/** -text !eol\n")
            (root / "source.py").write_bytes(b"value = 1\n")
            sealed = root / "sealed" / "receipt.json"
            sealed.parent.mkdir()
            sealed.write_bytes(b'{"receipt":true}\r\n')
            revision = commit_all(root, "qualified text and sealed evidence")
            self.assertEqual(check_git_revision(root, revision), [])

    def test_commit_range_checks_intermediate_commits_even_after_fixup(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "--quiet"], cwd=root, check=True)
            (root / ".gitattributes").write_bytes(b"* text=auto eol=lf\n")
            (root / "README.md").write_bytes(b"Clean baseline.\n")
            base = commit_all(root, "baseline")
            damaged_citation = root / "nested" / "CITATION.cff"
            damaged_citation.parent.mkdir()
            damaged_citation.write_bytes("title: caf\u00c3\u00a9\n".encode())
            bad_commit = commit_all(root, "temporary damaged citation")
            damaged_citation.unlink()
            head = commit_all(root, "remove temporary file")

            errors = check_git_range(root, base, head)
            self.assertTrue(any(bad_commit in error and "likely mojibake" in error for error in errors), errors)

    def test_committed_revision_rejects_nul_in_citation_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "--quiet"], cwd=root, check=True)
            (root / ".gitattributes").write_bytes(b"* text=auto eol=lf\n")
            (root / "CITATION.cff").write_bytes(b"title: math\x00case\n")
            revision = commit_all(root, "citation with damaged bytes")
            errors = check_git_revision(root, revision)
            self.assertTrue(any("NUL byte" in error for error in errors), errors)


if __name__ == "__main__":
    unittest.main()
