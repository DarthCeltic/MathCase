"""Fail when kept system files name a script, tool or UI file that is not in the tree.

Research campaign code and records are published separately with their data.
Nothing that stays in the system tree may call, import or link to such a file,
so a reference to a missing path under scripts/, ui/prototype/ or cmd/ is a
defect rather than a note.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {".py", ".go", ".cjs", ".js", ".mjs", ".ps1", ".sh", ".yml", ".yaml", ".md", ".html", ".toml"}
RECORD_DIRS = ("research/", "reproduction/", "paper/", "proofs/", "examples/", "saved-demo/", "visitor/examples/")
REFERENCE = re.compile(r"(?<![\w./-])((?:scripts|ui/prototype|docs/portable-hero)/[A-Za-z0-9_][A-Za-z0-9_./-]*\.(?:py|cjs|js|mjs|ps1|html|css|json))(?![\w-])")
# Written by the case-desk export, never committed.
GENERATED = {"ui/prototype/static-case-fixtures.js", "ui/prototype/static-case-manifest.json"}
# Research data and records published separately with their data. The preview
# server and the desk launcher treat each of these as optional and report it as
# unavailable when it is absent; no kept code builds or imports them.
OPTIONAL_DATA = {
    "ui/prototype/data/campaign-experimental-results.json",
    "ui/prototype/data/nat-add-assoc-explanation-drafts.json",
    "ui/prototype/data/nat-add-assoc-explanation-drafts-r4.json",
    "ui/prototype/portable-hero-tour.html",
    "docs/portable-hero/evidence/tavily-search.json",
    "config/pyramid_campaign_proposal.json",
}
# Tests that build their own temporary tree and name files inside it.
TEMP_TREE_TESTS = {"scripts/test_serve_ui_preview.py"}
# The one named exception. The saved-case server is the public edition's, pinned by
# `public-case-desk.json`, and it is deliberately kept byte for byte. It names the
# desk launcher in a start-up message and the optional hero-tour evidence file in
# its route list; neither file is part of this tree. The exception closes when the
# research data is published with the full local server, or when the server is made
# to tolerate an absent evidence package as its own reviewed change, whichever is first.
SINGLE_NAMED_EXCEPTION = "scripts/serve_ui_preview.py"
# Two more pinned public-edition files name one optional proposal file that is not part
# of this tree. The queue reports it as unavailable when it is absent, exactly as the
# public edition does; nothing else is allowed in these files.
CAMPAIGN_PROPOSAL = "config/pyramid_campaign_proposal.json"
CAMPAIGN_PROPOSAL_NAMERS = {"scripts/problem_queue.py", "ui/prototype/index.html"}
EXCEPTION_REFERENCES = {"scripts/start_case_desk.ps1"}
# Paths that are written but never expected to exist as files in a checkout.
PLACEHOLDER = re.compile(r"[<>{}$*]|\.\.|/(?:path|name|file|your)[-_a-z]*\.")


def _tracked() -> list[str]:
    output = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    return [name for name in output.decode("utf-8").split("\0") if name]


class DanglingReferenceTests(unittest.TestCase):
    def test_kept_files_name_only_files_that_exist(self) -> None:
        tracked = _tracked()
        existing = set(tracked)
        missing: dict[str, set[str]] = {}
        for name in tracked:
            path = Path(name)
            if name.startswith(RECORD_DIRS) or name in TEMP_TREE_TESTS or name == "tests/test_no_dangling_references.py" or path.suffix not in TEXT_SUFFIXES:
                continue
            try:
                text = (ROOT / name).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            for match in REFERENCE.finditer(text):
                target = match.group(1)
                if PLACEHOLDER.search(target) or target in existing or target in GENERATED or target in OPTIONAL_DATA:
                    continue
                if name == SINGLE_NAMED_EXCEPTION and target in EXCEPTION_REFERENCES:
                    continue
                missing.setdefault(name, set()).add(target)
        self.maxDiff = None
        self.assertEqual({}, {name: sorted(targets) for name, targets in sorted(missing.items())})

# Third-party packages a module may legitimately fail to import when they are not
# installed; the tests that need them skip themselves with a stated reason.
OPTIONAL_THIRD_PARTY = {"pantograph"}
MODULE_ROOTS = ("scripts/", "mathcase/")
STRING_LITERAL = re.compile(r"""["'`]([A-Za-z0-9_][A-Za-z0-9_./-]*)["'`]""")
LITERAL_SUFFIXES = {".py", ".go", ".cjs", ".js", ".mjs", ".ps1", ".sh", ".yml", ".yaml", ".html"}
IMPORT_PROBE = (
    "import importlib, sys\n"
    "root, scripts, name = sys.argv[1:4]\n"
    "sys.path[:0] = [scripts, root]\n"
    "importlib.import_module(name)\n"
)


def _module_name(path: str) -> str | None:
    parts = path[:-3].split("/")
    if parts[-1] == "__main__":
        return None
    if parts[-1] == "__init__":
        parts = parts[:-1]
    if parts[0] == "scripts":
        return ".".join(parts[1:]) or None
    return ".".join(parts)


def _import_failure(name: str) -> str | None:
    probe = subprocess.run(
        [sys.executable, "-B", "-c", IMPORT_PROBE, str(ROOT), str(ROOT / "scripts"), name],
        cwd=ROOT, capture_output=True, text=True, timeout=300,
    )
    if probe.returncode == 0:
        return None
    lines = [line for line in probe.stderr.strip().splitlines() if line.strip()]
    last = lines[-1] if lines else f"exit {probe.returncode}"
    missing = re.match(r"ModuleNotFoundError: No module named '([^'.]+)", last)
    if missing and missing.group(1) in OPTIONAL_THIRD_PARTY:
        return None
    return last


class ImportAndDeferredPathTests(unittest.TestCase):
    def test_every_kept_python_module_imports_in_a_clean_checkout(self) -> None:
        names = sorted({
            name
            for path in _tracked()
            if path.endswith(".py") and path.startswith(MODULE_ROOTS)
            for name in [_module_name(path)]
            if name
        })
        with ThreadPoolExecutor(max_workers=4) as pool:
            failures = {name: reason for name, reason in zip(names, pool.map(_import_failure, names)) if reason}
        self.maxDiff = None
        self.assertEqual({}, failures)

    def test_kept_files_do_not_name_a_path_published_with_the_research_data(self) -> None:
        record = json.loads((ROOT / "tests" / "deferred_path_digests.json").read_text(encoding="utf-8"))
        self.assertEqual(record["count"], len(record["digests"]))
        deferred = set(record["digests"])
        named: dict[str, set[str]] = {}
        for name in _tracked():
            if name in {"tests/deferred_path_digests.json", "tests/test_no_dangling_references.py"} or name.startswith(RECORD_DIRS):
                continue
            if Path(name).suffix not in LITERAL_SUFFIXES:
                continue
            try:
                text = (ROOT / name).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            for match in STRING_LITERAL.finditer(text):
                literal = match.group(1).lstrip("./")
                if name == SINGLE_NAMED_EXCEPTION and literal in OPTIONAL_DATA:
                    continue
                if name in CAMPAIGN_PROPOSAL_NAMERS and literal == CAMPAIGN_PROPOSAL:
                    continue
                if "/" in literal and hashlib.sha256(literal.encode("utf-8")).hexdigest() in deferred:
                    named.setdefault(name, set()).add(f"sha256:{hashlib.sha256(literal.encode('utf-8')).hexdigest()[:12]}")
        self.maxDiff = None
        self.assertEqual({}, {name: sorted(items) for name, items in sorted(named.items())})


if __name__ == "__main__":
    unittest.main()
