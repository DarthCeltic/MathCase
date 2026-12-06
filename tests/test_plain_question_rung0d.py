import copy
import unittest

from mathcase.connect import concrete_math, pipeline, projection


class PlainQuestionRung0dTests(unittest.TestCase):
    def _formalization(self, question):
        return pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]

    def test_combinations_and_equalities_use_the_typed_checker(self):
        cases = {
            "What is 10 choose 2?": ("Choices: 45", "CONCRETE_COMPUTED"),
            "How many ways can I choose 3 items from 10?": ("Choices: 120", "CONCRETE_COMPUTED"),
            "Is 10 choose 2 = 45?": ("True — 10 choose 2 = 45", "CONCRETE_TRUE"),
            "Is 10 choose 2 = 44?": ("False — 10 choose 2 = 45, not 44", "CONCRETE_FALSE"),
        }
        for question, (answer, verdict) in cases.items():
            with self.subTest(question=question):
                formalization = self._formalization(question)
                self.assertEqual(formalization["plain_answer"], answer)
                self.assertEqual(formalization["native_receipt"]["verdict"], verdict)
                self.assertEqual(formalization["native_receipt"]["schema"], concrete_math.SCHEMA)

    def test_negative_multiplication_and_bare_equality_do_not_become_linear_roots(self):
        for question, expected in (
            ("What is -7 * -8?", "-7 × -8 = 56"),
            ("What is -36 x -35?", "-36 × -35 = 1260"),
            ("-36 x -35 = 1260", "True — -36 × -35 = 1260"),
        ):
            with self.subTest(question=question):
                formalization = self._formalization(question)
                self.assertEqual(formalization["plain_answer"], expected)
                self.assertEqual(formalization["native_case_id"], "rational-arithmetic")
                self.assertNotEqual(formalization["native_case_id"], "quadratic-rational-roots")
        self.assertEqual(self._formalization("2x + 3 = 11")["plain_answer"], "Roots: 4")

    def test_square_equals_and_fractional_rectangle_dimensions(self):
        square = self._formalization("Solve x^2 = 4")
        self.assertEqual(square["plain_answer"], "Roots: -2 and 2")
        self.assertEqual(square["native_case_id"], "quadratic-rational-roots")

        area = self._formalization("What is the area of a rectangle with width 3/2 and height 1/4?")
        self.assertEqual(area["plain_answer"], "Area of rectangle 3/2 × 1/4 = 3/8")
        self.assertEqual(area["native_receipt"]["arguments"], {"width": "3/2", "height": "1/4"})
        perimeter = self._formalization("A rectangle is 3/2 by 1/4. What is its perimeter?")
        self.assertEqual(perimeter["plain_answer"], "Perimeter of rectangle 3/2 × 1/4 = 7/2")

    def test_unit_rate_keeps_unit_and_period_in_the_v2_receipt(self):
        for question, expected in (
            ("What is the unit rate of 60 kilometers in 2 hours?", "Unit rate: 30 kilometers/hour"),
            ("What is the unit rate for 4 dollars in 1 pound?", "Unit rate: 4 dollars/pound"),
        ):
            with self.subTest(question=question):
                formalization = self._formalization(question)
                receipt = formalization["native_receipt"]
                self.assertEqual(formalization["plain_answer"], expected)
                self.assertEqual(receipt["schema"], concrete_math.SCHEMA_V2)
                self.assertEqual(set(receipt["arguments"]), {"amount", "count", "unit", "period"})
                self.assertEqual(concrete_math.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")

        historical = concrete_math.check(
            {"operation": "unit_rate", "arguments": {"amount": "120", "count": "3"}, "expected": None}
        )["data"]["receipt"]
        self.assertEqual(set(historical["arguments"]), {"amount", "count"})
        self.assertEqual(concrete_math.replay(historical)["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_fraction_rhs_and_recognized_trig_decline_are_consistent(self):
        equality = self._formalization("Is 7/8 = 0.875?")
        self.assertEqual(equality["plain_answer"], "True — 7/8 = 0.875")
        trig = self._formalization("What is cos(60 degrees)?")
        self.assertEqual(trig["formalization_status"], "NEEDS_REVIEW")
        self.assertIn("trigonometric", trig["plain_answer"])
        self.assertTrue(trig["questions"])

    def test_changed_geometry_and_rate_receipts_are_refused(self):
        for inputs, field, changed in (
            (
                {"operation": "rectangle_area", "arguments": {"width": "3/2", "height": "1/4"}, "expected": None},
                "width",
                "5/2",
            ),
            (
                {"operation": "unit_rate", "arguments": {"amount": "60", "count": "2", "unit": "kilometers", "period": "hours"}, "expected": None},
                "amount",
                "61",
            ),
        ):
            receipt = concrete_math.check(inputs)["data"]["receipt"]
            altered = copy.deepcopy(receipt)
            altered["arguments"][field] = changed
            with self.subTest(operation=inputs["operation"]), self.assertRaises(projection.ConnectRefusal) as refused:
                concrete_math.replay(altered)
            self.assertEqual(refused.exception.code, "REPLAY_MISMATCH")


if __name__ == "__main__":
    unittest.main()
