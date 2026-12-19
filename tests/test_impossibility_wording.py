"""A sentence that says nothing exists is backed by a stated finite range or a checked proof; a bare
solver report is worded as the solver's report."""
from __future__ import annotations

import unittest
from pathlib import Path

from mathcase.connect import catalog, number_theory

ROOT = Path(__file__).resolve().parents[1]
RETIRED = (
    "a complete search found no",
    "unsatisfiable or unverified",
    "Z3 checker proves only",
)


class IdonealWordingTests(unittest.TestCase):
    def sentence(self, n):
        return number_theory.idoneal_sentence(n, number_theory.idoneal_evidence(n))

    def test_a_searched_range_is_stated_with_its_end_and_its_reason(self):
        text = self.sentence(1848)
        self.assertIn("every a from 1 to 23", text)
        self.assertIn("every divisor d of 1848 + a²", text)
        self.assertIn("2a < d and d² < 1848 + a²", text)
        self.assertNotIn("complete search", text)

    def test_a_number_below_the_least_value_is_decided_by_that_bound_not_by_a_search(self):
        for n in range(1, 11):
            text = self.sentence(n)
            self.assertIn("least value of ab + bc + ca with 0 < a < b < c is 11", text)
            self.assertNotIn("tried", text)
        self.assertEqual(number_theory.idoneal_evidence(11)["idoneal"], False)

    def test_the_one_value_of_a_case_names_that_value(self):
        self.assertIn("as a = 1 (the largest a", self.sentence(12))


class SolverReportWordingTests(unittest.TestCase):
    def test_the_linear_case_evidence_calls_true_the_solvers_report_with_an_unchecked_proof(self):
        text = catalog.get_evidence("linear-integer-implication")["data"]["interpretation"]
        self.assertIn("Z3 reported the negated conclusion unsatisfiable", text)
        self.assertIn("its proof was not checked", text)

    def test_the_retired_phrases_are_gone_from_product_source(self):
        for folder in ("mathcase", "internal", "visitor"):
            for path in (ROOT / folder).rglob("*"):
                if path.suffix not in (".py", ".go", ".js", ".html") or path.name.endswith("_test.go"):
                    continue
                text = path.read_text(encoding="utf-8")
                for phrase in RETIRED:
                    self.assertNotIn(phrase, text, f"{path.relative_to(ROOT)}: {phrase}")


if __name__ == "__main__":
    unittest.main()
