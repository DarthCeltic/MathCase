"""Generated exact controls for powers, roots, logarithms and identities."""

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


def _check(kind: str, problem: dict[str, object], answer: str, wrong: str) -> dict:
    checked = fraction_server.mathcase_check_math(kind, _json(problem), answer)
    assert not checked.get("refused"), checked
    data = checked["data"]
    assert data["verdict"] == "EXPONENT_TRUE", data
    assert catalog.replay(data["receipt"])["data"]["verdict"] == "RECEIPT_VERIFIED"
    false = fraction_server.mathcase_check_math(kind, _json(problem), wrong)
    assert false["data"]["verdict"] == "EXPONENT_FALSE", false
    return data


class ExponentsRootsTests(unittest.TestCase):
    def test_examples_replay_and_forgery(self):
        examples = (
            ("power", {"base": "2", "exponent": 10}, "1024", "1023"),
            ("power", {"base": "-3/2", "exponent": 3}, "-27/8", "27/8"),
            ("root", {"radicand": "144", "index": 2}, "12", "13"),
            ("root", {"radicand": "2", "index": 2}, "sqrt(2)", "2"),
            ("root", {"radicand": "8", "index": 3}, "2", "3"),
            ("log", {"base": "2", "argument": "8"}, "3", "4"),
            ("log", {"base": "10", "argument": "1/100"}, "-2", "2"),
            ("power_identity", {"base": "2", "left_exponent": 3, "right_exponent": 5, "operator": "+"}, "true", "false"),
            ("power_identity", {"base": "3", "left_exponent": 8, "right_exponent": 3, "operator": "-"}, "true", "false"),
            ("power_identity", {"base": "5", "left_exponent": 2, "right_exponent": 4, "operator": "*"}, "true", "false"),
        )
        for kind, problem, answer, wrong in examples:
            with self.subTest(kind=kind, problem=problem):
                data = _check(kind, problem, answer, wrong)
                forged = copy.deepcopy(data["receipt"])
                forged["answer"] = wrong
                with self.assertRaises(projection.ConnectRefusal):
                    catalog.replay(forged)

    def test_generated_200_true_and_false_cases_per_kind(self):
        counts = {"power": 0, "root": 0, "log": 0, "power_identity": 0}
        for index in range(200):
            base = Fraction(2 + index % 9, 1 + index % 4)
            exponent = -4 + index % 9
            power_problem = {"base": _text(base), "exponent": exponent}
            power_value = base**exponent
            _check("power", power_problem, _text(power_value), _text(power_value + 1))
            counts["power"] += 1

            root_value = Fraction((index % 200) + 1, 1)
            root_problem = {"radicand": _text(root_value * root_value), "index": 2}
            _check("root", root_problem, _text(root_value), _text(root_value + 1))
            counts["root"] += 1

            log_base = 2 + index % 8
            log_exponent = index % 9
            log_problem = {"base": str(log_base), "argument": str(log_base**log_exponent)}
            _check("log", log_problem, str(log_exponent), str(log_exponent + 1))
            counts["log"] += 1

            identity_problem = {
                "base": str(2 + index % 7),
                "left_exponent": index % 9,
                "right_exponent": (index * 3) % 9,
                "operator": "+" if index % 2 == 0 else "*",
            }
            _check("power_identity", identity_problem, "true", "false")
            counts["power_identity"] += 1
        self.assertEqual(counts, {"power": 200, "root": 200, "log": 200, "power_identity": 200})

    def test_exact_fraction_and_symbolic_boundaries(self):
        refusals = (
            ("power", {"base": "0", "exponent": -1}, "0"),
            ("root", {"radicand": "-4", "index": 2}, "2"),
            ("root", {"radicand": "2", "index": 3}, "1"),
            ("root", {"radicand": "2", "index": 13}, "1"),
            ("log", {"base": "2", "argument": "10"}, "3"),
            ("log", {"base": "1", "argument": "1"}, "0"),
            ("power_identity", {"base": "0", "left_exponent": -1, "right_exponent": 2, "operator": "+"}, "true"),
            ("power", {"base": "1" * 31, "exponent": 2}, "1"),
        )
        for kind, problem, answer in refusals:
            with self.subTest(kind=kind, problem=problem):
                result = fraction_server.mathcase_check_math(kind, _json(problem), answer)
                self.assertTrue(result.get("refused"), result)
                self.assertTrue(result["code"].startswith(("POWER_", "ROOT_", "LOG_", "EXPONENT_")), result)

    def test_replay_rejects_changed_problem_and_wrong_schema(self):
        result = fraction_server.mathcase_check_math("root", _json({"radicand": "81", "index": 2}), "9")
        packet = result["data"]["receipt"]
        changed = copy.deepcopy(packet)
        changed["problem"] = _json({"radicand": "100", "index": 2})
        with self.assertRaises(projection.ConnectRefusal):
            catalog.replay(changed)
        with self.assertRaises(projection.ConnectRefusal):
            catalog.replay({"schema": "mathcase-unknown-v1"})


if __name__ == "__main__":
    unittest.main()


