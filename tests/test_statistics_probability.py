"""Generated exact controls for descriptive statistics and binomial probability."""

from __future__ import annotations

import json
import random
import unittest
from fractions import Fraction
import math

from mathcase.connect import catalog, fraction_server


KINDS = ("mean", "median", "mode", "range", "variance")


def _text(value: object) -> str:
    return json.dumps(value, separators=(",", ":"))


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _stats(values: list[Fraction], kind: str):
    ordered = sorted(values)
    if kind == "mean":
        return sum(values, Fraction(0)) / len(values)
    if kind == "median":
        middle = len(ordered) // 2
        return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2
    if kind == "mode":
        counts = {value: values.count(value) for value in set(values)}
        maximum = max(counts.values())
        return sorted(value for value, count in counts.items() if count == maximum)
    if kind == "range":
        return ordered[-1] - ordered[0]
    mean = sum(values, Fraction(0)) / len(values)
    return sum((value - mean) ** 2 for value in values) / len(values)


class StatisticsProbabilityTests(unittest.TestCase):
    def _check(self, kind: str, problem: str, answer: str, wrong: str) -> None:
        result = fraction_server.mathcase_check_math(kind, problem, answer)
        self.assertEqual(result["data"]["verdict"], "STATISTICS_TRUE")
        receipt = result["data"]["receipt"]
        self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
        forged = dict(receipt)
        forged["answer"] = wrong
        with self.assertRaises(Exception):
            catalog.replay(forged)
        false = fraction_server.mathcase_check_math(kind, problem, wrong)
        self.assertEqual(false["data"]["verdict"], "STATISTICS_FALSE")

    def test_examples_and_refusal_boundaries(self):
        self._check("mean", _text([1, 2, 4]), "7/3", "3")
        self._check("median", _text([1, 2, 4, 8]), "3", "4")
        self._check("mode", _text([1, 2, 2, 3]), "[2]", "[1]")
        self._check("range", _text([-2, 1, 5]), "7", "8")
        self._check("variance", _text([1, 2, 3]), "2/3", "1")
        binomial = _text({"n": 3, "k": 2, "p": "1/2"})
        self._check("binomial_probability", binomial, "3/8", "1/2")
        for kind, problem, answer in (
            ("mean", "not json", "1"),
            ("median", _text([]), "1"),
            ("mode", _text([1, 2]), "1"),
            ("range", _text([1, "bad"]), "1"),
            ("variance", _text([1, 2]), "1/0"),
            ("binomial_probability", _text({"n": 3, "k": 4, "p": "1/2"}), "0"),
            ("binomial_probability", _text({"n": 3, "k": 2, "p": "3/2"}), "0"),
        ):
            with self.subTest(kind=kind, problem=problem):
                refused = fraction_server.mathcase_check_math(kind, problem, answer)
                self.assertIn("code", refused)

    def test_generated_200_true_and_false_cases_per_kind(self):
        rng = random.Random(20261209)
        counts = {kind: 0 for kind in (*KINDS, "binomial_probability")}
        for index in range(200):
            length = 3 + (index % 4)
            values = [Fraction(rng.randint(-20, 20), 1 + (index % 3)) for _ in range(length)]
            # Ensure mode has a deterministic non-tied maximum in every case.
            values[0] = Fraction(2)
            values[1] = Fraction(2)
            for kind in KINDS:
                expected = _stats(values, kind)
                answer = _text([_fraction_text(value) for value in expected]) if isinstance(expected, list) else _fraction_text(expected)
                if isinstance(expected, list):
                    wrong = _text([_fraction_text(expected[0] + 1)])
                else:
                    wrong = _fraction_text(expected + 1)
                self._check(kind, _text([_fraction_text(value) for value in values]), answer, wrong)
                counts[kind] += 1
            n = 4 + index % 8
            k = index % (n + 1)
            p = Fraction(1 + index % 4, 5)
            expected_probability = Fraction(math.comb(n, k)) * p**k * (1 - p) ** (n - k)
            problem = _text({"n": n, "k": k, "p": _fraction_text(p)})
            self._check("binomial_probability", problem, _fraction_text(expected_probability), _fraction_text(expected_probability + 1))
            counts["binomial_probability"] += 1
        self.assertTrue(all(value >= 200 for value in counts.values()), counts)

    def test_changed_input_and_forged_receipts_refuse(self):
        packet = fraction_server.mathcase_check_math("mean", _text([1, 2, 3]), "2")["data"]["receipt"]
        changed = dict(packet)
        changed["problem"] = _text([1, 2, 4])
        with self.assertRaises(Exception):
            catalog.replay(changed)
        forged = dict(packet)
        forged["computed"] = "99"
        with self.assertRaises(Exception):
            catalog.replay(forged)


if __name__ == "__main__":
    unittest.main()
