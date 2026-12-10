from __future__ import annotations

from fractions import Fraction
import random
import unittest

from mathcase.connect import catalog, fraction_server, structured_math
from mathcase.connect.projection import ConnectRefusal


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _independent_binary(left: Fraction, operator: str, right: Fraction) -> Fraction:
    if operator == "+":
        return left + right
    if operator == "-":
        return left - right
    if operator == "*":
        return left * right
    if right == 0:
        raise ZeroDivisionError
    return left / right


class StructuredMathTests(unittest.TestCase):
    def test_generated_closed_expressions_have_independent_fraction_oracles(self):
        rng = random.Random(20261206)
        operators = ["+", "-", "*", "/"]
        checked = 0
        for index in range(240):
            left = Fraction(rng.randint(-20, 20), rng.randint(1, 9))
            right = Fraction(rng.randint(-20, 20), rng.randint(1, 9))
            operator = operators[index % len(operators)]
            if operator == "/" and right == 0:
                right = Fraction(1)
            expression = f"({_fraction_text(left)}) {operator} ({_fraction_text(right)})"
            expected = _independent_binary(left, operator, right)
            true = fraction_server.mathcase_check_math("evaluate", expression, _fraction_text(expected))
            self.assertEqual(true["data"]["verdict"], "STRUCTURED_TRUE")
            self.assertEqual(catalog.replay(true["data"]["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
            false_value = expected + 1
            false = fraction_server.mathcase_check_math("evaluate", expression, _fraction_text(false_value))
            self.assertEqual(false["data"]["verdict"], "STRUCTURED_FALSE")
            sentence = false["data"]["answer_sentence"]
            self.assertEqual(sentence.count("="), 1)
            self.assertIn(f"not {_fraction_text(false_value)}", sentence)
            self.assertEqual(catalog.replay(false["data"]["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
            checked += 1
        self.assertGreaterEqual(checked, 200)

    def test_generated_polynomial_identities_and_changed_inputs(self):
        rng = random.Random(20261207)
        checked = 0
        for index in range(220):
            a, b = rng.randint(-9, 9), rng.randint(-9, 9)
            left = f"(x + {a}) * (x + {b})"
            right = f"x^2 + {a + b}*x + {a * b}"
            result = fraction_server.mathcase_check_math("identity", left, right)
            self.assertEqual(result["data"]["verdict"], "STRUCTURED_TRUE")
            receipt = result["data"]["receipt"]
            self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
            changed = {**receipt, "answer": f"x^2 + {a + b}*x + {a * b + 1}"}
            with self.assertRaises(ConnectRefusal):
                catalog.replay(changed)
            forged = {**receipt, "verdict": "STRUCTURED_FALSE"}
            with self.assertRaises(ConnectRefusal):
                catalog.replay(forged)
            false = fraction_server.mathcase_check_math("simplify", "x + 1", f"x + {index + 2}")
            self.assertEqual(false["data"]["verdict"], "STRUCTURED_FALSE")
            self.assertIn("at x =", false["data"]["answer_sentence"])
            self.assertEqual(catalog.replay(false["data"]["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
            checked += 1
        self.assertGreaterEqual(checked, 200)

    def test_limits_and_invalid_formal_notation_refuse(self):
        cases = [
            ("evaluate", "", "1"),
            ("evaluate", "x + 1", "2"),
            ("evaluate", "1/0", "0"),
            ("other", "1", "1"),
            ("identity", "x + 1", "x + 1" + "!"),
        ]
        for kind, problem, answer in cases:
            with self.subTest(kind=kind, problem=problem):
                result = fraction_server.mathcase_check_math(kind, problem, answer)
                self.assertIn(result["code"], {
                    "STRUCTURED_NOTATION_INVALID", "STRUCTURED_KIND_UNSUPPORTED",
                    "STRUCTURED_DIVISION_BY_ZERO", "STRUCTURED_EVALUATE_VARIABLES_UNSUPPORTED",
                })

    def test_plain_decline_names_a_structured_kind(self):
        data = fraction_server.mathcase_plain_question("What is the area of a rectangle?")["data"]
        self.assertIsNone(data["structured_kind_hint"])
        self.assertEqual(data["category"], "geometry")
        self.assertTrue(any("Which shape and dimensions" in question for question in data["questions"]))

    def test_plain_algebra_declines_name_the_rung_two_kind(self):
        cases = [
            ("Solve x^2 - 2 = 0", "roots"),
            ("Factor x^2 - 5x + 6", "factorization"),
            ("Solve x+y=5 and x-y=1", "linear_system"),
            ("Is 2x + 3 < 11?", "inequality"),
        ]
        for question, kind in cases:
            with self.subTest(question=question):
                data = fraction_server.mathcase_plain_question(question)["data"]
                self.assertEqual(data["structured_kind_hint"], kind)
                expected_labels = {
                    "roots": "polynomial roots",
                    "factorization": "factorization",
                    "linear_system": "linear equations",
                    "inequality": "inequality",
                }
                self.assertTrue(any(f"structured form for {expected_labels[kind]}" in text for text in data["questions"]))

    def test_wire_tool_has_formal_contract(self):
        result = fraction_server.mathcase_check_math("evaluate", "2 + 2", "4")
        self.assertEqual(result["data"]["receipt"]["schema"], structured_math.SCHEMA)
        self.assertEqual(result["data"]["verdict"], "STRUCTURED_TRUE")


class IdentitySentenceNamesWhereItHoldsTests(unittest.TestCase):
    """An identity with a variable denominator holds only where both sides are defined."""

    def _sentence(self, kind, problem, answer):
        result = fraction_server.mathcase_check_math(kind, problem, answer)
        self.assertFalse(result.get("refused"), result)
        self.assertEqual(result["data"]["verdict"], "STRUCTURED_TRUE", result)
        return result["data"]["answer_sentence"]

    def test_variable_denominators_name_the_excluded_values(self):
        for kind, problem, answer, excluded in (
            ("identity", "x/x", "1", "x ≠ 0"),
            ("simplify", "x/x", "1", "x ≠ 0"),
            ("identity", "(x^2-1)/(x-1)", "x + 1", "x ≠ 1"),
            ("identity", "x^2/x", "x", "x ≠ 0"),
            ("identity", "(x^2-4)/(x+2)", "x - 2", "x ≠ -2"),
        ):
            with self.subTest(problem=problem):
                sentence = self._sentence(kind, problem, answer)
                self.assertIn("wherever both sides are defined", sentence)
                self.assertIn(excluded, sentence)
                self.assertNotIn("for all rational variables", sentence)

    def test_identity_without_a_variable_denominator_invents_no_exclusion(self):
        for problem, answer in (("x + 1", "1 + x"), ("(x + 1)^2", "x^2 + 2*x + 1"), ("x/2", "x*1/2")):
            with self.subTest(problem=problem):
                sentence = self._sentence("identity", problem, answer)
                self.assertIn("for all rational variables", sentence)
                self.assertNotIn("≠", sentence)


if __name__ == "__main__":
    unittest.main()
