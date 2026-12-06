"""Independent generated controls for the exact calculus door."""

from __future__ import annotations

import random
import math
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
        self.assertIn(refused["code"], {"CALCULUS_NOT_SUPPORTED", "CALCULUS_NOT_PROVABLY_EQUAL"})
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

    def test_undefined_constant_domains_cannot_hide_in_zero_terms(self):
        for kind, problem, answer, message in (
            ("derivative", "x", "1 + 0*ln(-1)", "ln requires a positive argument"),
            ("tangent_line", "x^2; at=1", "2*x - 1 + 0*sqrt(-1)", "sqrt requires a non-negative argument"),
            ("derivative", "ln(x/x - 2)", "0", "ln requires a positive argument"),
        ):
            with self.subTest(kind=kind, problem=problem):
                result = fraction_server.mathcase_check_math(kind, problem, answer)
                self.assertEqual(result.get("code"), "CALCULUS_DOMAIN_UNDEFINED")
                self.assertIn(message, result.get("why", ""))

    def test_constant_domain_controls_and_negative_exponent_boundary(self):
        for problem, answer in (
            ("ln(1)", "0"),
            ("ln(2)*x", "ln(2)"),
            ("sqrt(0)*x", "0"),
            ("ln(x - x + 1)", "0"),
            ("ln(x)", "1/x"),
            ("x", "1 + 0*ln(2)"),
        ):
            with self.subTest(problem=problem):
                self.assertEqual(
                    fraction_server.mathcase_check_math("derivative", problem, answer)["data"]["verdict"],
                    "CALCULUS_TRUE",
                )
        self.assertEqual(
            fraction_server.mathcase_check_math("derivative", "x^-3", "-3*x^-4")["data"]["verdict"],
            "CALCULUS_TRUE",
        )
        refused = fraction_server.mathcase_check_math("derivative", "x^(-3)", "-3*x^-4")
        self.assertEqual(refused.get("code"), "CALCULUS_NOTATION_INVALID")
        self.assertIn("unparenthesized negative integer exponent", refused.get("why", ""))

    def test_round_two_limits_special_antiderivatives_and_fraction_forms(self):
        limits = (
            ("(x^2 - 5*x + 6)/(x - 2); at=2", "-1", "-5"),
            ("(x^3 - 8)/(x - 2); at=2", "12", "13"),
            ("(2*x^2 - 8)/(x - 2); at=2", "8", "9"),
            ("(x - 3)/(x^2 - 9); at=3", "1/6", "1/5"),
            ("(x^2 - 4*x + 4)/(x - 2); at=2", "0", "1"),
            ("(x^2 - 1)/(x + 1); at=-1", "-2", "-1"),
            ("(4*x^2 - 1)/(2*x - 1); at=1/2", "2", "3"),
        )
        for problem, answer, wrong in limits:
            with self.subTest(problem=problem):
                self._valid_and_forged("limit", problem, answer, wrong)
        for problem, answer in (
            ("exp(x)", "exp(x)"),
            ("1/x", "ln(x)"),
            ("2*x*cos(x^2)", "sin(x^2)"),
            ("1/x^2", "-1/x"),
        ):
            with self.subTest(problem=problem):
                result = fraction_server.mathcase_check_math("antiderivative", problem, answer)
                self.assertEqual(result["data"]["verdict"], "CALCULUS_TRUE")
                self.assertEqual(catalog.replay(result["data"]["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
        for kind, problem, answer, wrong in (
            ("antiderivative", "x^2", "x^3/3", "x^3/4"),
            ("antiderivative", "x", "x^2/2", "x^2/3"),
            ("definite_integral", "x/2 + 1/3; a=0; b=2", "5/3", "2"),
            ("tangent_line", "x^2/2; at=2", "2*x - 2", "2*x - 1"),
        ):
            with self.subTest(kind=kind, problem=problem):
                self._valid_and_forged(kind, problem, answer, wrong)

    def test_wrong_derivatives_are_false_or_named_declines(self):
        cases = (
            ("1/x", "1/x^2"),
            ("sin(x)", "-cos(x)"),
            ("exp(2*x)", "exp(2*x)"),
            ("(x+1)/(x-1)", "2/(x-1)^2"),
            ("sin(x^2)", "cos(x^2)"),
            ("ln(x)", "x"),
            ("sqrt(x)", "1/sqrt(x)"),
            ("x^2/2", "2*x"),
            ("x^4/4 - x^2/2", "x^3+x"),
        )
        for problem, answer in cases:
            with self.subTest(problem=problem):
                result = fraction_server.mathcase_check_math("derivative", problem, answer)
                self.assertIn(result.get("data", {}).get("verdict"), {"CALCULUS_FALSE", None})
                if result.get("code"):
                    self.assertTrue(result["code"].startswith("CALCULUS_"))

    def test_named_constants_never_create_rational_witnesses(self):
        for problem, answer in (
            ("x*ln(e)", "1"),
            ("ln(e^2)*x", "2"),
            ("e*x", "2"),
            ("x*exp(e - 1)", "2"),
        ):
            with self.subTest(problem=problem):
                result = fraction_server.mathcase_check_math("derivative", problem, answer)
                self.assertNotEqual(result.get("data", {}).get("verdict"), "CALCULUS_FALSE")
                self.assertEqual(result.get("code"), "CALCULUS_NOT_PROVABLY_EQUAL")

    def test_generated_derivative_witnesses_match_independent_math_oracle(self):
        """A witness is checked against Python math, never accepted from the receipt alone."""
        checked = 0
        for cycle in range(20):
            coefficient = (cycle % 5) - 2
            degree = 2 + (cycle % 3)
            quotient_a = 1 + (cycle % 3)
            quotient_b = quotient_a + 1
            cases = (
                (f"x^{degree} + {coefficient}*x + 1", f"{degree}*x^{degree - 1} + {coefficient}", "x", lambda x, d=degree, c=coefficient: d * x ** (d - 1) + c),
                ("sin(x)", "cos(x)", "x", lambda x: math.cos(x)),
                ("cos(x)", "-sin(x)", "x", lambda x: -math.sin(x)),
                ("exp(x)", "exp(x)", "x", lambda x: math.exp(x)),
                ("ln(x + 1)", "1/(x + 1)", "x", lambda x: 1.0 / (x + 1.0)),
                ("sqrt(x + 1)", "1/(2*sqrt(x + 1))", "x", lambda x: 1.0 / (2.0 * math.sqrt(x + 1.0))),
                (f"(x + {quotient_a})/(x + {quotient_b})", f"1/(x + {quotient_b})^2", "x", lambda x, b=quotient_b: 1.0 / (x + b) ** 2),
                (f"x^{degree}", f"{degree}*x^{degree - 1}", "x", lambda x, d=degree: d * x ** (d - 1)),
                ("e*x", "e", "x", lambda x: math.e),
                ("pi*x", "pi", "x", lambda x: math.pi),
            )
            for expression, correct, wrong, oracle in cases:
                for answer, is_correct in ((correct, True), (wrong, False)):
                    checked += 1
                    result = fraction_server.mathcase_check_math("derivative", expression, answer)
                    data = result.get("data", {})
                    verdict = data.get("verdict")
                    if is_correct:
                        self.assertEqual(verdict, "CALCULUS_TRUE", (expression, answer, result))
                    else:
                        self.assertIn(verdict, {"CALCULUS_FALSE", None}, (expression, answer, result))
                    if verdict == "CALCULUS_FALSE":
                        witness = data["receipt"]["details"].get("witness")
                        self.assertIsNotNone(witness, (expression, answer, result))
                        observed = float(Fraction(witness["computed"]))
                        expected = oracle(float(witness["x"]))
                        self.assertAlmostEqual(observed, expected, places=9, msg=(expression, answer, witness))
        self.assertEqual(checked, 400)

    def test_undecidable_calculus_messages_do_not_claim_difference(self):
        expected_derivative = "This checker could not show the claimed derivative equal to, or different from, the exact derivative."
        for problem, answer in (
            ("x*ln(x)", "ln(x)+1"),
            ("tan(x)", "1+tan(x)^2"),
            ("sqrt(x)", "sqrt(x)/(2*x)"),
            ("ln(x)^2", "2*ln(x)/x"),
        ):
            with self.subTest(kind="derivative", problem=problem):
                result = fraction_server.mathcase_check_math("derivative", problem, answer)
                self.assertEqual(result.get("code"), "CALCULUS_NOT_PROVABLY_EQUAL")
                self.assertEqual(result.get("why"), expected_derivative)
        antiderivative = fraction_server.mathcase_check_math("antiderivative", "sin(x)", "cos(x)")
        self.assertEqual(antiderivative.get("code"), "CALCULUS_NOT_PROVABLY_EQUAL")
        self.assertEqual(antiderivative.get("why"), "This checker could not show the claimed antiderivative equal to, or different from, the exact antiderivative.")

    def test_generated_cancelled_limits_use_independent_fraction_oracle(self):
        rng = random.Random(20261211)
        for index in range(200):
            point = Fraction(index % 7, 2)
            factor = f"(x - {_text(point)})" if point >= 0 else f"(x + {_text(-point)})"
            q_constant = rng.randint(1, 7)
            r_constant = rng.randint(2, 9)
            q = f"x + {q_constant}"
            r = f"x + {r_constant}"
            power = 2 if index % 2 == 0 else 1
            numerator = f"({factor})^{power}*({q})"
            denominator = f"({factor})^{power}*({r})"
            problem = f"{numerator}/({denominator}); at={_text(point)}"
            expected = Fraction(q_constant) + point
            expected /= Fraction(r_constant) + point
            self._valid_and_forged("limit", problem, _text(expected), _text(expected + 1))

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
            divisor = (index % 5) + 2
            divided_coefficients = [Fraction(coefficient, divisor) for coefficient in coefficients]
            divided_expression = f"({expression})/{divisor}"
            divided_antiderivative = _antiderivative(divided_coefficients)
            divided_wrong = _poly([value + (1 if degree == 0 else 0) for degree, value in enumerate([Fraction(0)] + [Fraction(coefficient, divisor * (degree + 1)) for degree, coefficient in enumerate(coefficients, 1)])])
            self._valid_and_forged("antiderivative", divided_expression, divided_antiderivative, divided_wrong)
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
