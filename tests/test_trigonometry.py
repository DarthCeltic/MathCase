"""Generated exact controls for the finite standard-angle trigonometry rung."""

from __future__ import annotations

import copy
import json
import unittest

from mathcase.connect import catalog, fraction_server, projection


KINDS = ("sin", "cos", "tan")
ANGLES = (0, 30, 45, 60, 90, 120, 135, 150, 180, 210, 225, 240, 270, 300, 315, 330)
# Independent reference table: only first-quadrant values are listed.  The
# test derives signs and reflections instead of copying the connector table.
FIRST_QUADRANT = {
    0: {"sin": "0", "cos": "1", "tan": "0"},
    30: {"sin": "1/2", "cos": "sqrt(3)/2", "tan": "sqrt(3)/3"},
    45: {"sin": "sqrt(2)/2", "cos": "sqrt(2)/2", "tan": "1"},
    60: {"sin": "sqrt(3)/2", "cos": "1/2", "tan": "sqrt(3)"},
    90: {"sin": "1", "cos": "0"},
}
RADIAN_NAMES = {0: "0", 30: "pi/6", 45: "pi/4", 60: "pi/3", 90: "pi/2", 120: "2*pi/3", 135: "3*pi/4", 150: "5*pi/6", 180: "pi", 210: "7*pi/6", 225: "5*pi/4", 240: "4*pi/3", 270: "3*pi/2", 300: "5*pi/3", 315: "7*pi/4", 330: "11*pi/6"}


def _problem(degree: int, index: int) -> str:
    if index % 2:
        return json.dumps({"angle": RADIAN_NAMES[degree], "unit": "radians"}, separators=(",", ":"))
    return json.dumps({"angle": str(degree), "unit": "degrees"}, separators=(",", ":"))


def _signed(value: str, sign: int) -> str:
    if value == "0" or sign > 0:
        return value
    return value if value.startswith("-") else "-" + value


def _oracle(kind: str, degree: int) -> str | None:
    degree %= 360
    if degree <= 90:
        reference, sin_sign, cos_sign = degree, 1, 1
    elif degree <= 180:
        reference, sin_sign, cos_sign = 180 - degree, 1, -1
    elif degree <= 270:
        reference, sin_sign, cos_sign = degree - 180, -1, -1
    else:
        reference, sin_sign, cos_sign = 360 - degree, -1, 1
    base = FIRST_QUADRANT[reference].get(kind)
    if base is None:
        return None
    if kind == "sin":
        return _signed(base, sin_sign)
    if kind == "cos":
        return _signed(base, cos_sign)
    return _signed(base, sin_sign * cos_sign)


def _check(kind: str, degree: int, answer: str, wrong: str, index: int) -> tuple[dict, dict]:
    result = fraction_server.mathcase_check_math(kind, _problem(degree, index), answer)
    if result.get("refused"):
        raise AssertionError(result)
    true_data = result["data"]
    if true_data["verdict"] != "TRIG_TRUE":
        raise AssertionError(true_data)
    if catalog.replay(true_data["receipt"])["data"]["verdict"] != "RECEIPT_VERIFIED":
        raise AssertionError(true_data)
    false = fraction_server.mathcase_check_math(kind, _problem(degree, index), wrong)
    if false.get("refused") or false["data"]["verdict"] != "TRIG_FALSE":
        raise AssertionError(false)
    if catalog.replay(false["data"]["receipt"])["data"]["verdict"] != "RECEIPT_VERIFIED":
        raise AssertionError(false)
    return true_data, false["data"]


