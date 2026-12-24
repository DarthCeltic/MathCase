import copy
import json
from pathlib import Path
import unittest

from mathcase.connect import catalog, concrete_math, number_theory, pipeline, projection

ROOT = Path(__file__).resolve().parents[1]
Z3_RECEIPT_FILES = (
    "examples/receipt-adapter-v1/linear-integer-implication.json",
    "deploy/mcp-http/verification/1.3.0.json",
    "deploy/mcp-http/verification/1.3.2.json",
    "deploy/mcp-http/verification/1.4.0.json",
    "reproduction/mcp-question-coverage-v1/hosted-capture-1.9.0.json",
)


def _z3_solver_records(value):
    if isinstance(value, dict):
        if value.get("engine") == "z3":
            yield value
        for item in value.values():
            yield from _z3_solver_records(item)
    elif isinstance(value, list):
        for item in value:
            yield from _z3_solver_records(item)


class ConcreteMathTests(unittest.TestCase):
    def test_typed_operations_compute_and_replay(self):
        examples = [
            {"operation": "is_prime", "arguments": {"n": 97}, "expected": None},
            {"operation": "is_composite", "arguments": {"n": 97}, "expected": None},
            {"operation": "is_divisible", "arguments": {"a": 10, "b": 3}, "expected": None},
            {"operation": "integer_sqrt", "arguments": {"n": 144}, "expected": None},
            {"operation": "gcd", "arguments": {"a": 84, "b": 126}, "expected": None},
            {"operation": "lcm", "arguments": {"a": 4, "b": 6}, "expected": None},
            {"operation": "factorial", "arguments": {"n": 12}, "expected": None},
            {"operation": "choose", "arguments": {"n": 10, "k": 3}, "expected": None},
            {"operation": "percent", "arguments": {"percent": "15", "amount": "80"}, "expected": None},
            {"operation": "unit_convert", "arguments": {"value": "5", "from_unit": "miles", "to_unit": "kilometers"}, "expected": None},
            {"operation": "mean", "arguments": {"values": ["4", "8", "15"]}, "expected": None},
            {"operation": "circle_area", "arguments": {"radius": "3"}, "expected": None},
        ]
        for inputs in examples:
            with self.subTest(operation=inputs["operation"]):
                result = concrete_math.check(inputs)["data"]
                self.assertEqual(result["verdict"], "CONCRETE_COMPUTED")
                replay = concrete_math.replay(result["receipt"])["data"]
                self.assertEqual(replay["verdict"], "RECEIPT_VERIFIED")
                self.assertEqual(replay["receipt"], result["receipt"])

    def test_geometry_and_ratio_v2_operations_replay_with_new_schema(self):
        examples = [
            {"operation": "rectangle_area", "arguments": {"width": "5", "height": "3"}, "expected": None},
            {"operation": "rectangle_perimeter", "arguments": {"width": "5", "height": "3"}, "expected": None},
            {"operation": "triangle_area", "arguments": {"base": "6", "height": "4"}, "expected": None},
            {"operation": "ratio_simplify", "arguments": {"a": 12, "b": 18}, "expected": None},
            {"operation": "unit_rate", "arguments": {"amount": "120", "count": "3"}, "expected": None},
        ]
        for inputs in examples:
            with self.subTest(operation=inputs["operation"]):
                result = concrete_math.check(inputs)["data"]
                self.assertEqual(result["receipt"]["schema"], concrete_math.SCHEMA_V2)
                replay = concrete_math.replay(result["receipt"])["data"]
                self.assertEqual(replay["verdict"], "RECEIPT_VERIFIED")
                self.assertEqual(replay["receipt"], result["receipt"])

    def test_decimal_front_door_receipts_replay_for_each_decimal_operation(self):
        # These are accepted decimal spellings at the concrete front door.  The
        # expected values are independent literals; the test never copies the
        # connector's computed result into its oracle.
        cases = {
            "percent": "What is 12.5% of 80.0?",
            "unit_convert": "Convert 2.5 miles to kilometers",
            "mean": "What is the mean of 1.5, 2 and 4?",
            "circle_area": "What is the area of a circle with radius 2.5?",
            "rectangle_area": "What is the area of a rectangle with width 2.5 and height 4?",
            "rectangle_perimeter": "What is the perimeter of a rectangle with width 2.5 and height 4?",
            "triangle_area": "What is the area of a triangle with base 2.5 and height 4?",
            "unit_rate": "What is the unit rate for 18.5 dollars in 4 boxes?",
        }
        for operation, question in cases.items():
            with self.subTest(operation=operation):
                state = pipeline.start_pipeline(question)["data"]["pipeline"]
                receipt = state["formalization"]["native_receipt"]
                self.assertEqual(receipt["operation"], operation)
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
                forged = copy.deepcopy(receipt)
                forged["arguments"] = copy.deepcopy(forged["arguments"])
                first = next(iter(forged["arguments"]))
                if isinstance(forged["arguments"][first], list):
                    forged["arguments"][first][0] = "9.25"
                else:
                    forged["arguments"][first] = "9.25"
                with self.assertRaises(Exception):
                    catalog.replay(forged)

    def test_v1_receipts_keep_their_original_schema(self):
        result = concrete_math.check({"operation": "gcd", "arguments": {"a": 84, "b": 126}, "expected": None})["data"]
        self.assertEqual(result["receipt"]["schema"], concrete_math.SCHEMA)
        self.assertEqual(concrete_math.replay(result["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_geometry_and_rate_controls_decline_or_refuse(self):
        for inputs in (
            {"operation": "rectangle_area", "arguments": {"width": "-1", "height": "3"}, "expected": None},
            {"operation": "triangle_area", "arguments": {"base": "3", "height": "x"}, "expected": None},
            {"operation": "ratio_simplify", "arguments": {"a": 0, "b": 3}, "expected": None},
            {"operation": "unit_rate", "arguments": {"amount": "120", "count": "0"}, "expected": None},
        ):
            with self.subTest(operation=inputs["operation"]):
                with self.assertRaises(projection.ConnectRefusal):
                    concrete_math.check(inputs)

    def test_changed_inputs_and_unknown_units_fail_closed(self):
        inputs = {"operation": "gcd", "arguments": {"a": 84, "b": 126}, "expected": None}
        receipt = concrete_math.check(inputs)["data"]["receipt"]
        changed = copy.deepcopy(receipt)
        changed["arguments"]["b"] = 125
        with self.assertRaises(projection.ConnectRefusal) as refused:
            concrete_math.replay(changed)
        self.assertEqual(refused.exception.code, "REPLAY_MISMATCH")
        with self.assertRaises(projection.ConnectRefusal) as refused:
            concrete_math.check({"operation": "unit_convert", "arguments": {"value": "1", "from_unit": "parsec", "to_unit": "km"}, "expected": None})
        self.assertEqual(refused.exception.code, "CONCRETE_UNIT_UNKNOWN")

    def test_prime_bound_and_bool_int_types_are_fail_closed(self):
        for size_limit in (10**1000, -(10**1000), True, 1.5, "12x"):
            with self.subTest(n=repr(size_limit)[:20]), self.assertRaises(projection.ConnectRefusal) as refused:
                concrete_math.check({"operation": "is_prime", "arguments": {"n": size_limit}, "expected": None})
            self.assertEqual(refused.exception.code, "CONCRETE_INPUT_INVALID")
        with self.assertRaises(projection.ConnectRefusal) as too_big_to_certify:
            concrete_math.check({"operation": "is_prime", "arguments": {"n": 2**1279 - 1}, "expected": None})
        self.assertEqual(too_big_to_certify.exception.code, "NUMBER_LIMIT_EXCEEDED")
        false_claim = concrete_math.check({"operation": "is_prime", "arguments": {"n": 97}, "expected": 1})["data"]
        self.assertEqual(false_claim["verdict"], "CONCRETE_FALSE")

    def test_primality_above_ten_to_the_twelve_carries_a_certificate_and_replays(self):
        # Receipts at or below the trial-division bound keep their bytes (hashes taken on main).
        small = concrete_math.check({"operation": "is_prime", "arguments": {"n": 97}, "expected": None})["data"]["receipt"]
        self.assertEqual(small["receipt_sha256"], "ffaf6fba507ba5901f785db7578a04604039d15f1c7bdf432400a69f059d1155")
        self.assertNotIn("evidence", small)
        for n, prime in ((10**12 + 39, True), (10**12 + 1, False), (2**127 - 1, True), (2**128 + 1, False)):
            for operation in ("is_prime", "is_composite"):
                with self.subTest(n=n, operation=operation):
                    receipt = concrete_math.check({"operation": operation, "arguments": {"n": n}, "expected": None})["data"]["receipt"]
                    self.assertEqual(receipt["result"], prime if operation == "is_prime" else not prime)
                    self.assertEqual(receipt["arguments"], {"n": str(n)})
                    self.assertEqual(receipt["evidence"]["prime"], prime)
                    self.assertEqual(receipt["schema"], "mathcase-bounded-concrete-math-v2")
                    if prime and n < number_theory.SORENSON_WEBSTER_PSI13:
                        self.assertEqual(receipt["evidence"]["rests_on"], "proved theorem")
                    elif prime:
                        self.assertEqual(receipt["evidence"]["base_bound"], number_theory.miller_base_bound(n))
                        self.assertEqual(receipt["evidence"]["rests_on"], "generalized Riemann hypothesis, proof reported by others")
                    else:
                        self.assertEqual(receipt["evidence"]["hypothesis"], "none")
                    self.assertEqual(concrete_math.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
                    forged = {**receipt, "evidence": {**receipt["evidence"], "bases_tested": 999999}}
                    with self.assertRaises(projection.ConnectRefusal):
                        concrete_math.replay(forged)
        # A digit string and an integer give the same receipt.
        as_text = concrete_math.check({"operation": "is_prime", "arguments": {"n": str(2**89 - 1)}, "expected": None})["data"]["receipt"]
        as_int = concrete_math.check({"operation": "is_prime", "arguments": {"n": 2**89 - 1}, "expected": None})["data"]["receipt"]
        self.assertEqual(as_text, as_int)

    def test_catalog_and_pipeline_use_the_same_typed_receipt(self):
        evidence = catalog.get_evidence(concrete_math.CASE_ID)["data"]
        self.assertEqual(evidence["example_input"]["operation"], "is_prime")
        checked = catalog.check_case(concrete_math.CASE_ID, evidence["example_input"])["data"]
        self.assertEqual(catalog.replay(checked["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
        started = pipeline.start_pipeline("What is the gcd of 84 and 126?")["data"]
        state = started["pipeline"]
        self.assertEqual(state["status"], "NATIVE_CHECKED")
        self.assertEqual(state["formalization"]["native_case_id"], concrete_math.CASE_ID)
        self.assertEqual(state["formalization"]["native_result"], 42)
        self.assertEqual(state["receipt"]["native_receipt_sha256"], state["formalization"]["native_receipt"]["receipt_sha256"])
        self.assertIn("receipt can be checked again", state["formalization"]["teaching"])

    def test_ambiguous_or_broad_claims_remain_reviewable(self):
        state = pipeline.start_pipeline("Is every even number greater than 2 the sum of two primes?")["data"]["pipeline"]
        self.assertEqual(state["status"], "NEEDS_FORMALIZATION_REVIEW")
        self.assertEqual(state["formalization"]["deterministic_verdict"], "NOT_INTERPRETED")
        for question in ("What is the sum of the angles in a triangle?",):
            ids = {row["case_id"] for row in catalog.find_case(question)["data"]["matches"]}
            self.assertNotIn(concrete_math.CASE_ID, ids)

    def test_plain_arithmetic_aliases_keep_a_replayable_receipt(self):
        state = pipeline.start_pipeline("Is 7 times 8 equal to 54?")["data"]["pipeline"]
        self.assertEqual(state["formalization"]["deterministic_verdict"], "DETERMINISTIC_CHECKED_FALSE")
        self.assertEqual(state["formalization"]["native_case_id"], "rational-arithmetic")
        self.assertEqual(catalog.replay(state["formalization"]["native_receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
        state = pipeline.start_pipeline("What is the derivative of x^3?")["data"]["pipeline"]
        self.assertEqual(state["status"], "NATIVE_CHECKED")
        self.assertEqual(state["formalization"]["deterministic_verdict"], "SYMBOLIC_DERIVATIVE_VERIFIED")
        self.assertEqual(state["formalization"]["native_case_id"], "polynomial-derivative")
        self.assertEqual(state["formalization"]["plain_answer"], "Derivative of x^3 = 3x^2")

    def test_new_plain_question_shapes_are_typed_and_changed_inputs_replay(self):
        cases = {
            "gcd(48, 180)": ("gcd", 12),
            "gcd(12,18)": ("gcd", 6),
            "lcm(4, 6)": ("lcm", 12),
            "Is the sum of two odd numbers always even?": ("odd-sum-parity", "PARITY_VERIFIED"),
            "Is 7 × 8 = 56?": ("rational-arithmetic", "DETERMINISTIC_CHECKED_TRUE"),
            "Is 3 x 4 equal to 12?": ("rational-arithmetic", "DETERMINISTIC_CHECKED_TRUE"),
            "What is 15 percent of 80?": ("percent", {"numerator": "12", "denominator": "1"}),
            "Is 97 composite?": ("is_composite", False),
            "Is 10 divisible by 3?": ("is_divisible", False),
            "What is the square root of 144?": ("integer_sqrt", 12),
            "What is 1,000 + 1?": ("rational-arithmetic", "DETERMINISTIC_CHECKED_TRUE"),
            "Is 12 factorial equal to 479001600?": ("factorial", "CONCRETE_TRUE"),
        }
        for claim, (operation, expected) in cases.items():
            with self.subTest(claim=claim):
                state = pipeline.start_pipeline(claim)["data"]["pipeline"]
                formalization = state["formalization"]
                self.assertEqual(state["status"], "NATIVE_CHECKED")
                receipt = formalization["native_receipt"]
                if operation == "rational-arithmetic":
                    self.assertEqual(formalization["deterministic_verdict"], expected)
                elif operation == "odd-sum-parity":
                    self.assertEqual(formalization["deterministic_verdict"], expected)
                elif operation == "factorial":
                    self.assertEqual(receipt["verdict"], expected)
                else:
                    self.assertEqual(receipt["operation"], operation)
                    self.assertEqual(receipt["result"], expected)
                self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")

        changed = pipeline.start_pipeline("What is 1,000 + 2?")["data"]["pipeline"]
        self.assertEqual(changed["status"], "NATIVE_CHECKED")
        self.assertNotEqual(
            changed["formalization"]["native_receipt"]["receipt_sha256"],
            pipeline.start_pipeline("What is 1,000 + 1?")["data"]["pipeline"]["formalization"]["native_receipt"]["receipt_sha256"],
        )

    def test_circle_area_is_exact_symbolic_pi_and_changes_with_radius(self):
        state = pipeline.start_pipeline("What is the area of a circle with radius 3?")["data"]["pipeline"]
        self.assertEqual(state["formalization"]["native_result"], {"coefficient": {"numerator": "9", "denominator": "1"}, "symbol": "pi"})
        self.assertEqual(state["formalization"]["native_receipt"]["operation"], "circle_area")
        changed = pipeline.start_pipeline("What is the area of a circle with radius 4?")["data"]["pipeline"]
        self.assertNotEqual(changed["formalization"]["native_receipt"]["receipt_sha256"], state["formalization"]["native_receipt"]["receipt_sha256"])

    def test_plain_answers_are_python_owned_and_whole_square_roots_only(self):
        expected = {
            "What is the square root of 144?": "√144 = 12",
            "What is the square root of 1,024?": "√1024 = 32",
            "What is 1,000 + 1?": "1,000 + 1 = 1001",
            "What is 1,000,000 / 1,000?": "1,000,000 / 1,000 = 1000",
            "Is the sum of two odd numbers always odd?": "False — the sum of two odd numbers is always even (1 + 1 = 2)",
            "odd + odd = odd": "False — the sum of two odd numbers is always even (1 + 1 = 2)",
            "What is 7 * 8?": "7 × 8 = 56",
            "What is 7 x 8?": "7 × 8 = 56",
            "Is 7 x 8 equal to 56?": "True — 7 × 8 = 56",
            "What is 5/1?": "5",
        }
        for claim, answer in expected.items():
            with self.subTest(claim=claim):
                formalization = pipeline.start_pipeline(claim)["data"]["pipeline"]["formalization"]
                self.assertEqual(formalization["plain_answer"], answer)

        for claim, fragment in {
            "What is the square root of 145?": "between 12 and 13",
            "What is the square root of 2?": "between 1 and 2",
            "What is the square root of 0.25?": "between 0 and 1",
            "What is the square root of -4?": "negative",
        }.items():
            with self.subTest(claim=claim):
                formalization = pipeline.start_pipeline(claim)["data"]["pipeline"]["formalization"]
                self.assertEqual(formalization["formalization_status"], "NEEDS_REVIEW")
                self.assertEqual(formalization["deterministic_verdict"], "NOT_INTERPRETED")
                self.assertIn(fragment, formalization["teaching"])
                self.assertNotIn("= ", formalization["teaching"])

    def test_next_plain_routes_have_named_boundaries_and_python_answers(self):
        factorial_false = pipeline.start_pipeline("Is 5 factorial equal to 100?")["data"]["pipeline"]["formalization"]
        self.assertEqual(factorial_false["plain_answer"], "False — 5! = 120, not 100")
        factorial_true = pipeline.start_pipeline("Is 12 factorial equal to 479001600?")["data"]["pipeline"]["formalization"]
        self.assertEqual(factorial_true["plain_answer"], "True — 12! = 479001600")

        mean = pipeline.start_pipeline("What is the average of 100,200 and 300?")["data"]["pipeline"]["formalization"]
        self.assertEqual(mean["plain_answer"], "Mean of 100200 and 300 = 50250")
        grouped_mean = pipeline.start_pipeline("What is the average of 1,000 and 2,000?")["data"]["pipeline"]["formalization"]
        self.assertEqual(grouped_mean["plain_answer"], "Mean of 1000 and 2000 = 1500")
        self.assertEqual(grouped_mean["formalization_status"], "NATIVE_CHECKED")
        ambiguous = pipeline.start_pipeline("What is the average of 1,000, 200 and 300?")["data"]["pipeline"]["formalization"]
        self.assertEqual(ambiguous["formalization_status"], "NEEDS_REVIEW")
        self.assertIn("comma-grouped number", ambiguous["teaching"])

        negative_prime = pipeline.start_pipeline("Is -7 prime?")["data"]["pipeline"]["formalization"]
        self.assertEqual(negative_prime["plain_answer"], "False — primes are whole numbers greater than 1")
        derivative = pipeline.start_pipeline("What is the derivative of x^3 at x = 2?")["data"]["pipeline"]["formalization"]
        self.assertEqual(derivative["native_case_id"], "polynomial-derivative")
        self.assertEqual(derivative["plain_answer"], "Derivative of x^3 at x = 2 = 12")

        kit = pipeline.start_pipeline("I need 37 kits and packs come in 6, how many packs?")["data"]["pipeline"]["formalization"]
        self.assertEqual(kit["case_suggestions"][0]["case_id"], "kit-order")
        sqrt_two = pipeline.start_pipeline("Is the square root of 2 rational?")["data"]["pipeline"]["formalization"]
        self.assertEqual(sqrt_two["case_suggestions"][0]["case_id"], "prime-sqrt2-source-replay-v1")
        linear = pipeline.start_pipeline("If x < 5 and y < 3, is x + y < 8 for integers?")["data"]["pipeline"]["formalization"]
        self.assertEqual(linear["case_suggestions"][0]["case_id"], "linear-integer-implication")

    def test_outside_set_followups_have_specific_boundaries(self):
        roots = pipeline.start_pipeline("Solve x^2 - 4 = 0")["data"]["pipeline"]["formalization"]
        self.assertEqual(roots["formalization_status"], "NATIVE_CHECKED")
        self.assertEqual(roots["plain_answer"], "Roots: -2 and 2")
        for question, expected in (
            ("How many ways can I pick 3 books from 7?", "Choices: 35"),
            ("In how many ways can 4 students be chosen from 9?", "Choices: 126"),
        ):
            with self.subTest(question=question):
                formalization = pipeline.start_pipeline(question)["data"]["pipeline"]["formalization"]
                self.assertEqual(formalization["formalization_status"], "NATIVE_CHECKED")
                self.assertEqual(formalization["plain_answer"], expected)
        cube = pipeline.start_pipeline("What is the cube root of 64?")["data"]["pipeline"]["formalization"]
        self.assertIn("Cube roots are not checked", cube["plain_answer"])
        factor_one = pipeline.start_pipeline("Factor 1")["data"]["pipeline"]["formalization"]
        self.assertIn("no prime factors", factor_one["plain_answer"])
        negative_radius = pipeline.start_pipeline("What is the area of a circle with radius -2?")["data"]["pipeline"]["formalization"]
        self.assertEqual(negative_radius["plain_answer"], "A circle radius cannot be negative.")
        convention = pipeline.start_pipeline("0^0 = 1")["data"]["pipeline"]["formalization"]
        self.assertEqual(convention["plain_answer"], "True — 0^0 = 1 by convention")

    def test_terminating_unit_conversion_is_exact_not_rounded(self):
        formalization = pipeline.start_pipeline("Convert 5 feet to meters")["data"]["pipeline"]["formalization"]
        self.assertEqual(formalization["plain_answer"], "5 feet = 1.524 meters")
        self.assertNotIn("rounded", formalization["plain_answer"])

    def test_whole_numbers_keep_their_trailing_zeros_when_displayed(self):
        for value, text in (
            ({"numerator": "3000", "denominator": "1"}, "3000"),
            ({"numerator": "50", "denominator": "1"}, "50"),
            ({"numerator": "0", "denominator": "1"}, "0"),
            ({"numerator": "5", "denominator": "2"}, "2.5"),
            ({"numerator": "-1200", "denominator": "1"}, "-1200"),
        ):
            with self.subTest(value=value):
                self.assertEqual(pipeline._decimal_display(value), text)

    def test_invalid_commas_and_route_boundaries_decline(self):
        invalid = {
            "What is 1,5 + 1?": "decimal point",
            "What is 3,14 + 1?": "decimal point",
            "What is 12,34 + 1?": "decimal point",
            "What is 1,0000 + 1?": "decimal point",
            "What is 7,8,90 + 1?": "decimal point",
            "What is 1,000 + 1?": None,
            "What is 1,000,000 / 1,000?": None,
            "Is 10 divisible by 0?": None,
            "What is 11 choose 3 from 10?": None,
            "What is -1 factorial?": None,
            "Convert 5 parsecs to kilometers": None,
            "What is the average of 4, x and 15?": None,
            "What is the area of a circle with radius -3?": None,
            "Is the sum of two odd numbers not always even?": None,
            "Is -7 composite?": None,
            "What is the probability of exactly 6 heads in three coin flips?": None,
            "How many ways can I choose 11 people from 10?": None,
            "What is 2.5 factorial?": None,
            "What is 0x10 + 1?": "hexadecimal",
        }
        for claim, fragment in invalid.items():
            with self.subTest(claim=claim):
                formalization = pipeline.start_pipeline(claim)["data"]["pipeline"]["formalization"]
                if fragment is None and claim in {"What is 1,000 + 1?", "What is 1,000,000 / 1,000?"}:
                    self.assertEqual(formalization["formalization_status"], "NATIVE_CHECKED")
                else:
                    self.assertEqual(formalization["formalization_status"], "NEEDS_REVIEW")
                    self.assertEqual(formalization["deterministic_verdict"], "NOT_INTERPRETED")
                    if fragment:
                        self.assertIn(fragment, " ".join([formalization.get("teaching", ""), *formalization.get("questions", [])]))

class SavedZ3ReceiptVersionTests(unittest.TestCase):
    def test_every_saved_z3_receipt_names_its_solver_version(self):
        found = 0
        for name in Z3_RECEIPT_FILES:
            document = json.loads((ROOT / name).read_text(encoding="utf-8"))
            for record in _z3_solver_records(document):
                found += 1
                with self.subTest(file=name):
                    self.assertRegex(record.get("version", ""), r"^\d+\.\d+\.\d+\.\d+$")
                    self.assertEqual(record.get("package"), "z3-solver==" + record["version"])
        self.assertGreater(found, 0)

    def test_replay_refuses_a_receipt_recorded_on_another_solver_version(self):
        from mathcase.connect import formal_verifier, linear_smt

        example = linear_smt.evidence()["data"]["example_input"]
        receipt = linear_smt.check(example)["data"]["receipt"]
        self.assertEqual(linear_smt.replay(copy.deepcopy(receipt))["data"]["verdict"], "RECEIPT_VERIFIED")
        other = copy.deepcopy(receipt)
        other["solver"]["version"] = "0.0.0.0"
        other["solver"]["package"] = "z3-solver==0.0.0.0"
        other.pop("receipt_sha256")
        other["receipt_sha256"] = formal_verifier._sha256(other)
        with self.assertRaises(projection.ConnectRefusal) as caught:
            linear_smt.replay(other)
        self.assertEqual(caught.exception.code, "REPLAY_MISMATCH")
        self.assertIn("solver metadata", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
