import unittest

from scripts.m3_replay_imports import (
    M3ReplayImportError,
    audit_replay_imports,
    rewrite_replay_imports,
    source_module_from_record,
    source_open_context,
)


class M3ReplayImportTests(unittest.TestCase):
    def test_option_template_rebuilds_for_real_power_item(self) -> None:
        option_item = {"source_path": "Mathlib/Data/Option/Basic.lean"}
        real_item = {"source_path": "Mathlib/Analysis/SpecialFunctions/Pow/Real.lean"}
        option_template = "import Mathlib.Data.Option.Basic\nopen Lean Elab Command\n#check Option"

        option_replay, option_audit = rewrite_replay_imports(option_item, option_template)
        real_replay, real_audit = rewrite_replay_imports(real_item, option_template)

        self.assertTrue(option_replay.startswith("import Mathlib.Data.Option.Basic\n"))
        self.assertTrue(real_replay.startswith("import Mathlib.Analysis.SpecialFunctions.Pow.Real\n"))
        self.assertNotIn("import Mathlib.Data.Option.Basic", real_replay)
        self.assertEqual(("Mathlib.Data.Option.Basic",), option_audit.discarded_template_imports)
        self.assertEqual(("Mathlib.Data.Option.Basic",), real_audit.discarded_template_imports)
        self.assertEqual("Mathlib.Analysis.SpecialFunctions.Pow.Real", real_audit.source_module)

    def test_candidate_recorded_module_must_match_path(self) -> None:
        with self.assertRaisesRegex(M3ReplayImportError, "disagrees with source_path"):
            source_module_from_record({
                "source_path": "Mathlib/Analysis/SpecialFunctions/Pow/Real.lean",
                "source_module": "Mathlib.Data.Option.Basic",
            })

    def test_audit_rejects_template_import_mismatch(self) -> None:
        result = audit_replay_imports(
            {"source_path": "Mathlib/Analysis/SpecialFunctions/Pow/Real.lean"},
            "import Mathlib.Data.Option.Basic\n#check Real.exp",
        )
        self.assertEqual("REFUSED_IMPORT_MISMATCH", result["status"])

    def test_qualified_template_import_directives_are_also_discarded(self) -> None:
        real_item = {"source_path": "Mathlib/Analysis/SpecialFunctions/Pow/Real.lean"}
        template = (
            "public meta import Mathlib.Data.Option.Basic\n"
            "private import Mathlib.Data.Prod.Basic\n"
            "#check Real.rpow\n"
        )

        replay, binding = rewrite_replay_imports(real_item, template)

        self.assertEqual(
            "import Mathlib.Analysis.SpecialFunctions.Pow.Real",
            replay.splitlines()[0],
        )
        self.assertNotIn("import Mathlib.Data.Option.Basic", replay)
        self.assertNotIn("import Mathlib.Data.Prod.Basic", replay)
        self.assertEqual(
            ("Mathlib.Data.Option.Basic", "Mathlib.Data.Prod.Basic"),
            binding.discarded_template_imports,
        )

    def test_metrics_tooling_import_is_derived_and_audited_per_replay(self) -> None:
        item = {"source_path": "Mathlib/Analysis/SpecialFunctions/Pow/Real.lean"}
        template = (
            "import Mathlib.Data.Option.Basic\n"
            "import Lean\n"
            "open Lean Elab Command\n"
            "#mathcase_expr_metrics Sample.proof\n"
        )

        replay, binding = rewrite_replay_imports(item, template)

        self.assertTrue(
            replay.startswith(
                "import Mathlib.Analysis.SpecialFunctions.Pow.Real\nimport Lean\n"
            )
        )
        self.assertNotIn("Mathlib.Data.Option.Basic", replay)
        self.assertEqual(
            ("Mathlib.Analysis.SpecialFunctions.Pow.Real", "Lean"),
            binding.emitted_imports,
        )
        self.assertEqual(
            ("Mathlib.Data.Option.Basic", "Lean"),
            binding.discarded_template_imports,
        )
        self.assertEqual("PASS", audit_replay_imports(item, replay)["status"])
        self.assertEqual(
            "REFUSED_IMPORT_MISMATCH",
            audit_replay_imports(
                item,
                replay.replace(
                    "import Lean\n",
                    "import Lean\nimport Mathlib.Data.Option.Basic\n",
                ),
            )["status"],
        )

    def test_metrics_import_is_not_carried_when_metrics_are_absent(self) -> None:
        item = {"source_path": "Mathlib/Analysis/SpecialFunctions/Pow/Real.lean"}
        replay, binding = rewrite_replay_imports(
            item,
            "import Lean\n"
            "-- #mathcase_expr_metrics Commented.proof\n"
            "/- #mathcase_expr_metrics AlsoCommented.proof -/\n"
            "open Lean Elab Command\n#check Real.rpow\n",
        )

        self.assertEqual(
            ["import Mathlib.Analysis.SpecialFunctions.Pow.Real"],
            [line for line in replay.splitlines() if line.startswith("import ")],
        )
        self.assertEqual(("Mathlib.Analysis.SpecialFunctions.Pow.Real",), binding.emitted_imports)
        self.assertEqual(("Lean",), binding.discarded_template_imports)

    def test_unsafe_or_non_mathlib_source_path_fails_closed(self) -> None:
        for source_path in ("../Mathlib/Data/Option/Basic.lean", "Mathlib/../Option.lean", "Option.lean"):
            with self.subTest(source_path=source_path):
                with self.assertRaises(M3ReplayImportError):
                    source_module_from_record({"source_path": source_path})

    def test_source_context_keeps_active_opens_and_drops_closed_section_opens(self) -> None:
        source = """import Mathlib
open scoped Topology
namespace MeasureTheory
open Set
section local_context
open Filter
theorem target : True := by trivial
end local_context
section after_context
open Nat
end after_context
end MeasureTheory
"""
        line, commands = source_open_context(source, "theorem target : True := by trivial")
        self.assertEqual(7, line)
        self.assertEqual(("open scoped Topology", "open Set", "open Filter"), commands)

    def test_source_context_ignores_commented_open_commands(self) -> None:
        source = """/-
open scoped Fake
/- nested open Wrong -/
-/
open scoped Real
-- open Option
theorem target : True := by trivial
"""
        _, commands = source_open_context(source, "theorem target : True := by trivial")
        self.assertEqual(("open scoped Real",), commands)

    def test_local_open_in_modifier_does_not_leak_to_later_declarations(self) -> None:
        source = (
            "open scoped Topology\n"
            "open scoped Option in\n"
            "theorem localTarget : True := by trivial\n"
            "theorem target : True := by trivial\n"
        )

        _, commands = source_open_context(source, "theorem target : True := by trivial")

        self.assertEqual(("open scoped Topology",), commands)

    def test_rewrite_replaces_stale_source_context_with_candidate_context(self) -> None:
        item = {
            "source_path": "Mathlib/MeasureTheory/Measure/FiniteMeasure.lean",
            "source_statement": "theorem target : True := by trivial",
        }
        source = "open scoped ENNReal NNReal Function\ntheorem target : True := by trivial\n"
        template = (
            "import Mathlib.Data.Option.Basic\n"
            "-- MATHCASE_DERIVED_SOURCE_OPEN_CONTEXT_BEGIN\n"
            "open scoped Option\n"
            "-- MATHCASE_DERIVED_SOURCE_OPEN_CONTEXT_END\n"
            "open Lean Elab Command\n#check True\n"
        )

        replay, binding = rewrite_replay_imports(item, template, source_file_text=source)

        self.assertTrue(replay.startswith("import Mathlib.MeasureTheory.Measure.FiniteMeasure\n"))
        self.assertIn("open scoped ENNReal NNReal Function", replay)
        self.assertIn("open Lean Elab Command", replay)
        self.assertNotIn("open scoped Option", replay)
        self.assertEqual(("open scoped ENNReal NNReal Function",), binding.source_open_commands)
        self.assertEqual(2, binding.source_declaration_line)

    def test_source_context_fails_closed_when_statement_is_ambiguous(self) -> None:
        with self.assertRaisesRegex(M3ReplayImportError, "occur exactly once"):
            source_open_context("theorem target : True := by trivial\n", "missing declaration")


if __name__ == "__main__":
    unittest.main()