class TrigonometryTests(unittest.TestCase):
    def test_every_supported_standard_angle_replays_and_forgery_is_refused(self):
        for kind in KINDS:
            for index, degree in enumerate(ANGLES):
                expected = _oracle(kind, degree)
                if expected is None:
                    continue
                with self.subTest(kind=kind, degree=degree):
                    true_data, _ = _check(kind, degree, expected, "0" if expected != "0" else "1", index)
                    forged = copy.deepcopy(true_data["receipt"])
                    forged["answer"] = "0" if expected != "0" else "1"
                    with self.assertRaises(projection.ConnectRefusal):
                        catalog.replay(forged)

    def test_generated_200_true_and_false_cases_per_kind(self):
        counts = {kind: 0 for kind in KINDS}
        for index in range(200):
            for kind in KINDS:
                supported = tuple(degree for degree in ANGLES if _oracle(kind, degree) is not None)
                degree = supported[index % len(supported)]
                expected = _oracle(kind, degree)
                wrong = "0" if expected != "0" else "1"
                true_data, false_data = _check(kind, degree, expected, wrong, index)
                self.assertEqual(true_data["receipt"]["computed"], expected)
                self.assertEqual(false_data["receipt"]["answer"], wrong)
                counts[kind] += 1
        self.assertEqual(counts, {"sin": 200, "cos": 200, "tan": 200})

    def test_boundaries_decline_without_float_approximation(self):
        cases = (
            ("sin", '{"angle":"22.5","unit":"degrees"}', "0"),
            ("cos", '{"angle":"0.5","unit":"radians"}', "1"),
            ("tan", '{"angle":"90","unit":"degrees"}', "0"),
            ("sin", '{"angle":"15","unit":"degrees"}', "0"),
            ("sin", '{"angle":"pi/7","unit":"radians"}', "0"),
            ("sin", '{"angle":"30","unit":"gradians"}', "1/2"),
            ("sec", '{"angle":"30","unit":"degrees"}', "2/sqrt(3)"),
            ("sin", '{"angle":"30","unit":"degrees"}', "0.5"),
            ("sin", '{"angle":"30","unit":"degrees"}', "1/0"),
        )
        for kind, problem, answer in cases:
            with self.subTest(kind=kind, problem=problem):
                result = fraction_server.mathcase_check_math(kind, problem, answer)
                self.assertTrue(result.get("refused"), result)
                self.assertIn(result["code"], {"TRIG_INPUT_INVALID", "TRIG_ANGLE_UNSUPPORTED", "TRIG_UNDEFINED", "TRIG_ANSWER_INVALID", "STRUCTURED_KIND_UNSUPPORTED"}, result)

    def test_changed_receipt_and_unknown_schema_are_refused(self):
        result = fraction_server.mathcase_check_math("sin", '{"angle":"30","unit":"degrees"}', "1/2")
        packet = copy.deepcopy(result["data"]["receipt"])
        packet["problem"] = '{"angle":"45","unit":"degrees"}'
        with self.assertRaises(projection.ConnectRefusal):
            catalog.replay(packet)
        with self.assertRaises(projection.ConnectRefusal):
            catalog.replay({"schema": "mathcase-trigonometry-unknown-v1"})


class TrigonometrySurdSpellingTests(unittest.TestCase):
    """The answer is a value; any spelling the shared surd reader accepts is compared by value."""

    def _check(self, kind, angle, answer):
        return fraction_server.mathcase_check_math(kind, json.dumps({"angle": angle, "unit": "degrees"}), answer)

    def test_equal_spellings_are_true_and_receipts_keep_the_table_spelling(self):
        for spelling in ("1/sqrt(2)", "1/2*sqrt(2)", "sqrt(1/2)", "sqrt(8)/4", "sqrt(2)/2"):
            with self.subTest(spelling=spelling):
                result = self._check("sin", "45", spelling)
                self.assertEqual(result["data"]["verdict"], "TRIG_TRUE", result)
                self.assertEqual(result["data"]["receipt"]["answer"], "sqrt(2)/2")

    def test_unequal_readable_values_are_false_not_refused(self):
        result = self._check("sin", "30", "1/sqrt(2)")
        self.assertEqual(result["data"]["verdict"], "TRIG_FALSE", result)
        self.assertEqual(result["data"]["receipt"]["answer"], "sqrt(2)/2")
        self.assertEqual(self._check("sin", "30", "sqrt(5)")["data"]["verdict"], "TRIG_FALSE")

    def test_unreadable_spelling_keeps_the_trig_refusal_code(self):
        self.assertEqual(self._check("sin", "45", "2^(1/2)/2").get("code"), "TRIG_ANSWER_INVALID")


if __name__ == "__main__":
    unittest.main()
