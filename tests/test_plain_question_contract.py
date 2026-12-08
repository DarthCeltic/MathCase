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
_NO_SCALAR_CASES = {"polynomial-derivative", "integer-primality-factorization"}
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
        self.assertEqual(len(CONTRACT["questions"]), 84)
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


if __name__ == "__main__":
    unittest.main()
