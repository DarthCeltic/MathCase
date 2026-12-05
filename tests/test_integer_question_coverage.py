import unittest

from mathcase.connect import catalog, integer_parity, projection


class OddSumParityTests(unittest.TestCase):
    def test_prompt_routes_to_symbolic_check_and_replays(self):
        question = "The sum of two odd numbers is always even."
        match = catalog.find_case(question)["data"]["matches"][0]
        self.assertEqual(match["case_id"], integer_parity.CASE_ID)
        self.assertEqual(match["conclusion_parity"], "even")
        evidence = catalog.get_evidence(integer_parity.CASE_ID)["data"]
        checked = catalog.check_case(integer_parity.CASE_ID, evidence["example_input"])["data"]
        self.assertEqual(checked["verdict"], "PARITY_VERIFIED")
        self.assertEqual(
            checked["receipt"]["identity"]["factorization"],
            "(2a + 1) + (2b + 1) = 2(a + b + 1)",
        )
        self.assertEqual(catalog.replay(checked["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_false_parity_conclusion_has_counterexample(self):
        evidence = catalog.get_evidence(integer_parity.CASE_ID)["data"]
        checked = catalog.check_case(integer_parity.CASE_ID, evidence["false_control_input"])["data"]
        self.assertEqual(checked["verdict"], "PARITY_CLAIM_FALSE")
        self.assertEqual(checked["receipt"]["counterexample"], {
            "left": 1, "right": 1, "sum": 2, "actual_parity": "even",
        })
        self.assertEqual(catalog.replay(checked["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
        with self.assertRaises(projection.ConnectRefusal) as caught:
            integer_parity.check({"left_parity": "odd", "right_parity": "odd", "conclusion_parity": ["odd"]})
        self.assertEqual(caught.exception.code, "PARITY_INPUT_INVALID")

    def test_empty_catalog_includes_the_ported_checker(self):
        ids = {row["case_id"] for row in catalog.find_case()["data"]["matches"]}
        self.assertIn(integer_parity.CASE_ID, ids)


if __name__ == "__main__":
    unittest.main()

