"""Every sentence about the November 2026 Lean release says only what riemann-source-audit-v1 records."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from mathcase.connect import coverage, fraction_server, number_theory, pipeline
from mathcase.connect.answer_printout import render_printout

ROOT = Path(__file__).resolve().parents[1]
WHO = "Reported by others, not checked by MathCase: the Lean release of November 20, 2026 (Levent Alpöge, working with Claude)"
NO_REVIEW = "the announcement, the joint statement and the verification page do not mention peer review (see riemann-source-audit-v1)."
# The generalized hypothesis: the joint statement does not name it, so the verification page is what is cited.
GRH = f"{WHO} includes that hypothesis, and the verification page the joint statement points to lists it as checked; {NO_REVIEW}"
# The Riemann hypothesis: the record says what the joint statement says about it.
RH = (
    f"{WHO} includes that hypothesis, and the Lean FRO and the Mathlib Initiative published a joint statement on "
    f"November 21, 2026 that its formal statement and Lean proof are correct; {NO_REVIEW}"
)
OVERSTATED = re.compile(r"certifies|certifying|certified (?:it|by|November)|upstream-certified|released a Lean proof|Checked upstream by|proof was checked upstream")


def _plain(question: str) -> dict:
    return fraction_server.mathcase_plain_question(question)


def _formalization(question: str) -> dict:
    return pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]


class ReleaseWordingTests(unittest.TestCase):
    def _says(self, text: str, expected: str) -> None:
        self.assertIn(expected, text)
        self.assertNotRegex(text, OVERSTATED)

    def test_the_prime_count_sentence(self):
        for result in (
            fraction_server.mathcase_check_math("prime_count", "10^27", "1"),
            _plain("How many primes are below a googol?"),
        ):
            self._says(result["data"]["answer_sentence"], RH)
            self._says(render_printout(result), RH)

    def test_the_prime_count_refusal_message(self):
        lower = number_theory.prime_count_evidence(10**27)["lower"]
        result = fraction_server.mathcase_check_math("prime_count", "10^27", lower)
        self.assertEqual(result["code"], "NUMBER_PRIME_COUNT_UNDECIDED")
        self._says(result["why"], RH)

    def test_the_robin_sentence(self):
        result = _plain("Does Robin's inequality hold for 10080?")
        self._says(result["data"]["answer_sentence"], RH)
        self._says(render_printout(result), RH)

    def test_the_primality_sentence_is_unchanged(self):
        self._says(fraction_server.mathcase_check_math("primality", str(2**127 - 1), "prime")["data"]["answer_sentence"], GRH)

    def test_the_primality_printout_of_a_concrete_receipt(self):
        result = fraction_server.mathcase_check_case(
            "bounded-concrete-math", {"operation": "is_prime", "arguments": {"n": str(2**127 - 1)}, "expected": None})
        self._says(render_printout(result), GRH)

    def test_the_stated_assumptions_of_a_prime_count_and_of_robin(self):
        for question in ("How many primes are below a googol?", "Does Robin's inequality hold for 10080?"):
            with self.subTest(question=question):
                self._says(" ".join(_formalization(question)["assumptions"]), RH)

    def test_the_riemann_answers(self):
        riemann = _formalization("Is the Riemann hypothesis true?")
        self._says(riemann["plain_answer"],
                   f"{WHO} includes the Riemann hypothesis and the generalized Riemann hypothesis for Dirichlet L-functions. "
                   "On November 21, 2026 the Lean FRO and the Mathlib Initiative published a joint statement that the formal "
                   "statement of the Riemann hypothesis and its Lean proof are correct; that statement does not name the generalized one.")
        self._says(riemann["teaching"],
                   f"{WHO} includes the Riemann hypothesis, and on November 21, 2026 the Lean FRO and the Mathlib Initiative "
                   "published a joint statement that the formal statement and the Lean proof are correct.")
        self._says(riemann["model_note"], "Reported correct by the Lean FRO and Mathlib Initiative joint statement; not replayed by MathCase. ")
        self._says(" ".join(riemann["breakdown"]), "Others report checking the proof; MathCase did not replay it")
        generalized = _formalization("Is the generalized Riemann hypothesis true?")
        self._says(generalized["plain_answer"],
                   "The joint statement of the Lean FRO and the Mathlib Initiative of November 21, 2026 says the formal statement of "
                   "the Riemann hypothesis and its Lean proof are correct, and does not name the generalized statement.")
        self._says(" ".join(generalized["breakdown"]), "Others report checking the proof; MathCase did not replay it")

    def test_the_coverage_rows(self):
        boundaries = [row["boundary"] for row in _rows(coverage)]
        robin = [text for text in boundaries if "Robin 1984" in text]
        counts = [text for text in boundaries if "Schoenfeld's step" in text]
        primes = [text for text in boundaries if "Bach 1990" in text and "Riemann" in text]
        for found, expected in ((robin, RH), (counts, RH), (primes, GRH)):
            self.assertEqual(len(found), 1)
            self._says(found[0], expected[:-1].replace(" (see riemann-source-audit-v1)", " (riemann-source-audit-v1)"))

    def test_a_saved_receipt_with_the_earlier_label(self):
        saved = json.loads((ROOT / "tests" / "fixtures" / "receipts_before_attribution.json").read_text(encoding="utf-8"))
        for name in ("nt_prime_count_1e30", "v2_is_prime_2_127_minus_1"):
            with self.subTest(name=name):
                shown = render_printout(fraction_server.mathcase_replay(saved[name]))
                self.assertIn("The receipt records an older label for this, which this version has replaced.", shown)
                self.assertNotIn("certified", shown.lower().replace("did not certify", ""))

    def test_the_pipeline_document(self):
        text = " ".join((ROOT / "docs" / "mathcase-mcp-pipeline.md").read_text(encoding="utf-8").split())
        self.assertNotRegex(text, OVERSTATED)
        self.assertEqual(text.count("that its formal statement and Lean proof are correct"), 2)


def _rows(module) -> list[dict]:
    found = []

    def walk(value):
        if isinstance(value, dict):
            if isinstance(value.get("boundary"), str):
                found.append(value)
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)

    for name in dir(module):
        walk(getattr(module, name)) if name.isupper() or name.startswith("_") and name[1:].isupper() else None
    unique = {row["boundary"]: row for row in found}
    return list(unique.values())


if __name__ == "__main__":
    unittest.main()
