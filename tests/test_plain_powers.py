"""Provider-free plain-language power routes and their replay boundary."""

from __future__ import annotations

import copy
import json
import unittest
from fractions import Fraction

from mathcase.connect import catalog, fraction_server, pipeline, projection
from scripts.plain_question_scoreboard import run_power_scoreboard


def _text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _repeated_power(base: Fraction, exponent: int) -> Fraction:
    result = Fraction(1)
    for _ in range(abs(exponent)):
        result *= base
    return result if exponent >= 0 else Fraction(1, 1) / result


class PlainPowerTests(unittest.TestCase):
    def _formalization(self, question: str) -> dict:
        return pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]

    def test_requested_plain_power_table_is_word_for_word(self):
        expected = {
            "What is 12 squared?": "12 squared = 144",
            "What is the square of 12?": "12 squared = 144",
            "What is 5 cubed?": "5 cubed = 125",
            "What is 2 to the power of 10?": "2 to the power of 10 = 1024",
            "What is 2 to the 10th power?": "2 to the power of 10 = 1024",
            "What is (2/3) squared?": "(2/3) squared = 4/9",
            "What is (-3) squared?": "(-3) squared = 9",
            "Is 12 squared equal to 144?": "True — 12 squared = 144",
            "Is 12 squared equal to 140?": "False — 12 squared = 144, not 140",
            "What is 2 to the power of -1?": "2 to the power of -1 = 1/2",
            "What's 9 cubed?": "9 cubed = 729",
            "whats 2 squared?": "2 squared = 4",
            "WHAT'S 3 cubed?": "3 cubed = 27",
        }
        for question, answer in expected.items():
            with self.subTest(question=question):
                formalization = self._formalization(question)
                self.assertEqual(formalization["plain_answer"], answer)
                receipt = formalization["native_receipt"]
                self.assertEqual(receipt["schema"], "mathcase-exponents-roots-v1")
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_ambiguous_and_out_of_scope_power_words_decline(self):
        cases = {
            "What is -3 squared?": "ambiguous",
            "What is 0 to the power of -1?": "divides by zero",
            "What is 2 to the power of 1/2?": "whole-number exponents only",
            "What is 12 squared plus 5?": "mixed expression",
            "What is x squared?": "number written in digits",
            "What is pi squared?": "number written in digits",
            "What is e cubed?": "number written in digits",
            "What is 10 to the power of 100000?": "size limit",
            "What is 9 to the power of 0.5?": "whole-number exponents only",
            "What is 3 squared squared?": "mixed expression",
        }
        for question, fragment in cases.items():
            with self.subTest(question=question):
                formalization = self._formalization(question)
                self.assertEqual(formalization["formalization_status"], "NEEDS_REVIEW")
                self.assertIn(fragment, formalization["teaching"])
                self.assertNotIn("native_receipt", formalization)

    def test_generated_base_exponent_pairs_use_independent_repeated_multiplication(self):
        count = 0
        for index in range(120):
            base = Fraction(2 + index % 7, 1 + index % 4)
            exponent = -4 + index % 9
            expected = _repeated_power(base, exponent)
            base_text = _text(base)
            question = f"What is {base_text} to the power of {exponent}?"
            with self.subTest(question=question):
                formalization = self._formalization(question)
                receipt = formalization["native_receipt"]
                self.assertEqual(receipt["computed"], _text(expected))
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
                forged = copy.deepcopy(receipt)
                forged["computed"] = _text(expected + 1)
                with self.assertRaises(projection.ConnectRefusal):
                    catalog.replay(forged)
                changed = self._formalization(f"What is {base_text} to the power of {exponent + 1}?")
                self.assertNotEqual(changed["native_receipt"]["receipt_sha256"], receipt["receipt_sha256"])
                count += 1
        self.assertEqual(count, 120)

    def test_plain_power_receipt_is_visible_through_mcp_shape(self):
        result = fraction_server.mathcase_plain_question("What is 12 squared?")["data"]
        self.assertEqual(result["answer_sentence"], "12 squared = 144")
        self.assertEqual(result["status"], "NATIVE_CHECKED")
        self.assertEqual(result["receipt"]["verdict"], "EXPONENT_TRUE")
        self.assertEqual(catalog.replay(result["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_word_zero_power_uses_receipt_bound_convention(self):
        for question, expected in {
            "What is 0 to the power of 0?": "0 to the power of 0 = 1 by convention",
            "Is 0 to the power of 0 equal to 1?": "True — 0 to the power of 0 = 1 by convention",
            "Is 0 to the power of 0 equal to 0?": "False — 0 to the power of 0 = 1 by convention, not 0",
            "What is (0/5) to the power of 0?": "(0/5) to the power of 0 = 1 by convention",
        }.items():
            with self.subTest(question=question):
                formalization = self._formalization(question)
                receipt = formalization["native_receipt"]
                self.assertEqual(formalization["plain_answer"], expected)
                self.assertEqual(receipt["convention"], "0^0 = 1")
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
                forged = copy.deepcopy(receipt)
                forged.pop("convention")
                with self.assertRaises(projection.ConnectRefusal):
                    catalog.replay(forged)
                changed = copy.deepcopy(receipt)
                changed["convention"] = "0^0 = 0"
                with self.assertRaises(projection.ConnectRefusal):
                    catalog.replay(changed)

    def test_power_rows_are_in_the_separate_scoreboard_source(self):
        report = run_power_scoreboard()
        self.assertEqual(report["suite_id"], "mathcase-plain-powers-v1")
        self.assertEqual(report["question_count"], 9)
        self.assertEqual(report["counts"]["checked_right"], 9)
        self.assertEqual(report["counts"]["checked_wrong"], 0)
        self.assertEqual(report["changed_controls_passed"], 9)
        self.assertTrue(report["replay_controls"]["all_checked_receipts_replayed"])

    def test_existing_caret_questions_keep_main_receipt_route_and_bytes(self):
        # These hashes are the receipts produced by public main 4657cc63,
        # captured before the word-form power route was added.
        expected = {
            "Is 2^10 equal to 1024?": "bd3fcbcbc8edb4faebef1c6a4118ea96da91ef6918cc1af06672fee0b7afd234",
            "Is 2^10 equal to 1000?": "0791152d56fe8917f97f2c6dae6ada100c8a84d8001e5b3708d4ecda59e9f60d",
            "What is 2^10?": "373d564c6b44dde9bea975325004c19c4aff6c1ae7103925d7948fb84d534694",
            "What is (2/3)^-2?": "589d597805e4c907425335ca90b2d02ab313611a97788ae092a674784fd185c0",
            "What is 2^-0?": "8e92a01ea31f4c1f5dcbf615a670fe6f9a95873878260806cae85253b889158a",
            "What is 1.5^2?": "1ededff757058d701166467d72c744b6eed7fd525cdc53b92f564c27aa43d72a",
            "Is 3^4 = 81?": "154de70ff031bd42f84aaeb6e298e21b03906938fc30bee63364a2a19dc0900f",
        }
        for question, expected_sha in expected.items():
            with self.subTest(question=question):
                formalization = self._formalization(question)
                receipt = formalization["native_receipt"]
                self.assertEqual(receipt["receipt_sha256"], expected_sha)
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_malformed_power_wordings_name_the_next_step(self):
        cases = {
            "Is 7 squared 48?": 'Ask it as "Is 7 squared equal to 48?"',
            "What is twelve squared?": 'Write the number in digits, like "What is 12 squared?"',
            "What is 2 to the power of 10 minus 24?": "mixed expression",
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                result = self._formalization(question)
                self.assertEqual(result["formalization_status"], "NEEDS_REVIEW")
                self.assertIn(expected, result["teaching"] + " " + " ".join(result.get("questions", [])))


if __name__ == "__main__":
    unittest.main()
