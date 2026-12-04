import copy
import json
from pathlib import Path
import unittest

from mathcase.connect import catalog, concrete_math, pipeline, projection, quadratic_roots


class BoundedConcreteMathTests(unittest.TestCase):
    def test_frozen_word_problem_routes_and_exact_results(self):
        cases = [
            ("What is the arithmetic mean of 2, 4, and 6?", "arithmetic_mean", {"numerator": 4, "denominator": 1}),
            ("Using linear interpolation of f(x)=x² from x=0 to x=2, estimate f(1).", "linear_interpolation", {"numerator": 2, "denominator": 1}),
            ("After one bisection step for x²−2 on [1,2], which interval still brackets the positive root?", "bisection_step", {"numerator": 3, "denominator": 2}),
            ("What is the Lorentz factor at speed 0.6c?", "lorentz_factor", {"numerator": 5, "denominator": 4}),
            ("A condition has prevalence 1%, a test has 95% sensitivity and 5% false positives. What is the probability of the condition after a positive result?", "bayes_positive_test", {"numerator": 19, "denominator": 118}),
            ("What is the Shannon entropy in bits of one fair coin flip?", "fair_coin_entropy", {"numerator": 1, "denominator": 1}),
            ("Starting at rest with constant acceleration 2 metres per second squared, what is displacement after 3 seconds?", "constant_acceleration_displacement", {"numerator": 9, "denominator": 1}),
            ("Under Hooke's law, what is the force magnitude for spring constant 3 N/m and extension 4 m?", "hooke_force", {"numerator": 12, "denominator": 1}),
            ("If a seismic wave travels 300 km at constant speed 6 km/s, how long does it take?", "constant_speed_time", {"numerator": 50, "denominator": 1}),
            ("Under the ideal gas law with nRT=12 and volume 4, what is the pressure in consistent units?", "gas_pressure", {"numerator": 3, "denominator": 1}),
            ("With refractive indices 1 and 2 and incident sine 1/2, what is the refracted sine under Snell's law?", "snell_refraction", {"numerator": 1, "denominator": 4}),
        ]
        for prompt, operation, expected in cases:
            with self.subTest(prompt=prompt):
                matches = catalog.find_case(prompt)["data"]["matches"]
                self.assertEqual(matches[0]["case_id"], concrete_math.CASE_ID)
                self.assertEqual([m["case_id"] for m in matches].count(quadratic_roots.CASE_ID), 0)
                inputs = concrete_math.parse_question(prompt)
                self.assertEqual(inputs["operation"], operation)
                receipt = concrete_math.check(inputs)["data"]["receipt"]
                self.assertEqual(receipt["result"], expected)
                self.assertEqual(concrete_math.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
                changed = copy.deepcopy(receipt)
                changed["result"]["numerator"] += 1
                with self.assertRaises(projection.ConnectRefusal):
                    concrete_math.replay(changed)

    def test_global_derivative_and_dynamical_local_subclaims_are_explicit(self):
        identity = concrete_math.parse_question("Prove the derivative identity d/dx(x^3)=3x² for all real x.")
        self.assertEqual(identity["operation"], "polynomial_derivative_identity")
        check = concrete_math.check(identity)["data"]
        self.assertEqual(check["verdict"], "EXACT_IDENTITY_TRUE")
        response = pipeline.start_pipeline("Prove the derivative identity d/dx(x^3)=3x² for all real x.")["data"]
        self.assertIn("bounded_concrete_math", response["typed_checks"])
        self.assertEqual(response["pipeline"]["formalization"]["formalization_status"], "NEEDS_REVIEW")
        local = concrete_math.parse_question("Is zero a fixed point of x ↦ 3x(1−x), and what is its derivative there?")
        detail = concrete_math.check(local)["data"]["receipt"]["detail"]
        self.assertEqual(detail["polynomial_value"], {"numerator": 0, "denominator": 1})
        self.assertEqual(detail["derivative_value"], {"numerator": 3, "denominator": 1})

    def test_scoped_refusals_and_open_domains_do_not_become_wrong_checkers(self):
        self.assertEqual(catalog.find_case("What is the square root of x?")["data"]["matches"], [])
        self.assertEqual(catalog.find_case("Does the two-dimensional Ising model have a phase transition?")["data"]["matches"], [])
        self.assertEqual(catalog.find_case("What is the probability of a positive result under Bayes' rule?")["data"]["matches"], [])
        complex_match = catalog.find_case("Find the complex roots of x^2 + 1 = 0.")["data"]["matches"][0]
        self.assertEqual(complex_match["availability"], "typed-refusal")
        with self.assertRaises(projection.ConnectRefusal) as caught:
            catalog.check_case(quadratic_roots.CASE_ID, {"coefficients": [1, 0, 1]})
        self.assertEqual(caught.exception.code, "EQUATION_COMPLEX_ROOTS_UNSUPPORTED")
        self.assertIsNone(concrete_math.parse_question("My object moves 10 in 2. Is its speed 5 metres per second?"))

    def test_operation_input_and_receipt_types_are_strict(self):
        valid = concrete_math.check({"operation": "bayes_positive_test", "prevalence": "1/100", "sensitivity": "19/20", "false_positive_rate": "1/20"})["data"]["receipt"]
        for corrupt in (True, 1.0):
            altered = copy.deepcopy(valid)
            altered["result"]["numerator"] = corrupt
            with self.assertRaises(projection.ConnectRefusal):
                concrete_math.replay(altered)


if __name__ == "__main__":
    unittest.main()
