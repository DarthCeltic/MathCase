"""M3 plain-question families and discovery boundaries."""

from __future__ import annotations

import unittest
import time

from mathcase.connect import algebra, catalog, pipeline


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
            "Is the Collatz conjecture true for numbers below 2^68?": "finite Collatz range (1 to 295147905179352825855)",
            "Has the Collatz conjecture been checked up to 2^71?": "finite Collatz range (1 to 2^71)",
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                formalization = _formalization(question)
                self.assertIn(expected, formalization["plain_answer"])
                self.assertNotIn("conjecture remains open", formalization["plain_answer"])
        empty = _formalization("Is Collatz true for every number less than 1?")
        self.assertIn("range is empty", empty["plain_answer"])
        self.assertNotIn("finite Collatz range (1 to 0)", empty["plain_answer"])

    def test_collatz_wording_is_never_invented_for_non_collatz_questions(self):
        rows = (
            "Is 7 less than 10?",
            "Count the integers from 4 to 16.",
            "List the odd numbers from 1 to 9.",
            "Is 100 less than 3 times 40?",
            "Is 8 below 1000?",
            "Is each number from 11 to 13 prime?",
            "How many primes are between 10 and 20?",
            "Is 15 between 10 and 20?",
            "Is 97 prime? I was reading about the Collatz conjecture.",
        )
        for question in rows:
            with self.subTest(question=question):
                answer = _formalization(question).get("plain_answer") or ""
                self.assertNotIn("Collatz", answer)

    def test_collatz_single_sequence_is_not_a_range_and_reversed_range_is_empty(self):
        sequence = _formalization("Does the Collatz sequence of 7 stay below 60?")
        self.assertNotIn("finite Collatz range", sequence.get("plain_answer", ""))
        self.assertIn("concrete Collatz instance", sequence.get("plain_answer", ""))
        reversed_range = _formalization("Does every number from 10 to 5 reach 1 under Collatz?")
        self.assertIn("range is empty", reversed_range.get("plain_answer", ""))
        self.assertIn("10", reversed_range["plain_answer"])
        self.assertIn("5", reversed_range["plain_answer"])

    def test_collatz_below_bounds_are_printed_as_numbers(self):
        for question, expected in (
            ("Does every number below 10K reach 1 under Collatz?", "finite Collatz range (1 to 9999)"),
            ("Collatz: does everything below 1000 get to 1?", "finite Collatz range (1 to 999)"),
        ):
            with self.subTest(question=question):
                self.assertIn(expected, _formalization(question)["plain_answer"])

    def test_three_n_plus_one_algebra_is_separate_from_collatz_wording(self):
        algebra = (
            "Solve 3n + 1 = 10",
            "Solve 3n + 1 = 16.",
            "What is 3n + 1 when n = 5?",
            "What is 3n+1 when n = 5?",
            "If n = 5, what is 3n + 1?",
            "If n = 7, what is 3n + 1?",
            "Is 3n + 1 equal to 10 when n is 3?",
            "Is 3n+1 equal to 16 when n = 5?",
            "Does the rule 3n + 1 give 16 when n = 5?",
            "In the sequence 3n + 1, what is the 5th term?",
            "What is the sum of the first 10 terms of the sequence 3n + 1?",
            "Evaluate the rule 3n + 1 at n = 4",
            "Use the rule 3n + 1 to find the output for n = 6",
            "For n = 2, does the rule 3n + 1 give 7?",
            "The problem says 3n + 1 = 13. Is n = 4 true?",
            "Is it true that 3n + 1 is even for odd n? This is a homework problem.",
            "Prove that 3n + 1 is odd when n is even. (Problem 4)",
            "If n is odd, is 3n+1 even?",
            "Is 3n + 1 even when n is odd?",
            "Simplify 3n + 1 + 2n",
            "What is 40 minus 13? Unrelated to the 3n+1 problem.",
        )
        for question in algebra:
            with self.subTest(question=question):
                answer = _formalization(question).get("plain_answer") or ""
                self.assertNotIn("Collatz", answer)
                self.assertNotIn("3n+1", answer)
                self.assertNotIn("3n + 1", answer)

    def test_three_n_plus_one_collatz_forms_get_the_right_boundary(self):
        for question in (
            "Is the 3n + 1 conjecture true?",
            "Is the 3n+1 problem solved?",
            "Has anyone proved the 3n+1 conjecture?",
            "Is the 3n+1 problem still open?",
        ):
            with self.subTest(question=question):
                open_problem = _formalization(question)
                self.assertIn("Collatz conjecture remains open", open_problem["plain_answer"])
        concrete = {"Does 27 reach 1 under the 3n + 1 rule?": "concrete Collatz instance"}
        for question, expected in concrete.items():
            with self.subTest(question=question):
                self.assertIn(expected, _formalization(question)["plain_answer"])
        for question in (
            "What is the 3n + 1 rule applied to 5?",
            "Use the rule 3n + 1 to find the output for n = 6",
            "For n = 2, does the rule 3n + 1 give 7?",
        ):
            with self.subTest(question=question):
                answer = _formalization(question).get("plain_answer") or ""
                self.assertNotIn("Collatz", answer)
        ranges = {
            "Does every number up to 1,000 reach 1 under the 3n + 1 rule?": "finite Collatz range (1 to 1,000)",
            "Does every starting value from 1 to 250 eventually hit 1 under the 3n+1 rule?": "finite Collatz range (1 to 250)",
            "Does every positive integer no greater than 33 reach 1 by the 3n+1 rule?": "finite Collatz range (1 to 33)",
        }
        for question, expected in ranges.items():
            with self.subTest(question=question):
                self.assertIn(expected, _formalization(question)["plain_answer"])
        unreadable = _formalization("Does every number up to x reach 1 under the 3n+1 rule?")
        self.assertIn("could not safely read", unreadable["plain_answer"])

    def test_collatz_explicit_one_is_an_instance_and_ranges_reject_nonpositive_starts(self):
        one = _formalization("Does 1 reach 1 under the Collatz map?")
        self.assertIn("concrete Collatz instance", one["plain_answer"])
        below = _formalization("Does every Collatz start below 1 reach 1?")
        self.assertIn("no positive Collatz starting values below 1", below["plain_answer"])
        mixed = _formalization("Is Collatz true for every number between -5 and 10?")
        self.assertIn("positive whole numbers", mixed["plain_answer"])
        self.assertIn("1 to 10", mixed["plain_answer"])

    def test_collatz_n_through_range_is_parsed(self):
        for question in (
            "Check Collatz for n = 1 through 64.",
            "Check Collatz for 1 to 64.",
            "Does the Collatz conjecture hold for 1 through 100?",
        ):
            with self.subTest(question=question):
                result = _formalization(question)
                self.assertIn("finite Collatz range", result["plain_answer"])
                self.assertIn("1 to", result["plain_answer"])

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

    def test_collatz_ranges_preserve_spacing_suffixes_and_sequence_value_questions(self):
        for question, expected in (
            ("Does every number up   to 300 reach 1 under the Collatz map?", "finite Collatz range (1 to 300)"),
            ("Does every number up\tto 40 reach 1 in the Collatz sequence?", "finite Collatz range (1 to 40)"),
            ("Does every number up  to 250 reach 1 in the Collatz sequence?", "finite Collatz range (1 to 250)"),
        ):
            with self.subTest(question=question):
                self.assertIn(expected, _formalization(question)["plain_answer"])
        for question in (
            "Does every number up to 5kg reach 1 under the Collatz sequence?",
            "Does every number up to 5km reach 1 under the Collatz sequence?",
            "Does every number below 30cm reach 1 under the Collatz sequence?",
            "Has Collatz been checked for all numbers less than 7kB?",
            "Does every number up to 12th reach 1 under the Collatz sequence?",
            "Does every number up to 2kk reach 1 under the Collatz sequence?",
            "Does every number up to 10e reach 1 under the Collatz sequence?",
            "Does every number up to 4mb reach 1 under the Collatz sequence?",
            "Does every number up to 20MM reach 1 under the Collatz sequence?",
            "Does every number up to 3x reach 1 under the Collatz map?",
        ):
            with self.subTest(question=question):
                self.assertIn("could not safely read", _formalization(question)["plain_answer"])
                self.assertNotIn("conjecture remains open", _formalization(question)["plain_answer"])
        for question, expected in (
            ("Does every term of the Collatz sequence starting at 7 lie between 1 and 52?", "concrete Collatz instance"),
            ("Do all the numbers in the Collatz sequence of 27 stay between 1 and 9232?", "concrete Collatz instance"),
            ("Does every value in the Collatz trajectory of 27 stay between 1 and 9232?", "concrete Collatz instance"),
            ("Starting from 7, does every Collatz term lie between 1 and 52?", "concrete Collatz instance"),
        ):
            with self.subTest(question=question):
                self.assertIn(expected, _formalization(question)["plain_answer"])
        for question in (
            "Does every number between 1 and 50kg reach 1 under the Collatz map?",
            "Does every number between 10km and 20 reach 1 under Collatz?",
        ):
            with self.subTest(question=question):
                answer = _formalization(question)["plain_answer"]
                self.assertIn("could not safely read", answer)
                self.assertNotIn("concrete Collatz instance", answer)
                self.assertNotIn("conjecture remains open", answer)
        for question in (
            "Does every hailstone sequence for 7 stay between 1 and 52?",
            "Which numbers lie between 10 and 20 in the Collatz sequence starting at 7?",
        ):
            with self.subTest(question=question):
                self.assertIn("could not identify a single Collatz claim", _formalization(question)["plain_answer"])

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

    def test_closed_comparisons_use_the_structured_inequality_receipt(self):
        cases = {
            "Is 7 less than 10?": ("True — 7 < 10", "ALGEBRA_TRUE"),
            "Is 3/4 less than 7/8?": ("True — 3/4 < 7/8", "ALGEBRA_TRUE"),
            "Is 2 + 2 less than 5?": ("True — 4 < 5", "ALGEBRA_TRUE"),
            "Is 5 below 4?": ("False — 5 > 4", "ALGEBRA_FALSE"),
            "Is 10 at least 10?": ("True — 10 ≥ 10", "ALGEBRA_TRUE"),
            "Is 5 above 10?": ("False — 5 < 10", "ALGEBRA_FALSE"),
            "Is 6 less than or equal to 6?": ("True — 6 ≤ 6", "ALGEBRA_TRUE"),
            "Is 4 no greater than 9?": ("True — 4 ≤ 9", "ALGEBRA_TRUE"),
            "Is 7 greater than or equal to 8?": ("False — 7 < 8", "ALGEBRA_FALSE"),
        }
        for question, (answer, verdict) in cases.items():
            with self.subTest(question=question):
                formalization = _formalization(question)
                self.assertEqual(formalization["deterministic_verdict"], verdict)
                self.assertEqual(formalization["plain_answer"], answer)
                self.assertEqual(formalization["native_receipt"]["schema"], "mathcase-algebra-v1")
                self.assertEqual(formalization["native_receipt"]["kind"], "inequality")
                self.assertEqual(catalog.replay(formalization["native_receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
                self.assertEqual(len(formalization["native_breakdown"]), 3)

    def test_structured_closed_comparison_sentence_reflects_claim_and_fact(self):
        cases = {
            ("2 > 3", "false"): ("ALGEBRA_TRUE", "True — 2 > 3 is false, because 2 < 3"),
            ("2 < 3", "false"): ("ALGEBRA_FALSE", "False — 2 < 3 is true"),
            ("x - x > 1", "false"): ("ALGEBRA_TRUE", "True — 0 > 1 is false, because 0 < 1"),
            ("2 > 3", "true"): ("ALGEBRA_FALSE", "False — 2 < 3"),
            ("2 < 3", "true"): ("ALGEBRA_TRUE", "True — 2 < 3"),
        }
        for (problem, answer), (verdict, sentence) in cases.items():
            with self.subTest(problem=problem, answer=answer):
                data = algebra.check_algebra("inequality", problem, answer)["data"]
                self.assertEqual(data["verdict"], verdict)
                self.assertEqual(data["answer_sentence"], sentence)

    def test_false_closed_comparisons_print_the_relation_that_holds(self):
        cases = {
            "Is 0.1 + 0.2 less than 0.3?": "False — 3/10 = 0.3",
            "Is 1/3 at most 0.333?": "False — 1/3 > 0.333",
            "Is 100 less than 99.99?": "False — 100 > 99.99",
            "Is 2/3 greater than 0.6667?": "False — 2/3 < 0.6667",
            "Is 1/7 less than 0.142857?": "False — 1/7 > 0.142857",
        }
        for question, answer in cases.items():
            with self.subTest(question=question):
                self.assertEqual(_formalization(question)["plain_answer"], answer)

    def test_comparison_division_by_zero_has_specific_decline(self):
        formalization = _formalization("Is 4/(2-2) greater than 1?")
        self.assertEqual(formalization["plain_answer"], "Division by zero is undefined.")
        self.assertEqual(formalization["deterministic_verdict"], "NOT_INTERPRETED")

    def test_comparison_boundary_does_not_turn_subtraction_or_variables_into_checks(self):
        subtraction = _formalization("What is 5 less than 12?")
        self.assertIsNone(subtraction.get("native_receipt"))
        self.assertIn("exact result", subtraction["teaching"])
        variable = _formalization("Is x less than 5?")
        self.assertIsNone(variable.get("native_receipt"))
        self.assertIn("closed exact expressions", variable["plain_answer"])


if __name__ == "__main__":
    unittest.main()
