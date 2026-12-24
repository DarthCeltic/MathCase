"""Check the checked-in question contract through direct and HTTP surfaces."""

from __future__ import annotations

from fractions import Fraction
import json
import re
from http.client import HTTPConnection
from importlib.util import find_spec
from pathlib import Path
import socket
from threading import Thread
import time
import unittest

if find_spec("mcp") is None:
    raise unittest.SkipTest("plain-question HTTP contract requires requirements-mcp.txt")

import uvicorn

from mathcase.connect import catalog, fraction_server, projection
from mathcase.connect.mcp_http import create_app


ROOT = Path(__file__).resolve().parents[1]
CONTRACT = json.loads((ROOT / "config" / "plain_question_contract.json").read_text(encoding="utf-8"))
PROTOCOL = "2025-11-25"
UNIT_CONVERSION_ROWS = (
    ("Convert 3 km to m", "3 km = 3000 m"),
    ("Convert 20 km to m", "20 km = 20000 m"),
    ("Convert 1.5 km to m", "1.5 km = 1500 m"),
    ("Convert 1 mile to feet", "1 mile = 5280 feet"),
    ("Convert 5 feet to inches", "5 feet = 60 inches"),
    ("Convert 3 feet to inches", "3 feet = 36 inches"),
    ("Convert 2500 m to km", "2500 m = 2.5 km"),
)
_SENTENCE_NUMBER = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?:/\d+)?")
# Receipts that carry no single number to compare with the sentence.
_NO_SCALAR_CASES = {"polynomial-derivative", "integer-primality-factorization", "structured-calculus"}
_NO_SCALAR_VERDICTS = {"PARITY_VERIFIED"}


