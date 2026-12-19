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

    def test_a_ci_job_runs_the_pantograph_tests_for_real(self) -> None:
        """tests/test_pantograph_search.py skips without PyPantograph; one CI job must check out the pinned source and require it."""
        workflow = (ROOT / ".github" / "workflows" / "text-hygiene.yml").read_text(encoding="utf-8")
        pin = (ROOT / "sandbox" / "pantograph" / "Dockerfile").read_text(encoding="utf-8")
        self.assertRegex(pin, r"(?m)^ARG PANTOGRAPH_SOURCE_COMMIT=[0-9a-f]{40}$")
        self.assertIn("sandbox/pantograph/Dockerfile", workflow)
        self.assertIn("stanford-centaur/PyPantograph", workflow)
        self.assertIn('MATHCASE_REQUIRE_PANTOGRAPH: "1"', workflow)
        self.assertIn("python -m unittest discover -s tests", workflow)

    def test_release_gate_runs_the_node_tests(self) -> None:
        commands: list[list[str]] = []
        original = check_all._run
        check_all._run = lambda command, **_: commands.append(list(command))
        try:
            check_all._node_checks(ROOT)
        finally:
            check_all._run = original
        ran = {part for command in commands for part in command}
        self.assertIn("scripts/test_classroom_visitor.cjs", ran)
        self.assertIn("scripts/test_lab_visitor.cjs", ran)
        for needs_argument in check_all.NODE_TESTS_NEEDING_ARGUMENTS:
            self.assertTrue((ROOT / needs_argument).is_file(), needs_argument)
            self.assertNotIn(needs_argument, ran)
