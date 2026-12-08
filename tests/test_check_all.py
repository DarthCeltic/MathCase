from __future__ import annotations

import unittest
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("mathcase_check_all", ROOT / "scripts" / "check_all.py")
assert SPEC and SPEC.loader
check_all = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_all)


class CheckAllGuardsTests(unittest.TestCase):
    def test_source_text_integrity_and_shallow_guards_pass(self) -> None:
        check_all.check_text_integrity(ROOT)
        check_all.check_no_history_calls(ROOT)

    def test_history_guard_has_no_known_git_history_tokens(self) -> None:
        git = "git"
        cat_file = "cat-file"
        self.assertRegex(f'[{git!r}, {cat_file!r}, "blob", "revision:path"]', check_all.HISTORY_PATTERN)
        self.assertRegex(f'[{git!r}, {cat_file!r}, "-e", "revision^{{commit}}"]', check_all.HISTORY_PATTERN)
        self.assertRegex(f'[{git!r}, "show", "revision:path"]', check_all.HISTORY_PATTERN)
