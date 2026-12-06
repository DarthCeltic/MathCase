import random
import unittest
from fractions import Fraction

from mathcase.connect import catalog, fraction_server, pipeline, projection


class PlainQuestionReleaseGapTests(unittest.TestCase):
    def _formalization(self, question):
        return pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]

    def test_seeded_integer_decimal_fraction_and_negative_claims_have_false_safe_words(self):
        rng = random.Random(20261205)
        cases = []
        for _ in range(8):
            left = rng.randint(-30, 30)
            right = rng.randint(-30, 30)
            total = left + right
            cases.extend([
                (f"What is {left} + {right} = {total}?", Fraction(total)),
                (f"What is {left} + {right} = {total + 1}?", Fraction(total)),
            ])
        for _ in range(6):
            left = f"{rng.randint(-9, 9)}.{rng.randint(1, 9)}"
            right = f"{rng.randint(-9, 9)}.{rng.randint(1, 9)}"
            total = Fraction(left) + Fraction(right)
            cases.append((f"What is {left} + {right} = {total.numerator}/{total.denominator}?", total))
        for _ in range(6):
            left_num, left_den = rng.randint(1, 9), rng.randint(2, 9)
            right_num, right_den = rng.randint(1, 9), rng.randint(2, 9)
            total = Fraction(left_num, left_den) + Fraction(right_num, right_den)
            cases.append((
                f"What is -{left_num}/{left_den} + {right_num}/{right_den} = {-Fraction(left_num, left_den) + Fraction(right_num, right_den)}?",
                -Fraction(left_num, left_den) + Fraction(right_num, right_den),
            ))
        for index, (question, independent_value) in enumerate(cases):
            with self.subTest(index=index, question=question):
                formalization = self._formalization(question)
                receipt = formalization["native_receipt"]
                answer = formalization["plain_answer"]
                self.assertIn(receipt["verdict"], {"ARITHMETIC_TRUE", "ARITHMETIC_FALSE"})
                self.assertEqual(Fraction(receipt["left"]), independent_value)
                self.assertLessEqual(answer.count("="), 1)
                if receipt["verdict"] == "ARITHMETIC_FALSE":
                    self.assertTrue(answer.startswith("False"), answer)
                    self.assertIn(str(independent_value), answer)
                else:
                    self.assertTrue(answer.startswith("True"), answer)

    def test_junk_and_unsupported_spacing_return_plain_question_shape(self):
        for question in ("What is 1 000 + 1?", "What is 1/0?", "This is not a supported route"):
            with self.subTest(question=question):
                result = fraction_server.mathcase_plain_question(question)
                data = result["data"]
                self.assertEqual(data["schema"], "mathcase-plain-question-v1")
                self.assertIsInstance(data["answer_sentence"], str)
                self.assertIsInstance(data["how_worked"], list)
                self.assertIsInstance(data["questions"], list)
                self.assertIsNone(data["receipt"])

    def test_v2_geometry_receipts_replay_through_catalog_and_guided_link(self):
        receipt = catalog.check_case(
            "bounded-concrete-math",
            {"operation": "rectangle_area", "arguments": {"width": "5", "height": "3"}, "expected": None},
        )["data"]["receipt"]
        self.assertEqual(receipt["schema"], "mathcase-bounded-concrete-math-v2")
        self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
        from mathcase.connect import guided_loop
        linked = guided_loop._link_receipts([receipt], field="receipts")
        self.assertEqual(linked[0]["case_id"], "bounded-concrete-math")
        self.assertEqual(linked[0]["verdict"], "CONCRETE_COMPUTED")
        altered = dict(receipt)
        altered["receipt_sha256"] = "0" * 64
        with self.assertRaises(projection.ConnectRefusal):
            catalog.replay(altered)

    def test_zero_power_plain_question_explains_convention(self):
        answer = self._formalization("What is 0^0?")["plain_answer"]
        self.assertEqual(answer, "0^0 = 1 by convention")


if __name__ == "__main__":
    unittest.main()
