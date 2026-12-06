"""Independent generated controls for the exact calculus door."""

from __future__ import annotations

import random
import unittest
from fractions import Fraction

from mathcase.connect import catalog, fraction_server


def _text(value: Fraction | int) -> str:
    value = Fraction(value)
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _poly(coefficients: list[int]) -> str:
    terms: list[str] = []
    for degree in range(len(coefficients) - 1, -1, -1):
        coefficient = coefficients[degree]
        if coefficient == 0:
            continue
        if degree == 0:
            term = str(abs(coefficient))
        elif degree == 1:
            term = "x" if abs(coefficient) == 1 else f"{abs(coefficient)}*x"
        else:
            term = f"x^{degree}" if abs(coefficient) == 1 else f"{abs(coefficient)}*x^{degree}"
        if not terms:
            terms.append(("-" if coefficient < 0 else "") + term)
        else:
            terms.append((" - " if coefficient < 0 else " + ") + term)
    return "".join(terms) or "0"


def _derivative(coefficients: list[int]) -> list[int]:
    return [index * coefficients[index] for index in range(1, len(coefficients))] or [0]


def _antiderivative(coefficients: list[int]) -> str:
    return _poly([0] + [Fraction(coefficient, index) for index, coefficient in enumerate(coefficients, 1)])


class CalculusStructuredTests(unittest.TestCase):
    def _valid_and_forged(self, kind: str, problem: str, answer: str, bad: str) -> None:
        result = fraction_server.mathcase_check_math(kind, problem, answer)
        self.assertEqual(result["data"]["verdict"], "CALCULUS_TRUE")
        receipt = result["data"]["receipt"]
        self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
        forged = dict(receipt)
        forged["answer"] = bad
        with self.assertRaises(Exception):
            catalog.replay(forged)
        wrong = fraction_server.mathcase_check_math(kind, problem, bad)
        self.assertEqual(wrong["data"]["verdict"], "CALCULUS_FALSE")

    def test_examples_and_refusal_boundaries(self):
        self._valid_and_forged("derivative", "x^3 + 2*x", "3*x^2 + 2", "3*x^2 + 1")
        result = fraction_server.mathcase_check_math("derivative", "sin(x^2)", "2*x*cos(x^2)")
        self.assertEqual(result["data"]["verdict"], "CALCULUS_TRUE")
        refused = fraction_server.mathcase_check_math("derivative", "sin(x^2)", "2*x*sin(x^2)")
        self.assertEqual(refused["code"], "CALCULUS_NOT_SUPPORTED")
        self._valid_and_forged("antiderivative", "3*x^2 + 2", "x^3 + 2*x", "x^3 + x")
        self._valid_and_forged("definite_integral", "x^2; a=0; b=3", "9", "8")
        self._valid_and_forged("limit", "(x^2 - 1)/(x - 1); at=2", "3", "4")
        self._valid_and_forged("limit", "(2*x^2 + 1)/(x^2 + 3); at=inf", "2", "3")
        self._valid_and_forged("tangent_line", "x^2; at=2", "4*x - 4", "4*x - 3")
        for kind, problem, answer in (
            ("antiderivative", "sin(x^2)", "-cos(x^2)/2"),
            ("definite_integral", "sin(x); a=0; b=1", "1"),
            ("tangent_line", "sqrt(x); at=1", "1 + (x - 1)/2"),
        ):
            result = fraction_server.mathcase_check_math(kind, problem, answer)
            self.assertIn(result["code"], {"CALCULUS_NOT_SUPPORTED", "CALCULUS_LIMIT_UNDEFINED", "CALCULUS_NOT_PROVABLY_EQUAL"})
        self.assertEqual(fraction_server.mathcase_check_math("limit", "(x^2 - 1)/(x - 1); at=1", "2")["data"]["verdict"], "CALCULUS_TRUE")

    def test_generated_200_true_and_false_cases_per_kind(self):
        rng = random.Random(20261207)
        counts = {kind: 0 for kind in ("derivative", "antiderivative", "definite_integral", "limit", "tangent_line")}
        for index in range(200):
            coefficients = [rng.randint(-5, 5) for _ in range(4)]
            if coefficients[-1] == 0:
                coefficients[-1] = 1
            expression = _poly(coefficients)
            derivative = _poly(_derivative(coefficients))
            self._valid_and_forged("derivative", expression, derivative, _poly([value + (1 if i == 0 else 0) for i, value in enumerate(_derivative(coefficients))]))
            counts["derivative"] += 1

            antiderivative = _antiderivative(coefficients)
            wrong_antiderivative = _poly([0] + [Fraction(coefficient, degree + 1) for degree, coefficient in enumerate(coefficients, 1)][:-1] + [Fraction(1)])
            self._valid_and_forged("antiderivative", expression, antiderivative, wrong_antiderivative)
            counts["antiderivative"] += 1

            a, b = Fraction(index % 3), Fraction((index % 4) + 1)
            expected_integral = sum(Fraction(coefficient, degree + 1) * (b ** (degree + 1) - a ** (degree + 1)) for degree, coefficient in enumerate(coefficients))
            integral_problem = f"{expression}; a={_text(a)}; b={_text(b)}"
            self._valid_and_forged("definite_integral", integral_problem, _text(expected_integral), _text(expected_integral + 1))
            counts["definite_integral"] += 1

            rational = f"({expression})/(x^2 + 1)"
            point = Fraction(index % 3)
            numerator = sum(Fraction(coefficient) * point ** degree for degree, coefficient in enumerate(coefficients))
            denominator = point * point + 1
            expected_limit = numerator / denominator
            limit_problem = f"{rational}; at={_text(point)}"
            self._valid_and_forged("limit", limit_problem, _text(expected_limit), _text(expected_limit + 1))
            counts["limit"] += 1

            tangent_point = Fraction((index % 3) + 1)
            value = sum(Fraction(coefficient) * tangent_point ** degree for degree, coefficient in enumerate(coefficients))
            slope_coefficients = _derivative(coefficients)
            slope = sum(Fraction(coefficient) * tangent_point ** degree for degree, coefficient in enumerate(slope_coefficients))
            intercept = value - slope * tangent_point
            tangent_problem = f"{expression}; at={_text(tangent_point)}"
            self._valid_and_forged("tangent_line", tangent_problem, _poly([int(intercept), int(slope)]), _poly([int(intercept + 1), int(slope)]))
            counts["tangent_line"] += 1
        self.assertTrue(all(value >= 200 for value in counts.values()), counts)

    def test_receipts_replay_after_each_kind(self):
        examples = [
            ("derivative", "x^2 + 1", "2*x"),
            ("antiderivative", "2*x", "x^2"),
            ("definite_integral", "2*x; a=0; b=3", "9"),
            ("limit", "(x + 1)/(x + 2); at=1", "2/3"),
            ("tangent_line", "x^2 + 1; at=1", "2*x"),
        ]
        for kind, problem, answer in examples:
            with self.subTest(kind=kind):
                result = fraction_server.mathcase_check_math(kind, problem, answer)
                self.assertEqual(catalog.replay(result["data"]["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")


if __name__ == "__main__":
    unittest.main()
