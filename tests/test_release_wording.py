"""Every sentence about the November 2026 Lean release says only what riemann-source-audit-v1 records."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from mathcase.connect import coverage, fraction_server, number_theory, pipeline
from mathcase.connect.answer_printout import render_printout

ROOT = Path(__file__).resolve().parents[1]
ANNOUNCED = (
    "Reported by others, not checked by MathCase: Levent Alpöge announced a Claude-assisted proof of the Riemann "
    "hypothesis on November 20, 2026"
)
NO_REVIEW = "; the announcement, the joint statement and the verification page do not mention peer review (see riemann-source-audit-v1)."
JOINT = (
    "on November 21, 2026 the Lean FRO and the Mathlib Initiative published a joint statement that the formal statement "
    "and the Lean proof are correct"
)
RH = (
    f"{ANNOUNCED}, and the Lean FRO and the Mathlib Initiative published a joint statement on November 21, 2026 that the "
    f"formal statement and the Lean proof are correct{NO_REVIEW}"
)
# The record says the release also treats the generalized hypothesis and the joint statement does not name it.  No more.
GRH = (
    f"{ANNOUNCED}; the release also treats the generalized Riemann hypothesis for Dirichlet L-functions, which the joint "
    f"statement of the Lean FRO and the Mathlib Initiative does not name{NO_REVIEW}"
)
UNRECORDED = re.compile(r"lists (?:it|that hypothesis)|five statements|page the joint statement points to")
OVERSTATED = re.compile(
    r"certifies|certifying|certified (?:it|by|November)|[Cc]ertified upstream|[Cc]hecked upstream|released a Lean proof|"
    r"released Lean proof|released proof|The release states|That is a machine check|Lean release|proof was checked upstream"
)
RIEMANN_QUESTIONS = (
    "Is the Riemann hypothesis true?",
    "Is the generalized Riemann hypothesis true?",
    "Is the extended Riemann hypothesis true?",
    "Is the Riemann hypothesis for Dedekind zeta functions true?",
    "Is the Riemann hypothesis for curves over finite fields true?",
)


def _plain(question: str) -> dict:
    return fraction_server.mathcase_plain_question(question)


def _formalization(question: str) -> dict:
    return pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]


class ReleaseWordingTests(unittest.TestCase):
    def _says(self, text: str, expected: str) -> None:
        self.assertIn(expected, text)
        self.assertNotRegex(text, OVERSTATED)
        self.assertNotRegex(text, UNRECORDED)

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

    def test_the_primality_sentence(self):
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
                   f"{ANNOUNCED}. On November 21, 2026 the Lean FRO and the Mathlib Initiative published a joint statement "
                   "that the formal statement and the Lean proof are correct. The release also treats the generalized Riemann "
                   "hypothesis for Dirichlet L-functions, which the joint statement does not name. What is reported is a "
                   "machine check of a formal proof, not peer review: the announcement, the joint statement and the "
                   "verification page do not mention peer review.")
        self._says(riemann["teaching"], f"{ANNOUNCED}, and {JOINT}.")
        self._says(riemann["model_note"], "Reported correct by the Lean FRO and Mathlib Initiative joint statement; not replayed by MathCase. ")

    def test_the_generalized_answers_say_only_what_the_record_says(self):
        result = pipeline.start_pipeline("Is the generalized Riemann hypothesis true?")
        generalized = result["data"]["pipeline"]["formalization"]
        self._says(generalized["plain_answer"],
                   f"{ANNOUNCED}, and the release also treats the generalized Riemann hypothesis for Dirichlet L-functions. "
                   "The joint statement of the Lean FRO and the Mathlib Initiative of November 21, 2026 does not name the "
                   "generalized statement. The announcement, the joint statement and the verification page do not mention "
                   "peer review.")
        self._says(generalized["teaching"],
                   f"{ANNOUNCED}; the release also treats the generalized Riemann hypothesis for Dirichlet L-functions, and "
                   "the joint statement of the Lean FRO and the Mathlib Initiative does not name it.")
        note = "The release treats it; the joint statement does not name it; MathCase did not check it."
        self.assertTrue(generalized["model_note"].startswith(note), generalized["model_note"])
        self.assertIn(note[:-1], generalized["breakdown"])
        for text in (generalized["model_note"], render_printout(result), " ".join(generalized["breakdown"])):
            self.assertNotRegex(text, r"(?i)(certified|checked|checking) (upstream|the proof)")
            self.assertNotRegex(text, UNRECORDED)

    def test_no_riemann_reply_speaks_of_a_proof_in_mathcases_voice(self):
        for question in RIEMANN_QUESTIONS:
            with self.subTest(question=question):
                result = pipeline.start_pipeline(question)
                formalization = result["data"]["pipeline"]["formalization"]
                shown = [str(formalization.get(key, "")) for key in ("plain_answer", "teaching", "model_note", "breakdown", "questions")]
                for text in shown + [render_printout(result)]:
                    self.assertNotRegex(text, OVERSTATED)
                    self.assertNotRegex(text, UNRECORDED)

    def test_no_contract_answer_claims_what_the_record_does_not(self):
        contract = json.loads((ROOT / "config" / "plain_question_contract.json").read_text(encoding="utf-8"))
        for row in contract["questions"]:
            with self.subTest(question=row["question"]):
                text = _plain(row["question"])["data"].get("answer_sentence", "")
                self.assertNotRegex(text, OVERSTATED)
                self.assertNotRegex(text, UNRECORDED)

    def test_the_coverage_rows(self):
        boundaries = [row["boundary"] for row in _rows(coverage)]
        robin = [text for text in boundaries if "Robin 1984" in text]
        counts = [text for text in boundaries if "Schoenfeld's step" in text]
        primes = [text for text in boundaries if "Bach 1990" in text and "Riemann" in text]
        for found, expected in ((robin, RH), (counts, RH), (primes, GRH)):
            self.assertEqual(len(found), 1)
            self._says(found[0], expected)

    def test_a_saved_receipt_with_the_earlier_label_shows_its_recorded_value(self):
        saved = json.loads((ROOT / "tests" / "fixtures" / "receipts_before_attribution.json").read_text(encoding="utf-8"))
        for name in ("nt_prime_count_1e30", "v2_is_prime_2_127_minus_1"):
            with self.subTest(name=name):
                shown = render_printout(fraction_server.mathcase_replay(saved[name]))
                self.assertIn(' Recorded value: "certified Riemann proof", an older label this version has replaced. '
                              "Current reading: ", shown)

    def test_the_pipeline_document(self):
        text = " ".join((ROOT / "docs" / "mathcase-mcp-pipeline.md").read_text(encoding="utf-8").split())
        self.assertNotRegex(text, OVERSTATED)
        self.assertNotRegex(text, UNRECORDED)
        self.assertEqual(text.count("that the formal statement and the Lean proof are correct;"), 2)
        self.assertEqual(text.count("the release also treats the generalized Riemann hypothesis for Dirichlet L-functions"), 1)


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
