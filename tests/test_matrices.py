"""Independent generated controls for the exact rational matrix door."""

from __future__ import annotations

import json
import random
import unittest
from fractions import Fraction

from mathcase.connect import catalog, fraction_server


def _matrix_text(matrix: list[list[int | str]]) -> str:
    return json.dumps(matrix, separators=(",", ":"))


def _problem_text(value: object) -> str:
    return json.dumps(value, separators=(",", ":"))


class MatrixStructuredTests(unittest.TestCase):
    def _check(self, kind: str, problem: str, answer: str, wrong: str) -> None:
        result = fraction_server.mathcase_check_math(kind, problem, answer)
        self.assertEqual(result["data"]["verdict"], "MATRIX_TRUE")
        receipt = result["data"]["receipt"]
        self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
        forged = dict(receipt)
        forged["answer"] = wrong
        with self.assertRaises(Exception):
            catalog.replay(forged)
        false = fraction_server.mathcase_check_math(kind, problem, wrong)
        self.assertEqual(false["data"]["verdict"], "MATRIX_FALSE")

    def _refused(self, kind: str, problem: str, answer: str) -> None:
        result = fraction_server.mathcase_check_math(kind, problem, answer)
        self.assertIn("code", result)
        self.assertNotEqual(result.get("code"), "MATRIX_TRUE")

    def test_examples_and_refusal_boundaries(self):
        self._check("matrix_sum", _problem_text({"A": [[1, 2], [3, 4]], "B": [[5, 6], [7, 8]]}), "[[6,8],[10,12]]", "[[6,8],[10,13]]")
        self._check("matrix_product", _problem_text({"A": [[1, 2], [3, 4]], "B": [[2, 0], [1, 2]]}), "[[4,4],[10,8]]", "[[4,4],[10,9]]")
        self._check("determinant", "[[1,2],[3,4]]", "-2", "-1")
        self._check("matrix_inverse", "[[1,2],[3,4]]", "[[-2,1],[\"3/2\",\"-1/2\"]]", "[[-2,1],[\"3/2\",\"1/2\"]]")
        self._check("linear_solve", _problem_text({"A": [[2, 0], [0, 3]], "b": [4, 9]}), "[2,3]", "[2,4]")
        self._check("matrix_rank", "[[1,2],[2,4]]", "1", "2")
        self._check("eigenpair", "[[2,0],[0,3]]", _problem_text({"value": 2, "vector": [1, 0]}), _problem_text({"value": 3, "vector": [1, 0]}))
        for kind, problem, answer in (
            ("matrix_product", _problem_text({"A": [[1, 2]], "B": [[1, 2]]}), "[[5]]"),
            ("matrix_inverse", "[[1,2],[2,4]]", "[[1,0],[0,1]]"),
            ("linear_solve", _problem_text({"A": [[1, 2], [2, 4]], "b": [1, 2]}), "[1,0]"),
            ("eigenpair", "[[1,0],[0,1]]", _problem_text({"value": 1, "vector": [0, 0]})),
        ):
            with self.subTest(kind=kind):
                self._refused(kind, problem, answer)
        self._refused("determinant", "[[1, 2.0], [3, 4]]", "-2")

    def test_generated_200_true_and_false_cases_per_kind(self):
        rng = random.Random(20261208)
        counts = {kind: 0 for kind in ("matrix_sum", "matrix_product", "determinant", "matrix_inverse", "linear_solve", "matrix_rank", "eigenpair")}
        for _ in range(200):
            a = [[rng.randint(-4, 4), rng.randint(-4, 4)], [rng.randint(-4, 4), rng.randint(-4, 4)]]
            b = [[rng.randint(-4, 4), rng.randint(-4, 4)], [rng.randint(-4, 4), rng.randint(-4, 4)]]
            sum_value = [[a[row][column] + b[row][column] for column in range(2)] for row in range(2)]
            self._check("matrix_sum", _problem_text({"A": a, "B": b}), _matrix_text(sum_value), _matrix_text([[sum_value[0][0] + 1, sum_value[0][1]], sum_value[1]]))
            counts["matrix_sum"] += 1

            product_value = [[sum(a[row][k] * b[k][column] for k in range(2)) for column in range(2)] for row in range(2)]
            self._check("matrix_product", _problem_text({"A": a, "B": b}), _matrix_text(product_value), _matrix_text([[product_value[0][0] + 1, product_value[0][1]], product_value[1]]))
            counts["matrix_product"] += 1

            determinant = a[0][0] * a[1][1] - a[0][1] * a[1][0]
            self._check("determinant", _matrix_text(a), str(determinant), str(determinant + 1))
            counts["determinant"] += 1

            invertible = [[1 + (_ % 3), 1], [1, 2 + (_ % 3)]]
            determinant = invertible[0][0] * invertible[1][1] - 1
            inverse = [[invertible[1][1], -1], [-1, invertible[0][0]]]
            inverse_values = [[Fraction(value, determinant) for value in row] for row in inverse]
            inverse_text = _matrix_text([[value.numerator if value.denominator == 1 else f"{value.numerator}/{value.denominator}" for value in row] for row in inverse_values])
            self._check("matrix_inverse", _matrix_text(invertible), inverse_text, _matrix_text([[1, 0], [0, 1]]))
            counts["matrix_inverse"] += 1

            system = [[2 + (_ % 2), 1], [1, 3 + (_ % 2)]]
            vector = [3, 4]
            det = system[0][0] * system[1][1] - 1
            solution = [Fraction(vector[0] * system[1][1] - vector[1], det), Fraction(system[0][0] * vector[1] - vector[0], det)]
            solution_text = _matrix_text([str(solution[0]) if solution[0].denominator != 1 else solution[0].numerator, str(solution[1]) if solution[1].denominator != 1 else solution[1].numerator])
            self._check("linear_solve", _problem_text({"A": system, "b": vector}), solution_text, _matrix_text([solution[0].numerator + 1, solution[1].numerator + 1]))
            counts["linear_solve"] += 1

            rank_matrix = [[1, 2], [2, 4]] if _ % 2 else [[1, 0], [0, 1]]
            rank = 1 if _ % 2 else 2
            self._check("matrix_rank", _matrix_text(rank_matrix), str(rank), str(rank + 1))
            counts["matrix_rank"] += 1

            diagonal = [[2 + (_ % 3), 0], [0, 3 + (_ % 3)]]
            eigenvalue = diagonal[0][0]
            eigen_problem = _matrix_text(diagonal)
            self._check("eigenpair", eigen_problem, _problem_text({"value": eigenvalue, "vector": [1, 0]}), _problem_text({"value": eigenvalue + 1, "vector": [1, 0]}))
            counts["eigenpair"] += 1
        self.assertTrue(all(value >= 200 for value in counts.values()), counts)

    def test_matrix_receipts_replay_and_changed_input_refuse(self):
        packet = fraction_server.mathcase_check_math("determinant", "[[1,2],[3,4]]", "-2")["data"]["receipt"]
        changed = dict(packet)
        changed["problem"] = "[[1,2],[3,5]]"
        with self.assertRaises(Exception):
            catalog.replay(changed)


if __name__ == "__main__":
    unittest.main()