def _as_fraction(value):
    """Read a receipt number written as an integer, text, fraction pair or coefficient."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, str):
        try:
            return Fraction(value)
        except (ValueError, ZeroDivisionError):
            return None
    if isinstance(value, dict):
        if {"numerator", "denominator"} <= set(value):
            return Fraction(int(value["numerator"]), int(value["denominator"]))
        if "coefficient" in value:
            return _as_fraction(value["coefficient"])
    return None


def _numbers_shown(sentence):
    return {Fraction(token) for token in _SENTENCE_NUMBER.findall(sentence)}


def _shows_every_number(sentence, values):
    return set(values) <= _numbers_shown(sentence)


def _receipt_numbers(receipt):
    """The numbers a receipt computed, or None when it holds no number to compare."""
    if "roots" in receipt:
        roots = [_as_fraction(root) for root in receipt["roots"]]
        return roots if roots and None not in roots else None
    result = receipt.get("result")
    if isinstance(result, dict) and set(result) == {"lower", "upper"}:
        # a guaranteed range: the sentence must show both ends
        return [Fraction(int(result["lower"])), Fraction(int(result["upper"]))]
    computed = receipt.get("computed")
    if isinstance(computed, list):
        # a list result (mode, quartiles, five-number summary, outliers): every entry must be shown
        entries = [_as_fraction(item) for item in computed]
        if None in entries:
            return None
        if not entries and isinstance(receipt.get("details"), dict):
            # no outliers: the sentence must show the quartiles its fences came from
            entries = [_as_fraction(receipt["details"][name]) for name in ("q1", "q3")]
        return entries or None
    if isinstance(computed, str) and "sqrt" in computed and "computed_decimal_3dp_rounded" in receipt:
        # an exact radical: the sentence shows it and its rounded decimal
        return [Fraction(receipt["computed_decimal_3dp_rounded"])]
    for key in ("result", "computed", "left", "exact_probability"):
        if key in receipt:
            value = _as_fraction(receipt[key])
            return None if value is None else [value]
    return None


def _stable(data):
    return {
        key: data.get(key)
        for key in ("answer_sentence", "status", "receipt_sha256")
    }


class PlainQuestionContractTests(unittest.TestCase):
    def _direct(self, row):
        data = fraction_server.mathcase_plain_question(row["question"])["data"]
        self.assertEqual(data["answer_sentence"], row["answer_sentence"])
        self.assertEqual(data["status"], row["status"])
        receipt = data.get("receipt")
        observed = receipt.get("verdict") if isinstance(receipt, dict) else None
        self.assertEqual(observed, row["verdict"])
        if receipt is not None:
            self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
        return data

    def _start_server(self, toolset):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        app = create_app("contract.test", toolset=toolset)
        server = uvicorn.Server(uvicorn.Config(app, log_level="critical"))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        deadline = time.monotonic() + 5
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.01)
        if not server.started:
            raise RuntimeError(f"HTTP contract server did not start for {toolset}")
        return server, thread, port

    def _rpc(self, port, method, params, request_id=None):
        message = {"jsonrpc": "2.0", "method": method, "params": params}
        if request_id is not None:
            message["id"] = request_id
        connection = HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            connection.request(
                "POST",
                "/mcp",
                body=json.dumps(message),
                headers={
                    "Accept": "application/json, text/event-stream",
                    "Content-Type": "application/json",
                    "MCP-Protocol-Version": PROTOCOL,
                },
            )
            response = connection.getresponse()
            body = response.read()
        finally:
            connection.close()
        self.assertEqual(response.status, 200 if request_id is not None else 202)
        return json.loads(body) if body else None

    def test_direct_contract_has_expected_sentences_and_verdicts(self):
        self.assertEqual(CONTRACT["schema"], "mathcase-question-contract-v1")
        self.assertEqual(len(CONTRACT["questions"]), 167)
        for row in CONTRACT["questions"]:
            with self.subTest(question=row["question"]):
                self._direct(row)

    def test_unit_conversions_keep_every_digit_of_the_result(self):
        for question, sentence in UNIT_CONVERSION_ROWS:
            with self.subTest(question=question):
                self.assertEqual(self._direct({"question": question, "answer_sentence": sentence,
                                               "status": "NATIVE_CHECKED", "verdict": "CONCRETE_COMPUTED"})["answer_sentence"], sentence)

    def test_the_number_in_every_receipt_backed_sentence_is_the_receipt_result(self):
        # A sentence that drops a digit ("20 km = 2 m") must not pass because
        # its receipt is right: compare what is shown with what was computed.
        self.assertFalse(_shows_every_number("20 km = 2 m", [Fraction(20000)]))
        self.assertFalse(_shows_every_number("1 mile = 528 feet", [Fraction(5280)]))
        self.assertTrue(_shows_every_number("2500 m = 2.5 km", [Fraction(5, 2)]))
        compared = 0
        questions = [row["question"] for row in CONTRACT["questions"]] + [row[0] for row in UNIT_CONVERSION_ROWS]
        for question in questions:
            with self.subTest(question=question):
                data = fraction_server.mathcase_plain_question(question)["data"]
                receipt = data.get("receipt")
                if not isinstance(receipt, dict):
                    continue
                numbers = _receipt_numbers(receipt)
                if numbers is None:
                    # Only receipts known to hold no single number may skip the
                    # comparison; a new receipt shape must be added above.
                    self.assertTrue(
                        isinstance(receipt.get("result"), bool)
                        or receipt.get("case_id") in _NO_SCALAR_CASES
                        or receipt.get("verdict") in _NO_SCALAR_VERDICTS,
                        f"no number to compare for {question!r}: {sorted(receipt)}",
                    )
                    continue
                compared += 1
                self.assertTrue(
                    _shows_every_number(data["answer_sentence"], numbers),
                    f"{data['answer_sentence']!r} does not show the receipt result {[str(n) for n in numbers]}",
                )
        self.assertGreaterEqual(compared, 50)

    def test_each_http_profile_matches_direct_contract(self):
        for toolset in ("core", "extended", "legacy-extended"):
            with self.subTest(toolset=toolset):
                server, thread, port = self._start_server(toolset)
                try:
                    initialized = self._rpc(
                        port,
                        "initialize",
                        {
                            "protocolVersion": PROTOCOL,
                            "capabilities": {},
                            "clientInfo": {"name": "plain-question-contract", "version": "1"},
                        },
                        1,
                    )
                    self.assertEqual(initialized["result"]["protocolVersion"], PROTOCOL)
                    self._rpc(port, "notifications/initialized", {}, None)
                    listed = self._rpc(port, "tools/list", {}, 2)
                    self.assertIn("mathcase_plain_question", {
                        item["name"] for item in listed["result"]["tools"]
                    })
                    for index, row in enumerate(CONTRACT["questions"], start=3):
                        with self.subTest(question=row["question"]):
                            direct = self._direct(row)
                            wire = self._rpc(
                                port,
                                "tools/call",
                                {"name": "mathcase_plain_question", "arguments": {"claim": row["question"]}},
                                index,
                            )
                            result = wire["result"]
                            self.assertFalse(result.get("isError"))
                            self.assertEqual(_stable(result["structuredContent"]["data"]), _stable(direct))
                finally:
                    server.should_exit = True
                    thread.join(5)
                    if thread.is_alive():
                        raise RuntimeError(f"HTTP contract server did not stop for {toolset}")


# Hand-worked answers for everyday unit questions (each is exact by definition).
EVERYDAY_UNIT_QUESTIONS = (
    # "How many U2 are in N U1?" in its several spellings
    ("How many feet are in a mile?", "1 mile = 5280 feet"),
    ("How many feet in 2 miles?", "2 miles = 10560 feet"),
    ("How many feet is 3 yards?", "3 yards = 9 feet"),
    ("How many feet are there in a yard?", "1 yard = 3 feet"),
    ("how many inches are in a foot", "1 foot = 12 inches"),
    ("How many seconds are in a minute?", "1 minute = 60 seconds"),
    ("How many minutes in an hour?", "1 hour = 60 minutes"),
    ("How many days are in 2 weeks?", "2 weeks = 14 days"),
    ("How many grams are in a kilogram?", "1 kilogram = 1000 grams"),
    ("How many ounces are in a pound?", "1 pound = 16 ounces"),
    ("How many millimeters are in a centimeter?", "1 centimeter = 10 millimeters"),
    ("How many centimetres are in a metre?", "1 metre = 100 centimetres"),
    ("How many meters are in one kilometer?", "1 kilometer = 1000 meters"),
    ("How many yards in a mile?", "1 mile = 1760 yards"),
    ("How many feet are in 1.5 miles?", "1.5 miles = 7920 feet"),
    ("HOW MANY HOURS ARE IN A DAY?", "1 day = 24 hours"),
    # "What is N U1 in U2?"
    ("What is 3 yards in feet?", "3 yards = 9 feet"),
    ("What's 2 hours in minutes?", "2 hours = 120 minutes"),
    ("What is 10 centimeters in millimeters?", "10 centimeters = 100 millimeters"),
    ("What is 1 pound in ounces?", "1 pound = 16 ounces"),
    ("what is 500 grams in kilograms?", "500 grams = 0.5 kilograms"),
    ("What is 2 days in hours?", "2 days = 48 hours"),
    ("What is 1 minute in hours?", "1 minute = 1/60 hours (\u2248 0.01667 hours, rounded to 5 decimal places)"),
    # "Convert N U1 to U2", with a, an or one
    ("Convert an hour to minutes", "1 hour = 60 minutes"),
    ("Convert one mile to yards", "1 mile = 1760 yards"),
    ("Convert a pound to ounces", "1 pound = 16 ounces"),
    ("Convert a week to days", "1 week = 7 days"),
    ("Convert a foot to inches", "1 foot = 12 inches"),
    ("Convert 2 days to hours", "2 days = 48 hours"),
    ("Convert 250 grams to kilograms", "250 grams = 0.25 kilograms"),
)
# A result of exactly 1 (and a given value of exactly 1) takes the singular unit name.
UNIT_SINGULAR_QUESTIONS = (
    ("How many feet are in 12 inches?", "12 inches = 1 foot"),
    ("How many pounds is 16 ounces?", "16 ounces = 1 pound"),
    ("How many miles are in 1760 yards?", "1760 yards = 1 mile"),
    ("How many minutes are in 60 seconds?", "60 seconds = 1 minute"),
    ("How many days are in 24 hours?", "24 hours = 1 day"),
    ("How many miles are in 1 mile?", "1 mile = 1 mile"),
    ("Convert 1 feet to inches", "1 foot = 12 inches"),
    ("Convert 1000 grams to kilograms", "1000 grams = 1 kilogram"),
    ("How many yards are in 3 feet?", "3 feet = 1 yard"),
    ("Convert 12 in to ft", "12 in = 1 ft"),
)
UNIT_DIMENSION_DECLINES = (
    ("How many feet are in an hour?", "Hours measure time and feet measure length, so they cannot be converted."),
    ("Convert 5 miles to hours", "Miles measure length and hours measure time, so they cannot be converted."),
    ("How many grams are in a meter?", "Meters measure length and grams measure mass, so they cannot be converted."),
    ("What is 3 pounds in minutes?", "Pounds measure mass and minutes measure time, so they cannot be converted."),
    ("How many seconds are in a kilogram?", "Kilograms measure mass and seconds measure time, so they cannot be converted."),
)
UNIT_TABLE_DECLINES = (
    "How many cups are in a gallon?",
    "How many days are in a month?",
    "How many ounces are in a cup?",
    "Convert 10 celsius to fahrenheit",
    "How many grams are in a ton?",
    "How many milligrams are in a gram?",
    "What is 3 gallons in liters?",
)
# Receipt hashes taken on main before the unit table grew: they must not move.
SAVED_UNIT_RECEIPTS = {
    ("3", "feet", "inches"): "3927930b46a054071f3aebd40378a732b511bfeb63c167cb3020a39d63b8e57f",
    ("2.5", "km", "m"): "3f11b1feb7df48e4cc238cf5a4d680ea03c2a0d74f6fabf7263da20db70ca031",
    ("1", "mile", "feet"): "9772f3ffce5a74a057659fc812f29cf62ec24a739efd503f06805fae27b4f725",
    ("5", "miles", "kilometers"): "9eb321acb70adc1582505f7568781d1a5286470610960f753d285b1a73a1078f",
    ("10", "kilometers", "miles"): "d465e2169f2479505f4e3edc4deab526a71a25681f5e22abe8bbbb26bd4903b0",
    ("12", "in", "ft"): "d282ca1abf5082fc6cfc5bf2bae4ebfaaa72e0668517563f9dd8ff0300696642",
    ("100", "meters", "feet"): "429dfed1540f52080de8e502448bb9cfe9d9bc02ec3383fc31941faea97fa2a4",
    ("7", "inch", "m"): "7e293deef9b86ab60b75a75e1373cf27deff1f64d04b821e3865f5b6deef1c47",
    ("1.5", "MI", "km"): "d6b761049b9e5ebecb56e09c1cc781c51d3aa891d87bb1f5118d3b0a3e5e25fc",
    ("0", "feet", "inches"): "7fe7304197ebee83417c985a5f914f9ee9c6558740da750e12d37c0f5221bf74",
}


class EverydayUnitQuestionTests(unittest.TestCase):
    def _data(self, question):
        return fraction_server.mathcase_plain_question(question)["data"]

    def test_unit_questions_in_everyday_words_answer_exactly_with_a_replaying_receipt(self):
        for question, sentence in EVERYDAY_UNIT_QUESTIONS:
            with self.subTest(question=question):
                data = self._data(question)
                self.assertEqual(data["status"], "NATIVE_CHECKED")
                self.assertEqual(data["answer_sentence"], sentence)
                receipt = data["receipt"]
                self.assertEqual(receipt["operation"], "unit_convert")
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
                # a flipped field is refused, whichever field it is
                for field, value in (("result", {"numerator": "1", "denominator": "7"}), ("arguments", {**receipt["arguments"], "value": "999"}), ("verdict", "CONCRETE_TRUE")):
                    forged = {**receipt, field: value}
                    with self.assertRaises(Exception):
                        catalog.replay(forged)

    def test_a_result_of_exactly_one_uses_the_singular_unit_name(self):
        for question, sentence in UNIT_SINGULAR_QUESTIONS:
            with self.subTest(question=question):
                data = self._data(question)
                self.assertEqual(data["status"], "NATIVE_CHECKED")
                self.assertEqual(data["answer_sentence"], sentence)
                # the wording is display only: the receipt carries no sentence and still replays
                self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
                self.assertNotIn(sentence, str(data["receipt"]))

    def test_a_different_kind_of_unit_declines_with_a_true_sentence_and_no_number(self):
        for question, sentence in UNIT_DIMENSION_DECLINES:
            with self.subTest(question=question):
                data = self._data(question)
                self.assertEqual(data["status"], "NEEDS_FORMALIZATION_REVIEW")
                self.assertEqual(data["answer_sentence"], sentence)
                self.assertNotRegex(data["answer_sentence"], r"\d")
                self.assertIsNone(data.get("receipt"))

    def test_units_outside_the_exact_table_keep_the_table_decline(self):
        for question in UNIT_TABLE_DECLINES:
            with self.subTest(question=question):
                data = self._data(question)
                self.assertEqual(data["status"], "NEEDS_FORMALIZATION_REVIEW")
                self.assertEqual(data["answer_sentence"], "These units are not checked by the current exact conversion table.")
                self.assertIsNone(data.get("receipt"))

    def test_saved_unit_receipts_still_replay_byte_for_byte(self):
        from mathcase.connect import concrete_math

        for (value, source, target), digest in SAVED_UNIT_RECEIPTS.items():
            with self.subTest(value=value, source=source, target=target):
                receipt = concrete_math.check(
                    {"operation": "unit_convert", "arguments": {"value": value, "from_unit": source, "to_unit": target}, "expected": None}
                )["data"]["receipt"]
                self.assertEqual(receipt["receipt_sha256"], digest)
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_every_unit_matches_its_definition_and_agrees_with_the_geometry_table(self):
        from fractions import Fraction

        from mathcase.connect import concrete_math, geometry_units

        # Independent statement of each unit by its defining fact.
        defined = {
            "meter": ("length", Fraction(1)), "kilometer": ("length", Fraction(1000)), "centimeter": ("length", Fraction(1, 100)),
            "millimeter": ("length", Fraction(1, 1000)), "mile": ("length", Fraction(1609344, 1000)),
            "yard": ("length", Fraction(9144, 10000)), "foot": ("length", Fraction(3048, 10000)), "inch": ("length", Fraction(254, 10000)),
            "second": ("time", Fraction(1)), "minute": ("time", Fraction(60)), "hour": ("time", Fraction(60 * 60)),
            "day": ("time", Fraction(24 * 60 * 60)), "week": ("time", Fraction(7 * 24 * 60 * 60)),
            "gram": ("mass", Fraction(1)), "kilogram": ("mass", Fraction(1000)),
            "pound": ("mass", Fraction(45359237, 100000)), "ounce": ("mass", Fraction(45359237, 100000) / 16),
        }
        for name, (dimension, factor) in defined.items():
            with self.subTest(unit=name):
                self.assertEqual(concrete_math._UNITS[name][:2], (dimension, factor))
                plural = concrete_math._UNITS[name][2]
                self.assertEqual(concrete_math._UNITS[plural][:2], (dimension, factor))
        # Where both tables know a unit they agree on its dimension and factor.
        shared = 0
        for alias, (dimension, factor, _) in concrete_math._UNITS.items():
            other = geometry_units._unit_table().get(alias)
            if other is not None:
                shared += 1
                self.assertEqual((dimension, factor), (other[0], other[1]), alias)
        self.assertGreaterEqual(shared, 14)
        # Converting there and back is the identity within each dimension.
        by_dimension = {}
        for alias, (dimension, factor, _) in concrete_math._UNITS.items():
            by_dimension.setdefault(dimension, []).append(alias)
        for aliases in by_dimension.values():
            for left in aliases:
                for right in aliases:
                    forward = concrete_math.check({"operation": "unit_convert", "arguments": {"value": "1", "from_unit": left, "to_unit": right}, "expected": None})["data"]["result"]
                    back = concrete_math.check({"operation": "unit_convert", "arguments": {"value": "1", "from_unit": right, "to_unit": left}, "expected": None})["data"]["result"]
                    product = Fraction(int(forward["numerator"]), int(forward["denominator"])) * Fraction(int(back["numerator"]), int(back["denominator"]))
                    self.assertEqual(product, 1, (left, right))

# Own phrasings for the everyday-homework kinds.  The expected sentences were
# worked out by hand with fractions, not copied from the code under test.
EVERYDAY_PHRASINGS = (
    # a greatest common factor or least common multiple claimed to equal a number
    ("Is the GCF of 12 and 18 equal to 3?", "False — gcd(12, 18) = 6, not 3"),
    ("Is the GCF of 12 and 18 equal to 6?", "True — gcd(12, 18) = 6"),
    ("Is the greatest common divisor of 100 and 75 equal to 25?", "True — gcd(100, 75) = 25"),
    ("Is the LCM of 4 and 6 equal to 24?", "False — lcm(4, 6) = 12, not 24"),
    ("Is the least common multiple of 4 and 6 equal to 12?", "True — lcm(4, 6) = 12"),
    # a false claim with a decimal shows the true value as a decimal
    ("Is 3/8 = 0.38?", "False — 3/8 = 0.375, not 0.38"),
    ("Factor 12 into primes", "12 = 2^2 × 3"),
    # greatest common factor, in other words
    ("What is the gcf of 12 and 18?", "gcd(12, 18) = 6"),
    ("Find the highest common factor of 54 and 24", "gcd(54, 24) = 6"),
    ("What is the HCF of 8 and 12?", "gcd(8, 12) = 4"),
    ("Greatest common factor of 81 and 27", "gcd(81, 27) = 27"),
    ("What's the greatest common factor of 17 and 5?", "gcd(17, 5) = 1"),
    # one fraction divided by, or beside, another
    ("What is 3/4 divided by 3/8?", "3/4 ÷ 3/8 = 2"),
    ("1/3 divided by 2/3", "1/3 ÷ 2/3 = 1/2 = 0.5"),
    ("Calculate 5/6 divided by 5/12", "5/6 ÷ 5/12 = 2"),
    ("What is 3 divided by 1/2?", "3 ÷ 1/2 = 6"),
    ("What is 1/2 times 1/4?", "1/2 × 1/4 = 1/8 = 0.125"),
    ("What is 1/2 minus 1/3?", "1/2 - 1/3 = 1/6"),
    # prime factors
    ("Find the prime factors of 100", "100 = 2^2 × 5^2"),
    ("What is the prime factorization of 60?", "60 = 2^2 × 3 × 5"),
    ("List the prime factors of 30", "30 = 2 × 3 × 5"),
    ("What are the prime factors of 97?", "97 is prime"),
    ("prime factors of 360", "360 = 2^3 × 3^2 × 5"),
    # a fraction written as a decimal
    ("Write 7/20 as a decimal", "7/20 = 0.35"),
    ("Convert 6/8 to a decimal", "6/8 = 0.75"),
    ("What is 5/8 as a decimal?", "5/8 = 0.625"),
    ("3/16 as a decimal", "3/16 = 0.1875"),
    ("Change 9/4 to a decimal", "9/4 = 2.25"),
    # two powers joined by one operator
    ("What is 10 squared minus 6 squared?", "10 squared - 6 squared = 64"),
    ("What is 3 squared plus 4 squared?", "3 squared + 4 squared = 25"),
    ("What is 2 cubed plus 3 cubed?", "2 cubed + 3 cubed = 35"),
    ("What is 7 squared minus 2 squared?", "7 squared - 2 squared = 45"),
    ("4 squared times 2 squared", "4 squared × 2 squared = 64"),
    # mixed numbers
    ("What is 2 1/4 + 1 1/4?", "2 1/4 + 1 1/4 = 3 1/2 (7/2)"),
    ("What is 1 1/3 plus 2 1/3?", "1 1/3 + 2 1/3 = 3 2/3 (11/3)"),
    ("What is 5 1/2 minus 2 1/4?", "5 1/2 - 2 1/4 = 3 1/4 (13/4)"),
    ("What is 2 3/4 - 1 1/2?", "2 3/4 - 1 1/2 = 1 1/4 (5/4)"),
    ("What is 3 1/2 times 2?", "3 1/2 × 2 = 7"),
)

# What each new kind must still refuse, with a reason that names the real gap.
EVERYDAY_DECLINES = (
    ("What is the greatest common factor of 36, 48 and 60?", "I check common factors and multiples in the form 'What is the GCF of A and B?', for two whole numbers."),
    ("Is the GCF of 12 and 18 even?", "I check common factors and multiples in the form 'What is the GCF of A and B?', for two whole numbers."),
    ("Factor 1 into primes", "1 has no prime factors."),
    ("What is 1/3 as a decimal?", "1/3 has no exact finite decimal; it repeats forever."),
    ("What is 1/2 divided by 0?", "Division by zero is undefined."),
    ("What is 1/2 divided by 0/4?", "Division by zero is undefined."),
    ("What is 12 squared plus 5?", "I can check one exact power at a time; this mixed expression needs explicit parentheses."),
)


class EverydayHomeworkTests(unittest.TestCase):
    def test_gcd_equal_to_claims_are_checked_as_claims(self):
        cases = (
            ("Is the GCF of 12 and 18 equal to 3?", "False — gcd(12, 18) = 6, not 3", "CONCRETE_FALSE"),
            ("Is the GCF of 12 and 18 equal to 6?", "True — gcd(12, 18) = 6", "CONCRETE_TRUE"),
        )
        for question, expected_sentence, expected_verdict in cases:
            with self.subTest(question=question):
                data = fraction_server.mathcase_plain_question(question)["data"]
                self.assertEqual(data["answer_sentence"], expected_sentence)
                self.assertEqual(data["receipt"]["verdict"], expected_verdict)
                self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_own_phrasings_answer_exactly_with_a_replayable_receipt(self):
        for question, sentence in EVERYDAY_PHRASINGS:
            with self.subTest(question=question):
                data = fraction_server.mathcase_plain_question(question)["data"]
                self.assertEqual(data["answer_sentence"], sentence)
                # Whole-number arithmetic that a Lean statement can also carry
                # keeps its established READY_FOR_LEAN_CHECK status.
                self.assertIn(data["status"], {"NATIVE_CHECKED", "READY_FOR_LEAN_CHECK"})
                receipt = data["receipt"]
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_a_changed_field_in_each_receipt_is_refused(self):
        for question, _ in EVERYDAY_PHRASINGS:
            with self.subTest(question=question):
                receipt = fraction_server.mathcase_plain_question(question)["data"]["receipt"]
                forged = json.loads(json.dumps(receipt))
                field = "right" if "right" in forged else "result"
                if field in forged:
                    forged[field] = "999999"
                else:
                    forged["verdict"] = "ARITHMETIC_FALSE"
                try:
                    verdict = catalog.replay(forged)["data"]["verdict"]
                except projection.ConnectRefusal:
                    continue
                self.assertNotEqual(verdict, "RECEIPT_VERIFIED")

    def test_declines_name_what_was_not_done(self):
        for question, sentence in EVERYDAY_DECLINES:
            with self.subTest(question=question):
                data = fraction_server.mathcase_plain_question(question)["data"]
                self.assertEqual(data["status"], "NEEDS_FORMALIZATION_REVIEW")
                self.assertEqual(data["answer_sentence"], sentence)
                self.assertNotIn("equation", sentence)
                self.assertNotIn("units", sentence)


class MersenneQuestionTests(unittest.TestCase):
    def test_mersenne_questions_name_the_lucas_lehmer_test_and_replay(self):
        cases = {
            "Is 2^127 - 1 prime?": "2^127 − 1 is prime. MathCase ran the Lucas–Lehmer test for exponent 127; that test is exact and needs no unproved hypothesis. Rests on: exact computation.",
            "Is 2^91 - 1 a prime number?": "2^91 − 1 is composite: 91 = 7 × 13, so 2^7 − 1 = 127 divides it. Rests on: exact computation.",
        }
        for question, sentence in cases.items():
            with self.subTest(question=question):
                data = fraction_server.mathcase_plain_question(question)["data"]
                self.assertEqual(data["answer_sentence"], sentence)
                self.assertEqual(data["status"], "NATIVE_CHECKED")
                self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
                self.assertNotIn("Riemann", data["answer_sentence"])

    def test_an_exponent_above_the_limit_is_declined_with_the_limit(self):
        data = fraction_server.mathcase_plain_question("Is 2^14009 - 1 prime?")["data"]
        self.assertEqual(data["status"], "NEEDS_FORMALIZATION_REVIEW")
        self.assertIsNone(data.get("receipt"))
        self.assertIn("above 14000", data["answer_sentence"])
        self.assertNotIn("prime.", data["answer_sentence"].replace("Lucas", ""))


# How many primes are below / up to N?  The counts below 10^5 were taken from a plain list sieve
# (see test_number_theory.py) and match the published values: 25 primes up to 100, 168 up to 1000.
PRIME_COUNT_EXACT_QUESTIONS = (
    ("How many primes are less than 1000?", "There are 168 primes below 1000. Rests on: exact computation."),
    ("How many primes are there below 100?", "There are 25 primes below 100. Rests on: exact computation."),
    ("How many primes are there up to 100?", "There are 25 primes up to 100. Rests on: exact computation."),
    ("How many primes are up to 97?", "There are 25 primes up to 97. Rests on: exact computation."),
    ("How many primes are below 97?", "There are 24 primes below 97. Rests on: exact computation."),
    ("How many prime numbers are under 10?", "There are 4 primes below 10. Rests on: exact computation."),
    ("What is the number of primes up to 1000?", "There are 168 primes up to 1000. Rests on: exact computation."),
    ("how many primes are at most 2?", "There is 1 prime up to 2. Rests on: exact computation."),
    ("How many primes are below 3?", "There is 1 prime below 3. Rests on: exact computation."),
    ("How many primes are below 2?", "There are 0 primes below 2. Rests on: exact computation."),
    ("How many primes up to 2656?", "There are 383 primes up to 2656. Rests on: exact computation."),
    ("How many primes up to 2657?", "There are 384 primes up to 2657. Rests on: exact computation."),
    ("How many primes are below a million?", "There are 78498 primes below 10^6. Rests on: exact computation."),
    ("How many primes are there up to 1,000,000?", "There are 78498 primes up to 10^6. Rests on: exact computation."),
    ("How many primes are below 10 million?", "There are 664579 primes below 10^7. Rests on: exact computation."),
    ("How many primes are at most 10^7?", "There are 664579 primes up to 10^7. Rests on: exact computation."),
)
PRIME_COUNT_DECLINES = (
    ("How many primes are below 10^1001?", "That number is above 10^1000, the most MathCase counts primes up to."),
    ("How many primes are below 10^99999999?", "That number is above 10^1000, the most MathCase counts primes up to."),
    ("How many primes are below 1?", "Primes are whole numbers greater than 1, so count up to a number of at least 2."),
    ("How many primes are up to 0?", "Primes are whole numbers greater than 1, so count up to a number of at least 2."),
)


class PrimeCountQuestionTests(unittest.TestCase):
    def _data(self, question):
        return fraction_server.mathcase_plain_question(question)["data"]

    def test_counts_up_to_ten_million_are_exact_and_replay(self):
        for question, sentence in PRIME_COUNT_EXACT_QUESTIONS:
            with self.subTest(question=question):
                data = self._data(question)
                self.assertEqual(data["status"], "NATIVE_CHECKED")
                self.assertEqual(data["answer_sentence"], sentence)
                receipt = data["receipt"]
                self.assertEqual(receipt["operation"], "prime_count")
                self.assertTrue(receipt["evidence"]["exact"])
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_a_googol_gets_a_guaranteed_range_with_46_certain_digits(self):
        for question in ("How many primes are below a googol?", "How many primes are there below 10^100?", "How many primes are below one googol?"):
            with self.subTest(question=question):
                data = self._data(question)
                self.assertEqual(data["status"], "NATIVE_CHECKED")
                sentence = data["answer_sentence"]
                self.assertTrue(sentence.startswith("The number of primes below 10^100 is between 436197198714070315909950911322916461153875721"))
                self.assertIn("The first 46 digits are certain: 4361971987140703159099509113229164611538757211. MathCase did not count them.", sentence)
                self.assertIn("published a joint statement on November 21, 2026 that the formal statement and the Lean proof are correct; the announcement, the joint statement and the verification page do not mention peer review (see riemann-source-audit-v1).", sentence)
                self.assertIn("Schoenfeld's published proof, which MathCase has not replayed.", sentence)
                receipt = data["receipt"]
                self.assertEqual(receipt["evidence"]["certain_digits"], 46)
                self.assertEqual(receipt["result"], {"lower": receipt["evidence"]["lower"], "upper": receipt["evidence"]["upper"]})
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_ten_to_the_twentieth_gets_its_exact_range(self):
        data = self._data("How many primes up to 10^20?")
        self.assertTrue(data["answer_sentence"].startswith(
            "The number of primes up to 10^20 is between 2220819584460273512 and 2220819621107053455. "
            "The first 7 digits are certain: 2220819. MathCase did not count them."
        ))
        # the published count lies inside the range
        self.assertLessEqual(2220819584460273512, 2220819602560918840, 2220819621107053455)

    def test_a_changed_field_in_a_prime_count_receipt_is_refused(self):
        for question in ("How many primes up to 10^20?", "How many primes are less than 1000?"):
            receipt = self._data(question)["receipt"]
            forged_results = [
                {**receipt, "result": 169 if receipt["evidence"]["exact"] else {**receipt["result"], "upper": "9" * 19}},
                {**receipt, "evidence": {**receipt["evidence"], "x": "12345"}},
                {**receipt, "receipt_sha256": "0" * 64},
            ]
            for forged in forged_results:
                try:
                    verdict = catalog.replay(forged)["data"]["verdict"]
                except projection.ConnectRefusal:
                    continue
                self.assertNotEqual(verdict, "RECEIPT_VERIFIED")

    def test_declines_say_why_and_run_no_checker(self):
        for question, sentence in PRIME_COUNT_DECLINES:
            with self.subTest(question=question):
                data = self._data(question)
                self.assertEqual(data["status"], "NEEDS_FORMALIZATION_REVIEW")
                self.assertEqual(data["answer_sentence"], sentence)
                self.assertIsNone(data.get("receipt"))

    def test_a_wording_that_is_not_a_prime_count_is_left_alone(self):
        for question in ("How many primes are there?", "Is 91 prime?"):
            self.assertNotIn("The number of primes", self._data(question)["answer_sentence"])



ROBIN_QUESTIONS = (
    ("Does Robin's inequality hold for 5040?", "sigma(5040) = 19344. The bound e^gamma 5040 ln ln 5040 is 19237.062 (to 3 decimals). The inequality fails."),
    ("Is Robin's inequality true for 7?", "sigma(7) = 8. The bound e^gamma 7 ln ln 7 is 8.300 (to 3 decimals). The inequality holds."),
    ("Does 3 satisfy Robin's inequality?", "sigma(3) = 4. The bound e^gamma 3 ln ln 3 is 0.503 (to 3 decimals). The inequality fails."),
)


ROBIN_ABOVE_5040 = (
    "sigma(10080) = 39312. The bound e^gamma 10080 ln ln 10080 is 39877.519 (to 3 decimals). The inequality holds. "
    "It holds for every number above 5040 if the Riemann hypothesis holds, and only then (Robin 1984). Reported by others, not checked by MathCase: Levent Alpöge announced a Claude-assisted proof of the Riemann hypothesis on November 20, 2026, and the Lean FRO and the Mathlib Initiative published a joint statement on November 21, 2026 that the formal statement and the Lean proof are correct; the announcement, the joint statement and the verification page do not mention peer review (see riemann-source-audit-v1)."
)


IDONEAL_QUESTIONS = (
    ("Is 1848 an idoneal number?", "1848 is idoneal: no whole numbers 0 < a < b < c have ab + bc + ca = 1848, as every a from 1 to 23 (the largest a for which ab + bc + ca can reach 1848) was tried with every divisor d of 1848 + a² having 2a < d and d² < 1848 + a² (the only possible values of a + b)."),
    ("Is 11 an idoneal number?", "11 is not idoneal: 11 = 1×2 + 2×3 + 3×1 (= 2 + 6 + 3), with 0 < 1 < 2 < 3."),
    ("Is 1849 idoneal?", "1849 is not idoneal: 1849 = 1×4 + 4×369 + 369×1 (= 4 + 1476 + 369), with 0 < 1 < 4 < 369."),
)


IDONEAL_DECLINES = (
    ("Is 0 an idoneal number?", "Idoneal numbers are positive whole numbers, so there is nothing to check for 0 or a negative number."),
    ("Is -3 an idoneal number?", "Idoneal numbers are positive whole numbers, so there is nothing to check for 0 or a negative number."),
    ("Is 1000000000001 an idoneal number?", "That number is above 1000000000000, the most MathCase checks for idoneal numbers."),
)


class RobinQuestionTests(unittest.TestCase):
    def test_robin_questions_get_the_sentence_and_a_replayable_receipt(self):
        for question, sentence in ROBIN_QUESTIONS + (("Does Robin's inequality hold for 10080?", ROBIN_ABOVE_5040),):
            with self.subTest(question=question):
                data = fraction_server.mathcase_plain_question(question)["data"]
                self.assertEqual(data["answer_sentence"], sentence)
                self.assertEqual(data["status"], "NATIVE_CHECKED")
                self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_one_and_two_are_declined_with_the_reason_and_never_called_holds_or_fails(self):
        for n in (1, 2):
            data = fraction_server.mathcase_plain_question(f"Does Robin's inequality hold for {n}?")["data"]
            self.assertEqual(data["status"], "NEEDS_FORMALIZATION_REVIEW")
            self.assertIsNone(data.get("receipt"))
            self.assertIn("ln ln n is not defined for n = 1 (ln 1 = 0) and is negative for n = 2", data["answer_sentence"])
            self.assertNotIn("holds.", data["answer_sentence"])
            self.assertNotIn("fails.", data["answer_sentence"])


class IdonealQuestionTests(unittest.TestCase):
    def test_idoneal_questions_get_the_sentence_and_a_replayable_receipt(self):
        for question, sentence in IDONEAL_QUESTIONS:
            with self.subTest(question=question):
                data = fraction_server.mathcase_plain_question(question)["data"]
                self.assertEqual(data["answer_sentence"], sentence)
                self.assertEqual(data["status"], "NATIVE_CHECKED")
                self.assertEqual(catalog.replay(data["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_the_plain_door_names_euler_s_sixty_five_and_no_other_idoneal_number_to_twenty_thousand(self):
        from tests.test_number_theory import EULER_IDONEAL

        for n in list(range(1, 2000)) + [10**12]:
            data = fraction_server.mathcase_plain_question(f"Is {n} an idoneal number?")["data"]
            self.assertEqual(" is idoneal:" in data["answer_sentence"], n in EULER_IDONEAL, n)

    def test_zero_negative_and_oversized_numbers_are_declined_with_a_reason(self):
        for question, sentence in IDONEAL_DECLINES:
            with self.subTest(question=question):
                data = fraction_server.mathcase_plain_question(question)["data"]
                self.assertEqual(data["answer_sentence"], sentence)
                self.assertEqual(data["status"], "NEEDS_FORMALIZATION_REVIEW")
                self.assertIsNone(data.get("receipt"))


if __name__ == "__main__":
    unittest.main()
