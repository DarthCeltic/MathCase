"""Independent generated controls for the exact calculus door."""

from __future__ import annotations

import random
import math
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
        self.assertEqual(replayed["issued_verdict"], "CALCULUS_TRUE")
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


if __name__ == "__main__":
    unittest.main()
