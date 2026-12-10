"""Generated exact controls for powers, roots, logarithms and identities."""

from __future__ import annotations

import copy
import hashlib
import json
import unittest
from fractions import Fraction
from pathlib import Path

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


# --- One reader for surds: values, not spellings ------------------------
# Receipts issued before 2026-12-10-domain-surd, kept as saved.  The two FALSE
# ones are wrong (the root is equal to the claimed value); the TRUE ones stand.
_OLD_RECEIPTS = {
    'half_false': '{"answer":"1/2*sqrt(2)","case_id":"structured-exponents-roots-logs","computed":"sqrt(1/2)","kind":"root","limits":{"maximum_absolute_value":1000000000000000000000000000000,"maximum_exponent":1000},"problem":"{\\"index\\":2,\\"radicand\\":\\"1/2\\"}","receipt_sha256":"3521dffd015a6e792d99f3245e58a23f136479c022ef64d372305d4da69e4d53","schema":"mathcase-exponents-roots-v1","scope":"Exact integer and rational powers, perfect rational roots, symbolic square roots, and integral logarithms under bounded typed inputs; no floating-point approximation.","verdict":"EXPONENT_FALSE"}',
    'w32_false': '{"answer":"2*2*sqrt(2)","case_id":"structured-exponents-roots-logs","computed":"4*sqrt(2)","kind":"root","limits":{"maximum_absolute_value":1000000000000000000000000000000,"maximum_exponent":1000},"problem":"{\\"index\\":2,\\"radicand\\":\\"32\\"}","receipt_sha256":"86089cb9cc13cc44d6a79b56816ea13310ff78bc39f0e765e16b92b49b318192","schema":"mathcase-exponents-roots-v1","scope":"Exact integer and rational powers, perfect rational roots, symbolic square roots, and integral logarithms under bounded typed inputs; no floating-point approximation.","verdict":"EXPONENT_FALSE"}',
    'half_true': '{"answer":"sqrt(1/2)","case_id":"structured-exponents-roots-logs","computed":"sqrt(1/2)","kind":"root","limits":{"maximum_absolute_value":1000000000000000000000000000000,"maximum_exponent":1000},"problem":"{\\"index\\":2,\\"radicand\\":\\"1/2\\"}","receipt_sha256":"b5f90386f94c7dccfedb18d9a307159fdd54bd9654a6c72d4bd0fc7a1525784c","schema":"mathcase-exponents-roots-v1","scope":"Exact integer and rational powers, perfect rational roots, symbolic square roots, and integral logarithms under bounded typed inputs; no floating-point approximation.","verdict":"EXPONENT_TRUE"}',
    'w32_true': '{"answer":"4*sqrt(2)","case_id":"structured-exponents-roots-logs","computed":"4*sqrt(2)","kind":"root","limits":{"maximum_absolute_value":1000000000000000000000000000000,"maximum_exponent":1000},"problem":"{\\"index\\":2,\\"radicand\\":\\"32\\"}","receipt_sha256":"0c8cb370e801a7d80576c7f5a0a01e9fae8c19dc9316d4641a7c37cac5471a76","schema":"mathcase-exponents-roots-v1","scope":"Exact integer and rational powers, perfect rational roots, symbolic square roots, and integral logarithms under bounded typed inputs; no floating-point approximation.","verdict":"EXPONENT_TRUE"}',
}


def _surd_outcome(kind: str, problem: dict, answer: str) -> tuple[str, str]:
    result = fraction_server.mathcase_check_math(kind, json.dumps(problem), answer)
    if result.get("refused"):
        return "REFUSED", result.get("why", "")
    data = result["data"]
    return ("TRUE" if data["verdict"].endswith("_TRUE") else "FALSE"), data["answer_sentence"]


