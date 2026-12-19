import unittest
from dataclasses import replace

from mathcase.discovery.closure import NegativeClaim, gate_negative, negative_status
from mathcase.discovery.contract import Outcome, Status

D = "a" * 64


def claim(**kw):
    base = dict(problem_id="p", statement="no 3-colouring exists", proof_kind="drat",
                proof_digest=D, checker_id="checker-a", checker_passed=True)
    base.update(kw)
    return NegativeClaim(**base)


class GateTests(unittest.TestCase):
    def test_full_claim_clears_gate_as_candidate_only(self):
        self.assertEqual(gate_negative(claim()), Outcome.NEGATIVE_CANDIDATE)
        self.assertEqual(negative_status(claim()), Status.CANDIDATE)

    def test_no_proof_digest(self):
        self.assertEqual(gate_negative(claim(proof_digest="")), Outcome.UNPROVED_NEGATIVE)

    def test_malformed_digest(self):
        for d in ("abc", "G" * 64, "A" * 64, "a" * 63, "a" * 65):
            self.assertEqual(gate_negative(claim(proof_digest=d)), Outcome.UNPROVED_NEGATIVE, d)

    def test_no_checker(self):
        for c in ("", "  "):
            self.assertEqual(gate_negative(claim(checker_id=c)), Outcome.UNPROVED_NEGATIVE)

    def test_checker_failed(self):
        self.assertEqual(gate_negative(claim(checker_passed=False)), Outcome.UNPROVED_NEGATIVE)

    def test_checker_passed_must_be_true_not_truthy(self):
        self.assertEqual(gate_negative(claim(checker_passed=1)), Outcome.UNPROVED_NEGATIVE)
        self.assertEqual(gate_negative(claim(checker_passed="yes")), Outcome.UNPROVED_NEGATIVE)

    def test_search_found_nothing_is_not_proof(self):
        for kind in ("search", "search_exhausted", "timeout", "unsat_line", "bare_unsat",
                     "UNSAT", "", "none"):
            self.assertEqual(gate_negative(claim(proof_kind=kind)),
                             Outcome.UNPROVED_NEGATIVE, kind)

    def test_checker_may_not_be_the_solver(self):
        self.assertEqual(gate_negative(claim(solver_id="s", checker_id="s")),
                         Outcome.UNPROVED_NEGATIVE)
        self.assertEqual(gate_negative(claim(solver_id="s", checker_id="c")),
                         Outcome.NEGATIVE_CANDIDATE)

    def test_empty_statement_or_problem(self):
        self.assertEqual(gate_negative(claim(statement="")), Outcome.UNPROVED_NEGATIVE)
        self.assertEqual(gate_negative(claim(problem_id=" ")), Outcome.UNPROVED_NEGATIVE)

    def test_non_text_fields_do_not_raise(self):
        self.assertEqual(gate_negative(claim(proof_digest=None)), Outcome.UNPROVED_NEGATIVE)
        self.assertEqual(gate_negative(claim(checker_id=None)), Outcome.UNPROVED_NEGATIVE)
        self.assertEqual(gate_negative(claim(proof_kind=None)), Outcome.UNPROVED_NEGATIVE)

    def test_never_ruled_out(self):
        for c in (claim(), claim(proof_digest=""), claim(checker_passed=False)):
            self.assertNotEqual(negative_status(c), Status.RULED_OUT)
            self.assertNotEqual(negative_status(c), Status.PROVED)

    def test_unchecked_status_when_gate_closed(self):
        self.assertEqual(negative_status(claim(checker_passed=False)), Status.UNCHECKED)

    def test_claim_is_frozen(self):
        with self.assertRaises(Exception):
            claim().checker_passed = False  # type: ignore[misc]
        self.assertFalse(replace(claim(), checker_passed=False).checker_passed)


if __name__ == "__main__":
    unittest.main()
