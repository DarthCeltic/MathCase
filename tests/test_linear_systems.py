from __future__ import annotations

import copy
import json
import unittest
from fractions import Fraction

from mathcase.connect import catalog, fraction_server


def _call(problem: dict, answer: dict) -> dict:
    return fraction_server.mathcase_check_math("linear_systems", json.dumps(problem), json.dumps(answer))["data"]


def _fmt(value: Fraction | int) -> str:
    value = Fraction(value)
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _rhs(matrix: list[list[int]], values: list[Fraction]) -> list[str]:
    return [_fmt(sum(Fraction(coefficient) * value for coefficient, value in zip(row, values))) for row in matrix]


class LinearSystemsTests(unittest.TestCase):
    def test_examples_replay_and_forgery(self):
        cases = [
            ({"matrix": [[2, 1], [1, -1]], "rhs": [5, 1], "variables": ["x", "y"]}, {"x": "2", "y": "1"}),
            ({"matrix": [[3, 1, 0], [0, 2, 1], [1, 0, 2]], "rhs": [5, 7, 7], "variables": ["x", "y", "z"]}, {"x": "1", "y": "2", "z": "3"}),
        ]
        for problem, answer in cases:
            with self.subTest(problem=problem):
                data = _call(problem, answer)
                self.assertEqual(data["verdict"], "LINEAR_SYSTEM_TRUE")
                self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
                forged = copy.deepcopy(data["receipt"])
                forged["claimed"][next(iter(forged["claimed"]))] = "999"
                with self.assertRaises(Exception):
                    catalog.replay(forged)

    def test_generated_200_true_and_false_cases_for_2x2_and_3x3(self):
        for dimension in (2, 3):
            for index in range(200):
                if dimension == 2:
                    matrix = [[2 + index % 3, 1], [1, 3 + index % 2]]
                else:
                    matrix = [[3 + index % 2, 1, 0], [0, 2 + index % 3, 1], [1, 0, 2 + index % 2]]
                values = [Fraction(index + offset, (index % 4) + 1) for offset in range(1, dimension + 1)]
                problem = {"matrix": matrix, "rhs": _rhs(matrix, values), "variables": [f"x{n + 1}" for n in range(dimension)]}
                answer = {f"x{n + 1}": _fmt(value) for n, value in enumerate(values)}
                data = _call(problem, answer)
                self.assertEqual(data["verdict"], "LINEAR_SYSTEM_TRUE")
                self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
                changed = dict(answer)
                changed["x1"] = _fmt(values[0] + 1)
                false_data = _call(problem, changed)
                self.assertEqual(false_data["verdict"], "LINEAR_SYSTEM_FALSE")
                forged = copy.deepcopy(data["receipt"])
                forged["rhs"]=[]
                with self.assertRaises(Exception):
                    catalog.replay(forged)

    def test_singular_malformed_and_outside_boundaries_decline(self):
        for problem in (
            {"matrix": [[1, 2], [2, 4]], "rhs": [3, 6]},
            {"matrix": [[1, 2], [2, 4]], "rhs": [3, 7]},
            {"matrix": [[1, 2, 3], [4, 5, 6]], "rhs": [1, 2]},
            {"matrix": [[1.5, 0], [0, 1]], "rhs": [1, 1]},
        ):
            result = fraction_server.mathcase_check_math("linear_systems", json.dumps(problem), json.dumps({"x1": "1", "x2": "1"}))
            self.assertTrue(result["refused"])
            self.assertTrue(result["code"].startswith("LINEAR_SYSTEM_"))


if __name__ == "__main__":
    unittest.main()
