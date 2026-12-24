import copy
import unittest
from unittest import mock

from mathcase.connect import fraction_server, number_theory
from mathcase.connect.answer_printout import render_printout


class PlainQuestionMCPTests(unittest.TestCase):
    def test_checked_projection_matches_pipeline_owned_sentence(self):
        result = fraction_server.mathcase_plain_question("What is 2 + 2?")
        data = result["data"]
        self.assertEqual(data["schema"], "mathcase-plain-question-v1")
        self.assertEqual(data["answer_sentence"], "2 + 2 = 4")
        self.assertTrue(data["how_worked"])
        self.assertTrue(data["receipt_sha256"])
        self.assertIn("Not yet proved in Lean", data["not_checked"])

    def test_decline_projection_has_next_questions_and_no_receipt(self):
        result = fraction_server.mathcase_plain_question("What is the square root of 2?")
        data = result["data"]
        self.assertIsNone(data["receipt"])
        self.assertTrue(data["questions"])
        self.assertIn("No checker ran", data["not_checked"])

    def test_current_copy_uses_plain_boundaries_not_internal_formalization_jargon(self):
        declined = fraction_server.mathcase_plain_question("Explain this graph claim")["data"]
        visible = " ".join([
            declined["answer_sentence"],
            *declined["how_worked"],
            declined["not_checked"],
            *declined["questions"],
        ])
        for phrase in ("unique safe proposition", "open formalization", "objects, assumptions, and conclusion"):
            self.assertNotIn(phrase, visible)
        self.assertIn("mathematical kind", visible)

        checked = fraction_server.mathcase_plain_question("What is 2 + 2?")["data"]
        self.assertNotIn("Run the pinned Lean checker", " ".join(checked["how_worked"]))
        self.assertIn("Not yet proved in Lean", checked["not_checked"])


PLAIN_LINE = "Checked with exact arithmetic. Not yet proved in Lean."
CITED_LINE = (
    "Checked with exact arithmetic, resting on a cited result named in the answer. "
    "MathCase did not check that result itself. Not yet proved in Lean."
)
GENERALIZED_LINE = (
    "Checked with exact arithmetic, resting on the generalized Riemann hypothesis for Dirichlet L-functions. "
    "MathCase did not check that hypothesis. Not yet proved in Lean."
)
ASSUMED_LINE = (
    "Checked with exact arithmetic, resting on the assumption stated in the answer. "
    "MathCase did not check that assumption itself. Not yet proved in Lean."
)
UNKNOWN_LINE = (
    "Checked with exact arithmetic, resting on something this version does not recognise. "
    "MathCase did not check that. Not yet proved in Lean."
)


class CheckedLineTests(unittest.TestCase):
    """The unchecked-limit line must not say more than MathCase checked."""

    def _assert_line(self, result: dict, line: str) -> None:
        self.assertEqual(result["data"]["not_checked"], line)
        self.assertIn(f"\n**Not checked:** {line}\n", render_printout(result))

    def test_a_verdict_resting_on_a_cited_result_says_so(self):
        for question, line in (
            ("Is 170141183460469231731687303715884105727 prime?", GENERALIZED_LINE),
            ("How many primes are below a googol?", CITED_LINE),
            ("Is 1000000000039 prime?", CITED_LINE),
        ):
            with self.subTest(question=question):
                self._assert_line(fraction_server.mathcase_plain_question(question), line)

    def test_every_rests_on_value_has_its_line(self):
        envelope = fraction_server.pipeline.start_pipeline("How many primes are below 100?")
        lines = {
            number_theory.REST_EXACT: PLAIN_LINE,
            number_theory.REST_THEOREM: CITED_LINE,
            number_theory.REST_RIEMANN: CITED_LINE,
            number_theory.REST_GRH: GENERALIZED_LINE,
            number_theory.EARLIER_REST_RIEMANN: CITED_LINE,
            number_theory.REST_ASSUMPTION: ASSUMED_LINE,
        }
        self.assertLessEqual(set(number_theory.RESTS_ON), set(lines), "a new engine value needs its line")
        lines.update({"something new": UNKNOWN_LINE, "": UNKNOWN_LINE})
        for value, line in lines.items():
            for key in ("evidence", "result"):
                with self.subTest(value=value, key=key):
                    changed = copy.deepcopy(envelope)
                    receipt = changed["data"]["pipeline"]["formalization"]["native_receipt"]
                    del receipt["evidence"]
                    receipt[key] = {"rests_on": value}
                    with mock.patch.object(fraction_server.pipeline, "start_pipeline", return_value=changed):
                        self._assert_line(fraction_server.mathcase_plain_question("How many primes are below 100?"), line)

    def test_answers_that_rest_on_nothing_else_print_exactly_as_before(self):
        printouts = {
            "Is 91 prime?": (
                "# MathCase\n\n**Question:** Is 91 prime?\n**Answer:** False \u2014 91 is not prime\n**Working:**\n"
                "- 91 = 7 \u00d7 13.\n**Not checked:** Checked with exact arithmetic. Not yet proved in Lean.\n"
                "**Receipt:** `d8a3a2263873` \u2014 replay with `mathcase_replay`\n"
                "**Board:** [Open the MathCase board](https://darthceltic.github.io/mathcase/visitor/#pipeline=eyJjbGFpbSI6IklzIDkxIHByaW1lPyJ9)\n"
                "**How MathCase checked it:** Factored the integer by exact trial division. Ran the bounded primality checker."
            ),
            "How many primes are below 100?": (
                "# MathCase\n\n**Question:** How many primes are below 100?\n"
                "**Answer:** There are 25 primes below 100. Rests on: exact computation.\n**Working:**\n"
                "- Sieved the odd numbers up to 100 and counted the primes found, plus 2: 25.\n"
                "**Not checked:** Checked with exact arithmetic. Not yet proved in Lean.\n"
                "**Receipt:** `98f30d048958` \u2014 replay with `mathcase_replay`\n"
                "**Board:** [Open the MathCase board](https://darthceltic.github.io/mathcase/visitor/#pipeline=eyJjbGFpbSI6IkhvdyBtYW55IHByaW1lcyBhcmUgYmVsb3cgMTAwPyJ9)\n"
                "**How MathCase checked it:** Parsed the typed operation and arguments. Ran the bounded exact arithmetic checker."
            ),
        }
        for question, printout in printouts.items():
            with self.subTest(question=question):
                self.assertEqual(render_printout(fraction_server.mathcase_plain_question(question)), printout)


if __name__ == "__main__":
    unittest.main()
