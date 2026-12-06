"""Generated exact controls for the finite sequences and series rung."""

from __future__ import annotations

import copy
import json
import unittest
from fractions import Fraction

from mathcase.connect import catalog, fraction_server, projection


def _json(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _text(value: Fraction | int) -> str:
    value = Fraction(value)
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _oracle(kind: str, first: Fraction, multiplier: Fraction, increment: Fraction, count: int) -> Fraction:
    current = first
    if kind == "recurrence_term":
        for _ in range(count):
            current = multiplier * current + increment
        return current
    total = Fraction(0)
    for _ in range(count):
        total += current
        current = multiplier * current + increment
    return total


def _check(kind: str, problem: dict[str, str], expected: Fraction, wrong: Fraction) -> tuple[dict, dict]:
    correct = fraction_server.mathcase_check_math(kind, "; ".join(f"{key}={value}" for key, value in problem.items()), _text(expected))
    if correct.get("refused"):
        raise AssertionError(correct)
    correct_data = correct["data"]
    if correct_data["verdict"] != "SEQUENCE_TRUE":
        raise AssertionError(correct_data)
    if catalog.replay(correct_data["receipt"])["data"]["verdict"] != "RECEIPT_VERIFIED":
        raise AssertionError(correct_data)

    false = fraction_server.mathcase_check_math(kind, "; ".join(f"{key}={value}" for key, value in problem.items()), _text(wrong))
    if false.get("refused"):
        raise AssertionError(false)
    false_data = false["data"]
    if false_data["verdict"] != "SEQUENCE_FALSE":
        raise AssertionError(false_data)
    if catalog.replay(false_data["receipt"])["data"]["verdict"] != "RECEIPT_VERIFIED":
        raise AssertionError(false_data)
    return correct_data, false_data


class SequencesSeriesTests(unittest.TestCase):
    def test_examples_replay_and_forgery(self):
        examples = (
            ("recurrence_term", {"first": "2", "multiplier": "3", "increment": "1", "index": "4"}, Fraction(202)),
            ("recurrence_sum", {"first": "1", "multiplier": "2", "increment": "0", "terms": "5"}, Fraction(31)),
            ("recurrence_term", {"first": "1/2", "multiplier": "-1", "increment": "3/2", "index": "3"}, Fraction(1)),
            ("recurrence_sum", {"first": "-2", "multiplier": "1", "increment": "1/2", "terms": "4"}, Fraction(-5)),
            ("recurrence_sum", {"first": "9", "multiplier": "0", "increment": "4", "terms": "0"}, Fraction(0)),
        )
        for kind, problem, expected in examples:
            with self.subTest(kind=kind, problem=problem):
                correct, _ = _check(kind, problem, expected, expected + 1)
                forged = copy.deepcopy(correct["receipt"])
                forged["answer"] = _text(expected + 1)
                with self.assertRaises(projection.ConnectRefusal):
                    catalog.replay(forged)

    def test_generated_200_true_and_false_cases_per_kind_with_fraction_oracle(self):
        counts = {"recurrence_term": 0, "recurrence_sum": 0}
        for index in range(200):
            first = Fraction(-3 + index % 7, 1 + index % 3)
            multiplier = Fraction((-1, 0, 1, 2)[index % 4])
            increment = Fraction(-2 + index % 5, 1 + index % 2)
            for kind in counts:
                count = index % 12
                key = "index" if kind == "recurrence_term" else "terms"
                problem = {
                    "first": _text(first),
                    "multiplier": _text(multiplier),
                    "increment": _text(increment),
                    key: str(count),
                }
                expected = _oracle(kind, first, multiplier, increment, count)
                correct, false = _check(kind, problem, expected, expected + Fraction(1, 7))
                self.assertEqual(correct["receipt"]["result"]["expected"], _text(expected))
                self.assertEqual(false["receipt"]["result"]["claimed"], _text(expected + Fraction(1, 7)))
                counts[kind] += 1
        self.assertEqual(counts, {"recurrence_term": 200, "recurrence_sum": 200})

    def test_changed_inputs_and_forged_schema_are_refused(self):
        result = fraction_server.mathcase_check_math(
            "recurrence_sum",
            "first=1; multiplier=2; increment=0; terms=5",
            "31",
        )
        packet = result["data"]["receipt"]
        changed = copy.deepcopy(packet)
        changed["problem"] = "first=1; multiplier=2; increment=0; terms=6"
        with self.assertRaises(projection.ConnectRefusal):
            catalog.replay(changed)
        with self.assertRaises(projection.ConnectRefusal):
            catalog.replay({"schema": "mathcase-unknown-v1"})

    def test_boundaries_decline_without_partial_results(self):
        cases = (
            ("recurrence_term", "first=1; multiplier=2; increment=0; index=1001", "1"),
            ("recurrence_sum", "first=1; multiplier=2; increment=0; terms=1001", "1"),
            ("recurrence_term", "first=1; multiplier=2; increment=0", "1"),
            ("recurrence_sum", "first=1; multiplier=2; increment=0; terms=-1", "1"),
            ("recurrence_term", "first=1; multiplier=2; increment=0; index=1; extra=2", "3"),
            ("recurrence_sum", "first=1/0; multiplier=2; increment=0; terms=2", "1"),
            ("recurrence_term", "first=1; multiplier=2; increment=0; index=one", "3"),
        )
        for kind, problem, answer in cases:
            with self.subTest(kind=kind, problem=problem):
                result = fraction_server.mathcase_check_math(kind, problem, answer)
                self.assertTrue(result.get("refused"), result)
                self.assertTrue(result["code"].startswith("SEQUENCE_"), result)


if __name__ == "__main__":
    unittest.main()
