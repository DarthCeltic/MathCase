"""M3 plain-question families and discovery boundaries."""

from __future__ import annotations

import unittest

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
            "Does every positive integer reach 1 under the Collatz map?",
            "Can every even integer above 2 be written as the sum of two primes?",
        )
        for question in open_questions:
            with self.subTest(question=question):
                formalization = _formalization(question)
                self.assertEqual(formalization["problem_category"], "open problem")
                self.assertTrue("Explore" in formalization.get("plain_answer", "") or "explore_url" in formalization)
                self.assertIsNone(formalization.get("structured_kind_hint"))
                self.assertIn("explore_url", formalization)

        largest = _formalization("Is there a largest prime?")
        self.assertIsNone(largest.get("structured_kind_hint"))
        self.assertIn("Explore", largest["plain_answer"])

    def test_specific_collatz_question_has_no_wrong_set_form_hint(self):
        formalization = _formalization("What happens to 7 under the Collatz map?")
        self.assertIsNone(formalization.get("structured_kind_hint"))
        self.assertNotEqual(formalization.get("structured_kind_hint"), "sequence_sum")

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
            "Is 5 below 4?": ("False — 5 < 4", "ALGEBRA_FALSE"),
            "Is 10 at least 10?": ("True — 10 ≥ 10", "ALGEBRA_TRUE"),
            "Is 5 above 10?": ("False — 5 > 10", "ALGEBRA_FALSE"),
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

    def test_comparison_boundary_does_not_turn_subtraction_or_variables_into_checks(self):
        subtraction = _formalization("What is 5 less than 12?")
        self.assertIsNone(subtraction.get("native_receipt"))
        self.assertIn("exact result", subtraction["teaching"])
        variable = _formalization("Is x less than 5?")
        self.assertIsNone(variable.get("native_receipt"))
        self.assertIn("closed exact expressions", variable["plain_answer"])


if __name__ == "__main__":
    unittest.main()
