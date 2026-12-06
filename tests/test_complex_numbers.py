"""Independent exact controls for the rectangular complex-number rung."""

from __future__ import annotations

import copy
import json
import unittest
from fractions import Fraction

from mathcase.connect import catalog, coverage, fraction_server, projection


KINDS = (
    "complex_add",
    "complex_subtract",
    "complex_multiply",
    "complex_divide",
    "complex_conjugate",
    "complex_modulus_squared",
)


def _text(value: Fraction) -> str:
    value = Fraction(value)
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _complex(real: Fraction, imag: Fraction) -> dict[str, str]:
    return {"real": _text(real), "imag": _text(imag)}


def _answer(value: tuple[Fraction, Fraction] | Fraction) -> str:
    if isinstance(value, tuple):
        return json.dumps(_complex(*value), sort_keys=True, separators=(",", ":"))
    return _text(value)


def _oracle(kind: str, left: tuple[Fraction, Fraction], right: tuple[Fraction, Fraction] | None) -> tuple[Fraction, Fraction] | Fraction:
    a, b = left
    if kind == "complex_conjugate":
        return a, -b
    if kind == "complex_modulus_squared":
        return a * a + b * b
    assert right is not None
    c, d = right
    if kind == "complex_add":
        return a + c, b + d
    if kind == "complex_subtract":
        return a - c, b - d
    if kind == "complex_multiply":
        return a * c - b * d, a * d + b * c
    denominator = c * c + d * d
    return (a * c + b * d) / denominator, (b * c - a * d) / denominator


def _problem(kind: str, left: tuple[Fraction, Fraction], right: tuple[Fraction, Fraction] | None) -> str:
    if kind in {"complex_conjugate", "complex_modulus_squared"}:
        return json.dumps({"value": _complex(*left)}, sort_keys=True, separators=(",", ":"))
    assert right is not None
    return json.dumps({"left": _complex(*left), "right": _complex(*right)}, sort_keys=True, separators=(",", ":"))


def _wrong(expected: tuple[Fraction, Fraction] | Fraction) -> str:
    if isinstance(expected, tuple):
        return _answer((expected[0] + 1, expected[1]))
    return _answer(expected + 1)


class ComplexNumberTests(unittest.TestCase):
    def test_examples_and_receipt_replay(self):
        examples = (
            ("complex_add", (Fraction(1), Fraction(2)), (Fraction(3), Fraction(-1))),
            ("complex_subtract", (Fraction(1), Fraction(2)), (Fraction(3), Fraction(-1))),
            ("complex_multiply", (Fraction(1), Fraction(2)), (Fraction(3), Fraction(-1))),
            ("complex_divide", (Fraction(1), Fraction(2)), (Fraction(3), Fraction(-1))),
            ("complex_conjugate", (Fraction(1, 2), Fraction(-3, 4)), None),
            ("complex_modulus_squared", (Fraction(3), Fraction(4)), None),
        )
        for kind, left, right in examples:
            with self.subTest(kind=kind):
                expected = _oracle(kind, left, right)
                result = fraction_server.mathcase_check_math(kind, _problem(kind, left, right), _answer(expected))
                self.assertEqual(result["data"]["verdict"], "COMPLEX_TRUE")
                self.assertEqual(catalog.replay(result["data"]["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
                forged = copy.deepcopy(result["data"]["receipt"])
                forged["answer"] = _wrong(expected)
                with self.assertRaises(projection.ConnectRefusal):
                    catalog.replay(forged)

    def test_generated_200_true_and_false_cases_per_kind_with_fraction_oracle(self):
        counts = {kind: 0 for kind in KINDS}
        for index in range(200):
            left = (Fraction(-10 + index % 9, 1 + index % 4), Fraction(-7 + index % 7, 1 + index % 3))
            right = (Fraction(2 + index % 6, 1 + index % 4), Fraction(-3 + index % 8, 1 + (index + 1) % 3))
            for kind in KINDS:
                expected = _oracle(kind, left, right if kind in {"complex_add", "complex_subtract", "complex_multiply", "complex_divide"} else None)
                problem = _problem(kind, left, right if kind in {"complex_add", "complex_subtract", "complex_multiply", "complex_divide"} else None)
                true_result = fraction_server.mathcase_check_math(kind, problem, _answer(expected))
                self.assertEqual(true_result["data"]["verdict"], "COMPLEX_TRUE")
                self.assertEqual(catalog.replay(true_result["data"]["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
                false_result = fraction_server.mathcase_check_math(kind, problem, _wrong(expected))
                self.assertEqual(false_result["data"]["verdict"], "COMPLEX_FALSE")
                self.assertEqual(catalog.replay(false_result["data"]["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
                counts[kind] += 1
        self.assertEqual(counts, {kind: 200 for kind in KINDS})

    def test_changed_inputs_and_unknown_schema_are_refused(self):
        result = fraction_server.mathcase_check_math(
            "complex_divide",
            _problem("complex_divide", (Fraction(1), Fraction(2)), (Fraction(3), Fraction(-1))),
            _answer((Fraction(1, 2), Fraction(5, 2))),
        )
        changed = copy.deepcopy(result["data"]["receipt"])
        changed["problem"] = _problem("complex_divide", (Fraction(2), Fraction(2)), (Fraction(3), Fraction(-1)))
        with self.assertRaises(projection.ConnectRefusal):
            catalog.replay(changed)
        with self.assertRaises(projection.ConnectRefusal):
            catalog.replay({"schema": "mathcase-complex-unknown-v1"})

    def test_boundaries_decline_without_float_or_partial_complex_results(self):
        cases = (
            ("complex_divide", {"left": {"real": "1", "imag": "2"}, "right": {"real": "0", "imag": "0"}}, {"real": "0", "imag": "0"}),
            ("complex_add", {"left": {"real": 1.5, "imag": "0"}, "right": {"real": "1", "imag": "0"}}, {"real": "2.5", "imag": "0"}),
            ("complex_add", {"left": {"real": "1/0", "imag": "0"}, "right": {"real": "1", "imag": "0"}}, {"real": "2", "imag": "0"}),
            ("complex_add", {"left": {"real": "1", "imag": "0"}, "right": {"real": "1", "imag": "0"}}, {"real": "sqrt(2)", "imag": "0"}),
            ("complex_add", {"left": {"real": "1" * 100, "imag": "0"}, "right": {"real": "1", "imag": "0"}}, {"real": "2", "imag": "0"}),
        )
        for kind, problem, answer in cases:
            with self.subTest(kind=kind, problem=problem):
                result = fraction_server.mathcase_check_math(kind, json.dumps(problem), json.dumps(answer))
                self.assertTrue(result.get("refused"), result)
                self.assertTrue(result["code"].startswith("COMPLEX_"), result)
        result = fraction_server.mathcase_check_math(
            "complex_add",
            json.dumps({"left": {"real": "1", "imag": "0"}, "right": {"real": "1", "imag": "0"}}),
            json.dumps({"real": "2", "imag": "0"}),
        )
        self.assertTrue(result["data"]["receipt"]["limits"]["maximum_component_abs"] > 0)

    def test_coverage_advertises_the_same_checked_boundary(self):
        rows = coverage.get_map()["data"]["entries"]
        row = next(item for item in rows if item["kind"] == "exact complex arithmetic")
        self.assertEqual(row["state"], "checked_structured_not_plain")
        self.assertIn("Fraction", row["checked_by"])
        self.assertIn("zero division", row["boundary"])


if __name__ == "__main__":
    unittest.main()
