"""Independent generated controls for the exact calculus door."""

from __future__ import annotations

import copy
import math
import os
import random
import unittest
from fractions import Fraction

from mathcase.connect import catalog, fraction_server, projection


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
            ("derivative", "x", "1 + 0*ln(-1)", "ln needs a positive number. Here its argument is -1."),
            ("tangent_line", "x^2; at=1", "2*x - 1 + 0*sqrt(-1)", "sqrt needs a number that is zero or more. Here its argument is -1."),
            ("derivative", "ln(x/x - 2)", "0", "ln needs a positive number. Here its argument is -1."),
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
            ("1/x", "ln(abs(x))"),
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

    def test_constant_domain_refusals_and_defined_witnesses(self):
        expected_code = "CALCULUS_DOMAIN_UNDEFINED"
        cases = (
            ("derivative", "ln(-1)", "0", "ln needs a positive number. Here its argument is -1."),
            ("derivative", "ln(-1)*x", "ln(-1)", "ln needs a positive number. Here its argument is -1."),
            ("derivative", "ln(x - x - 1)", "0", "ln needs a positive number. Here its argument is -1."),
            ("antiderivative", "0", "ln(-1)", "ln needs a positive number. Here its argument is -1."),
            ("derivative", "ln(0)", "0", "ln needs a positive number. Here its argument is 0."),
            ("derivative", "sqrt(-4)", "0", "sqrt needs a number that is zero or more. Here its argument is -4."),
        )
        for kind, problem, answer, message in cases:
            with self.subTest(kind=kind, problem=problem):
                result = fraction_server.mathcase_check_math(kind, problem, answer)
                self.assertEqual(result.get("code"), expected_code)
                self.assertIn(message, result.get("why", ""))

        for kind, problem, answer, witness_point in (
            ("derivative", "ln(x)", "1", 2),
            ("derivative", "ln(-x)", "-1/x", -1),
            ("antiderivative", "1/x", "ln(x) + x^2/2 - x", 2),
        ):
            with self.subTest(kind=kind, problem=problem):
                result = fraction_server.mathcase_check_math(kind, problem, answer)
                self.assertEqual(result.get("data", {}).get("verdict"), "CALCULUS_FALSE")
                self.assertEqual(result["data"]["receipt"]["details"]["witness"]["x"], witness_point)

    def test_domain_rule_covers_reducible_and_unknown_constants(self):
        rows = (
            ("derivative", "x", "1 + 0*ln(-e)"),
            ("derivative", "x", "1 + 0*sqrt(-pi)"),
            ("derivative", "x", "1 + 0*ln(sin(0))"),
            ("derivative", "x", "1 + 0*ln(3 - pi)"),
            ("derivative", "x", "1 + 0*ln(1 - e)"),
            ("derivative", "x", "1 + 0*sqrt(e - 3)"),
            ("derivative", "x", "1 + 0*(1/sin(0))"),
            ("derivative", "x", "1 + 0*(1/ln(1))"),
            ("derivative", "x + 0*ln(-e)", "1"),
            ("antiderivative", "1", "x + 0*ln(-e)"),
            ("derivative", "ln((x - 1)/(x - 1) - 2)", "0"),
            ("derivative", "ln((x + 1)/(x + 1) - 2)", "0"),
            ("derivative", "ln((x^2 - 1)/(x - 1) - x - 3)", "0"),
            ("derivative", "ln((2*x + 2)/(x + 1) - 3)", "0"),
            ("derivative", "ln(-1)", "0"),
            ("derivative", "sqrt(-4)", "0"),
            ("derivative", "ln(x - x - 1)", "0"),
        )
        for kind, problem, answer in rows:
            with self.subTest(kind=kind, problem=problem):
                result = fraction_server.mathcase_check_math(kind, problem, answer)
                self.assertTrue(
                    result.get("code", "").startswith("CALCULUS_DOMAIN_")
                    or result.get("code") == "CALCULUS_DIVISION_BY_ZERO",
                    result,
                )
                self.assertNotEqual(result.get("data", {}).get("verdict"), "CALCULUS_FALSE")

        self.assertEqual(
            fraction_server.mathcase_check_math("derivative", "ln(-1)", "0")["why"],
            "ln needs a positive number. Here its argument is -1.",
        )
        self.assertEqual(
            fraction_server.mathcase_check_math("derivative", "sqrt(-4)", "0")["why"],
            "sqrt needs a number that is zero or more. Here its argument is -4.",
        )
        unknown = fraction_server.mathcase_check_math("derivative", "ln(pi - 3)", "0")
        self.assertEqual(unknown.get("code"), "CALCULUS_DOMAIN_UNDECIDED")
        self.assertIn("pi", unknown.get("why", ""))
        self.assertIn("domain of ln", unknown.get("why", ""))

    def test_tangent_constant_poles_use_the_same_domain_rule(self):
        for problem in ("tan(pi/2)", "tan(-pi/2)", "tan(5*pi/2)"):
            with self.subTest(problem=problem):
                result = fraction_server.mathcase_check_math("derivative", problem, "0")
                self.assertEqual(result.get("code"), "CALCULUS_DOMAIN_UNDEFINED")
                self.assertEqual(
                    result.get("why"),
                    f"tan needs cos of its argument to be nonzero. Here cos({problem[4:-1]}) is 0.",
                )
        for problem in ("tan(1)", "tan(pi/4)", "tan(e)"):
            with self.subTest(problem=problem):
                result = fraction_server.mathcase_check_math("derivative", problem, "0")
                self.assertEqual(result.get("code"), "CALCULUS_DOMAIN_UNDECIDED")
                self.assertIn(problem[4:-1], result.get("why", ""))
        self.assertEqual(
            fraction_server.mathcase_check_math("derivative", "tan(x)", "1/cos(x)^2")["data"]["verdict"],
            "CALCULUS_TRUE",
        )

    def test_generated_zero_terms_cannot_hide_domain_faults(self):
        undefined = (
            "ln(-e)", "ln(-pi)", "sqrt(-e)", "sqrt(-pi)", "ln(3 - pi)",
            "ln(1 - e)", "ln(sin(0))", "sqrt(e - 3)", "1/sin(0)",
            "1/ln(1)", "ln(x - x - 1)", "1/(x - x)", "ln((x - 1)/(x - 1) - 2)",
            "ln((x^2 - 1)/(x - 1) - x - 3)", "1/(pi - pi)",
            "tan(1)", "tan(pi/4)", "tan(T)",
        )
        templates = (
            "1 + 0*{term}",
            "1 + ({term} - {term})",
            "1 + ({term})^0",
            "1 + (x - x)*{term}",
        )
        for index in range(150):
            term = undefined[index % len(undefined)]
            expression = templates[index % len(templates)].format(term=term)
            result = fraction_server.mathcase_check_math("derivative", "x", expression)
            with self.subTest(index=index, expression=expression):
                self.assertTrue(result.get("code", "").startswith("CALCULUS_"), result)
                self.assertNotEqual(result.get("data", {}).get("verdict"), "CALCULUS_FALSE")

        defined = ("1", "2", "1/2", "sqrt(4)", "ln(1)", "sin(0)", "exp(0)", "e")
        for index in range(150):
            term = defined[index % len(defined)]
            # Keep the valid controls provably equal to the derivative while
            # varying the exact, supported term being multiplied by zero.
            expression = templates[0].format(term=term)
            result = fraction_server.mathcase_check_math("derivative", "x", expression)
            with self.subTest(defined=index, expression=expression):
                self.assertFalse(result.get("refused"), result)

    def test_generated_derivative_witnesses_match_independent_math_oracle(self):
        """Many distinct derivatives use Python's numerical slope as an oracle."""
        rng = random.Random(20261206)
        cases = []

        def add(expression, correct, wrong_a, wrong_b, function, claim_a, claim_b, domain=lambda x: True):
            cases.append({
                "expression": expression,
                "correct": correct,
                "wrong": ((wrong_a, claim_a), (wrong_b, claim_b)),
                "function": function,
                "domain": domain,
            })

        for index in range(20):
            degree = 2 + index % 5
            coefficient = (index % 9) - 4
            constant = (index % 7) - 3
            expression = f"x^{degree} + {coefficient}*x + {constant}"
            correct = f"{degree}*x^{degree - 1} + {coefficient}"
            fn = lambda x, d=degree, c=coefficient, k=constant: x**d + c*x + k
            add(expression, correct, f"{correct} + 1", f"{degree}*x^{degree} + {coefficient}", fn, lambda x, d=degree, c=coefficient: d*x**(d-1) + c + 1, lambda x, d=degree, c=coefficient: d*x**d + c)

        for index in range(20):
            shift = f"{index + 1}/10"
            value = (index + 1) / 10
            add(f"sin(x + {shift})", f"cos(x + {shift})", f"sin(x + {shift})", f"-cos(x + {shift})", lambda x, a=value: math.sin(x + a), lambda x, a=value: math.sin(x + a), lambda x, a=value: -math.cos(x + a))
            add(f"cos(x + {shift})", f"-sin(x + {shift})", f"sin(x + {shift})", f"-cos(x + {shift})", lambda x, a=value: math.cos(x + a), lambda x, a=value: math.sin(x + a), lambda x, a=value: -math.cos(x + a))

        for index in range(20):
            shift = f"{index + 1}/10"
            value = (index + 1) / 10
            add(f"exp(x + {shift})", f"exp(x + {shift})", f"exp(x + {shift}) + 1", f"2*exp(x + {shift})", lambda x, a=value: math.exp(x + a), lambda x, a=value: math.exp(x + a) + 1, lambda x, a=value: 2 * math.exp(x + a))
            offset = index + 2
            add(f"ln(x + {offset})", f"1/(x + {offset})", f"1/(x + {offset})^2", "x", lambda x, a=offset: math.log(x + a), lambda x, a=offset: 1 / (x + a) ** 2, lambda x: x, lambda x, a=offset: x + a > 0)

        for index in range(20):
            offset = index + 4
            add(f"sqrt(x + {offset})", f"1/(2*sqrt(x + {offset}))", f"1/sqrt(x + {offset})", f"sqrt(x + {offset})", lambda x, a=offset: math.sqrt(x + a), lambda x, a=offset: 1 / math.sqrt(x + a), lambda x, a=offset: math.sqrt(x + a), lambda x, a=offset: x + a >= 0)
            shift = (index + 1) / 100
            shift_text = f"{index + 1}/100"
            add(f"tan(x + {shift_text})", f"1/cos(x + {shift_text})^2", f"tan(x + {shift_text})", f"1/cos(x + {shift_text})", lambda x, a=shift: math.tan(x + a), lambda x, a=shift: math.tan(x + a), lambda x, a=shift: 1 / math.cos(x + a), lambda x, a=shift: abs(math.cos(x + a)) > 1e-9)

        for index in range(20):
            shift = index + 1
            shift_text = str(shift)
            add(f"x*sin(x + {shift_text})", f"sin(x + {shift_text}) + x*cos(x + {shift_text})", f"sin(x + {shift_text}) + cos(x + {shift_text})", f"x*sin(x + {shift_text})", lambda x, a=shift: x * math.sin(x + a), lambda x, a=shift: math.sin(x + a) + math.cos(x + a), lambda x, a=shift: x * math.sin(x + a))
            a, b = shift, shift + 3
            delta = b - a
            add(f"(x + {a})/(x + {b})", f"{delta}/(x + {b})^2", f"{delta}/(x + {b})", f"-{delta}/(x + {b})^2", lambda x, aa=a, bb=b: (x + aa) / (x + bb), lambda x, d=delta, bb=b: d / (x + bb), lambda x, d=delta, bb=b: -d / (x + bb) ** 2, lambda x, bb=b: x + bb != 0)

        for index in range(20):
            offset = index + 1
            exponent = 2 + index % 4
            add(f"(x + {offset})^{exponent}", f"{exponent}*(x + {offset})^{exponent - 1}", f"{exponent}*(x + {offset})^{exponent}", f"{exponent}*(x + {offset})^{exponent - 1} + 1", lambda x, a=offset, n=exponent: (x + a) ** n, lambda x, a=offset, n=exponent: n * (x + a) ** n, lambda x, a=offset, n=exponent: n * (x + a) ** (n - 1) + 1)
            add(f"e*x + {offset}", "e", "pi", "1", lambda x, a=offset: math.e * x + a, lambda x: math.pi, lambda x: 1)
            add(f"pi*x + {offset}", "pi", "e", "1", lambda x, a=offset: math.pi * x + a, lambda x: math.e, lambda x: 1)

        rng.shuffle(cases)
        self.assertGreaterEqual(len(cases), 200)

        def numerical_slope(function, point):
            h = 1e-6
            return (function(point + h) - function(point - h)) / (2 * h)

        false_count = 0
        for case in cases:
            expression = case["expression"]
            correct_result = fraction_server.mathcase_check_math("derivative", expression, case["correct"])
            self.assertIn(correct_result.get("data", {}).get("verdict"), {"CALCULUS_TRUE", None}, case)
            for wrong, claim_function in case["wrong"]:
                result = fraction_server.mathcase_check_math("derivative", expression, wrong)
                verdict = result.get("data", {}).get("verdict")
                self.assertIn(verdict, {"CALCULUS_FALSE", None}, (expression, wrong, result))
                if verdict != "CALCULUS_FALSE":
                    continue
                false_count += 1
                details = result["data"]["receipt"]["details"]
                witness = details.get("witness")
                self.assertIsNotNone(witness, (expression, wrong, result))
                point = float(witness["x"])
                self.assertTrue(case["domain"](point), (expression, wrong, witness))
                observed = float(Fraction(witness["computed"]))
                expected = numerical_slope(case["function"], point)
                tolerance = max(1e-3, abs(expected) * 1e-6)
                self.assertLessEqual(abs(observed - expected), tolerance, (expression, wrong, witness, expected))
                self.assertGreater(abs(claim_function(point) - observed), tolerance, (expression, wrong, witness))
        self.assertGreater(false_count, 0)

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


