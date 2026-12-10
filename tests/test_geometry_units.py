"""Generated independent controls for exact geometry and unit checks."""

from __future__ import annotations

import json
import math
import random
import unittest
from fractions import Fraction

from mathcase.connect import catalog, fraction_server


def _json(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), sort_keys=True)


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _sqrt_text(value: Fraction) -> str:
    root_num = math.isqrt(value.numerator); root_den = math.isqrt(value.denominator)
    if root_num * root_num == value.numerator and root_den * root_den == value.denominator:
        return _fraction_text(Fraction(root_num, root_den))
    return f"sqrt({_fraction_text(value)})"


class GeometryUnitsTests(unittest.TestCase):
    def _check(self, kind: str, problem: str, answer: str, wrong: str) -> None:
        result = fraction_server.mathcase_check_math(kind, problem, answer)
        self.assertEqual(result["data"]["verdict"], "GEOMETRY_TRUE")
        receipt = result["data"]["receipt"]
        self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
        forged = dict(receipt); forged["answer"] = wrong
        with self.assertRaises(Exception):
            catalog.replay(forged)
        false = fraction_server.mathcase_check_math(kind, problem, wrong)
        self.assertEqual(false["data"]["verdict"], "GEOMETRY_FALSE")

    def test_examples_and_boundaries(self):
        self._check("circle_area", _json({"radius": 3}), "9*pi", "10*pi")
        self._check("circle_circumference", _json({"radius": "3/2"}), "3*pi", "4*pi")
        self._check("rectangle_area", _json({"width": 6, "height": 9}), "54", "55")
        self._check("rectangle_perimeter", _json({"width": 6, "height": 9}), "30", "31")
        self._check("triangle_area", _json({"base": 6, "height": 4}), "12", "13")
        self._check("cube_volume", _json({"side": 3}), "27", "28")
        self._check("pythagoras", _json({"a": 3, "b": 4}), "5", "6")
        self._check("pythagoras", _json({"a": "1/2", "b": "1/2"}), "1/2*sqrt(2)", "sqrt(2)")
        self._check("pythagoras", _json({"a": 1, "b": 3}), "1*sqrt(10)", "2*sqrt(10)")
        self._check("distance", _json({"x1": 0, "y1": 0, "x2": 3, "y2": 4}), "5", "6")
        self._check("slope", _json({"x1": 0, "y1": 1, "x2": 2, "y2": 5}), "2", "3")
        self._check("midpoint", _json({"x1": 0, "y1": 0, "x2": 4, "y2": 6}), "[2,3]", "[2,4]")
        self._check("line_through_points", _json({"x1": 0, "y1": 1, "x2": 2, "y2": 5}), _json({"slope": 2, "intercept": 1}), _json({"slope": 2, "intercept": 2}))
        self._check("unit_conversion", _json({"value": 12, "from": "miles", "to": "kilometers"}), "301752/15625", "301753/15625")
        for kind, problem, answer in (
            ("circle_area", _json({"radius": -1}), "1*pi"),
            ("rectangle_area", _json({"width": 2, "height": "bad"}), "1"),
            ("slope", _json({"x1": 1, "y1": 2, "x2": 1, "y2": 4}), "1"),
            ("line_through_points", _json({"x1": 1, "y1": 2, "x2": 1, "y2": 4}), _json({"slope": 1, "intercept": 1})),
            ("unit_conversion", _json({"value": 1, "from": "meters", "to": "seconds"}), "1"),
            ("unit_conversion", _json({"value": 1, "from": "furlongs", "to": "meters"}), "1"),
        ):
            with self.subTest(kind=kind):
                refused = fraction_server.mathcase_check_math(kind, problem, answer)
                self.assertIn("code", refused)

    def test_generated_200_true_and_false_cases_per_kind(self):
        rng = random.Random(20261210)
        counts = {kind: 0 for kind in ("circle_area", "circle_circumference", "rectangle_area", "rectangle_perimeter", "triangle_area", "cube_volume", "pythagoras", "distance", "slope", "midpoint", "line_through_points", "unit_conversion")}
        for index in range(200):
            radius = Fraction(1 + index % 17, 1 + index % 3)
            self._check("circle_area", _json({"radius": _fraction_text(radius)}), f"{_fraction_text(radius * radius)}*pi", f"{_fraction_text(radius * radius + 1)}*pi"); counts["circle_area"] += 1
            self._check("circle_circumference", _json({"radius": _fraction_text(radius)}), f"{_fraction_text(2 * radius)}*pi", f"{_fraction_text(2 * radius + 1)}*pi"); counts["circle_circumference"] += 1
            width = Fraction(1 + index % 13, 1 + index % 2); height = Fraction(2 + index % 11, 1 + (index + 1) % 2)
            self._check("rectangle_area", _json({"width": _fraction_text(width), "height": _fraction_text(height)}), _fraction_text(width * height), _fraction_text(width * height + 1)); counts["rectangle_area"] += 1
            self._check("rectangle_perimeter", _json({"width": _fraction_text(width), "height": _fraction_text(height)}), _fraction_text(2 * (width + height)), _fraction_text(2 * (width + height) + 1)); counts["rectangle_perimeter"] += 1
            base = Fraction(2 + index % 15); high = Fraction(1 + index % 9, 1 + index % 2)
            self._check("triangle_area", _json({"base": _fraction_text(base), "height": _fraction_text(high)}), _fraction_text(base * high / 2), _fraction_text(base * high / 2 + 1)); counts["triangle_area"] += 1
            side = Fraction(1 + index % 12, 1 + index % 3)
            self._check("cube_volume", _json({"side": _fraction_text(side)}), _fraction_text(side ** 3), _fraction_text(side ** 3 + 1)); counts["cube_volume"] += 1
            a = Fraction(3 + index % 5); b = Fraction(4 + (index * 2) % 7); radicand = a * a + b * b
            self._check("pythagoras", _json({"a": _fraction_text(a), "b": _fraction_text(b)}), _sqrt_text(radicand), _sqrt_text(radicand + 1)); counts["pythagoras"] += 1
            x1 = Fraction(rng.randint(-20, 20)); y1 = Fraction(rng.randint(-20, 20)); x2 = x1 + 1 + index % 7; y2 = y1 + index % 9
            distance_rad = (x2 - x1) ** 2 + (y2 - y1) ** 2
            point_problem = _json({"x1": _fraction_text(x1), "y1": _fraction_text(y1), "x2": _fraction_text(x2), "y2": _fraction_text(y2)})
            self._check("distance", point_problem, _sqrt_text(distance_rad), _sqrt_text(distance_rad + 1)); counts["distance"] += 1
            slope = (y2 - y1) / (x2 - x1)
            self._check("slope", point_problem, _fraction_text(slope), _fraction_text(slope + 1)); counts["slope"] += 1
            midpoint = _json([_fraction_text((x1 + x2) / 2), _fraction_text((y1 + y2) / 2)])
            self._check("midpoint", point_problem, midpoint, _json([_fraction_text((x1 + x2) / 2 + 1), _fraction_text((y1 + y2) / 2)])); counts["midpoint"] += 1
            intercept = y1 - slope * x1
            line = _json({"slope": _fraction_text(slope), "intercept": _fraction_text(intercept)})
            self._check("line_through_points", point_problem, line, _json({"slope": _fraction_text(slope), "intercept": _fraction_text(intercept + 1)})); counts["line_through_points"] += 1
            value = Fraction(1 + index % 19); expected = value * Fraction(201168, 125) / 1000
            unit_problem = _json({"value": _fraction_text(value), "from": "miles", "to": "kilometers"})
            self._check("unit_conversion", unit_problem, _fraction_text(expected), _fraction_text(expected + 1)); counts["unit_conversion"] += 1
        self.assertTrue(all(value >= 200 for value in counts.values()), counts)

    def test_changed_input_refuses(self):
        packet = fraction_server.mathcase_check_math("rectangle_area", _json({"width": 2, "height": 3}), "6")["data"]["receipt"]
        changed = dict(packet); changed["problem"] = _json({"width": 2, "height": 4})
        with self.assertRaises(Exception):
            catalog.replay(changed)

    def test_generated_equivalent_square_root_spellings(self):
        rng = random.Random(20261211)
        square_free = ((1, 1, 2), (1, 2, 5), (1, 3, 10), (2, 3, 13), (1, 4, 17))
        for index in range(200):
            coefficient = Fraction(1 + rng.randrange(1, 8), 1 + rng.randrange(1, 5))
            first, second, radicand = square_free[index % len(square_free)]
            radicand = Fraction(radicand)
            problem = _json({"a": _fraction_text(coefficient * first), "b": _fraction_text(coefficient * second)})
            # The independent oracle is the squared value c^2*r, not the
            # connector's canonical string representation.
            square = coefficient * coefficient * radicand
            answers = (
                f"{_fraction_text(coefficient)}*sqrt({_fraction_text(radicand)})",
                f"sqrt({_fraction_text(square)})",
                f"{_fraction_text(coefficient * 2)}*sqrt({_fraction_text(radicand / 4)})",
            )
            for answer in answers:
                with self.subTest(index=index, answer=answer):
                    result = fraction_server.mathcase_check_math("pythagoras", problem, answer)
                    self.assertEqual(result["data"]["verdict"], "GEOMETRY_TRUE")
                    self.assertEqual(catalog.replay(result["data"]["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
                    forged = dict(result["data"]["receipt"])
                    forged["answer"] = "0"
                    with self.assertRaises(Exception):
                        catalog.replay(forged)


class GeometrySurdSpellingTests(unittest.TestCase):
    """Distances and hypotenuses are compared by value through the shared surd reader."""

    def test_distance_accepts_every_spelling_of_one_value(self):
        problem = '{"x1":0,"y1":0,"x2":"1/2","y2":"1/2"}'
        for spelling in ("sqrt(1/2)", "1/2*sqrt(2)", "sqrt(2)/2", "1/sqrt(2)", "sqrt(8)/4"):
            with self.subTest(spelling=spelling):
                result = fraction_server.mathcase_check_math("distance", problem, spelling)
                self.assertEqual(result["data"]["verdict"], "GEOMETRY_TRUE", result)
                self.assertEqual(result["data"]["receipt"]["computed"], "sqrt(1/2)")
                self.assertEqual(result["data"]["receipt"]["answer"], "sqrt(1/2)")

    def test_unequal_values_are_false_and_unreadable_ones_keep_the_geometry_code(self):
        problem = '{"x1":0,"y1":0,"x2":"1/2","y2":"1/2"}'
        for spelling in ("-sqrt(2)/2", "sqrt(3)/2", "1/2"):
            with self.subTest(spelling=spelling):
                self.assertEqual(fraction_server.mathcase_check_math("distance", problem, spelling)["data"]["verdict"], "GEOMETRY_FALSE")
        self.assertEqual(fraction_server.mathcase_check_math("distance", problem, "2^(1/2)/2").get("code"), "GEOMETRY_INPUT_INVALID")


if __name__ == "__main__":
    unittest.main()
