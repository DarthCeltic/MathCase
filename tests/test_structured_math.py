from __future__ import annotations

from fractions import Fraction
import random
import unittest

from mathcase.connect import catalog, fraction_server, structured_math
from mathcase.connect.projection import ConnectRefusal


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _independent_binary(left: Fraction, operator: str, right: Fraction) -> Fraction:
    if operator == "+":
        return left + right
    if operator == "-":
        return left - right
    if operator == "*":
        return left * right
    if right == 0:
        raise ZeroDivisionError
    return left / right


class StructuredMathTests(unittest.TestCase):
    def test_generated_closed_expressions_have_independent_fraction_oracles(self):
        rng = random.Random(20261206)
        operators = ["+", "-", "*", "/"]
        checked = 0
        for index in range(240):
            left = Fraction(rng.randint(-20, 20), rng.randint(1, 9))
            right = Fraction(rng.randint(-20, 20), rng.randint(1, 9))
            operator = operators[index % len(operators)]
            if operator == "/" and right == 0:
                right = Fraction(1)
            expression = f"({_fraction_text(left)}) {operator} ({_fraction_text(right)})"
            expected = _independent_binary(left, operator, right)
            true = fraction_server.mathcase_check_math("evaluate", expression, _fraction_text(expected))
            self.assertEqual(true["data"]["verdict"], "STRUCTURED_TRUE")
            self.assertEqual(catalog.replay(true["data"]["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
            false_value = expected + 1
            false = fraction_server.mathcase_check_math("evaluate", expression, _fraction_text(false_value))
            self.assertEqual(false["data"]["verdict"], "STRUCTURED_FALSE")
            sentence = false["data"]["answer_sentence"]
            self.assertEqual(sentence.count("="), 1)
            self.assertIn(f"not {_fraction_text(false_value)}", sentence)
            self.assertEqual(catalog.replay(false["data"]["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
            checked += 1
        self.assertGreaterEqual(checked, 200)

    def test_generated_polynomial_identities_and_changed_inputs(self):
        rng = random.Random(20261207)
        checked = 0
        for index in range(220):
            a, b = rng.randint(-9, 9), rng.randint(-9, 9)
            left = f"(x + {a}) * (x + {b})"
            right = f"x^2 + {a + b}*x + {a * b}"
            result = fraction_server.mathcase_check_math("identity", left, right)
            self.assertEqual(result["data"]["verdict"], "STRUCTURED_TRUE")
            receipt = result["data"]["receipt"]
            self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
            changed = {**receipt, "answer": f"x^2 + {a + b}*x + {a * b + 1}"}
            with self.assertRaises(ConnectRefusal):
                catalog.replay(changed)
            forged = {**receipt, "verdict": "STRUCTURED_FALSE"}
            with self.assertRaises(ConnectRefusal):
                catalog.replay(forged)
            false = fraction_server.mathcase_check_math("simplify", "x + 1", f"x + {index + 2}")
            self.assertEqual(false["data"]["verdict"], "STRUCTURED_FALSE")
            self.assertIn("at x =", false["data"]["answer_sentence"])
            self.assertEqual(catalog.replay(false["data"]["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
            checked += 1
        self.assertGreaterEqual(checked, 200)

    def test_limits_and_invalid_formal_notation_refuse(self):
        cases = [
            ("evaluate", "", "1"),
            ("evaluate", "x + 1", "2"),
            ("evaluate", "1/0", "0"),
            ("other", "1", "1"),
            ("identity", "x + 1", "x + 1" + "!"),
        ]
        for kind, problem, answer in cases:
            with self.subTest(kind=kind, problem=problem):
                result = fraction_server.mathcase_check_math(kind, problem, answer)
                self.assertIn(result["code"], {
                    "STRUCTURED_NOTATION_INVALID", "STRUCTURED_KIND_UNSUPPORTED",
                    "STRUCTURED_DIVISION_BY_ZERO", "STRUCTURED_EVALUATE_VARIABLES_UNSUPPORTED",
                })

    def test_plain_decline_names_a_structured_kind(self):
        data = fraction_server.mathcase_plain_question("What is the area of a rectangle?")["data"]
        self.assertIsNone(data["structured_kind_hint"])
        self.assertEqual(data["category"], "geometry")
        self.assertTrue(any("Which shape and dimensions" in question for question in data["questions"]))

    def test_plain_algebra_declines_name_the_rung_two_kind(self):
        cases = [
            ("Solve x^2 - 2 = 0", "roots"),
            ("Factor x^2 - 5x + 6", "factorization"),
            ("Solve x+y=5 and x-y=1", "linear_system"),
            ("Is 2x + 3 < 11?", "inequality"),
        ]
        for question, kind in cases:
            with self.subTest(question=question):
                data = fraction_server.mathcase_plain_question(question)["data"]
                self.assertEqual(data["structured_kind_hint"], kind)
                expected_labels = {
                    "roots": "polynomial roots",
                    "factorization": "factorization",
                    "linear_system": "linear equations",
                    "inequality": "inequality",
                }
                self.assertTrue(any(f"structured form for {expected_labels[kind]}" in text for text in data["questions"]))

    def test_wire_tool_has_formal_contract(self):
        result = fraction_server.mathcase_check_math("evaluate", "2 + 2", "4")
        self.assertEqual(result["data"]["receipt"]["schema"], structured_math.SCHEMA)
        self.assertEqual(result["data"]["verdict"], "STRUCTURED_TRUE")


class IdentitySentenceNamesWhereItHoldsTests(unittest.TestCase):
    """An identity with a variable denominator holds only where both sides are defined."""

    def _sentence(self, kind, problem, answer, verdict="STRUCTURED_TRUE"):
        result = fraction_server.mathcase_check_math(kind, problem, answer)
        self.assertFalse(result.get("refused"), result)
        self.assertEqual(result["data"]["verdict"], verdict, result)
        return result["data"]["answer_sentence"]

    def test_variable_denominators_name_the_excluded_values(self):
        for kind, problem, answer, excluded in (
            ("identity", "x/x", "1", "x ≠ 0"),
            ("simplify", "x/x", "1", "x ≠ 0"),
            ("identity", "(x^2-1)/(x-1)", "x + 1", "x ≠ 1"),
            ("identity", "x^2/x", "x", "x ≠ 0"),
            ("identity", "(x^2-4)/(x+2)", "x - 2", "x ≠ -2"),
        ):
            with self.subTest(problem=problem):
                sentence = self._sentence(kind, problem, answer, "STRUCTURED_TRUE_ON_SMALLER_DOMAIN")
                self.assertIn("only", sentence)
                self.assertIn(excluded, sentence)
                self.assertNotIn("for all rational variables", sentence)

    def test_the_same_divisor_on_both_sides_keeps_the_plain_verdict(self):
        sentence = self._sentence("identity", "1/x + 1/x", "2/x")
        self.assertIn("wherever both sides are defined", sentence)
        self.assertIn("x ≠ 0", sentence)

    def test_identity_without_a_variable_denominator_invents_no_exclusion(self):
        for problem, answer in (("x + 1", "1 + x"), ("(x + 1)^2", "x^2 + 2*x + 1"), ("x/2", "x*1/2")):
            with self.subTest(problem=problem):
                sentence = self._sentence("identity", problem, answer)
                self.assertIn("for all rational variables", sentence)
                self.assertNotIn("≠", sentence)


class StoredReceiptsStillReplayTests(unittest.TestCase):
    """Every receipt of these five checkers kept anywhere in the repository verifies,
    except the ones a correction deliberately retired."""

    SCHEMAS = (
        "mathcase-calculus-v1", "mathcase-exponents-roots-v1", "mathcase-geometry-units-v1",
        "mathcase-trigonometry-v1", "mathcase-structured-math-v1",
    )
    # Issued by an earlier revision with a verdict the engine no longer gives
    # (an undefined point called a tangent line); kept as test input.
    # f52f43148957 and 3521dffd015a are receipts of the 265f836 engine, kept in
    # tests/fixtures/superseded_refusal_inputs.json: a tangent line at an undefined point, and
    # the root of 1/2 answered 1/2*sqrt(2) (an exact surd comparison the engine now judges differently).
    SUPERSEDED = {"f52f43148957", "3521dffd015a"}
    # Not a receipt any engine issued: a derivative of x^2 answered 2*x, hand-edited to the verdict
    # CALCULUS_FALSE with the digest recomputed. It is stored in the same fixture to test that a
    # self-consistent packet is still refused; it carries no issuer or engine-revision field.
    FORGED = {"4d418103bd11"}
    SUFFIXES = (".json", ".md", ".py", ".html", ".js", ".txt", ".yml", ".yaml", ".ipynb")

    def _stored(self):
        import json
        import os
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        decoder = json.JSONDecoder()
        found = {}

        def walk(value, where):
            if isinstance(value, dict):
                if value.get("schema") in self.SCHEMAS and "receipt_sha256" in value:
                    found.setdefault(value["receipt_sha256"], (where, value))
                for item in value.values():
                    walk(item, where)
            elif isinstance(value, list):
                for item in value:
                    walk(item, where)

        for folder, names, files in os.walk(root):
            names[:] = [name for name in names if name not in {".git", "node_modules", "__pycache__"}]
            for name in files:
                path = Path(folder) / name
                if path.suffix not in self.SUFFIXES or path.stat().st_size > 5_000_000:
                    continue
                try:
                    text = path.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
                if "receipt_sha256" not in text or not any(schema in text for schema in self.SCHEMAS):
                    continue
                try:
                    walk(json.loads(text), path.name)
                    continue
                except ValueError:
                    pass
                position = text.find("{")
                while position != -1:
                    try:
                        value, _end = decoder.raw_decode(text, position)
                        walk(value, path.name)
                    except ValueError:
                        pass
                    position = text.find("{", position + 1)
        return found

    def test_every_stored_receipt_verifies_or_is_listed_as_superseded(self):
        stored = self._stored()
        self.assertTrue(stored, "no stored receipt found; the scan is not looking in the right place")
        for digest, (where, packet) in stored.items():
            with self.subTest(receipt=digest[:12], file=where):
                try:
                    verdict = catalog.replay(packet)["data"]["verdict"]
                except ConnectRefusal as refusal:
                    self.assertEqual(refusal.code, "RECEIPT_SUPERSEDED", refusal.why)
                    if digest[:12] in self.FORGED:
                        self.assertEqual(refusal.fields["submitted_verdict"], "CALCULUS_FALSE")
                        self.assertNotIn("issuer", packet)
                        self.assertNotIn("engine_revision", packet)
                    else:
                        self.assertIn(digest[:12], self.SUPERSEDED)
                else:
                    self.assertEqual(verdict, "RECEIPT_VERIFIED")
                    self.assertNotIn(digest[:12], self.SUPERSEDED | self.FORGED)


class RestrictedIdentityTests(unittest.TestCase):
    """An identity that holds only where both sides are defined is true on a smaller domain, not plain true."""

    def _door(self, kind, problem, answer):
        return fraction_server.mathcase_check_math(kind, problem, answer)

    def _replays(self, result):
        return catalog.replay(result["data"]["receipt"])["data"]["verdict"] == "RECEIPT_VERIFIED"

    def test_a_variable_divisor_makes_the_verdict_restricted(self):
        import copy

        for kind, problem, answer, excluded in (
            ("identity", "x/x", "1", "x ≠ 0"),
            ("simplify", "x/x", "1", "x ≠ 0"),
            ("simplify", "(x^2-1)/(x-1)", "x + 1", "x ≠ 1"),
            ("identity", "x^2/x", "x", "x ≠ 0"),
            ("identity", "x + 0/x", "x", "x ≠ 0"),
            ("identity", "x", "x + 0/(x-2)", "x ≠ 2"),
        ):
            with self.subTest(problem=problem, answer=answer):
                result = self._door(kind, problem, answer)
                self.assertEqual(result["data"]["verdict"], "STRUCTURED_TRUE_ON_SMALLER_DOMAIN", result)
                self.assertIn(excluded, result["data"]["answer_sentence"])
                self.assertIn("only", result["data"]["answer_sentence"])
                self.assertNotIn("for all rational variables", result["data"]["answer_sentence"])
                self.assertEqual(result["data"]["receipt"]["result"]["restriction"], [excluded])
                self.assertTrue(self._replays(result))
                forged = copy.deepcopy(result["data"]["receipt"])
                forged["result"]["restriction"] = []
                with self.assertRaises(ConnectRefusal):
                    catalog.replay(forged)

    def test_without_a_divisor_it_stays_plainly_true(self):
        for kind, problem, answer in (
            ("identity", "x + 1", "1 + x"),
            ("identity", "(x + 1)^2", "x^2 + 2*x + 1"),
            ("simplify", "x/2", "x*1/2"),
            ("evaluate", "2 + 2", "4"),
        ):
            with self.subTest(problem=problem):
                result = self._door(kind, problem, answer)
                self.assertEqual(result["data"]["verdict"], "STRUCTURED_TRUE", result)
                self.assertTrue(self._replays(result))

    def test_a_wrong_identity_with_a_divisor_is_still_false(self):
        result = self._door("identity", "x/x", "2")
        self.assertEqual(result["data"]["verdict"], "STRUCTURED_FALSE", result)

    def test_algebra_kinds_refuse_a_variable_divisor_whatever_it_is(self):
        for kind, problem, answer in (
            ("roots", "x*(x-1)/(x-1)", "0"),
            ("roots", "x + 0/(x^2-2)", "0"),
            ("roots", "0/x", "0"),
            ("inequality", "x + 0/x > 0", "x > 0"),
            ("inequality", "1/(x-1) > 0", "x > 1"),
            ("factorization", "(x^2-1)/(x-1)", "x + 1"),
        ):
            with self.subTest(kind=kind, problem=problem):
                result = self._door(kind, problem, answer)
                self.assertTrue(result.get("refused"), result)


class StructuredSentenceAgreesWithReceiptTests(unittest.TestCase):
    """The values a sentence leaves out are the receipt's restriction, and are exactly where a divisor is 0."""

    def test_the_stated_exclusions_are_exactly_the_zeros_of_the_divisors(self):
        from fractions import Fraction

        for a in range(1, 8):
            for problem, answer, zero in (
                (f"(x^2-{a * a})/(x-{a})", f"x + {a}", lambda x, a=a: x == a),
                (f"(x^2-{a * a})/(x+{a})", f"x - {a}", lambda x, a=a: x == -a),
                (f"x/(x-{a})*(x-{a})", "x", lambda x, a=a: x == a),
            ):
                with self.subTest(problem=problem):
                    result = fraction_server.mathcase_check_math("identity", problem, answer)
                    self.assertEqual(result["data"]["verdict"], "STRUCTURED_TRUE_ON_SMALLER_DOMAIN", result)
                    restriction = result["data"]["receipt"]["result"]["restriction"]
                    self.assertIn(", ".join(restriction) + " only", result["data"]["answer_sentence"])
                    for k in range(-20, 21):
                        x = Fraction(k, 2)
                        stated_ok = all(
                            (x != Fraction(item.split("≠")[1].strip())) if item.startswith("x ≠") else False
                            for item in restriction
                        )
                        self.assertEqual(stated_ok, not zero(x), (restriction, x))


class RootSearchCostTests(unittest.TestCase):
    """The rational-root search is bounded before it allocates, and each divisor list is built once."""

    def test_worst_divisor_inside_the_size_limit_stays_cheap(self):
        calls = []
        original = structured_math._divisors_of

        def counting(number):
            found = original(number)
            calls.append(len(found))
            return found

        # 735134400 has 1344 divisors, the most below 10^9; x^2 + 735134400 has no real root.
        divisor = "x^2 + 735134400*x + 735134400"
        structured_math._divisors_of = counting
        try:
            result = fraction_server.mathcase_check_math("identity", f"x/({divisor})*({divisor})", "x")
        finally:
            structured_math._divisors_of = original
        self.assertEqual(result["data"]["verdict"], "STRUCTURED_TRUE_ON_SMALLER_DOMAIN", result)
        # one list for the constant term and one for the leading coefficient, never rebuilt per candidate
        self.assertLessEqual(len(calls), 4, calls)
        self.assertLessEqual(sum(calls[i] * calls[j] for i in range(len(calls)) for j in range(len(calls)) if i < j), 2_000_000, calls)


if __name__ == "__main__":
    unittest.main()
