from __future__ import annotations

import unittest

from mathcase.connect import fraction_server
from mathcase.connect.answer_printout import attach_answer_board_url, render_printout


class AnswerPrintoutTests(unittest.TestCase):
    def test_plain_arithmetic_printout_has_receipt_backed_working(self):
        result = fraction_server.mathcase_plain_question("Is 7 times 8 equal to 54?")
        text = render_printout(result)
        self.assertIn("False", text)
        self.assertIn("7 × 8 = 56", text)
        self.assertIn("56 ≠ 54", text)
        self.assertIn("replay with `mathcase_replay`", text)
        self.assertIn("Open this answer on your board", text)

    def test_true_fraction_printout_names_both_sides(self):
        result = fraction_server.mathcase_plain_question("Is 1/2 + 1/3 = 5/6?")
        text = render_printout(result)
        self.assertIn("True", text)
        self.assertIn("1/2 + 1/3 = 5/6", text)
        self.assertIn("Both sides equal 5/6", text)

    def test_derivative_printout_uses_power_rule_sentence(self):
        result = fraction_server.mathcase_check_math("derivative", "x^3", "3*x^2")
        text = render_printout(result)
        self.assertIn("True — the derivative of x^3 is 3x^2.", text)
        self.assertIn("3·x^(3−1) = 3x^2", text)

    def test_false_derivative_printout_is_a_refusal_of_the_claim(self):
        result = fraction_server.mathcase_check_math("derivative", "x^3", "2*x")
        text = render_printout(result)
        self.assertIn("False", text)
        self.assertIn("the derivative of x^3 is 3x^2", text)
        self.assertIn("not 2*x", text)

    def test_fraction_printout_uses_cross_products(self):
        result = fraction_server.mathcase_check_fraction("157", ["40", "2094", "6575160"])
        text = render_printout(result)
        self.assertIn("True", text)
        self.assertIn("Both cross products equal 2202941606400", text)

    def test_open_problem_has_no_claimed_working(self):
        result = fraction_server.mathcase_plain_question("Is every even number greater than 2 a sum of two primes?")
        text = render_printout(result)
        self.assertNotIn("Ran the exact bounded checker", text)
        self.assertIn("remains open", text.lower())

    def test_registered_case_uses_the_same_printout_contract(self):
        result = fraction_server.mathcase_check_case(
            "bounded-concrete-math", {"operation": "gcd", "arguments": {"a": 84, "b": 126}, "expected": 42}
        )
        text = render_printout(result)
        self.assertIn("# MathCase", text)
        self.assertIn("Receipt", text)
        self.assertIn("Open this answer on your board", text)

    def test_existing_case_board_path_is_preserved(self):
        result = {"data": {"board_url": "https://darthceltic.github.io/mathcase/visitor/kit-order.html"}}
        self.assertEqual(attach_answer_board_url(result)["data"]["board_url"], result["data"]["board_url"])


if __name__ == "__main__":
    unittest.main()
