from __future__ import annotations

import unittest

from mathcase.connect import fraction_server
from mathcase.connect.answer_printout import as_call_tool_result, attach_answer_board_url, render_printout


class AnswerPrintoutTests(unittest.TestCase):
    def test_plain_arithmetic_printout_has_receipt_backed_working(self):
        result = fraction_server.mathcase_plain_question("Is 7 times 8 equal to 54?")
        text = render_printout(result)
        self.assertIn("False", text)
        self.assertIn("7 × 8 = 56", text)
        self.assertIn("56 ≠ 54", text)
        self.assertIn("replay with `mathcase_replay`", text)
        self.assertIn("Open the MathCase board", text)

    def test_true_fraction_printout_names_both_sides(self):
        result = fraction_server.mathcase_plain_question("Is 1/2 + 1/3 = 5/6?")
        text = render_printout(result)
        self.assertIn("True", text)
        self.assertIn("1/2 + 1/3 = 5/6", text)
        self.assertIn("Both sides equal 5/6", text)

    def test_derivative_printout_uses_power_rule_sentence(self):
        result = fraction_server.mathcase_check_math("derivative", "x^3", "3*x^2")
        text = render_printout(result)
        self.assertIn("Derivative of x^3 (claimed answer: 3*x^2)", text)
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
        self.assertIn("Open the MathCase board", text)

    def test_existing_case_board_path_is_preserved(self):
        result = {"data": {"board_url": "https://darthceltic.github.io/mathcase/visitor/kit-order.html"}}
        self.assertEqual(attach_answer_board_url(result)["data"]["board_url"], result["data"]["board_url"])

    def test_false_fraction_printout_shows_inequality_and_cross_products(self):
        result = fraction_server.mathcase_check_fraction("157", ["40", "2094", "6575161"])
        text = render_printout(result)
        self.assertIn("False — 4/157 ≠ 1/40 + 1/2094 + 1/6575161", text)
        self.assertIn("2202941941440 ≠ 2202941941438", text)

    def test_plain_derivatives_use_power_rule_working_for_each_term(self):
        for problem, expected in (("x^3", "The derivative of x^3 is 3x^2."), ("x^4", "The derivative of x^4 is 4x^3.")):
            with self.subTest(problem=problem):
                text = render_printout(fraction_server.mathcase_plain_question(f"What is the derivative of {problem}?"))
                self.assertIn(expected, text)
                self.assertIn("Power rule:", text)
        text = render_printout(fraction_server.mathcase_check_math("derivative", "x^5+2*x", "5*x^4+2"))
        self.assertIn("Derivative of x^5+2*x (claimed answer: 5*x^4+2)", text)
        self.assertIn("5·x^(5−1) = 5x^4", text)
        self.assertIn("d/dx (2x) = 2.", text)

    def test_structured_primality_printout_uses_claimed_question_and_factors(self):
        result = fraction_server.mathcase_check_math("primality", "91", "prime")
        text = render_printout(result)
        self.assertIn("Is 91 prime? (claimed answer: prime)", text)
        self.assertIn("91 = 7 × 13.", text)
        self.assertIn("Factored the integer by exact trial division.", text)

    def test_plain_primality_and_choose_printouts_are_plain(self):
        prime = render_printout(fraction_server.mathcase_plain_question("Is 91 prime?"))
        self.assertIn("91 = 7 × 13, so 91 is not prime.", prime)
        choose = render_printout(fraction_server.mathcase_plain_question("What is 12 choose 5?"))
        self.assertIn("12 choose 5 = 792.", choose)

    def test_plain_goldbach_is_explicit_open_problem(self):
        text = render_printout(fraction_server.mathcase_plain_question("Can every even number greater than 2 be written as the sum of two primes?"))
        self.assertIn("No checker ran: this is an open problem.", text)
        self.assertIn("Goldbach's conjecture is open; no finite search proves it.", text)

    def test_structured_content_contains_printout_working(self):
        result = fraction_server.mathcase_plain_question("Is 7 times 8 equal to 54?")
        card = as_call_tool_result(result, include_working=True)
        data = card.structured_content["data"]
        self.assertEqual(data["working"], ["7 × 8 = 56", "56 ≠ 54"])
        self.assertNotEqual(data["working"], data["how_worked"])

    def test_answer_app_uses_real_mcp_apps_json_rpc_messages(self):
        from pathlib import Path
        html = Path(__file__).parents[1].joinpath("mathcase", "connect", "answer_app.html").read_text(encoding="utf-8")
        self.assertIn('message?.jsonrpc !== "2.0"', html)
        self.assertIn('case "ui/notifications/tool-result"', html)
        self.assertIn('request("ui/initialize"', html)
        self.assertIn('post({ method: "ui/notifications/initialized" })', html)
        self.assertIn('request("ui/open-link"', html)
        self.assertIn("Whiteboard", html)
        self.assertIn('data.working', html)
        self.assertIn('data-theme="whiteboard"', html)
        self.assertIn('toggle.textContent = whiteboard ? "Chalkboard" : "Whiteboard"', html)
        self.assertNotIn('working.hidden = !working.hidden', html)

    def test_answer_tool_titles_use_directory_titles(self):
        from mathcase.connect import fraction_server
        from mathcase.connect.fraction_app import build_fraction_app
        app = build_fraction_app(fraction_server.mathcase_check_fraction, annotations=fraction_server.READ_ONLY,
                                 answer_tools=(fraction_server.mathcase_plain_question, fraction_server.mathcase_check_math, fraction_server.mathcase_check_case))
        self.assertIsNotNone(app)
        self.assertEqual(fraction_server.TOOL_TITLES["mathcase_plain_question"], "Answer a plain math question")
        self.assertEqual(fraction_server.TOOL_TITLES["mathcase_check_math"], "Check a math result")
        self.assertEqual(fraction_server.TOOL_TITLES["mathcase_check_case"], "Run a registered math check")


if __name__ == "__main__":
    unittest.main()
