import copy
import unittest
from unittest.mock import patch

from mathcase.connect import catalog, ising_recount, projection


def expected_transfer_output():
    return {
        "schema": "mathcase-ising-low-boundary-transfer-v1",
        "L": 8,
        "m": 4,
        "N": 64,
        "max_boundary": 12,
        "boundary_counts": dict(ising_recount.EXPECTED_COUNTS),
        "status": "PASS_EXACT_LOW_BOUNDARY_TRANSFER",
    }


class IsingRecountTests(unittest.TestCase):
    def test_empty_and_natural_discovery_put_the_finite_case_first(self):
        empty = catalog.find_case()["data"]["matches"]
        finite = next(row for row in empty if row["case_id"] == ising_recount.CASE_ID)
        self.assertEqual(finite["availability"], "live-finite-computation")
        natural = catalog.find_case("What are the 8x8 Ising boundary counts?")["data"]["matches"]
        self.assertEqual(natural[0]["case_id"], ising_recount.CASE_ID)
        self.assertEqual(catalog.find_case("Is the Diophantine claim true?")["data"]["matches"], [])

    def test_broad_ising_theorem_and_other_grids_do_not_claim_this_checker(self):
        for question in (
            "Does the two-dimensional Ising model have a phase transition?",
            "What are the boundary counts on a 12x12 Ising torus?",
        ):
            with self.subTest(question=question):
                matches = catalog.find_case(question)["data"]["matches"]
                self.assertNotIn(ising_recount.CASE_ID, [row["case_id"] for row in matches])

    def test_fixed_inputs_return_exact_histogram_and_replay(self):
        with patch.object(ising_recount, "_run_fixed_transfer", return_value=expected_transfer_output()):
            result = catalog.check_case(ising_recount.CASE_ID, dict(ising_recount.INPUT))["data"]
            receipt = result["receipt"]
            self.assertEqual(result["verdict"], "FINITE_COUNTS_VERIFIED")
            self.assertEqual(receipt["cut_counts"], {"120": 1920, "118": 2048, "116": 37504})
            self.assertTrue(receipt["log_concavity_violation"])
            self.assertEqual(catalog.replay(receipt)["data"]["verdict"], "RECEIPT_VERIFIED")

    def test_receipt_changes_and_arbitrary_sizes_refuse(self):
        with patch.object(ising_recount, "_run_fixed_transfer", return_value=expected_transfer_output()):
            receipt = ising_recount.check(dict(ising_recount.INPUT))["data"]["receipt"]
            altered = copy.deepcopy(receipt)
            altered["cut_counts"]["118"] += 1
            with self.assertRaises(projection.ConnectRefusal) as caught:
                ising_recount.replay(altered)
            self.assertEqual(caught.exception.code, "ISING_REPLAY_MISMATCH")
        with self.assertRaises(projection.ConnectRefusal) as caught:
            ising_recount.check({"side": 10, "marked_sites": 50, "max_deficit": 12})
        self.assertEqual(caught.exception.code, "ISING_INPUT_INVALID")
        with self.assertRaises(projection.ConnectRefusal):
            ising_recount.check({"side": True, "marked_sites": 32, "max_deficit": 12})

    def test_only_one_native_transfer_can_run_at_a_time(self):
        with ising_recount._TRANSFER_LOCK:
            with self.assertRaises(projection.ConnectRefusal) as caught:
                ising_recount._run_fixed_transfer()
        self.assertEqual(caught.exception.code, "ISING_COMPUTATION_BUSY")

    def test_evidence_separates_live_finite_count_from_paper_and_lean_scope(self):
        evidence = catalog.get_evidence(ising_recount.CASE_ID)["data"]
        self.assertEqual(evidence["availability"], "live-finite-computation")
        self.assertEqual(evidence["example_input"], ising_recount.INPUT)
        self.assertIn("not a proof", evidence["interpretation"])
        self.assertIn("No arbitrary grid size", evidence["boundary"])
        self.assertIn(ising_recount.SOURCE_COMMIT, evidence["source"])


if __name__ == "__main__":
    unittest.main()
