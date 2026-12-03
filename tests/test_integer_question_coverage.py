import copy
import unittest

from mathcase.connect import catalog, integer_parity, pipeline, unbounded_linear
from mathcase.connect import projection


class UnboundedIntegerQuestionTests(unittest.TestCase):
    def setUp(self):
        self.question = "If x < 5 and y < 3, is x + y < 8 for integers?"

    def test_unbounded_affine_implication_and_receipt_replay(self):
        claim = unbounded_linear.parse_question(self.question)
        self.assertIsNotNone(claim)
        self.assertEqual([set(variable) for variable in claim["variables"]], [{"name", "type"}, {"name", "type"}])
        self.assertEqual(catalog.find_case(self.question)["data"]["matches"][0]["case_id"], catalog.LINEAR)
        result = catalog.check_case(catalog.LINEAR, claim)["data"]
        self.assertEqual(result["verdict"], "TRUE")
        self.assertEqual(result["receipt"]["schema"], unbounded_linear.SCHEMA)
        self.assertEqual(catalog.replay(result["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_unbounded_counterexample_has_no_invented_bounds_and_replays(self):
        claim = unbounded_linear.parse_question(self.question)
        claim["conclusion"]["constant"] = 0
        result = catalog.check_case(catalog.LINEAR, claim)["data"]
        self.assertEqual(result["verdict"], "FALSE")
        witness = result["receipt"]["counterexample"]
        self.assertTrue(all(type(value) is int for value in witness.values()))
        self.assertLess(witness["x"], 5)
        self.assertLess(witness["y"], 3)
        self.assertGreaterEqual(witness["x"] + witness["y"], 0)
        self.assertEqual(catalog.replay(result["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_replay_rejects_missing_or_invalidated_models_after_rehash(self):
        claim = unbounded_linear.parse_question(self.question)
        receipt = unbounded_linear.check(claim)["data"]["receipt"]
        missing_model = copy.deepcopy(receipt)
        missing_model.pop("premise_model")
        missing_model["receipt_sha256"] = unbounded_linear._sha({k: v for k, v in missing_model.items() if k != "receipt_sha256"})
        with self.assertRaises(projection.ConnectRefusal) as caught:
            unbounded_linear.replay(missing_model)
        self.assertEqual(caught.exception.code, "UNBOUNDED_REPLAY_MISMATCH")

        false_claim = unbounded_linear.parse_question(self.question)
        false_claim["conclusion"]["constant"] = 0
        false_receipt = unbounded_linear.check(false_claim)["data"]["receipt"]
        false_receipt["counterexample"]["x"] = 5
        false_receipt["receipt_sha256"] = unbounded_linear._sha({k: v for k, v in false_receipt.items() if k != "receipt_sha256"})
        with self.assertRaises(projection.ConnectRefusal) as caught:
            unbounded_linear.replay(false_receipt)
        self.assertEqual(caught.exception.code, "UNBOUNDED_REPLAY_MISMATCH")

    def test_partial_bounds_and_non_affine_fields_refuse(self):
        claim = unbounded_linear.parse_question(self.question)
        claim["variables"][0]["lower"] = 0
        with self.assertRaises(projection.ConnectRefusal) as caught:
            unbounded_linear.check(claim)
        self.assertEqual(caught.exception.code, "UNBOUNDED_INPUT_INVALID")

        unsupported = unbounded_linear.parse_question(self.question)
        unsupported["conclusion"]["expression"] = "x*y"
        with self.assertRaises(projection.ConnectRefusal):
            unbounded_linear.check(unsupported)

    def test_infeasible_premises_are_not_reported_as_a_proof(self):
        claim = unbounded_linear.parse_question(self.question)
        claim["premises"] = [
            {"type": "affine_integer_inequality", "coefficients": {"x": 1}, "relation": "<", "constant": 0},
            {"type": "affine_integer_inequality", "coefficients": {"x": 1}, "relation": ">=", "constant": 0},
        ]
        result = unbounded_linear.check(claim)["data"]
        self.assertEqual(result["verdict"], "VACUOUS_PREMISES_UNSAT")
        self.assertNotIn("premise_model", result["receipt"])
        self.assertEqual(unbounded_linear.replay(result["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
        with self.assertRaises(projection.ConnectRefusal) as caught:
            unbounded_linear.check(claim, timeout_ms=unbounded_linear.MAX_TIMEOUT_MS + 1)
        self.assertEqual(caught.exception.code, "UNBOUNDED_INPUT_INVALID")

    def test_counterexample_can_lie_below_the_legacy_bound_limit(self):
        claim = {
            "kind": unbounded_linear.CLAIM_KIND,
            "variables": [{"name": "x", "type": "Int"}],
            "premises": [{"type": "affine_integer_inequality", "coefficients": {"x": 1},
                          "relation": "<", "constant": -1_000_000}],
            "conclusion": {"type": "affine_integer_inequality", "coefficients": {"x": 1},
                           "relation": ">=", "constant": -1_000_000},
        }
        result = unbounded_linear.check(claim)["data"]
        self.assertEqual(result["verdict"], "FALSE")
        self.assertLess(result["receipt"]["counterexample"]["x"], -1_000_000)
        self.assertEqual(unbounded_linear.replay(result["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")


class OddSumParityTests(unittest.TestCase):
    def test_prompt_routes_to_symbolic_check_and_replays(self):
        question = "The sum of two odd numbers is always even."
        match = catalog.find_case(question)["data"]["matches"][0]
        self.assertEqual(match["case_id"], integer_parity.CASE_ID)
        self.assertEqual(match["conclusion_parity"], "even")
        evidence = catalog.get_evidence(integer_parity.CASE_ID)["data"]
        checked = catalog.check_case(integer_parity.CASE_ID, evidence["example_input"])["data"]
        self.assertEqual(checked["verdict"], "PARITY_VERIFIED")
        self.assertEqual(checked["receipt"]["identity"]["factorization"], "(2a + 1) + (2b + 1) = 2(a + b + 1)")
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

    def test_pipeline_exposes_response_only_exact_checks(self):
        claim = "The sum of two odd numbers is always even."
        data = pipeline.start_pipeline(claim)["data"]
        self.assertEqual(data["typed_checks"]["odd_sum_parity"]["verdict"], "PARITY_VERIFIED")
        self.assertEqual(data["typed_checks"]["odd_sum_parity"]["lean_status"], "NOT_RUN")
        self.assertIn("replay", data["question_guidance"]["next_step"])
        self.assertNotIn("typed_checks", data["checkpoint"])
        self.assertNotIn("question_guidance", data["checkpoint"])

    def test_pipeline_checks_exact_unbounded_fixture_response_only(self):
        data = pipeline.start_pipeline("If x < 5 and y < 3, is x + y < 8 for integers?")["data"]
        check = data["typed_checks"]["unbounded_affine_integer"]
        self.assertEqual(check["verdict"], "TRUE")
        self.assertEqual(check["lean_status"], "NOT_RUN")
        self.assertIn("no lower or upper bounds", check["scope"])
        self.assertIn("replay", data["question_guidance"]["next_step"])
        self.assertNotIn("typed_checks", data["checkpoint"])
        revised = pipeline.continue_pipeline(
            checkpoint=data["checkpoint"], action="revise_claim", revision="Is every even integer greater than 2 the sum of two primes?",
        )["data"]
        self.assertNotIn("typed_checks", revised)


if __name__ == "__main__":
    unittest.main()
