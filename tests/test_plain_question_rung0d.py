import copy
import unittest

from mathcase.connect import catalog, concrete_math, pipeline, projection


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
        self.assertEqual(perimeter["plain_answer"], "Perimeter of a 3/2 by 1/4 rectangle = 2 × (3/2 + 1/4) = 7/2")

    def test_unit_rate_receipt_keeps_numeric_inputs_and_copies_words_from_question(self):
        for question, expected in (
            ("What is the unit rate of 60 kilometers in 2 hours?", "Unit rate: 30 kilometers per hour"),
            ("What is the unit rate for 4 dollars in 1 pound?", "Unit rate: 4 dollars per pound"),
        ):
            with self.subTest(question=question):
                formalization = self._formalization(question)
                receipt = formalization["native_receipt"]
                self.assertEqual(formalization["plain_answer"], expected)
                self.assertEqual(receipt["schema"], concrete_math.SCHEMA_V2)
                self.assertEqual(set(receipt["arguments"]), {"amount", "count"})
                self.assertIn("Unit words are copied from the question", formalization["model_note"])
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")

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

    def test_grouping_hint_uses_the_claim_and_not_left_associative_chains(self):
        hinted = self._formalization("What is 3/4 / 5/6?")
        self.assertIn("Did you mean (3/4) / (5/6) = 9/10?", hinted["questions"])
        for question in ("What is 6 / 3 / 2?", "What is 64/8/4/2?"):
            with self.subTest(question=question):
                self.assertFalse(any("Did you mean" in item for item in self._formalization(question)["questions"]))

    def test_spaced_fraction_division_declines_both_possible_groupings(self):
        cases = {
            "What is 3/5 / 9/10?": ("2/3", "1/150"),
            "What is 2/3 / 4/9?": ("3/2", "1/54"),
            "What is 3/4 / 1/2?": ("3/2", "3/8"),
        }
        for question, (grouped, left_to_right) in cases.items():
            with self.subTest(question=question):
                result = self._formalization(question)
                self.assertEqual(result["formalization_status"], "NEEDS_REVIEW")
                self.assertIn("ambiguous", result["plain_answer"])
                self.assertEqual(result["problem_category"], "exact rational arithmetic")
                self.assertTrue(any(grouped in item and "?" in item for item in result["questions"]))
                self.assertTrue(any(left_to_right in item and "?" in item for item in result["questions"]))
        parenthesized = self._formalization("What is (2/3) / (4/9)?")
        self.assertIn("3/2", parenthesized["plain_answer"])
        self.assertIn("64/8/4/2 = 1", self._formalization("What is 64/8/4/2?")["plain_answer"])

    def test_spaced_fraction_division_boundaries_do_not_misquote_or_miss(self):
        for question, first, second in (
            ("What is 0.5/2 / 1/4?", "(0.5/2) / (1/4)", None),
            ("What is 3/5 /9/10?", "(3/5) / (9/10)", "1/150"),
            ("What is 3/5/ 9/10?", "(3/5) / (9/10)", "1/150"),
            ("What is 12 / 3/4?", "(12) / (3/4)", "1"),
        ):
            with self.subTest(question=question):
                result = self._formalization(question)
                self.assertEqual(result["formalization_status"], "NEEDS_REVIEW")
                self.assertEqual(result["problem_category"], "exact rational arithmetic")
                self.assertIn(first, " ".join(result["questions"]))
                if second is not None:
                    self.assertIn(second, " ".join(result["questions"]))
                else:
                    self.assertNotIn("= 10", " ".join(result["questions"]))
        kept = self._formalization("What is 3/4 / 2?")
        self.assertIn("3/8", kept["plain_answer"])

    def test_spaced_division_declines_are_recognised_and_keep_their_questions(self):
        # The board shows its generic "I can't check this one yet" only for an
        # unmatched question, so a read-but-ambiguous division must not be one.
        for question in ("What is 1/2 / 1/4?", "What is 6 / 1/2?", "What is 3/4 / 3 / 1/2?"):
            with self.subTest(question=question):
                result = self._formalization(question)
                self.assertEqual(result["problem_category"], "exact rational arithmetic")
                self.assertEqual(result["problem_subcategory"], "exact rational arithmetic")
                self.assertIn("ambiguous", result["plain_answer"])
                self.assertFalse(any("recurring" in item for item in result["questions"]))
        for question in ("What is the meaning of life?", "What is 1/0?"):
            with self.subTest(question=question):
                self.assertEqual(self._formalization(question)["problem_category"], "unmatched question")

    def test_mixed_numbers_and_decimal_fraction_division_decline_without_misquoting(self):
        for question in ("What is 1 1/2 / 3/4?", "What is 2 1/2 / 1/2?"):
            with self.subTest(question=question):
                formalization = self._formalization(question)
                self.assertEqual(formalization["formalization_status"], "NEEDS_REVIEW")
                self.assertIn("mixed number", formalization["plain_answer"])
                self.assertEqual(formalization["problem_category"], "exact rational arithmetic")
                self.assertFalse(any("=" in item for item in formalization["questions"]))

        for question in ("What is 0.5 / 1/4?",):
            with self.subTest(question=question):
                formalization = self._formalization(question)
                self.assertEqual(formalization["formalization_status"], "NEEDS_REVIEW")
                self.assertIn("decimal divided by a fraction", formalization["plain_answer"])
                self.assertEqual(formalization["problem_category"], "exact rational arithmetic")
                self.assertFalse(any("Did you mean" in item for item in formalization["questions"]))

        for question, expected in (("What is 0.5/1/4?", "1/8"), ("What is 0.5/2/4?", "1/16")):
            with self.subTest(question=question):
                formalization = self._formalization(question)
                self.assertEqual(formalization["formalization_status"], "NATIVE_CHECKED")
                self.assertIn(expected, formalization["plain_answer"])

        for question in ("Is 3 1/2 = 7/2?", "What is 2 3/4 + 1/4?"):
            with self.subTest(question=question):
                formalization = self._formalization(question)
                self.assertNotIn(
                    "this division needs explicit grouping",
                    formalization.get("plain_answer", ""),
                )
                self.assertNotIn(
                    "this division needs explicit grouping",
                    formalization.get("teaching", ""),
                )

    def test_unit_rate_variants_keep_words_and_use_per(self):
        cases = {
            "A car goes 180 miles in 4 hours. What is the unit rate?": "Unit rate: 45 miles per hour",
            "A runner covers 400 meters in 50 seconds. What is the unit rate?": "Unit rate: 8 meters per second",
            "20 dollars for 8 pounds. What is the unit rate?": "Unit rate: 5/2 dollars per pound",
            "What is the unit rate of 20 dollars for 8 pounds?": "Unit rate: 5/2 dollars per pound",
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                formalization = self._formalization(question)
                self.assertEqual(formalization["plain_answer"], expected)
                self.assertEqual(catalog.replay(formalization["native_receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_shape_and_choose_spelling_variants(self):
        cases = {
            "What is the area of a rectangle 6 by 9?": ("Area of rectangle 6 × 9 = 54", "rectangle_area"),
            "What is the area of a 6 by 9 rectangle?": ("Area of rectangle 6 × 9 = 54", "rectangle_area"),
            "What is the perimeter of a rectangle with length 9 and width 7?": ("Perimeter of a 9 by 7 rectangle = 2 × (9 + 7) = 32", "rectangle_perimeter"),
            "9 choose 4": ("Choices: 126", "choose"),
            "what's 14 choose 4": ("Choices: 1001", "choose"),
            "15 choose 2 = 105": ("True — 15 choose 2 = 105", "choose"),
        }
        for question, (expected, operation) in cases.items():
            with self.subTest(question=question):
                formalization = self._formalization(question)
                self.assertEqual(formalization["plain_answer"], expected)
                self.assertEqual(formalization["native_receipt"]["operation"], operation)

    def test_perimeter_uses_addition_and_accepts_all_rectangle_spellings(self):
        cases = {
            "What is the perimeter of a rectangle with width 9 and height 4?": "Perimeter of a 9 by 4 rectangle = 2 × (9 + 4) = 26",
            "A rectangle is 9 by 4. What is its perimeter?": "Perimeter of a 9 by 4 rectangle = 2 × (9 + 4) = 26",
            "What is the perimeter of a rectangle with length 9 and width 4?": "Perimeter of a 9 by 4 rectangle = 2 × (9 + 4) = 26",
            "What is the perimeter of a rectangle 9 by 4?": "Perimeter of a 9 by 4 rectangle = 2 × (9 + 4) = 26",
            "What is the perimeter of a 9 by 4 rectangle?": "Perimeter of a 9 by 4 rectangle = 2 × (9 + 4) = 26",
            "What is the perimeter of a rectangle with sides 3/2 and 1/4?": "Perimeter of a 3/2 by 1/4 rectangle = 2 × (3/2 + 1/4) = 7/2",
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                result = self._formalization(question)
                self.assertEqual(result["plain_answer"], expected)
                self.assertEqual(result["native_receipt"]["operation"], "rectangle_perimeter")

    def test_changed_geometry_and_rate_receipts_are_refused(self):
        for inputs, field, changed in (
            (
                {"operation": "rectangle_area", "arguments": {"width": "1.5", "height": "0.25"}, "expected": None},
                "width",
                "2.5",
            ),
            (
                {"operation": "unit_rate", "arguments": {"amount": "60", "count": "2"}, "expected": None},
                "amount",
                "61",
            ),
        ):
            receipt = concrete_math.check(inputs)["data"]["receipt"]
            altered = copy.deepcopy(receipt)
            altered["arguments"][field] = changed
            with self.subTest(operation=inputs["operation"]), self.assertRaises(projection.ConnectRefusal) as refused:
                catalog.replay(altered)
            self.assertEqual(refused.exception.code, "REPLAY_MISMATCH")

    def test_decimal_plain_concrete_receipts_replay_and_forged_copies_fail(self):
        questions = (
            "What is 12.5% of 80?",
            "What is the mean of 1.5, 2 and 4?",
            "What is the area of a circle with radius 2.5?",
            "Convert 2.5 miles to kilometers",
        )
        for question in questions:
            with self.subTest(question=question):
                receipt = self._formalization(question)["native_receipt"]
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
                forged = copy.deepcopy(receipt)
                forged["receipt_sha256"] = "0" * 64
                with self.assertRaises(projection.ConnectRefusal) as refused:
                    catalog.replay(forged)
                self.assertEqual(refused.exception.code, "REPLAY_MISMATCH")


if __name__ == "__main__":
    unittest.main()