# --- Domain of the typed expression -------------------------------------
# A function's domain comes from the expression as typed, before the parser
# cancels anything: 0/x has no value at 0 even though it simplifies to 0.

# Receipt the live service (revision before 2026-12-10-domain-surd) gave for
# the tangent line of 0/x at 0.  It is internally consistent and wrong.
_OLD_TANGENT_0_OVER_X = '{"answer":"0","case_id":"structured-calculus","computed":"0","details":{"point":"0","slope":"0","value":"0"},"kind":"tangent_line","limits":{"coefficient_absolute_value":1000000000000000000,"expression_characters":500,"polynomial_degree":12},"problem":"0/x; at=0","receipt_sha256":"f52f43148957b5d44114be1e72b58402f2c6abe8cbb302491482e0038413bdf7","schema":"mathcase-calculus-v1","scope":"Exact symbolic differentiation and rational polynomial calculus. exp, ln, sin, cos, tan, sqrt, pi and e are parsed for derivative rules; integrals, limits and tangent lines use an exact rational polynomial boundary.","verdict":"CALCULUS_TRUE"}'


def _outcome(kind: str, problem: str, answer: str) -> tuple[str, str, dict]:
    result = fraction_server.mathcase_check_math(kind, problem, answer)
    if result.get("refused"):
        return "REFUSED", result.get("why", ""), result
    data = result["data"]
    word = "TRUE" if data["verdict"].endswith("_TRUE") else "FALSE"
    return word, data["answer_sentence"], result


