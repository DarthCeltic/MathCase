"""M3 plain-question families and discovery boundaries."""

from __future__ import annotations

import unittest
import time

from mathcase.connect import catalog, pipeline


def _formalization(question: str) -> dict:
    return pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]


class PlainQuestionM3Tests(unittest.TestCase):
    def test_word_power_claims_share_exact_arithmetic(self):
        expected = {
            "Is 5 squared 24?": ("EXPONENT_FALSE", "5^2 = 25", "not 24"),
            "Is 10 squared minus 1 equal to 99?": ("DETERMINISTIC_CHECKED_TRUE", "10", "99"),
            "Is 1000000 squared equal to 10^12?": ("DETERMINISTIC_CHECKED_TRUE", "1000000", "10^12"),
        }
        for question, (verdict, *fragments) in expected.items():
            with self.subTest(question=question):
                formalization = _formalization(question)
                self.assertEqual(formalization["deterministic_verdict"], verdict)
                answer = formalization["plain_answer"]
                for fragment in fragments:
                    self.assertIn(fragment, answer)
                self.assertIn("native_receipt", formalization)

    def test_fractional_power_claims_use_principal_root_checker(self):
        for question in ("Is 4^0.5 = 2?", "Is 9^(1/2) = 3?"):
            with self.subTest(question=question):
                formalization = _formalization(question)
                self.assertEqual(formalization["deterministic_verdict"], "EXPONENT_TRUE")
                self.assertIn("True", formalization["plain_answer"])
                self.assertIn("= 2" if "4" in question else "= 3", formalization["plain_answer"])

    def test_universal_named_questions_are_open_and_specific_instances_are_not(self):
        open_questions = (
            "Is P equal to NP?",
            "Is P not equal to NP?",
            "Does every positive integer reach 1 under the Collatz map?",
            "Does every positive integer eventually reach 1 under the Collatz map?",
            "Is the Collatz conjecture true for all n greater than 1?",
            "Can every even integer above 2 be written as the sum of two primes?",
        )
        for question in open_questions:
            with self.subTest(question=question):
                formalization = _formalization(question)
                self.assertEqual(formalization["problem_category"], "open problem")
                self.assertTrue("Explore" in formalization.get("plain_answer", "") or "explore_url" in formalization)
                self.assertIsNone(formalization.get("structured_kind_hint"))
                self.assertIn("explore_url", formalization)
                if "collatz" in question.casefold():
                    self.assertIn("Collatz conjecture remains open", formalization["plain_answer"])

        largest = _formalization("Is there a largest prime?")
        self.assertIsNone(largest.get("structured_kind_hint"))
        self.assertIn("Explore", largest["plain_answer"])

    def test_specific_collatz_question_has_no_wrong_set_form_hint(self):
        formalization = _formalization("What happens to 7 under the Collatz map?")
        self.assertIsNone(formalization.get("structured_kind_hint"))
        self.assertNotEqual(formalization.get("structured_kind_hint"), "sequence_sum")
        self.assertTrue(any("collatz" in row["case_id"] for row in formalization["case_suggestions"]))
        self.assertIn("concrete Collatz instance", formalization["plain_answer"])
        self.assertEqual(formalization["case_suggestions"][0]["availability"], "explain-only")
        self.assertEqual(formalization["questions"], [])

    def test_universal_collatz_questions_remain_named_open_problems(self):
        cases = {
            "Does every positive integer reach 1 under the Collatz map?": "Collatz conjecture remains open",
            "Does every positive integer eventually reach 1 under the Collatz map?": "Collatz conjecture remains open",
            "Is the Collatz conjecture true for all n greater than 1?": "Collatz conjecture remains open",
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                formalization = _formalization(question)
                self.assertIn(expected, formalization["plain_answer"])
                self.assertIn("Explore", formalization["plain_answer"])
                self.assertIsNone(formalization.get("structured_kind_hint"))

        for question in (
            "Does 97 reach 1 in the Collatz sequence?",
            "What happens to 7 under the Collatz map?",
        ):
            with self.subTest(question=question):
                formalization = _formalization(question)
                self.assertIn("concrete Collatz instance", formalization["plain_answer"])
                self.assertNotIn("Collatz conjecture remains open", formalization["plain_answer"])
                self.assertEqual(formalization["case_suggestions"][0]["availability"], "explain-only")

    def test_collatz_prose_and_finite_ranges_do_not_become_open_problem_claims(self):
        concrete = (
            "Prove that 27 reaches 1 under the Collatz map.",
            "Is the Collatz conjecture true for 27?",
        )
        for question in concrete:
            with self.subTest(question=question):
                formalization = _formalization(question)
                self.assertIn("concrete Collatz instance", formalization["plain_answer"])
                self.assertNotIn("conjecture remains open", formalization["plain_answer"])
                self.assertEqual(formalization["case_suggestions"][0]["availability"], "explain-only")
        finite = _formalization("Does every number from 1 to 1000 reach 1 under the Collatz map?")
        self.assertIn("finite Collatz range (1 to 1000)", finite["plain_answer"])
        self.assertNotIn("conjecture remains open", finite["plain_answer"])
        self.assertEqual(finite["case_suggestions"], [])

    def test_collatz_power_and_reversed_or_empty_ranges_keep_truthful_bounds(self):
        cases = {
            "Is the Collatz conjecture true for numbers below 2^68?": "finite Collatz range (1 to 2^68 − 1)",
            "Has the Collatz conjecture been checked up to 2^71?": "finite Collatz range (1 to 2^71)",
            "Does Collatz hold from 1000 to 1?": "finite Collatz range (1 to 1000)",
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                formalization = _formalization(question)
                self.assertIn(expected, formalization["plain_answer"])
                self.assertNotIn("conjecture remains open", formalization["plain_answer"])
        empty = _formalization("Is Collatz true for every number less than 1?")
        self.assertIn("no positive Collatz starting values below 1", empty["plain_answer"])
        self.assertNotIn("finite Collatz range (1 to 0)", empty["plain_answer"])

    def test_collatz_range_parser_handles_spaced_grouped_word_and_safe_bounds(self):
        cases = {
            "Has the Collatz conjecture been checked up to 2 ^ 71?": "finite Collatz range (1 to 2^71)",
            "Has the Collatz conjecture been checked up to 1,000?": "finite Collatz range (1 to 1,000)",
            "Has the Collatz conjecture been checked up to 10 million?": "finite Collatz range (1 to 10 million)",
            "Has the Collatz conjecture been checked up to 1e6?": "finite Collatz range (1 to 1e6)",
            "Has the Collatz conjecture been checked up to 2⁶⁸?": "finite Collatz range (1 to 2⁶⁸)",
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                self.assertIn(expected, _formalization(question)["plain_answer"])
        for question in (
            "Is the Collatz conjecture true for numbers below 9^99999999?",
            "Is the Collatz conjecture true for numbers below 7^400000000?",
            "Has the Collatz conjecture been checked up to 2^3^2?",
        ):
            with self.subTest(question=question):
                formalization = _formalization(question)
                self.assertIn("could not safely read", formalization["plain_answer"])
                self.assertNotIn("conjecture remains open", formalization["plain_answer"])

    def test_collatz_boundaries_are_token_aware_and_fast(self):
        cases = (
            ("Does the Collatz sequence starting from 27 reach 1?", "concrete Collatz instance"),
            ("Starting from 27, does the Collatz sequence reach 1?", "concrete Collatz instance"),
            ("Is the Collatz conjecture true? I read about it from a book.", "Collatz conjecture remains open"),
            ("Does every positive integer reach 1 under the Collatz map, starting from any number?", "Collatz conjecture remains open"),
            ("Has the Collatz conjecture been proved for numbers below infinity?", "Collatz conjecture remains open"),
            ("Is 3n+1 from Collatz always even for odd n?", "I could not identify a single Collatz claim"),
            ("Does every number up to 1.5 million reach 1 in the Collatz sequence?", "finite Collatz range (1 to 1.5 million)"),
            ("Does every number up to 10 thousand reach 1 in the Collatz sequence?", "finite Collatz range (1 to 10 thousand)"),
            ("Does every number up to 3 trillion reach 1 in the Collatz sequence?", "finite Collatz range (1 to 3 trillion)"),
            ("Does every number up to 12,34 reach 1 in the Collatz sequence?", "I could not safely read that finite Collatz bound"),
            ("Does every number up to 5 × 10^18 reach 1 in the Collatz sequence?", "I could not safely read that finite Collatz bound"),
            ("Does every number up to 2^68 - 1 reach 1 in the Collatz sequence?", "I could not safely read that finite Collatz bound"),
            ("Does 7^400000000 reach 1 in the Collatz sequence?", "I could not safely read that starting value"),
        )
        for question, expected in cases:
            with self.subTest(question=question):
                started = time.perf_counter()
                answer = _formalization(question)["plain_answer"]
                elapsed = time.perf_counter() - started
                self.assertLess(elapsed, 1.0)
                self.assertIn(expected, answer)

    def test_collatz_remaining_range_spellings_and_ambiguous_between_are_truthful(self):
        cases = {
            "Does every number up to 5k reach 1 in the Collatz sequence?": "finite Collatz range (1 to 5k)",
            "Does every number up to 20M reach 1 in the Collatz sequence?": "finite Collatz range (1 to 20M)",
            "Is Collatz true below 100?": "finite Collatz range (1 to 99)",
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                answer = _formalization(question)["plain_answer"]
                self.assertIn(expected, answer)
                self.assertNotIn("conjecture remains open", answer)
        for question in (
            "What is between 3 and 5 in the Collatz sequence of 27?",
            "In the Collatz sequence from 7, what comes between 22 and 34?",
        ):
            with self.subTest(question=question):
                formalization = _formalization(question)
                self.assertIn("could not identify a single Collatz claim", formalization["plain_answer"])
                self.assertIsNone(formalization.get("structured_kind_hint"))

    def test_non_collatz_between_and_recurrence_wording_stays_on_main_path(self):
        ordinary = (
            "What is the difference between 9 and 4?",
            "Is 5 between 3 and 7?",
            "What is the midpoint between 3 and 7?",
            "How many primes are there between 1 and 100?",
            "Between you and me, is 91 prime?",
            "What is 20 percent of the difference between 90 and 40?",
            "If n = 5, what is 3n + 1?",
            "Solve 3n + 1 = 16.",
        )
        for question in ordinary:
            with self.subTest(question=question):
                formalization = _formalization(question)
                answer = formalization.get("plain_answer", "")
                self.assertNotIn("single Collatz claim", answer)
                self.assertNotIn("starting value should I use", answer)
                self.assertNotIn("single Collatz claim", str(formalization))
                self.assertNotIn("starting value should I use", str(formalization))
        self.assertIn("finite Collatz range (1 to 250)", _formalization("Does every number up to 250 reach 1 under the Collatz map?")["plain_answer"])

    def test_collatz_bounds_normalize_whitespace_and_reject_attached_units(self):
        spaced = _formalization("Does every number up  to 250 reach 1 under the Collatz map?")["plain_answer"]
        self.assertIn("finite Collatz range (1 to 250)", spaced)
        for question in (
            "Does every number up to 5kg reach 1 under the Collatz map?",
            "Does every number up to 20MM reach 1 under the Collatz map?",
        ):
            with self.subTest(question=question):
                self.assertIn("could not safely read that finite Collatz bound", _formalization(question)["plain_answer"])

    def test_fractional_root_display_parenthesizes_the_radicand(self):
        formalization = _formalization("Is 0.25^0.5 equal to 0.5?")
        self.assertEqual(formalization["plain_answer"], "True — √(1/4) = 1/2")

    def test_log_and_collatz_instances_get_the_right_kind(self):
        collatz = _formalization("Does 97 reach 1 in the Collatz sequence?")
        self.assertIsNone(collatz.get("structured_kind_hint"))
        self.assertTrue(any("collatz" in row["case_id"] for row in collatz["case_suggestions"]))
        self.assertIn("concrete Collatz instance", collatz["plain_answer"])
        self.assertEqual(collatz["case_suggestions"][0]["availability"], "explain-only")
        logarithm = _formalization("What is log base 10 of 1000?")
        self.assertEqual(logarithm.get("structured_kind_hint"), "log")

    def test_discovery_prefers_log_ratio_and_named_collatz_records(self):
        logs = catalog.find_case("What is log2(8)?")["data"]["matches"]
        self.assertEqual(logs[0]["case_id"], "structured-exponents-roots-logs")

        ratios = catalog.find_case("Reduce 12:18")["data"]["matches"]
        self.assertEqual(ratios[0]["case_id"], "structured-ratios-rates")

        collatz = catalog.find_case("What happens to 7 under the Collatz map?")["data"]["matches"]
        self.assertTrue(collatz)
        self.assertTrue(any("collatz" in row["case_id"] for row in collatz))


if __name__ == "__main__":
    unittest.main()
