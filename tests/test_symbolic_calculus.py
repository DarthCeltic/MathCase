import copy
import unittest

from mathcase.connect import catalog, calculus, pipeline
from mathcase.connect.projection import ConnectRefusal


class SymbolicCalculusTests(unittest.TestCase):
    def test_bounded_symbolic_derivatives_are_replayable(self):
        cases = {
            "What is the derivative of x^3?": "Derivative of x^3 = 3x^2",
            "What is the derivative of 4x^5 - 2x?": "Derivative of 4x^5 - 2x = 20x^4 - 2",
        }
        for claim, expected_answer in cases.items():
            with self.subTest(claim=claim):
                formalization = pipeline.start_pipeline(claim)["data"]["pipeline"]["formalization"]
                self.assertEqual(formalization["native_case_id"], calculus.CASE_ID)
                self.assertEqual(formalization["plain_answer"], expected_answer)
                receipt = formalization["native_receipt"]
                self.assertEqual(receipt["schema"], calculus.SYMBOLIC_SCHEMA)
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
                controls = formalization["statement_check"]["controls"]
                self.assertEqual(controls["positive"]["control_verdict"], "TYPED_RESULT_TRUE")
                self.assertEqual(controls["changed"]["control_verdict"], "TYPED_RESULT_FALSE")

    def test_old_point_receipt_and_changed_target_remain_compatible(self):
        inputs = {
            "coefficients": [1, 0, 1],
            "x": {"numerator": 2, "denominator": 1},
            "expected": {"numerator": 4, "denominator": 1},
        }
        receipt = catalog.check_case(calculus.CASE_ID, inputs)["data"]["receipt"]
        self.assertEqual(receipt["schema"], calculus.SCHEMA)
        self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
        altered = copy.deepcopy(receipt)
        altered["input"]["coefficients"][2] = 2
        with self.assertRaises(ConnectRefusal):
            catalog.replay(altered)

    def test_symbolic_forged_receipt_and_out_of_scope_expression_are_refused(self):
        receipt = catalog.check_case(calculus.CASE_ID, {"coefficients": [0, 0, 0, 1]})["data"]["receipt"]
        forged = copy.deepcopy(receipt)
        forged["computed_polynomial"] = "4x^2"
        with self.assertRaises(ConnectRefusal):
            catalog.replay(forged)
        for claim in (
            "What is the derivative of x^3 + sin(x)?",
            "What is the derivative of x^21?",
            "What is the derivative of x/2?",
        ):
            with self.subTest(claim=claim):
                formalization = pipeline.start_pipeline(claim)["data"]["pipeline"]["formalization"]
                self.assertIsNone(formalization.get("native_case_id"))
                self.assertEqual(formalization["formalization_status"], "NEEDS_REVIEW")


if __name__ == "__main__":
    unittest.main()