class DomainOfTheTypedExpressionTests(unittest.TestCase):
    def test_defined_cases_stay_true(self):
        for kind, problem, answer in (
            ("tangent_line", "0/x; at=1", "0"),
            ("limit", "0/x; at=0", "0"),
            ("limit", "(x^2-1)/(x-1); at=1", "2"),
            ("tangent_line", "0*ln(x); at=1", "0"),
            ("limit", "x/x; at=0", "1"),
            ("definite_integral", "0/x; a=1; b=2", "0"),
            ("definite_integral", "0*ln(x); a=1; b=2", "0"),
            ("tangent_line", "x^2 + 1; at=1", "2*x"),
        ):
            with self.subTest(kind=kind, problem=problem):
                self.assertEqual(_outcome(kind, problem, answer)[0], "TRUE")

    def test_undefined_cases_are_never_true(self):
        for kind, problem, answer, says in (
            ("tangent_line", "0/x; at=0", "0", "has no value at x = 0"),
            ("tangent_line", "0*ln(x); at=-1", "0", "has no value at x = -1"),
            ("tangent_line", "0*sqrt(x); at=-1", "0", "has no value at x = -1"),
            ("definite_integral", "0/x; a=-1; b=1", "0", "has no value at x = 0"),
            ("definite_integral", "0*ln(x); a=-2; b=-1", "0", "has no value"),
            ("limit", "0*ln(x); at=-1", "0", "no real values"),
            ("tangent_line", "x/x; at=0", "1", None),
            ("tangent_line", "(x^2-1)/(x-1); at=1", "y = x + 1", None),
        ):
            with self.subTest(kind=kind, problem=problem):
                word, sentence, _ = _outcome(kind, problem, answer)
                self.assertNotEqual(word, "TRUE", sentence)
                if says:
                    self.assertEqual(word, "REFUSED", sentence)
                    self.assertIn(says, sentence)

    def test_refusal_uses_the_existing_domain_code(self):
        _word, _sentence, result = _outcome("tangent_line", "0/x; at=0", "0")
        self.assertEqual(result.get("code"), "CALCULUS_DOMAIN_UNDEFINED")

    def test_derivative_names_where_it_is_defined(self):
        for problem in ("x/x", "0/x"):
            with self.subTest(problem=problem):
                word, sentence, _ = _outcome("derivative", problem, "0")
                self.assertEqual(word, "TRUE")
                self.assertIn("x ≠ 0", sentence)
                self.assertNotIn("(-1 * x + x)", sentence)
        word, sentence, _ = _outcome("derivative", "x^2 + 1", "2*x")
        self.assertEqual(word, "TRUE")
        self.assertNotIn("≠", sentence)

    def test_superseded_receipt_is_not_verified(self):
        old = _OLD_TANGENT_0_OVER_X
        import json
        packet = json.loads(old)
        self.assertEqual(packet["receipt_sha256"][:12], "f52f43148957")
        replayed = fraction_server.mathcase_replay(packet)
        self.assertTrue(replayed.get("refused"), replayed)
        self.assertEqual(replayed["code"], "RECEIPT_SUPERSEDED")
        self.assertEqual(replayed["engine_revision"], projection.ENGINE_REVISION)
        self.assertEqual(replayed["submitted_verdict"], "CALCULUS_TRUE")
        self.assertNotIn("issued_verdict", replayed)
        for word in ("issued", "version 1.", "265f836"):
            self.assertNotIn(word, replayed["why"])
        self.assertIn("CALCULUS_DOMAIN_UNDEFINED", replayed["current_result"])
        self.assertIn("not verified", replayed["why"])

    def test_tampering_with_a_new_receipt_is_still_refused(self):
        import copy
        for kind, problem, answer in (
            ("tangent_line", "0/x; at=1", "0"),
            ("limit", "(x^2-1)/(x-1); at=1", "2"),
            ("derivative", "x/x", "0"),
        ):
            receipt = fraction_server.mathcase_check_math(kind, problem, answer)["data"]["receipt"]
            self.assertEqual(fraction_server.mathcase_replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
            for field in ("answer", "computed", "verdict", "problem", "kind", "details"):
                forged = copy.deepcopy(receipt)
                forged[field] = "tampered" if field != "details" else {"point": "9"}
                with self.subTest(kind=kind, field=field):
                    replayed = fraction_server.mathcase_replay(forged)
                    self.assertTrue(replayed.get("refused"), replayed)
                    self.assertNotEqual(replayed["code"], "RECEIPT_SUPERSEDED")


# --- Round 2: default deny on every typed domain condition ----------------------

def _classify(result: dict) -> str:
    """REFUSED, TRUE, RESTRICTED (true on a smaller domain) or FALSE."""
    if result.get("refused"):
        return "REFUSED"
    verdict = result["data"]["verdict"]
    if verdict.endswith("_TRUE"):
        return "TRUE"
    if verdict.endswith("_TRUE_ON_SMALLER_DOMAIN"):
        return "RESTRICTED"
    return "FALSE"


def _door(kind: str, problem: str, answer: str) -> dict:
    return fraction_server.mathcase_check_math(kind, problem, answer)


def _replays(result: dict) -> bool:
    return catalog.replay(result["data"]["receipt"])["data"]["verdict"] == "RECEIPT_VERIFIED"


class RoundTwoFaultTableTests(unittest.TestCase):
    """The eight faults of the second review, with the outcome each one needs."""

    def test_d1_to_d6_are_never_true(self):
        for label, kind, problem, answer in (
            ("D1", "tangent_line", "0/(sqrt(x)-sqrt(2)); at=2", "0"),
            ("D2", "definite_integral", "0*ln(x-sqrt(2)); a=0; b=1", "0"),
            ("D3", "definite_integral", "0*ln(sin(x)); a=-1; b=1", "0"),
            ("D4", "limit", "0*sqrt(x)*sqrt(-x); at=0", "0"),
            ("D5", "tangent_line", "0*sqrt(x)*sqrt(-x); at=0", "0"),
            ("D6", "tangent_line", "x^2; at=0", "0+0/x"),
        ):
            with self.subTest(fault=label):
                result = _door(kind, problem, answer)
                self.assertEqual(_classify(result), "REFUSED", result)
                self.assertTrue(result["code"].startswith("CALCULUS_"), result)

    def test_d1_d2_d3_name_a_domain_code(self):
        for kind, problem in (
            ("tangent_line", "0/(sqrt(x)-sqrt(2)); at=2"),
            ("definite_integral", "0*ln(x-sqrt(2)); a=0; b=1"),
            ("definite_integral", "0*ln(sin(x)); a=-1; b=1"),
        ):
            with self.subTest(problem=problem):
                self.assertIn(_door(kind, problem, "0")["code"], {"CALCULUS_DOMAIN_UNDEFINED", "CALCULUS_DOMAIN_UNDECIDED"})

    def test_an_isolated_point_has_no_limit_and_no_tangent(self):
        for kind in ("limit", "tangent_line"):
            result = _door(kind, "0*sqrt(x)*sqrt(-x); at=0", "0")
            with self.subTest(kind=kind):
                self.assertEqual(result["code"], "CALCULUS_DOMAIN_UNDEFINED", result)
                self.assertIn("only at x = 0", result["why"])

    def test_a_domain_with_no_nearby_points_has_no_limit(self):
        for problem in ("0*sqrt(x-1)*sqrt(1-x); at=1", "0*ln(x)*ln(-x); at=0", "0*sqrt(x)*sqrt(-x-1); at=-1"):
            with self.subTest(problem=problem):
                self.assertEqual(_classify(_door("limit", problem, "0")), "REFUSED")

    def test_d7_and_d8_are_true_on_a_smaller_domain_with_the_restriction_in_the_receipt(self):
        for kind, problem, answer in (
            ("derivative", "x^2", "2*x+0/x"),
            ("antiderivative", "1", "x+0/x"),
        ):
            with self.subTest(kind=kind):
                result = _door(kind, problem, answer)
                self.assertEqual(result["data"]["verdict"], "CALCULUS_TRUE_ON_SMALLER_DOMAIN", result)
                self.assertIn("x ≠ 0", result["data"]["answer_sentence"])
                self.assertIn("only", result["data"]["answer_sentence"])
                receipt = result["data"]["receipt"]
                self.assertEqual(receipt["details"]["restriction"], ["x ≠ 0"])
                self.assertTrue(_replays(result))
                forged = copy.deepcopy(receipt)
                forged["details"]["restriction"] = []
                with self.assertRaises(projection.ConnectRefusal):
                    catalog.replay(forged)

    def test_ln_x_for_one_over_x_is_neither_true_nor_false(self):
        result = _door("antiderivative", "1/x", "ln(x)")
        self.assertEqual(result["data"]["verdict"], "CALCULUS_TRUE_ON_SMALLER_DOMAIN", result)
        self.assertIn("x > 0", result["data"]["answer_sentence"])
        self.assertEqual(result["data"]["receipt"]["details"]["restriction"], ["x > 0"])
        self.assertTrue(_replays(result))

    def test_a_derivative_defined_wherever_the_problem_is_stays_true(self):
        for kind, problem, answer in (
            ("derivative", "ln(x)", "1/x"),
            ("derivative", "1/x", "-1/x^2"),
            ("derivative", "x^2", "2*x"),
            ("antiderivative", "1/x^2", "-1/x"),
            ("antiderivative", "1", "x"),
        ):
            with self.subTest(kind=kind, problem=problem):
                result = _door(kind, problem, answer)
                self.assertEqual(_classify(result), "TRUE", result)
                self.assertTrue(_replays(result))

    def test_the_controls_do_not_move(self):
        self.assertEqual(_door("tangent_line", "0/x; at=0", "0")["code"], "CALCULUS_DOMAIN_UNDEFINED")
        for kind, problem, answer in (
            ("tangent_line", "0/x; at=1", "0"),
            ("limit", "0/x; at=0", "0"),
            ("limit", "(x^2-1)/(x-1); at=1", "2"),
            ("derivative", "x^2", "2*x"),
        ):
            with self.subTest(kind=kind, problem=problem):
                result = _door(kind, problem, answer)
                self.assertEqual(_classify(result), "TRUE", result)
                self.assertTrue(_replays(result))

    def test_an_undecidable_condition_declines_with_its_own_code(self):
        result = _door("limit", "0*ln(sin(x^2)); at=0", "0")
        self.assertEqual(result["code"], "CALCULUS_DOMAIN_UNDECIDED", result)
        self.assertIn("sin(x^2)", result["why"])
        result = _door("derivative", "x^2", "2*x + 0/(sqrt(x)-sqrt(3))")
        self.assertEqual(result["code"], "CALCULUS_DOMAIN_UNDECIDED", result)

    def test_defined_twins_are_not_declined(self):
        for kind, problem, answer in (
            ("tangent_line", "0/(sqrt(x)-sqrt(2)); at=1", "0"),
            ("tangent_line", "0*sqrt(x); at=1", "0"),
            ("definite_integral", "0*ln(x-sqrt(2)); a=2; b=3", "0"),
            ("definite_integral", "0*ln(sin(x)); a=1/10; b=3/2", "0"),
            ("limit", "0*sqrt(x); at=1", "0"),
            ("limit", "0/(sqrt(x)-sqrt(3)); at=1", "0"),
            ("definite_integral", "x + 0/tan(x); a=1/4; b=1", "15/32"),
        ):
            with self.subTest(kind=kind, problem=problem):
                result = _door(kind, problem, answer)
                self.assertEqual(_classify(result), "TRUE", result)
                self.assertTrue(_replays(result))

    def test_the_tangent_answer_must_be_a_line(self):
        for answer in ("2*x - 1 + 0/x", "2*x - 1 + 0/(x-3)", "2*x - 1 + 0*ln(x)", "(2*x - 1)*x/x"):
            with self.subTest(answer=answer):
                self.assertEqual(_classify(_door("tangent_line", "x^2; at=1", answer)), "REFUSED")

    def test_a_number_with_a_space_or_underscore_inside_is_not_one_number(self):
        for kind, problem, answer in (
            ("limit", "x^2; at=1", "1 0"),
            ("limit", "x^2; at=1", "1_0"),
            ("definite_integral", "x; a=0; b=2", "1 2"),
            ("definite_integral", "x; a=0; b=2", "2e0"),
        ):
            with self.subTest(answer=answer):
                self.assertNotEqual(_classify(_door(kind, problem, answer)), "TRUE")


# Each g vanishes ("zero") or has no value ("undef") at the places listed, and is
# defined and non-zero ("ok") at the others.
_G_TABLE = (
    ("x-1", {1: "zero", 2: "ok", 0: "ok"}, {(0, 2): "zero", (2, 3): "ok"}),
    ("x^2-2", {0: "ok", 3: "ok", 1: "ok"}, {(1, 2): "zero", (2, 3): "ok"}),
    ("sqrt(x)-sqrt(3)", {3: "zero", 1: "ok", 4: "ok", -1: "undef"}, {(1, 4): "zero", (4, 5): "ok", (-1, 1): "undef"}),
    ("ln(x-1)", {1: "edge", 0: "undef", 2: "zero", 3: "ok", 4: "ok"}, {(0, 3): "undef", (Fraction(5, 2), 4): "ok", (2, 3): "zero"}),
    ("sqrt(x-sqrt(5))", {2: "undef", 3: "ok", 5: "ok"}, {(2, 3): "undef", (3, 4): "ok"}),
    ("cos(x)", {0: "ok", 1: "ok"}, {(1, 2): "zero", (0, 1): "ok"}),
    ("tan(x)", {0: "zero", 1: "ok"}, {(Fraction(-1, 2), Fraction(1, 2)): "zero", (1, 2): "undef", (Fraction(1, 4), 1): "ok"}),
)
# shape -> does a zero of g make the typed expression undefined?  (0*g only breaks where g has no value)
_SHAPES = (
    ("0*g", "0*({g})", False, "0"),
    ("f+0/g", "x^2 + 0/({g})", True, "x^2"),
    ("g/g", "({g})/({g})", True, "1"),
    ("f*g/g", "x^2*({g})/({g})", True, "x^2"),
)


def _line(point: Fraction) -> str:
    return f"({2 * point})*x - ({point * point})"


class GeneratedDomainClassTests(unittest.TestCase):
    """Expressions 0*g, f+0/g, g/g, f*g/g where g vanishes or is undefined, and their defined twins."""

    def _rows(self):
        for g, points, intervals in _G_TABLE:
            for shape, template, zero_breaks, _base in _SHAPES:
                expression = template.format(g=g)
                for where, status in points.items():
                    yield "point", g, shape, expression, Fraction(where), status, zero_breaks
                for (low, high), status in intervals.items():
                    yield "interval", g, shape, expression, (Fraction(low), Fraction(high)), status, zero_breaks

    def test_no_defect_is_ever_true_and_no_twin_is_wrongly_false(self):
        tally = {"defect": {"TRUE": 0, "FALSE": 0, "REFUSED": 0}, "twin": {"TRUE": 0, "FALSE": 0, "REFUSED": 0}, "neutral": {"TRUE": 0, "FALSE": 0, "REFUSED": 0}}
        simple_twins = {"TRUE": 0, "total": 0}
        for scope, g, shape, expression, where, status, zero_breaks in self._rows():
            kinds = []
            if scope == "point":
                point = where
                base = {"0*g": Fraction(0), "f+0/g": point * point, "g/g": Fraction(1), "f*g/g": point * point}[shape]
                if status == "undef":
                    limit_class = "defect"
                elif status == "ok":
                    limit_class = "twin"
                else:
                    limit_class = "neutral"
                if status in ("undef", "edge") or (status == "zero" and zero_breaks):
                    tangent_class = "defect"
                else:
                    tangent_class = "twin"
                tangent_answer = "0" if shape == "0*g" else "0*x + 1" if shape == "g/g" else _line(point)
                kinds.append(("limit", f"{expression}; at={_text(point)}", _text(base), limit_class))
                kinds.append(("tangent_line", f"{expression}; at={_text(point)}", tangent_answer, tangent_class))
            else:
                low, high = where
                if shape == "0*g":
                    answer = "0"
                elif shape == "g/g":
                    answer = _text(high - low)
                else:
                    answer = _text((high ** 3 - low ** 3) / 3)
                klass = "defect" if status == "undef" or (status == "zero" and zero_breaks) else "twin"
                kinds.append(("definite_integral", f"{expression}; a={_text(low)}; b={_text(high)}", answer, klass))
            for kind, problem, answer, klass in kinds:
                result = _door(kind, problem, answer)
                outcome = _classify(result)
                tally[klass][outcome if outcome in tally[klass] else "FALSE"] += 1
                with self.subTest(kind=kind, problem=problem, expected=klass):
                    self.assertNotEqual(outcome, "FALSE", result)
                    if klass == "defect":
                        self.assertNotEqual(outcome, "TRUE", result)
                    if outcome == "TRUE":
                        self.assertTrue(_replays(result))
                    if klass == "twin" and shape in ("0*g", "f+0/g"):
                        simple_twins["total"] += 1
                        simple_twins["TRUE"] += outcome == "TRUE"
        if os.environ.get("MATHCASE_PRINT_COUNTS"):
            print("generated domain class counts:", tally, simple_twins)
        self.assertGreaterEqual(simple_twins["TRUE"] * 10, simple_twins["total"] * 7, (tally, simple_twins))

    def test_holes_in_the_claimed_answer_are_never_plain_true_and_never_false(self):
        counts = {"RESTRICTED": 0, "REFUSED": 0}
        for g, _points, _intervals in _G_TABLE:
            for kind, problem, base in (("derivative", "x^2", "2*x"), ("antiderivative", "1", "x")):
                for answer in (
                    f"{base} + 0/({g})",
                    f"{base} + 0*ln({g})",
                    f"{base} + 0*sqrt({g})",
                    f"({base})*({g})/({g})",
                ):
                    result = _door(kind, problem, answer)
                    outcome = _classify(result)
                    counts[outcome if outcome in counts else "FALSE"] = counts.get(outcome, 0) + 1
                    with self.subTest(kind=kind, answer=answer):
                        self.assertIn(outcome, {"RESTRICTED", "REFUSED"}, result)
                        if outcome == "RESTRICTED":
                            self.assertTrue(result["data"]["receipt"]["details"]["restriction"])
                            self.assertTrue(_replays(result))
                        else:
                            self.assertEqual(result["code"], "CALCULUS_DOMAIN_UNDECIDED", result)
        if os.environ.get("MATHCASE_PRINT_COUNTS"):
            print("claimed-answer hole counts:", counts)

    def test_holes_in_the_problem_are_named_or_declined(self):
        for g, _points, _intervals in _G_TABLE:
            for problem in (f"x^2 + 0/({g})", f"x^2 + 0*ln({g})", f"x^2*({g})/({g})"):
                result = _door("derivative", problem, "2*x")
                with self.subTest(problem=problem):
                    outcome = _classify(result)
                    self.assertNotEqual(outcome, "FALSE", result)
                    if outcome == "TRUE":
                        self.assertIn("wherever", result["data"]["answer_sentence"])
                        self.assertTrue(_replays(result))


_OUTCOME = {"TRUE": "T", "RESTRICTED": "R", "FALSE": "F"}


def _outcome_letter(result: dict) -> str:
    if result.get("refused"):
        return {"CALCULUS_DOMAIN_UNDEFINED": "U", "CALCULUS_DOMAIN_UNDECIDED": "D"}.get(result.get("code"), "X")
    return _OUTCOME[_classify(result)]


_HAND_WORKED_SET_3 = [  # kind, problem, answer, the outcomes a correct engine may give (T true, R restricted, F false, U undefined, D undecided, X refused)
("limit","x/x; at=0","1","T"),("limit","(x^2-4)/(x-2); at=2","4","T"),("limit","(x^2-1)/(x-1); at=1","2","T"),
("limit","0*sqrt(x-1); at=3","0","T"),("limit","0*sqrt(x-3)*sqrt(3-x); at=3","0","UD"),
("limit","x/x; at=0","2","F"),
("tangent_line","x^2; at=3","6*x-9","T"),("tangent_line","x^2; at=3","6*x-8","F"),
("tangent_line","0/(x-1); at=1","0","UD"),("tangent_line","0/(x-1); at=2","0","T"),
("tangent_line","0*ln(x); at=-1","0","UD"),("tangent_line","0*ln(x); at=1","0","T"),
("tangent_line","x^2; at=1","2*x-1+0/(x-5)","XD"),
("definite_integral","0*ln(x); a=1; b=2","0","T"),("definite_integral","0*ln(x); a=-1; b=2","0","UD"),
("definite_integral","0*ln(x-2); a=2; b=3","0","UD"),("definite_integral","0/(x-1); a=0; b=2","0","UD"),
("definite_integral","0/(x-1); a=2; b=3","0","T"),("definite_integral","0*tan(x); a=0; b=1","0","T"),
("definite_integral","0*tan(x); a=0; b=2","0","UD"),("definite_integral","x^2; a=0; b=3","9","T"),
("derivative","x^3","3*x^2","T"),("derivative","x^3","3*x^2 + 0/x","R"),("derivative","x^3","3*x^2+1","F"),
("derivative","1/x","-1/x^2","T"),("derivative","x^2","2*x + 0/(x^2+1)","T"),
("antiderivative","2*x","x^2 + 0/(x-1)","R"),("antiderivative","1/x","ln(x)","R"),("antiderivative","1/x","ln(x)+1","R"),
("antiderivative","x","x^2/2 + 7","T"),("antiderivative","x","x^2","F"),
("identity","(x^2-9)/(x-3)","x+3","R"),("identity","x/x","2","F"),("simplify","x^2 + 0/(x^2+1)","x^2","T"),
("identity","x + 1","1 + x","T"),
("root",'{"index":2,"radicand":"1/8"}',"sqrt(2)/4","T"),("root",'{"index":2,"radicand":"1/8"}',"1/2/sqrt(2)","TX"),
("root",'{"index":2,"radicand":"1/8"}',"1/(2*sqrt(2))","TX"),("root",'{"index":2,"radicand":"12"}',"2*sqrt(3)","T"),
("root",'{"index":2,"radicand":"12"}',"sqrt(12)","T"),("root",'{"index":2,"radicand":"12"}',"3*sqrt(2)","F"),
("root",'{"index":2,"radicand":"2"}',"sqrt(2) / 2","F"),("root",'{"index":2,"radicand":"1/2"}',"sqrt(2) / 2","T"),
("root",'{"index":2,"radicand":"1/2"}',"1 2","X"),("root",'{"index":2,"radicand":"1/2"}',"\u221a2/2","T"),
("root",'{"index":2,"radicand":"1/2"}',"\u221a(2)/2","T"),("root",'{"index":2,"radicand":"1/2"}',"0.5*sqrt(2)","T"),
("distance",'{"x1":0,"y1":0,"x2":1,"y2":1}',"sqrt(2)","T"),("distance",'{"x1":0,"y1":0,"x2":1,"y2":1}',"1.5","F"),
("distance",'{"x1":0,"y1":0,"x2":1,"y2":1}',"\u221a2","T"),("pythagoras",'{"a":1,"b":1}',"sqrt(2)","T"),
("sin",'{"angle":"45","unit":"degrees"}',"0.5*sqrt(2)","T"),("cos",'{"angle":"60","unit":"degrees"}',"0.5","T"),
("cos",'{"angle":"60","unit":"degrees"}',"1/2","T"),("tan",'{"angle":"30","unit":"degrees"}',"sqrt(3)/3","T"),
("tan",'{"angle":"30","unit":"degrees"}',"1/sqrt(3)","T"),("sin",'{"angle":"60","unit":"degrees"}',"sqrt(3)/2","T"),
("sin",'{"angle":"60","unit":"degrees"}',"0.866","FX"),
]


class HandWorkedSetThreeTests(unittest.TestCase):
    """A third set, worked by hand before the engine was run on it: every row states the outcomes a correct checker may give."""

    def test_no_row_is_wrong_and_every_issued_receipt_replays(self):
        wrong = []
        for kind, problem, answer, allowed in _HAND_WORKED_SET_3:
            with self.subTest(kind=kind, problem=problem, answer=answer):
                result = _door(kind, problem, answer)
                outcome = _outcome_letter(result)
                self.assertIn(outcome, allowed, result)
                if outcome in {"T", "R", "F"}:
                    self.assertTrue(_replays(result))


class SentencesNameWhereTheyHoldTests(unittest.TestCase):
    """A sentence that names an exact result or a domain must be true on the whole claim and name the right domain."""

    def _sentence(self, kind, problem, answer, verdict):
        result = _door(kind, problem, answer)
        self.assertFalse(result.get("refused"), result)
        self.assertEqual(result["data"]["verdict"], verdict, result)
        return result["data"]["answer_sentence"]

    def test_an_exact_result_that_holds_on_less_than_the_claim_names_where(self):
        # The sentence writer itself: ln(x) is an antiderivative of 1/x only for x > 0, so naming it alone is false for x < 0.
        from mathcase.connect import calculus_structured as engine

        problem_expr, problem_atoms = engine._parse_domain("1/x")
        for expected_text, outcome in (("ln(x)", "for x > 0 only"), ("ln(abs(x))", None), ("x^2", None)):
            expected = engine._parse(expected_text)
            sentence = engine._antiderivative_sentence(problem_atoms, expected, expected_text, "1/x", "2*ln(x)")
            with self.subTest(expected=expected_text):
                if outcome:
                    self.assertIn(outcome, sentence)
                else:
                    self.assertEqual(sentence, f"False — exact result is {expected_text}, not 2*ln(x)")

    def test_a_false_derivative_names_where_the_derivative_exists(self):
        for problem, answer, domain in (
            ("sqrt(x-1)", "1/(2*sqrt(x-1)) + 1", "x > 1"),
            ("sqrt(x)", "x", "x > 0"),
            ("1/(x-2)", "x", "x ≠ 2"),
        ):
            with self.subTest(problem=problem):
                sentence = self._sentence("derivative", problem, answer, "CALCULUS_FALSE")
                self.assertIn(domain, sentence)

    def test_true_derivative_names_where_the_derivative_and_the_answer_are_defined(self):
        for problem, answer, domain, wrong in (
            ("sqrt(x-1)", "1/(2*sqrt(x-1))", "x > 1", "x ≥ 1"),
            ("sqrt(x)", "1/(2*sqrt(x))", "x > 0", "x ≥ 0"),
            ("ln(x)", "1/x", "x > 0", "x ≥"),
            ("1/(x-2)", "-1/(x-2)^2", "x ≠ 2", "x > 2"),
        ):
            with self.subTest(problem=problem):
                sentence = self._sentence("derivative", problem, answer, "CALCULUS_TRUE")
                self.assertIn(domain, sentence)
                self.assertNotIn(wrong, sentence)

    def test_the_class_for_every_shift(self):
        from mathcase.connect import answer_printout

        for a in range(1, 10):
            with self.subTest(shift=a):
                problem, answer = f"sqrt(x-{a})", f"1/(2*sqrt(x-{a}))"
                result = _door("derivative", problem, answer)
                self.assertEqual(result["data"]["verdict"], "CALCULUS_TRUE", result)
                self.assertIn(f"x > {a}", result["data"]["answer_sentence"])
                self.assertNotIn("≥", result["data"]["answer_sentence"])
                self.assertIn(f"x > {a}", answer_printout.render_printout(result))

    def test_a_sentence_without_a_domain_says_nothing_about_one(self):
        for kind, problem, answer, verdict in (
            ("derivative", "x^2", "2*x", "CALCULUS_TRUE"),
            ("derivative", "x^2", "3*x", "CALCULUS_FALSE"),
            ("antiderivative", "x", "x^2/2", "CALCULUS_TRUE"),
            ("antiderivative", "x", "x^2", "CALCULUS_FALSE"),
        ):
            with self.subTest(problem=problem, answer=answer):
                sentence = self._sentence(kind, problem, answer, verdict)
                for word in ("only", "wherever", "≠", ">", "≥"):
                    self.assertNotIn(word, sentence)


_GRID = [Fraction(k, 2) for k in range(-24, 25)]  # includes every shift a used below, and its neighbours


def _statement_holds(statement: str, x: Fraction) -> bool:
    """Evaluate a stated condition such as 'x > 3', 'x ≠ 2' or 'x^2 - 2 > 0' at one rational value."""
    import re

    match = re.fullmatch(r"([x0-9^*+\-/ ()]+) (≠|>|≥|<|≤) (-?[0-9/]+)", statement)
    if not match:
        raise AssertionError(f"a statement the test cannot read: {statement!r}")
    left = eval(match.group(1).replace("^", "**"), {"__builtins__": {}}, {"x": x})
    right = Fraction(match.group(3))
    return {"≠": left != right, ">": left > right, "≥": left >= right, "<": left < right, "≤": left <= right}[match.group(2)]


def _all_hold(statements, x: Fraction) -> bool:
    return all(_statement_holds(item, x) for item in statements)


def _stated_set_matches(testcase, statements, oracle, context) -> None:
    for x in _GRID:
        testcase.assertEqual(_all_hold(statements, x), oracle(x), (context, statements, x))


# problem, answer, where the derivative and the answer are defined
_DERIVATIVE_DOMAINS = (
    ("sqrt(x-{a})", "1/(2*sqrt(x-{a}))", lambda a, x: x > a),
    ("ln(x-{a})", "1/(x-{a})", lambda a, x: x > a),
    ("1/(x-{a})", "-1/(x-{a})^2", lambda a, x: x != a),
    ("sqrt({a}-x)", "-1/(2*sqrt({a}-x))", lambda a, x: x < a),
    ("ln({a}-x)", "1/(x-{a})", lambda a, x: x < a),
)
# a typed hole in the answer, and where it is defined
_HOLE_FORMS = (
    ("{base} + 0/({g})", lambda v: v != 0),
    ("{base} + 0*ln({g})", lambda v: v > 0),
    ("{base} + 0*sqrt({g})", lambda v: v >= 0),
)
_HOLE_G = (("x-{a}", lambda a, x: x - a), ("{a}-x", lambda a, x: a - x), ("x^2-{a}", lambda a, x: x * x - a))


class SentenceAgreesWithReceiptTests(unittest.TestCase):
    """Every domain a sentence states is compared with the receipt and with an independent oracle: any mismatch fails."""

    def test_a_stated_domain_of_a_derivative_is_where_it_and_the_answer_exist(self):
        import re

        for template, answer_template, oracle in _DERIVATIVE_DOMAINS:
            for a in range(1, 7):
                problem, answer = template.format(a=a), answer_template.format(a=a)
                with self.subTest(problem=problem, answer=answer):
                    result = _door("derivative", problem, answer)
                    self.assertEqual(result["data"]["verdict"], "CALCULUS_TRUE", result)
                    sentence = result["data"]["answer_sentence"]
                    match = re.search(r"wherever it is defined \(([^)]*)\)", sentence)
                    self.assertIsNotNone(match, sentence)
                    _stated_set_matches(self, [match.group(1)], lambda x: oracle(a, x), sentence)
                    # the same clause in a false verdict, so a wrong answer is not told a wrong domain
                    wrong = _door("derivative", problem, f"({answer}) + 1")
                    self.assertEqual(wrong["data"]["verdict"], "CALCULUS_FALSE", wrong)
                    match = re.search(r"wherever it is defined \(([^)]*)\)", wrong["data"]["answer_sentence"])
                    self.assertIsNotNone(match, wrong["data"]["answer_sentence"])
                    _stated_set_matches(self, [match.group(1)], lambda x: oracle(a, x), wrong["data"]["answer_sentence"])

    def test_the_endpoint_of_a_square_root_derivative_is_not_in_the_stated_domain(self):
        result = _door("derivative", "sqrt(x-1)", "1/(2*sqrt(x-1))")
        sentence = result["data"]["answer_sentence"]
        self.assertFalse(_statement_holds("x > 1", Fraction(1)))
        self.assertIn("x > 1", sentence)
        self.assertNotIn("≥", sentence)

    def test_a_restricted_verdict_states_what_the_receipt_holds_and_what_the_oracle_says(self):
        for kind, problem, base in (("derivative", "x^2", "2*x"), ("antiderivative", "1", "x")):
            for form, predicate in _HOLE_FORMS:
                for g_template, g_value in _HOLE_G:
                    for a in (2, 3, 5):
                        g = g_template.format(a=a)
                        answer = form.format(base=base, g=g)
                        with self.subTest(kind=kind, answer=answer):
                            result = _door(kind, problem, answer)
                            if form.startswith("{base} + 0/(") and g_template.startswith("x^2"):
                                # the divisor is 0 only at an irrational point: no witness the checker can name, so no verdict
                                self.assertEqual(result["code"], "CALCULUS_DOMAIN_UNDECIDED", result)
                                continue
                            self.assertEqual(result["data"]["verdict"], "CALCULUS_TRUE_ON_SMALLER_DOMAIN", result)
                            details = result["data"]["receipt"]["details"]
                            restriction = details["restriction"]
                            self.assertIn(", ".join(restriction) + " only", result["data"]["answer_sentence"])
                            _stated_set_matches(self, restriction, lambda x: predicate(g_value(a, x)), answer)
                            # a witness is named in the receipt and the sentence, and the oracle confirms the answer has no value there
                            self.assertTrue(details["witness"])
                            for point in details["witness"]:
                                self.assertFalse(predicate(g_value(a, Fraction(point))), (answer, point))
                                self.assertIn(f"x = {point}", result["data"]["answer_sentence"])

    def test_an_exact_result_in_a_false_antiderivative_holds_on_the_whole_claim(self):
        # ln(abs(x)) is an antiderivative of 1/x for every x except 0, the whole domain of 1/x
        for answer in ("2*ln(x)", "2*ln(abs(x))", "ln(abs(x)) + x"):
            with self.subTest(answer=answer):
                result = _door("antiderivative", "1/x", answer)
                self.assertEqual(result["data"]["verdict"], "CALCULUS_FALSE", result)
                self.assertIn("exact result is ln(abs(x)), not", result["data"]["answer_sentence"])

    def test_abs_is_read_inside_ln_and_declined_elsewhere(self):
        for kind, problem, answer, verdict in (
            ("antiderivative", "1/x", "ln(abs(x))", "CALCULUS_TRUE"),
            ("antiderivative", "1/x", "ln(abs(x)) + 3", "CALCULUS_TRUE"),
            ("derivative", "ln(abs(x-1))", "1/(x-1)", "CALCULUS_TRUE"),
            ("antiderivative", "1/x", "ln(x)", "CALCULUS_TRUE_ON_SMALLER_DOMAIN"),
        ):
            with self.subTest(problem=problem, answer=answer):
                result = _door(kind, problem, answer)
                self.assertEqual(result["data"]["verdict"], verdict, result)
                self.assertTrue(_replays(result))
        for problem, answer in (("1/x", "abs(x)"), ("abs(x)", "x"), ("1/x", "ln(abs(abs(x)))")):
            with self.subTest(problem=problem, answer=answer):
                self.assertTrue(_door("antiderivative", problem, answer).get("refused"))
        # the point where abs(x) is 0 is not in the domain
        self.assertEqual(_door("definite_integral", "0*ln(abs(x)); a=-1; b=2", "0")["code"], "CALCULUS_DOMAIN_UNDEFINED")
        self.assertEqual(_classify(_door("definite_integral", "0*ln(abs(x)); a=1; b=2", "0")), "TRUE")

    def test_a_restricted_verdict_recommends_nothing_the_door_refuses(self):
        import re

        result = _door("antiderivative", "1/x", "ln(x)")
        sentence = result["data"]["answer_sentence"]
        self.assertEqual(result["data"]["verdict"], "CALCULUS_TRUE_ON_SMALLER_DOMAIN", result)
        self.assertIn("x > 0 only", sentence)
        self.assertIn("it has no value at x = ", sentence)
        for suggestion in re.findall(r"(?:ln|abs)\(abs\([^)]*\)\)", sentence):
            self.assertFalse(_door("antiderivative", "1/x", suggestion).get("refused"), suggestion)


class RestrictedVerdictNeedsProofTests(unittest.TestCase):
    """A restricted verdict is issued only with a point of the claim's domain where the answer is undefined."""

    def test_an_answer_defined_everywhere_the_claim_is_gets_true(self):
        for kind, problem, answer in (
            ("derivative", "x^2", "2*x+0*sqrt(x^2)"),
            ("derivative", "x^2", "2*x+0*sqrt(x^2+1)"),
            ("derivative", "x^2", "2*x+0/(x^2+1)"),
            ("antiderivative", "1/x", "ln(x^2)/2"),
            ("antiderivative", "1/x", "ln(abs(x))+0*ln(x^2)"),
            ("antiderivative", "1/x", "ln(abs(x))+0*ln(x^4)"),
            ("antiderivative", "1", "x+0*ln(x^2+1)"),
        ):
            with self.subTest(problem=problem, answer=answer):
                result = _door(kind, problem, answer)
                self.assertEqual(result["data"]["verdict"], "CALCULUS_TRUE", result)
                self.assertTrue(_replays(result))

    def test_a_restricted_verdict_names_a_witness_and_the_simplest_exact_set(self):
        for kind, problem, answer, excluded in (
            ("derivative", "x^2", "2*x+0/x", ["x ≠ 0"]),
            ("antiderivative", "1", "x+0*ln(x^2)", ["x ≠ 0"]),
            ("antiderivative", "1/x", "ln(x)", ["x > 0"]),
            ("derivative", "x^2", "2*x+0/(x-3)", ["x ≠ 3"]),
        ):
            with self.subTest(answer=answer):
                result = _door(kind, problem, answer)
                self.assertEqual(result["data"]["verdict"], "CALCULUS_TRUE_ON_SMALLER_DOMAIN", result)
                details = result["data"]["receipt"]["details"]
                self.assertEqual(details["restriction"], excluded)
                # the witness is a point the claim is defined at and the stated set leaves out
                for point in details["witness"]:
                    self.assertFalse(_all_hold(excluded, Fraction(point)), (answer, point))
                    self.assertIn(f"x = {point}", result["data"]["answer_sentence"])
                self.assertTrue(_replays(result))

    def test_no_witness_means_no_verdict(self):
        # the divisor is 0 only at an irrational point of the claim's domain: unproved, so declined
        result = _door("antiderivative", "1", "x+0/(x^2-2)")
        self.assertEqual(result["code"], "CALCULUS_DOMAIN_UNDECIDED", result)
        self.assertIn("could not settle exactly where x^2-2 equals 0, so the answer's domain is not decided", result["why"])
        self.assertNotIn("is defined. So", result["why"])
        # the same message from the derivative path
        other = _door("derivative", "x^2", "2*x+0/(x^2-3)")
        self.assertIn("could not settle exactly where x^2-3 equals 0, so the answer's domain is not decided", other["why"])

    def test_no_sentence_prints_an_absolute_value_bar(self):
        for kind, problem, answer in (
            ("antiderivative", "1/x", "ln(abs(x))"), ("antiderivative", "1/x", "ln(x)"), ("antiderivative", "1/x", "2*ln(x)"),
            ("derivative", "ln(abs(x))", "1/x"), ("tangent_line", "0*ln(abs(x)); at=0", "0"), ("limit", "0*ln(abs(x-1)); at=1", "0"),
            ("derivative", "x^2", "2*x+0*ln(abs(x))"),
        ):
            with self.subTest(problem=problem, answer=answer):
                result = _door(kind, problem, answer)
                text = str(result)
                self.assertNotIn("|", text)
        for kind, problem, answer in (("antiderivative", "1/x", "|x|"), ("antiderivative", "1/x", "ln(|x|)")):
            self.assertTrue(_door(kind, problem, answer).get("refused"), answer)

    def test_a_forged_witness_or_restriction_is_not_verified(self):
        import copy

        result = _door("derivative", "x^2", "2*x+0/x")
        for field, value in (("witness", ["7"]), ("restriction", ["x ≠ 1"])):
            receipt = copy.deepcopy(result["data"]["receipt"])
            receipt["details"][field] = value
            with self.assertRaises(projection.ConnectRefusal):
                catalog.replay(receipt)


class EndpointTests(unittest.TestCase):
    """At an endpoint of the domain a limit exists from one side only, and a tangent line does not exist."""

    def test_a_limit_at_an_endpoint_is_true_only_as_a_named_one_sided_limit(self):
        for problem, side, below in (
            ("0*sqrt(x); at=0", "right", True),
            ("0*sqrt(-x); at=0", "left", False),
            ("0*ln(sqrt(x)-sqrt(2)); at=2", "right", True),
            ("0*ln(x^2-1); at=1", "right", True),
            ("0*sqrt(x-1)*sqrt(3-x); at=3", "left", False),
        ):
            with self.subTest(problem=problem):
                result = _door("limit", problem, "0")
                self.assertEqual(result["data"]["verdict"], "CALCULUS_TRUE", result)
                self.assertEqual(result["data"]["receipt"]["details"]["side"], side)
                sentence = result["data"]["answer_sentence"]
                self.assertIn(f"limit from the {side} only", sentence)
                self.assertIn("just below" if below else "just above", sentence)
                self.assertTrue(_replays(result))
                wrong = _door("limit", problem, "1")
                self.assertEqual(wrong["data"]["verdict"], "CALCULUS_FALSE", wrong)
                self.assertIn(f"limit from the {side} is 0", wrong["data"]["answer_sentence"])

    def test_the_sentence_agrees_with_the_receipt_field_and_the_oracle(self):
        import re

        for a in range(1, 6):
            for template, side_for in (("0*sqrt(x-{a})", "right"), ("0*sqrt({a}-x)", "left"), ("0*ln(x-{a})", "right")):
                problem = template.format(a=a) + f"; at={a}"
                with self.subTest(problem=problem):
                    result = _door("limit", problem, "0")
                    receipt = result["data"]["receipt"]
                    sentence = result["data"]["answer_sentence"]
                    self.assertEqual(receipt["details"]["side"], side_for)
                    self.assertEqual(re.search(r"limit from the (right|left) only", sentence).group(1), receipt["details"]["side"])
                    # the oracle: the function has values just on the named side and none on the other
                    values = lambda x: (x - a >= 0) if "x-{a}" in template else (a - x >= 0)
                    near = Fraction(1, 1000) if side_for == "right" else Fraction(-1, 1000)
                    self.assertTrue(values(a + near))
                    self.assertFalse(values(a - near))
                    self.assertIn("just below" if side_for == "right" else "just above", sentence)

    def test_a_forged_side_is_not_verified(self):
        import copy

        result = _door("limit", "0*sqrt(x); at=0", "0")
        receipt = copy.deepcopy(result["data"]["receipt"])
        receipt["details"]["side"] = "left"
        with self.assertRaises(projection.ConnectRefusal):
            catalog.replay(receipt)
        receipt = copy.deepcopy(result["data"]["receipt"])
        del receipt["details"]["side"]
        with self.assertRaises(projection.ConnectRefusal):
            catalog.replay(receipt)

    def test_an_isolated_point_or_an_unproved_side_gives_no_limit(self):
        for problem in ("0*sqrt(x)*sqrt(-x); at=0", "0*ln(sin(x^2)); at=0"):
            with self.subTest(problem=problem):
                result = _door("limit", problem, "0")
                self.assertTrue(result.get("refused"), result)
                self.assertNotIn("limit from the", str(result))

    def test_a_two_sided_limit_is_unchanged_and_names_no_side(self):
        for problem in ("0*sqrt(x); at=1", "(x^2-1)/(x-1); at=1", "0/x; at=2"):
            with self.subTest(problem=problem):
                result = _door("limit", problem, "0" if problem[0] == "0" else "2")
                self.assertEqual(result["data"]["verdict"], "CALCULUS_TRUE", result)
                self.assertNotIn("side", result["data"]["receipt"]["details"])

    def test_a_tangent_at_an_endpoint_is_declined_with_the_true_reason(self):
        for problem in ("0*sqrt(x); at=0", "0*sqrt(-x); at=0", "0*sqrt(x-3); at=3"):
            with self.subTest(problem=problem):
                result = _door("tangent_line", problem, "0")
                self.assertEqual(result["code"], "CALCULUS_DOMAIN_UNDEFINED", result)
                self.assertIn("is an endpoint of the domain; a tangent line needs the function defined on both sides", result["why"])
        # inside the domain it is unchanged
        self.assertEqual(_door("tangent_line", "0*sqrt(x); at=1", "0")["data"]["verdict"], "CALCULUS_TRUE")

    def test_an_old_endpoint_tangent_receipt_replays_as_superseded(self):
        import copy
        import hashlib
        import json

        core = {
            "schema": "mathcase.calculus_structured/1", "case_id": None, "kind": "tangent_line",
            "problem": "0*sqrt(x); at=0", "answer": "0", "verdict": "CALCULUS_TRUE", "computed": "0",
            "details": {}, "scope": None, "limits": {},
        }
        live = _door("tangent_line", "0*sqrt(x); at=1", "0")["data"]["receipt"]
        for key in ("schema", "case_id", "scope", "limits"):
            core[key] = live[key]
        packet = {**core, "receipt_sha256": hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()}
        with self.assertRaises(projection.ConnectRefusal) as caught:
            catalog.replay(copy.deepcopy(packet))
        self.assertEqual(caught.exception.code, "RECEIPT_SUPERSEDED")


class StatedReasonIsARecordedConditionTests(unittest.TestCase):
    """A reason in an undefined-point sentence names a condition the engine recorded for that expression."""

    CASES = (
        ("tangent_line", "0/x; at=0", "it divides by x, which is 0 there"),
        ("tangent_line", "0*ln(abs(x)); at=0", "ln needs a positive number, and abs(x) is 0 there"),
        ("tangent_line", "0*ln(x); at=0", "ln needs a positive number, and x is not positive there"),
        ("tangent_line", "0*sqrt(x-1); at=0", "sqrt needs a number that is zero or more, and x-1 is negative there"),
        ("limit", "0*ln(abs(x-2)); at=2", None),
    )

    def test_the_stated_reason_is_one_of_the_recorded_conditions(self):
        import re
        from mathcase.connect import calculus_structured as engine

        for kind, problem, expected in self.CASES:
            if expected is None:
                continue
            with self.subTest(problem=problem):
                result = _door(kind, problem, "0")
                self.assertEqual(result["code"], "CALCULUS_DOMAIN_UNDEFINED", result)
                reason = re.search(r"\(([^()]*(?:\([^()]*\)[^()]*)*)\)\.?$", result["why"]).group(1)
                self.assertEqual(reason, expected)
                expression = problem.split(";")[0]
                _parsed, atoms = engine._parse_domain(expression)
                kinds = {"it divides by": "ne0", "ln needs": None, "sqrt needs": "nonneg"}
                named = [atom for atom in atoms if atom[2] in reason or engine._format(atom[1]) in reason]
                self.assertTrue(named, (reason, atoms))
                if reason.startswith("ln needs a positive number, and abs("):
                    self.assertTrue(any(a[0] == "ne0" and a[2].startswith("abs(") for a in atoms))
                elif reason.startswith("ln needs"):
                    self.assertTrue(any(a[0] == "pos" for a in atoms))
                elif reason.startswith("sqrt"):
                    self.assertTrue(any(a[0] == "nonneg" for a in atoms))
                else:
                    self.assertTrue(any(a[0] == "ne0" and not a[2].startswith("abs(") for a in atoms))

    def test_an_abs_point_is_never_said_to_divide(self):
        for kind in ("tangent_line", "limit"):
            result = _door(kind, "0*ln(abs(x)); at=0" if kind == "tangent_line" else "0*ln(abs(x-1)); at=1", "0")
            text = str(result)
            self.assertNotIn("divides", text)


if __name__ == "__main__":
    unittest.main()
