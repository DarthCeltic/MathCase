import unittest

from mathcase.connect import catalog, modular_descent


CLAIM = "Prove that the equation 5y² − 4x² = 2z² has no non-zero integer solutions."


class ModularDescentCatalogTests(unittest.TestCase):
    def test_exact_prompt_discovers_checker_and_receipt_replays(self):
        matches = catalog.find_case(CLAIM)["data"]["matches"]
        self.assertEqual(matches[0]["case_id"], modular_descent.CASE_ID)
        evidence = catalog.get_evidence(modular_descent.CASE_ID)["data"]
        checked = catalog.check_case(modular_descent.CASE_ID, evidence["example_input"])["data"]
        self.assertEqual(checked["verdict"], "ONLY_ZERO_INTEGER_SOLUTION")
        self.assertEqual(catalog.replay(checked["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_raw_equation_does_not_route_as_an_assertion(self):
        self.assertEqual(catalog.find_case("5y^2 - 4x^2 = 2z^2")["data"]["matches"], [])

    def test_changed_coefficients_are_not_silently_reused(self):
        evidence = catalog.get_evidence(modular_descent.CASE_ID)["data"]
        changed = dict(evidence["example_input"])
        changed["coefficients"] = [-4, 5, -1]
        self.assertNotEqual(
            catalog.check_case(modular_descent.CASE_ID, changed)["data"]["receipt"],
            catalog.check_case(modular_descent.CASE_ID, evidence["example_input"])["data"]["receipt"],
        )


if __name__ == "__main__":
    unittest.main()

