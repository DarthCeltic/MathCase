"""Independent generated controls for the Rung 2 exact algebra door."""

from __future__ import annotations

import copy
import unittest
from fractions import Fraction

from mathcase.connect import algebra, catalog, fraction_server


def _call(kind: str, problem: str, answer: str) -> dict:
    return fraction_server.mathcase_check_math(kind, problem, answer)["data"]


class AlgebraRungTests(unittest.TestCase):
    def test_roots_replay_and_changed_claim(self):
        data = _call("roots", "x^2 - 5*x + 6", "2, 3")
        self.assertEqual(data["verdict"], "ALGEBRA_TRUE")
        self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
        changed = copy.deepcopy(data["receipt"])
        changed["answer"] = "2, 4"
        with self.assertRaises(Exception):
            catalog.replay(changed)

    def test_factorization_system_and_inequality_examples(self):
        cases = [
            ("factorization", "x^2 - 5*x + 6", "(x - 2)*(x - 3)"),
            ("linear_system", "x+y=5; x-y=1", "x=3; y=2"),
            ("inequality", "2*x+3 < 11", "x < 4"),
        ]
        for kind, problem, answer in cases:
            with self.subTest(kind=kind):
                data = _call(kind, problem, answer)
                self.assertEqual(data["verdict"], "ALGEBRA_TRUE")
                self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
                forged = copy.deepcopy(data["receipt"])
                forged["verdict"] = "ALGEBRA_FALSE"
                with self.assertRaises(Exception):
                    catalog.replay(forged)

    def test_unsupported_algebra_is_a_named_refusal(self):
        for kind, problem, answer in [
            ("roots", "x^2 - 2", "-1, 1"),
            ("linear_system", "x+y=5; 2*x+2*y=10", "x=3; y=2"),
            ("inequality", "x^2 < 4", "x < 2"),
        ]:
            with self.subTest(kind=kind):
                result = fraction_server.mathcase_check_math(kind, problem, answer)
                self.assertTrue(result["refused"])
                self.assertTrue(result["code"].startswith("ALGEBRA_"))

    def test_generated_roots_against_fraction_oracle(self):
        for index in range(200):
            left = Fraction(index % 19 - 9, (index % 5) + 1)
            right = Fraction((index * 3) % 17 - 8, (index % 7) + 1)
            if left == right:
                right += 1
            # The independent oracle is the construction itself: the claimed
            # roots are the exact factors used to make the polynomial.
            a = left + right
            b = left * right
            problem = f"x^2 - {_fmt(a)}*x + {_fmt(b)}"
            answer = f"{_fmt(left)}, {_fmt(right)}"
            data = _call("roots", problem, answer)
            self.assertEqual(data["verdict"], "ALGEBRA_TRUE")
            wrong = right + 1
            if wrong == left:
                wrong += 1
            false = _call("roots", problem, f"{_fmt(left)}, {_fmt(wrong)}")
            self.assertEqual(false["verdict"], "ALGEBRA_FALSE")

    def test_generated_factorizations_against_fraction_oracle(self):
        for index in range(220):
            a = index % 37 + 2
            b = (index * 5) % 31 + 2
            problem = str(a * b)
            answer = f"{a}*{b}"
            data = _call("factorization", problem, answer)
            self.assertEqual(data["verdict"], "ALGEBRA_TRUE")
            false = _call("factorization", problem, f"{a}*{b + 1}")
            self.assertEqual(false["verdict"], "ALGEBRA_FALSE")

    def test_generated_linear_systems_against_fraction_oracle(self):
        for index in range(200):
            x = Fraction(index % 23 - 11, (index % 4) + 1)
            y = Fraction((index * 7) % 29 - 14, (index % 3) + 1)
            problem = f"x+y={_fmt(x + y)}; x-y={_fmt(x - y)}"
            data = _call("linear_system", problem, f"x={_fmt(x)}; y={_fmt(y)}")
            self.assertEqual(data["verdict"], "ALGEBRA_TRUE")
            false = _call("linear_system", problem, f"x={_fmt(x + 1)}; y={_fmt(y)}")
            self.assertEqual(false["verdict"], "ALGEBRA_FALSE")

    def test_generated_inequalities_against_fraction_oracle(self):
        operators = ["<", "<=", ">", ">="]
        for index in range(220):
            coefficient = Fraction((index % 9) + 1, (index % 4) + 1)
            bound = Fraction(index % 17 - 8, (index % 5) + 1)
            constant = Fraction(index % 13 - 6, 2)
            threshold = coefficient * bound + constant
            operator = operators[index % len(operators)]
            problem = f"{_fmt(coefficient)}*x+{_fmt(constant)} {operator} {_fmt(threshold)}"
            answer = f"x {operator} {_fmt(bound)}"
            data = _call("inequality", problem, answer)
            self.assertEqual(data["verdict"], "ALGEBRA_TRUE")
            flipped = {"<": ">=", "<=": ">", ">": "<=", ">=": "<"}[operator]
            false = _call("inequality", problem, f"x {flipped} {_fmt(bound)}")
            self.assertEqual(false["verdict"], "ALGEBRA_FALSE")


def _fmt(value: Fraction | int) -> str:
    value = Fraction(value)
    return str(value.numerator) if value.denominator == 1 else f"({value.numerator}/{value.denominator})"


if __name__ == "__main__":
    unittest.main()
