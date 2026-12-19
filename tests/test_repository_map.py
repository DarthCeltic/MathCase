"""The repository map covers every top-level tree entry."""
from __future__ import annotations

import hashlib
import json
import subprocess
import unittest
from pathlib import Path


class RepositoryMapTests(unittest.TestCase):
    ALLOWED_TOP_LEVEL = {
        ".devcontainer", ".gitattributes", ".github", ".gitignore", ".nojekyll", ".vscode",
        "ARCHITECTURE.md", "CITATION.cff", "CODE_OF_CONDUCT.md", "CONTRIBUTING.md", "DATASETS.md", "DCO", "LICENSE",
        "NOTICE", "PUBLIC_SNAPSHOT_SCOPE.md", "README.md", "SECURITY.md", "SOURCE_NOTICE.md", "app.css", "app.js",
        "assets", "cmd", "config", "deploy", "docs", "examples", "go.mod", "index.html", "internal",
        "lean-toolchain", "llms.txt", "mathcase", "paper", "proofs", "public-case-desk.json", "records.lock.json", "render.yaml",
        "reproduction", "requirements-corpus.txt", "requirements-mcp.txt", "requirements-research.txt", "requirements-smt.txt",
        "research", "sandbox", "saved-demo", "schemas", "scripts", "tests", "tools", "ui", "visitor",
    }

    def test_covers_top_level_tree(self) -> None:
        root = Path(__file__).resolve().parents[1]
        env = {key: value for key, value in __import__("os").environ.items()}
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY"):
            env.pop(key, None)
        result = subprocess.run(
            ["git", "-C", str(root), "ls-tree", "--name-only", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        entries = {line for line in result.stdout.splitlines() if line}
        map_text = (root / "docs" / "REPOSITORY-MAP.md").read_text(encoding="utf-8")
        missing = [entry for entry in sorted(entries) if f"| `{entry}` |" not in map_text]
        self.assertEqual([], missing, f"repository map missing top-level entries: {missing}")

    def test_top_level_tree_is_explicitly_allowed(self) -> None:
        root = Path(__file__).resolve().parents[1]
        env = {key: value for key, value in __import__("os").environ.items()}
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY"):
            env.pop(key, None)
        result = subprocess.run(
            ["git", "-C", str(root), "ls-tree", "--name-only", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
        )
        entries = {line for line in result.stdout.splitlines() if line}
        self.assertEqual(self.ALLOWED_TOP_LEVEL, entries)

    def test_public_coordination_paths_are_not_tracked(self) -> None:
        root = Path(__file__).resolve().parents[1]
        for rel in (".agents", ".kiro", "docs/MATHCASE-INTEGRATION-LEDGER.md"):
            self.assertFalse((root / rel).exists(), f"public coordination path remains: {rel}")

    def test_the_named_server_exception_is_pinned_and_documented(self) -> None:
        root = Path(__file__).resolve().parents[1]
        manifest = json.loads((root / "public-case-desk.json").read_text(encoding="utf-8"))
        pinned = manifest["files"]["scripts/serve_ui_preview.py"]
        pinned = pinned["sha256"] if isinstance(pinned, dict) else pinned
        actual = hashlib.sha256((root / "scripts/serve_ui_preview.py").read_bytes()).hexdigest()
        self.assertEqual(pinned, actual)
        text = (root / "docs/REPOSITORY-MAP.md").read_text(encoding="utf-8")
        self.assertIn("`scripts/serve_ui_preview.py` is the saved-case server of the public edition", text)
        self.assertIn("The exception closes when", text)
        self.assertIn("campaign proposal file", text)
        self.assertFalse((root / "config" / "pyramid_campaign_proposal.json").exists())
        for rel in ("scripts/problem_queue.py", "ui/prototype/index.html"):
            entry = manifest["files"][rel]
            entry = entry["sha256"] if isinstance(entry, dict) else entry
            self.assertEqual(entry, hashlib.sha256((root / rel).read_bytes()).hexdigest(), rel)
