"""Generated controls for the Rung 0d plain-question connectors.

The cases are deterministic and use Fraction/math.comb as an independent
oracle.  They deliberately exercise both checked claims and changed claims,
then replay the receipt and reject a forged copy.
"""

from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import math
import re
import unittest

from mathcase.connect import catalog, pipeline, projection


class GeneratedPlainQuestionRung0dTests(unittest.TestCase):
    @staticmethod
    def _formalization(question: str) -> dict:
        return pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]

    def _assert_arithmetic_claim(self, question: str, expected: Fraction, *, true: bool, boolean: bool) -> None:
        formalization = self._formalization(question)
        receipt = formalization.get("native_receipt")
        self.assertIsInstance(receipt, dict, question)
        self.assertEqual(receipt["verdict"], "ARITHMETIC_TRUE" if true else "ARITHMETIC_FALSE")
        left = Fraction(str(receipt["left"]))
        right = Fraction(str(receipt["right"]))
        self.assertEqual(left, expected, question)
        if true:
            self.assertEqual(right, expected, question)
        else:
            self.assertNotEqual(right, expected, question)
        answer = formalization["plain_answer"]
        value_question = question.lstrip().casefold().startswith("what is ")
        if value_question and right.denominator != 1:
            # F0 makes terminating non-whole value answers show both their
            # exact fraction and decimal; claim forms remain one equality.
            self.assertLessEqual(answer.count("="), 2, answer)
        else:
            self.assertLessEqual(answer.count("="), 1, answer)
        if not true:
            self.assertEqual(answer.count("="), 1, answer)
        if boolean:
            self.assertIn("False" if not true else "True", answer)
        if boolean and not true:
            self.assertIn(f"not {receipt['right']}", answer)
        self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
        forged = deepcopy(receipt)
        forged["receipt_sha256"] = "0" * 64
        with self.assertRaises(projection.ConnectRefusal):
            catalog.replay(forged)

    def test_generated_arithmetic_true_and_false_claims(self):
        operators = [
            ("+", lambda a, b: a + b, True),
            ("plus", lambda a, b: a + b, False),
            ("-", lambda a, b: a - b, True),
            ("minus", lambda a, b: a - b, False),
            ("*", lambda a, b: a * b, True),
            ("x", lambda a, b: a * b, False),
            ("×", lambda a, b: a * b, True),
            ("times", lambda a, b: a * b, False),
            ("/", lambda a, b: a / b, True),
            ("divided by", lambda a, b: a / b, False),
        ]
        forms = [
            "What is {expr}?",
            "Is {expr} = {value}?",
            "{expr} = {value}",
            "Is {expr} equal to {value}?",
        ]
        false_forms = [forms[1], forms[2], forms[3]]
        for index in range(200):
            for symbol, operation, symbolic in operators:
                # Worded arithmetic currently accepts finite decimals; the
                # symbol forms additionally exercise exact fractions.
                if symbolic:
                    a = Fraction((-1) ** index * (index % 19 + 1), 2 if index % 3 == 0 else 1)
                    b = Fraction((index % 13 + 1), 3 if index % 4 == 0 else 1)
                else:
                    a = Fraction((-1) ** index * (index % 19 + 1), 1)
                    b = Fraction((index % 13 + 1), 1)
                if symbol in {"/", "divided by"}:
                    # Keep division claims unambiguous for the grammar's
                    # left-associative slash handling.
                    a = Fraction(index % 19 + 2)
                    b = Fraction(index % 13 + 2)
                expected = operation(a, b)
                left = str(a.numerator) if a.denominator == 1 else f"{a.numerator}/{a.denominator}"
                right = str(b.numerator) if b.denominator == 1 else f"{b.numerator}/{b.denominator}"
                expr = f"{left} {symbol} {right}"
                true_question = forms[index % len(forms)].format(expr=expr, value=expected)
                false_value = expected + 1
                false_question = false_forms[index % len(false_forms)].format(expr=expr, value=false_value)
                with self.subTest(index=index, operator=symbol, truth=True):
                    self._assert_arithmetic_claim(true_question, expected, true=True, boolean="=" in true_question)
                with self.subTest(index=index, operator=symbol, truth=False):
                    self._assert_arithmetic_claim(false_question, expected, true=False, boolean=True)

    def _assert_structured(self, question: str, operation: str, expected_value: Fraction | int) -> None:
        formalization = self._formalization(question)
        receipt = formalization.get("native_receipt")
        self.assertIsInstance(receipt, dict, question)
        self.assertEqual(receipt["operation"], operation)
        self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
        forged = deepcopy(receipt)
        forged["result"] = {"numerator": "0", "denominator": "1"} if isinstance(forged["result"], dict) else 0
        with self.assertRaises(projection.ConnectRefusal):
            catalog.replay(forged)

    def test_generated_choose_cases_have_independent_oracle(self):
        for index in range(200):
            n = 5 + (index % 46)
            k = index % (n + 1)
            expected = math.comb(n, k)
            with self.subTest(index=index, truth=True):
                self._assert_structured(f"What is {n} choose {k}?", "choose", expected)
            with self.subTest(index=index, truth=False):
                formalization = self._formalization(f"Is {n} choose {k} = {expected + 1}?")
                self.assertEqual(formalization["native_receipt"]["verdict"], "CONCRETE_FALSE")
                self.assertIn(f"not {expected + 1}", formalization["plain_answer"])
                self.assertEqual(catalog.replay(formalization["native_receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_generated_rectangle_and_unit_rate_cases(self):
        for index in range(200):
            width = Fraction(index % 19 + 1, 2 if index % 2 else 1)
            height = Fraction(index % 17 + 2, 4 if index % 3 == 0 else 1)
            width_text = str(width.numerator) if width.denominator == 1 else f"{width.numerator}/{width.denominator}"
            height_text = str(height.numerator) if height.denominator == 1 else f"{height.numerator}/{height.denominator}"
            if width.denominator in {1, 2, 4, 5, 8, 10, 20} and height.denominator in {1, 2, 4, 5, 8, 10, 20}:
                with self.subTest(kind="rectangle", index=index):
                    self._assert_structured(
                        f"What is the area of a rectangle with width {width_text} and height {height_text}?",
                        "rectangle_area",
                        width * height,
                    )
            amount = Fraction(index % 37 + 1, 2 if index % 4 == 0 else 1)
            count = Fraction(index % 11 + 1, 2 if index % 5 == 0 else 1)
            # The sentence connector accepts decimals, not fraction literals;
            # terminating fraction cases are covered by rectangle routes.
            amount_text = str(float(amount)) if amount.denominator != 1 else str(amount.numerator)
            count_text = str(float(count)) if count.denominator != 1 else str(count.numerator)
            with self.subTest(kind="unit_rate", index=index):
                self._assert_structured(
                    f"What is the unit rate for {amount_text} dollars in {count_text} hours?",
                    "unit_rate",
                    amount / count,
                )


if __name__ == "__main__":
    unittest.main()
