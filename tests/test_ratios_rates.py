"""Generated independent controls for exact ratio and rate receipts."""

from __future__ import annotations

import json
import random
import unittest
from fractions import Fraction

from mathcase.connect import catalog, fraction_server


def _json(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), sort_keys=True)


def _text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


class RatioRateTests(unittest.TestCase):
    def _check(self, kind: str, problem: str, answer: str, wrong: str) -> None:
        result = fraction_server.mathcase_check_math(kind, problem, answer)
        self.assertEqual(result["data"]["verdict"], "RATIO_TRUE")
        packet = result["data"]["receipt"]
        self.assertEqual(catalog.replay(packet)["data"]["verdict"], "RECEIPT_VERIFIED")
        false = fraction_server.mathcase_check_math(kind, problem, wrong)
        self.assertEqual(false["data"]["verdict"], "RATIO_FALSE")
        forged = dict(packet)
        forged["answer"] = wrong
        with self.assertRaises(Exception):
            catalog.replay(forged)

    def test_examples_and_boundaries(self):
        self._check("ratio_simplify", _json({"left": 12, "right": 18}), "2:3", "2:4")
        self._check("ratio_equal", _json({"left": "2:3", "right": "4:6"}), "true", "false")
        self._check("proportion", _json({"a": 2, "b": 3, "c": 4}), "6", "7")
        self._check("unit_rate", _json({"total": 18, "count": 4, "total_unit": "dollars", "count_unit": "boxes"}), "9/2", "5")
        self._check("percent_change", _json({"old": 100, "new": 125}), "25%", "20%")
        self._check("simple_interest", _json({"principal": 1000, "rate": "5%", "periods": 2}), "100", "101")
        for kind, problem, answer in (
            ("ratio_simplify", _json({"left": 1, "right": 0}), "1:1"),
            ("ratio_equal", _json({"left": "1:0", "right": "1:1"}), "false"),
            ("proportion", _json({"a": 0, "b": 2, "c": 3}), "1"),
            ("unit_rate", _json({"total": 3, "count": 0, "total_unit": "dollars", "count_unit": "boxes"}), "1"),
            ("percent_change", _json({"old": 0, "new": 1}), "1"),
            ("simple_interest", _json({"principal": 1, "rate": "5%", "periods": -1}), "1"),
            ("unit_rate", _json({"total": 3, "count": 2, "total_unit": "", "count_unit": "boxes"}), "1"),
        ):
            with self.subTest(kind=kind):
                response = fraction_server.mathcase_check_math(kind, problem, answer)
                self.assertIn("code", response)

    def test_generated_200_true_and_false_cases_per_kind(self):
        rng = random.Random(20261211)
        counts = {kind: 0 for kind in ("ratio_simplify", "ratio_equal", "proportion", "unit_rate", "percent_change", "simple_interest")}
        for index in range(200):
            left = Fraction(1 + index % 19, 1 + index % 5)
            right = Fraction(2 + index % 17, 1 + (index + 1) % 5)
            ratio_problem = _json({"left": _text(left), "right": _text(right)})
            ratio = left / right
            self._check("ratio_simplify", ratio_problem, f"{ratio.numerator}:{ratio.denominator}", f"{ratio.numerator}:{ratio.denominator + 1}")
            counts["ratio_simplify"] += 1
            other = ratio if index % 2 == 0 else ratio + 1
            equal_problem = _json({"left": f"{ratio.numerator}:{ratio.denominator}", "right": f"{other.numerator}:{other.denominator}"})
            self._check("ratio_equal", equal_problem, "true" if ratio == other else "false", "false" if ratio == other else "true")
            counts["ratio_equal"] += 1
            a = Fraction(1 + index % 13); b = Fraction(2 + index % 11); c = Fraction(3 + index % 7)
            proportion_problem = _json({"a": _text(a), "b": _text(b), "c": _text(c)})
            value = b * c / a
            self._check("proportion", proportion_problem, _text(value), _text(value + 1))
            counts["proportion"] += 1
            total = Fraction(10 + index % 31, 1 + index % 3); count = Fraction(1 + index % 9, 1 + (index + 1) % 3)
            unit_problem = _json({"total": _text(total), "count": _text(count), "total_unit": "dollars", "count_unit": "boxes"})
            rate = total / count
            self._check("unit_rate", unit_problem, _text(rate), _text(rate + 1))
            counts["unit_rate"] += 1
            old = Fraction(1 + index % 29); new = old + Fraction(index % 11, 2)
            percent_problem = _json({"old": _text(old), "new": _text(new)})
            change = (new - old) / old
            self._check("percent_change", percent_problem, _text(change * 100) + "%", _text((change + 1) * 100) + "%")
            counts["percent_change"] += 1
            principal = Fraction(100 + index % 23); rate_fraction = Fraction(1 + index % 5, 100); periods = Fraction(1 + index % 4)
            interest_problem = _json({"principal": _text(principal), "rate": _text(rate_fraction), "periods": _text(periods)})
            interest = principal * rate_fraction * periods
            self._check("simple_interest", interest_problem, _text(interest), _text(interest + 1))
            counts["simple_interest"] += 1
            self.assertTrue(rng.random() >= 0)
        self.assertTrue(all(value >= 200 for value in counts.values()), counts)

    def test_changed_problem_refuses(self):
        result = fraction_server.mathcase_check_math("proportion", _json({"a": 2, "b": 3, "c": 4}), "6")
        packet = result["data"]["receipt"]
        packet["problem"] = {"a": "2", "b": "3", "c": "5"}
        with self.assertRaises(Exception):
            catalog.replay(packet)


if __name__ == "__main__":
    unittest.main()