# The same value, 1/sqrt(2), reached through four doors.
def _one_over_root_two_doors(answer: str) -> dict[str, tuple[str, str]]:
    return {
        "root": _surd_outcome("root", {"radicand": "1/2", "index": 2}, answer),
        "pythagoras": _surd_outcome("pythagoras", {"a": "1/2", "b": "1/2"}, answer),
        "distance": _surd_outcome("distance", {"x1": 0, "y1": 0, "x2": "1/2", "y2": "1/2"}, answer),
        "sin 45": _surd_outcome("sin", {"angle": "45", "unit": "degrees"}, answer),
    }


def _root_three_over_two_doors(answer: str) -> dict[str, tuple[str, str]]:
    return {
        "root": _surd_outcome("root", {"radicand": "3/4", "index": 2}, answer),
        "sin 60": _surd_outcome("sin", {"angle": "60", "unit": "degrees"}, answer),
    }


class SurdValueTests(unittest.TestCase):
    def test_root_door_table(self):
        for radicand, answer, expected in (
            ("1/2", "1/2*sqrt(2)", "TRUE"),
            ("1/2", "sqrt(2)/2", "TRUE"),
            ("1/2", "1/sqrt(2)", "TRUE"),
            ("1/2", "sqrt(1/2)", "TRUE"),
            ("1/2", "0.5*sqrt(2)", "TRUE"),
            ("1/2", "0.707", "FALSE"),
            ("1/2", "1/2", "FALSE"),
            ("1/2", "sqrt(2)", "FALSE"),
            ("1/2", "-sqrt(2)/2", "FALSE"),
            ("1/2", "sqrt(3)/2", "FALSE"),
            ("32", "2*sqrt(8)", "TRUE"),
            ("32", "4*sqrt(2)", "TRUE"),
            ("32", "sqrt(8)*2", "REFUSED"),
        ):
            with self.subTest(radicand=radicand, answer=answer):
                word, sentence = _surd_outcome("root", {"radicand": radicand, "index": 2}, answer)
                self.assertEqual(word, expected, sentence)

    def test_every_door_agrees_on_every_spelling(self):
        equal = ("sqrt(1/2)", "1/2*sqrt(2)", "sqrt(2)/2", "1/sqrt(2)", "sqrt(8)/4", "\u221a(2)/2", " 1 / 2 * sqrt( 2 ) ")
        unequal = ("sqrt(2)", "1/2", "-sqrt(2)/2", "sqrt(3)/2", "sqrt(1/3)", "-1/sqrt(2)")
        unreadable = ("2^(1/2)/2", "sqrt2/2", "sqrt(2)/", "pi")
        for group, expected in ((equal, "TRUE"), (unequal, "FALSE"), (unreadable, "REFUSED")):
            for spelling in group:
                with self.subTest(spelling=spelling, group=expected):
                    outcomes = _one_over_root_two_doors(spelling)
                    self.assertEqual({name: word for name, (word, _s) in outcomes.items()}, {name: expected for name in outcomes}, outcomes)
        for spelling in ("sqrt(2)/2", "1/2", "-sqrt(3)/2", "sqrt(3)", "3/2"):
            with self.subTest(spelling=spelling, group="FALSE", doors="root, sin 60"):
                outcomes = _root_three_over_two_doors(spelling)
                self.assertEqual({word for word, _s in outcomes.values()}, {"FALSE"}, outcomes)

    def test_root_three_over_two_through_both_doors(self):
        for spelling in ("sqrt(3)/2", "1/2*sqrt(3)", "sqrt(3/4)", "sqrt(12)/4", "3/sqrt(12)"):
            with self.subTest(spelling=spelling):
                self.assertEqual({w for w, _s in _root_three_over_two_doors(spelling).values()}, {"TRUE"})

    def test_every_door_shows_one_form(self):
        for doors in (_one_over_root_two_doors("1/2*sqrt(2)"),):
            for name, (word, sentence) in doors.items():
                with self.subTest(door=name):
                    self.assertEqual(word, "TRUE")
                    self.assertIn("sqrt(2)/2", sentence.replace("\u221a", "sqrt"))

    def test_the_two_wrong_receipts_are_superseded(self):
        # half_false is on projection.ARCHIVED_RECEIPTS and is described as issued; w32_false is not,
        # so it carries only what the engine knows (the verdict it was submitted with).
        for key, field in (("half_false", "issued_verdict"), ("w32_false", "submitted_verdict")):
            packet = json.loads(_OLD_RECEIPTS[key])
            replayed = fraction_server.mathcase_replay(packet)
            with self.subTest(receipt=key):
                self.assertTrue(replayed.get("refused"), replayed)
                self.assertEqual(replayed["code"], "RECEIPT_SUPERSEDED")
                self.assertEqual(replayed["engine_revision"], projection.ENGINE_REVISION)
                self.assertEqual(replayed[field], "EXPONENT_FALSE")
                self.assertIn("not verified", replayed["why"])

    def test_receipts_whose_verdict_stands_still_verify(self):
        for key in ("half_true", "w32_true"):
            replayed = fraction_server.mathcase_replay(json.loads(_OLD_RECEIPTS[key]))
            with self.subTest(receipt=key):
                self.assertEqual(replayed["data"]["verdict"], "RECEIPT_VERIFIED", replayed)

    def test_tampering_with_a_new_receipt_is_still_refused(self):
        for radicand, answer in (("1/2", "sqrt(2)/2"), ("32", "2*sqrt(8)"), ("1/2", "1/2")):
            receipt = fraction_server.mathcase_check_math("root", json.dumps({"radicand": radicand, "index": 2}), answer)["data"]["receipt"]
            self.assertEqual(fraction_server.mathcase_replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
            for field in ("answer", "computed", "verdict", "problem", "kind"):
                forged = copy.deepcopy(receipt)
                forged[field] = "tampered"
                with self.subTest(radicand=radicand, field=field):
                    replayed = fraction_server.mathcase_replay(forged)
                    self.assertTrue(replayed.get("refused"), replayed)
                    self.assertNotEqual(replayed["code"], "RECEIPT_SUPERSEDED")


# --- Round 2: one reader, one answer grammar, five doors -------------------------
_RAD = chr(0x221A)


def _five_doors_for_root_two_over_two(answer: str) -> dict[str, tuple[str, str]]:
    doors = _one_over_root_two_doors(answer)
    doors["cos 45"] = _surd_outcome("cos", {"angle": "45", "unit": "degrees"}, answer)
    return doors


def _three_doors_for_root_three_over_two(answer: str) -> dict[str, tuple[str, str]]:
    doors = _root_three_over_two_doors(answer)
    doors["cos 30"] = _surd_outcome("cos", {"angle": "30", "unit": "degrees"}, answer)
    return doors


def _three_doors_for_root_two_over_four(answer: str) -> dict[str, tuple[str, str]]:
    return {
        "root": _surd_outcome("root", {"radicand": "1/8", "index": 2}, answer),
        "pythagoras": _surd_outcome("pythagoras", {"a": "1/4", "b": "1/4"}, answer),
        "distance": _surd_outcome("distance", {"x1": 0, "y1": 0, "x2": "1/4", "y2": "1/4"}, answer),
    }


class OneAnswerGrammarTests(unittest.TestCase):
    """Every spelling of every value has one outcome, whichever door is asked."""

    def _agree(self, doors, spelling, expected):
        outcomes = doors(spelling)
        self.assertEqual({name: word for name, (word, _s) in outcomes.items()}, {name: expected for name in outcomes}, (spelling, outcomes))

    def test_one_over_root_two_through_all_five_doors(self):
        equal = (
            "sqrt(1/2)", "1/2*sqrt(2)", "sqrt(2)/2", "1/sqrt(2)", "sqrt(8)/4", "0.5*sqrt(2)", ".5*sqrt(2)", "0.50*sqrt(2)",
            _RAD + "2/2", _RAD + "(2)/2", " 1 / 2 * sqrt( 2 ) ",
        )
        unequal = ("sqrt(2)", "1/2", "-sqrt(2)/2", "sqrt(3)/2", "sqrt(1/3)", "-1/sqrt(2)", "0.707", "0.5")
        unreadable = ("2^(1/2)/2", "sqrt2/2", "sqrt(2)/", "pi", "1 2", "1_2", "sqrt(2) sqrt(2)")
        for group, expected in ((equal, "TRUE"), (unequal, "FALSE"), (unreadable, "REFUSED")):
            for spelling in group:
                with self.subTest(spelling=spelling, expected=expected):
                    self._agree(_five_doors_for_root_two_over_two, spelling, expected)

    def test_root_three_over_two_through_root_sin_and_cos(self):
        equal = ("sqrt(3)/2", "1/2*sqrt(3)", "sqrt(3/4)", "sqrt(12)/4", "3/sqrt(12)", "0.5*sqrt(3)", _RAD + "3/2", _RAD + "(3)/2")
        unequal = ("sqrt(2)/2", "1/2", "-sqrt(3)/2", "sqrt(3)", "3/2", "0.866")
        unreadable = ("sqrt3/2", "3^(1/2)/2", "1 2")
        for group, expected in ((equal, "TRUE"), (unequal, "FALSE"), (unreadable, "REFUSED")):
            for spelling in group:
                with self.subTest(spelling=spelling, expected=expected):
                    self._agree(_three_doors_for_root_three_over_two, spelling, expected)

    def test_a_rational_numerator_over_a_square_root(self):
        equal = ("sqrt(2)/4", "1/4*sqrt(2)", "1/2/sqrt(2)", "sqrt(1/8)", "0.25*sqrt(2)", "0.5/sqrt(2)")
        for spelling in equal:
            with self.subTest(spelling=spelling):
                self._agree(_three_doors_for_root_two_over_four, spelling, "TRUE")
        for spelling in ("sqrt(2)/2", "1/4", "-sqrt(2)/4"):
            with self.subTest(spelling=spelling):
                self._agree(_three_doors_for_root_two_over_four, spelling, "FALSE")

    def test_a_space_inside_a_number_is_not_one_number(self):
        for kind, problem, answer in (
            ("root", {"radicand": "144", "index": 2}, "1 2"),
            ("pythagoras", {"a": 5, "b": 12}, "1 3"),
            ("distance", {"x1": 0, "y1": 0, "x2": 5, "y2": 12}, "1 3"),
            ("sin", {"angle": "30", "unit": "degrees"}, "0 .5"),
            ("root", {"radicand": "144", "index": 2}, "1_2"),
        ):
            with self.subTest(kind=kind, answer=answer):
                self.assertEqual(_surd_outcome(kind, problem, answer)[0], "REFUSED")
        # spaces between tokens are still ignored
        self.assertEqual(_surd_outcome("root", {"radicand": "144", "index": 2}, " 12 ")[0], "TRUE")
        self.assertEqual(_surd_outcome("root", {"radicand": "2", "index": 2}, " sqrt ( 2 ) ")[0], "TRUE")

    def test_a_true_decimal_value_is_read_exactly_in_every_door(self):
        for kind, problem, answer, expected in (
            ("sin", {"angle": "30", "unit": "degrees"}, "0.5", "TRUE"),
            ("cos", {"angle": "60", "unit": "degrees"}, ".5", "TRUE"),
            ("sin", {"angle": "30", "unit": "degrees"}, "0.5000000000000000000001", "FALSE"),
            ("root", {"radicand": "1/4", "index": 2}, "0.5", "TRUE"),
            ("pythagoras", {"a": "0.3", "b": "0.4"}, "0.5", "TRUE"),
            ("distance", {"x1": 0, "y1": 0, "x2": "0.3", "y2": "0.4"}, "0.5", "TRUE"),
        ):
            with self.subTest(kind=kind, answer=answer):
                self.assertEqual(_surd_outcome(kind, problem, answer)[0], expected)

    def test_every_door_shows_sqrt_not_the_radical_sign(self):
        for name, (word, sentence) in _five_doors_for_root_two_over_two("0.5*sqrt(2)").items():
            with self.subTest(door=name):
                self.assertEqual(word, "TRUE")
                self.assertIn("sqrt(2)/2", sentence)
                self.assertNotIn(_RAD, sentence.rsplit("=", 1)[-1])

    def test_an_unreadable_answer_gets_a_sentence_that_does_not_contradict_itself(self):
        for kind, problem in (
            ("root", {"radicand": "1/2", "index": 2}),
            ("distance", {"x1": 0, "y1": 0, "x2": "1/2", "y2": "1/2"}),
            ("pythagoras", {"a": "1/2", "b": "1/2"}),
            ("sin", {"angle": "45", "unit": "degrees"}),
        ):
            word, why = _surd_outcome(kind, problem, "2^(1/2)/2")
            with self.subTest(kind=kind):
                self.assertEqual(word, "REFUSED")
                self.assertNotIn("not a form such as", why)
                self.assertIn("sqrt(2)/2", why)


# --- Round 2: what a superseded receipt says --------------------------------------

def _forge(receipt: dict, **changes) -> dict:
    forged = {key: value for key, value in copy.deepcopy(receipt).items() if key != "receipt_sha256"}
    forged.update(changes)
    forged["receipt_sha256"] = hashlib.sha256(projection._canonical_json(forged).encode("utf-8")).hexdigest()
    return forged


class SupersededWordingTests(unittest.TestCase):
    def test_a_packet_no_engine_issued_is_not_said_to_be_issued(self):
        receipt = fraction_server.mathcase_check_math("root", json.dumps({"radicand": "1/2", "index": 2}), "sqrt(2)/2")["data"]["receipt"]
        forged = _forge(receipt, verdict="EXPONENT_FALSE")
        replayed = fraction_server.mathcase_replay(forged)
        self.assertEqual(replayed["code"], "RECEIPT_SUPERSEDED", replayed)
        self.assertEqual(replayed["submitted_verdict"], "EXPONENT_FALSE")
        self.assertNotIn("issued_verdict", replayed)
        self.assertEqual(replayed["current_result"], "EXPONENT_TRUE")
        for word in ("issued", "earlier revision", "version 1."):
            self.assertNotIn(word, replayed["why"])
        self.assertIn("does not give", replayed["why"])
        self.assertIn("EXPONENT_TRUE", replayed["why"])

    def test_only_archived_receipts_get_the_historical_wording(self):
        self.assertTrue(hasattr(projection, "ARCHIVED_RECEIPTS"))
        archived = projection.ARCHIVED_RECEIPTS
        digests = {key[:12] for key in archived}
        self.assertTrue({"f52f43148957", "3521dffd015a"} <= digests, digests)
        root = Path(__file__).resolve().parents[1]
        for digest, source in archived.items():
            with self.subTest(digest=digest[:12]):
                self.assertEqual(len(digest), 64)
                self.assertTrue((root / source["copy"]).is_file(), source)
                self.assertIn(digest, (root / source["copy"]).read_text(encoding="utf-8"))
        half_false = fraction_server.mathcase_replay(json.loads(_OLD_RECEIPTS["half_false"]))
        self.assertEqual(half_false["code"], "RECEIPT_SUPERSEDED")
        self.assertEqual(half_false["issued_verdict"], "EXPONENT_FALSE")
        self.assertIn("1.21.0", half_false["why"])
        self.assertIn("265f836", half_false["why"])
        not_archived = fraction_server.mathcase_replay(json.loads(_OLD_RECEIPTS["w32_false"]))
        self.assertEqual(not_archived["code"], "RECEIPT_SUPERSEDED")
        self.assertEqual(not_archived["submitted_verdict"], "EXPONENT_FALSE")
        self.assertNotIn("1.21.0", not_archived["why"])


# --- Round 2: a JavaScript round trip must not break an honest receipt -------------

def _js_round_trip(text: str) -> str:
    """JSON.stringify(JSON.parse(text)) as a JavaScript engine writes it, for the numbers a receipt carries."""
    value = json.loads(text, parse_int=float)

    def number(item: float) -> str:
        if item == int(item) and abs(item) < 1e21:
            return str(int(item))
        return repr(item)

    def write(item) -> str:
        if isinstance(item, bool):
            return "true" if item else "false"
        if item is None:
            return "null"
        if isinstance(item, float):
            return number(item)
        if isinstance(item, str):
            return json.dumps(item, ensure_ascii=False)
        if isinstance(item, list):
            return "[" + ",".join(write(part) for part in item) + "]"
        return "{" + ",".join(json.dumps(key, ensure_ascii=False) + ":" + write(part) for key, part in item.items()) + "}"

    return write(value)


_REPO_ROOT = Path(__file__).resolve().parents[1]


def _contract_receipts():
    rows = json.loads((_REPO_ROOT / "config" / "structured_question_contract.json").read_text(encoding="utf-8"))["questions"]
    for row in rows:
        result = fraction_server.mathcase_check_math(row["kind"], row["problem"], row["answer"])
        receipt = (result.get("data") or {}).get("receipt")
        if isinstance(receipt, dict):
            yield row["kind"], receipt


def _numbers_beyond_a_safe_integer(value, path=""):
    if isinstance(value, bool):
        return
    if isinstance(value, float) or (isinstance(value, int) and abs(value) > 2 ** 53 - 1):
        yield path, value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _numbers_beyond_a_safe_integer(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _numbers_beyond_a_safe_integer(item, f"{path}[{index}]")


class ReceiptRoundTripTests(unittest.TestCase):
    def test_no_receipt_carries_a_number_a_javascript_reader_would_change(self):
        found = {}
        for kind, receipt in _contract_receipts():
            for path, value in _numbers_beyond_a_safe_integer(receipt):
                found.setdefault((receipt["schema"], path), value)
        self.assertEqual(found, {})

    def test_every_honest_receipt_replays_after_a_javascript_round_trip(self):
        checked = set()
        for kind, receipt in _contract_receipts():
            text = _js_round_trip(json.dumps(receipt, sort_keys=True))
            packet = json.loads(text)
            with self.subTest(schema=receipt["schema"], kind=kind):
                replayed = fraction_server.mathcase_replay(packet)
                self.assertEqual(replayed.get("data", {}).get("verdict"), "RECEIPT_VERIFIED", replayed)
                forged = copy.deepcopy(packet)
                forged["verdict"] = forged["verdict"] + "_X"
                self.assertNotEqual(fraction_server.mathcase_replay(forged).get("data", {}).get("verdict"), "RECEIPT_VERIFIED")
            checked.add(receipt["schema"])
        self.assertGreaterEqual(len(checked), 14, checked)

    def _fixture(self, name):
        data = json.loads((_REPO_ROOT / "tests" / "fixtures" / name).read_text(encoding="utf-8"))
        self.assertIn("Node", data["made_with"])
        return data

    def test_receipts_saved_after_a_real_node_round_trip_still_replay(self):
        for name in ("node_roundtrip_receipts_before_round2.json", "node_roundtrip_receipts_round2.json"):
            data = self._fixture(name)
            self.assertGreaterEqual(len(data["receipts"]), 80)
            for text in data["receipts"]:
                packet = json.loads(text)
                with self.subTest(fixture=name, schema=packet["schema"], kind=packet.get("kind")):
                    replayed = fraction_server.mathcase_replay(packet)
                    self.assertEqual(replayed.get("data", {}).get("verdict"), "RECEIPT_VERIFIED", replayed)
                    forged = copy.deepcopy(packet)
                    forged["computed"] = "tampered"
                    self.assertNotEqual(fraction_server.mathcase_replay(forged).get("data", {}).get("verdict"), "RECEIPT_VERIFIED")


if __name__ == "__main__":
    unittest.main()


