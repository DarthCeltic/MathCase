"""The adapters that connect existing engines to the discovery loop."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from mathcase.discovery.adapters import certificate, critic, intake, oracles
from mathcase.discovery.closure import gate_negative
from mathcase.discovery.contract import (Candidate, Decision, DecisionKind, Outcome,
                                         Proposal, Verdict, digest)
from mathcase.discovery.ledger import FileLedger
from mathcase.discovery.oracle_health import check_health

SHA = "a" * 64


def good_receipt(**over):
    receipt = {
        "schema_version": "mathcase-lean-verification-v4", "status": "PASSED",
        "kernel_passed": True, "axioms_passed": True, "output_truncated": False,
        "allowed_axioms": ["Classical.choice", "Quot.sound", "propext"],
        "observed_axioms": ["propext"], "receipt_sha256": SHA,
        "bound_audit": {"audit_execution": {"mode": "isolated"}, "candidate_sha256": SHA},
    }
    receipt.update(over)
    return receipt


class OracleAdapterTests(unittest.TestCase):
    def test_each_family_passes_the_health_check_with_its_planted_controls(self):
        for oracle in (oracles.egyptian_fractions_oracle(), oracles.odd_sum_parity_oracle()):
            with self.subTest(oracle.oracle_id):
                report = check_health(oracle)
                self.assertTrue(report.healthy, report.problems)
                self.assertFalse(report.vacuous)

    def test_a_good_body_passes_with_a_receipt_digest_and_a_bad_body_fails(self):
        oracle = oracles.egyptian_fractions_oracle()
        good = oracle.evaluate(Candidate(oracle.problem_id, oracle.known_good()[0], "t", 1))
        self.assertEqual(good.outcome, Outcome.PASS_CANDIDATE)
        self.assertRegex(good.evidence["receipt"], r"^[0-9a-f]{64}$")
        bad = oracle.evaluate(Candidate(oracle.problem_id, oracle.known_bad()[0], "t", 1))
        self.assertEqual(bad.outcome, Outcome.FAIL)

    def test_malformed_bodies_are_invalid_not_failures(self):
        oracle = oracles.egyptian_fractions_oracle()
        for body in ("not json", "[1, 2, 3]", '["1","2"]', '{"a": "b"}'):
            with self.subTest(body):
                self.assertIsNone(oracle.parse(Proposal("p", 1, 0.0, 0, body)))
                self.assertEqual(oracle.evaluate(Candidate(oracle.problem_id, body, "p", 1)).outcome,
                                 Outcome.INVALID)
        self.assertIsNone(oracle.parse(Proposal("p", 1, 0.0, 0, "   ")))

    def test_a_checker_that_cannot_replay_its_receipt_is_blocked_not_a_pass(self):
        oracle = oracles.odd_sum_parity_oracle()
        original = oracles.catalog.replay
        try:
            oracles.catalog.replay = lambda receipt: {"data": {"verdict": "RECEIPT_MISMATCH"}}
            verdict = oracle.evaluate(Candidate(oracle.problem_id, "even", "p", 1))
        finally:
            oracles.catalog.replay = original
        self.assertEqual(verdict.outcome, Outcome.BLOCKED_ENVIRONMENT)

    def test_a_checker_fault_is_blocked_environment(self):
        oracle = oracles.odd_sum_parity_oracle()
        original = oracles.catalog.check_case
        def boom(*_):
            raise OSError("disk")
        try:
            oracles.catalog.check_case = boom
            verdict = oracle.evaluate(Candidate(oracle.problem_id, "even", "p", 1))
        finally:
            oracles.catalog.check_case = original
        self.assertEqual(verdict.outcome, Outcome.BLOCKED_ENVIRONMENT)

    def test_an_unknown_verdict_is_never_a_pass(self):
        oracle = oracles.odd_sum_parity_oracle()
        original = oracles.catalog.check_case
        try:
            oracles.catalog.check_case = lambda *_: {"data": {"verdict": "SOMETHING_NEW", "receipt": {}}}
            oracles.catalog.replay = lambda receipt: {"data": {"verdict": "RECEIPT_VERIFIED"}}
            verdict = oracle.evaluate(Candidate(oracle.problem_id, "even", "p", 1))
        finally:
            oracles.catalog.check_case = original
            import importlib
            importlib.reload(oracles.catalog)
        self.assertEqual(verdict.outcome, Outcome.BLOCKED_ENVIRONMENT)

    def test_an_oracle_that_accepts_everything_is_caught_by_its_health_check(self):
        oracle = oracles.odd_sum_parity_oracle()
        oracle._reject = frozenset()
        oracle._accept = frozenset({"PARITY_VERIFIED", "PARITY_CLAIM_FALSE"})
        report = check_health(oracle)
        self.assertFalse(report.healthy)
        self.assertTrue(report.vacuous)


class CriticAdapterTests(unittest.TestCase):
    def candidate(self):
        return Candidate("p", "body", "prop", 1)

    def critic(self, answer, **kw):
        calls = []
        def runner(args, timeout):
            calls.append(list(args))
            if isinstance(answer, Exception):
                raise answer
            return answer
        built = critic.FalsifyLocalCritic("go-falsifier", ["mathcase"], lambda c: {"proposal_id": c.id},
                                          runner=runner, **kw)
        return built, calls

    def result(self, **fields):
        return (1, json.dumps(fields).encode("utf-8"), b"")

    def test_a_kernel_checked_counterexample_refutes(self):
        built, calls = self.critic(self.result(
            status="COUNTEREXAMPLE_PROVED", counterexample_found=True,
            counterexample_verification={"kernel_passed": True, "axioms_passed": True}))
        report = built.attack(self.candidate(), Verdict(Outcome.PASS_CANDIDATE, "o"))
        self.assertTrue(report.refuted)
        self.assertEqual(report.candidate_id, self.candidate().id)
        self.assertEqual(calls[0][1], "falsify-local")
        self.assertIn("--proposal", calls[0])

    def test_finding_nothing_does_not_confirm_and_says_so(self):
        built, _ = self.critic(self.result(status="NO_COUNTEREXAMPLE_FOUND"))
        report = built.attack(self.candidate(), Verdict(Outcome.PASS_CANDIDATE, "o"))
        self.assertFalse(report.refuted)
        self.assertIn("does not show the claim is true", " ".join(report.objections))

    def test_an_unusable_answer_raises_so_the_loop_treats_it_as_a_refutation(self):
        for answer in ((2, b"", b"boom"), (0, b"not json", b""), (0, b"[]", b""),
                       self.result(status="SEARCH_INCOMPLETE"), OSError("missing"),
                       subprocess.TimeoutExpired("x", 1)):
            with self.subTest(str(answer)[:30]):
                built, _ = self.critic(answer)
                with self.assertRaises(critic.CriticUnavailable):
                    built.attack(self.candidate(), Verdict(Outcome.PASS_CANDIDATE, "o"))

    def test_a_critic_that_cannot_run_blocks_a_pass_in_the_loop(self):
        from mathcase.discovery.brief import LedgerBriefBuilder, lint_brief
        from mathcase.discovery.loop import Config, run
        from mathcase.discovery.oracle_health import check_health, lint_oracle
        from mathcase.discovery.stop import TrendStop
        built, _ = self.critic(OSError("missing"))
        oracle = oracles.odd_sum_parity_oracle()

        class Fixed:
            proposer_id = "fixed"
            cost_tier = 0

            def propose(self, brief, temperature, seed, round):
                return Proposal("fixed", round, temperature, seed, "even")

        with tempfile.TemporaryDirectory() as folder:
            ledger = FileLedger(os.path.join(folder, "a.ledger.jsonl"))
            builder = LedgerBriefBuilder("Name the parity.", ledger, problem_id=oracle.problem_id)
            report = run(oracle.problem_id, [Fixed()], oracle, [built], ledger, builder,
                         TrendStop(cap=1), Config(k=1, rounds=1),
                         check_health=check_health, lint_oracle=lint_oracle, lint_brief=lint_brief)
            self.assertNotEqual(report.reason, "pass")
            self.assertEqual(report.candidate_ids, ())
            notes = [r.get("text", "") for r in ledger.records("note")]
            self.assertTrue(any("Critic unavailable" in n for n in notes))


class CertificateTests(unittest.TestCase):
    def test_a_receipt_inside_the_standing_policy_passes(self):
        self.assertEqual(certificate.receipt_problems(good_receipt()), [])
        self.assertEqual(certificate.receipt_problems(good_receipt(schema_version="mathcase-lean-verification-v3",
                                                                    bound_audit=None)), [])

    def test_each_way_a_receipt_can_fail_is_named(self):
        cases = {
            "unsupported schema": good_receipt(schema_version="other"),
            "v4 without audit block": good_receipt(bound_audit=None),
            "did not pass": good_receipt(status="FAILED"),
            "kernel": good_receipt(kernel_passed=False),
            "axiom audit": good_receipt(axioms_passed=False),
            "truncated": good_receipt(output_truncated=True),
            "sorry": good_receipt(observed_axioms=["sorryAx"]),
            "outside policy": good_receipt(observed_axioms=["Lean.ofReduceBool"]),
            "wider allowance": good_receipt(allowed_axioms=["propext", "MyAxiom"]),
            "no axiom list": good_receipt(observed_axioms=None),
        }
        for name, receipt in cases.items():
            with self.subTest(name):
                self.assertTrue(certificate.receipt_problems(receipt))
        for value in (None, "text", [], 5):
            self.assertTrue(certificate.receipt_problems(value))

    def test_an_accept_without_a_passing_receipt_is_refused_and_other_decisions_are_not(self):
        accept = Decision("c" * 64, DecisionKind.ACCEPT, "reviewer", "ok")
        with self.assertRaises(certificate.CertificateRefused):
            certificate.require_certificate(accept, good_receipt(kernel_passed=False))
        with self.assertRaises(certificate.CertificateRefused):
            certificate.require_certificate(accept, None)
        self.assertIs(certificate.require_certificate(accept, good_receipt()), accept)
        reject = Decision("c" * 64, DecisionKind.REJECT, "reviewer", "no")
        self.assertIs(certificate.require_certificate(reject, None), reject)

    def test_sorry_can_never_be_added_to_the_policy(self):
        with self.assertRaises(ValueError):
            certificate.receipt_problems(good_receipt(), policy={"propext", "sorryAx"})

    def test_a_negative_claim_clears_the_gate_only_with_a_checked_proof(self):
        outcome = certificate.gate("p", "There is no solution.", good_receipt())
        self.assertEqual(outcome, Outcome.NEGATIVE_CANDIDATE)
        for receipt in (None, good_receipt(kernel_passed=False), good_receipt(observed_axioms=["sorryAx"]),
                        good_receipt(bound_audit=None)):
            with self.subTest(str(receipt)[:40]):
                self.assertEqual(certificate.gate("p", "There is no solution.", receipt),
                                 Outcome.UNPROVED_NEGATIVE)

    def test_the_kernel_is_not_the_solver(self):
        claim = certificate.negative_claim("p", "No solution.", good_receipt(), solver_id="lean-kernel")
        self.assertEqual(gate_negative(claim), Outcome.UNPROVED_NEGATIVE)


class IntakeTests(unittest.TestCase):
    def test_examples_start_unconfirmed_and_are_not_usable(self):
        labelled = intake.label_examples(["2 + 2 = 4", " 3 + 3 = 7 "], "model-a")
        self.assertEqual([i["status"] for i in labelled], ["unconfirmed", "unconfirmed"])
        self.assertEqual(labelled[1]["example"], "3 + 3 = 7")
        self.assertEqual(intake.usable(labelled), [])
        self.assertIn("unconfirmed", intake.note_text(labelled[0]))

    def test_a_person_confirms_and_only_those_become_usable(self):
        labelled = intake.label_examples(["a", "b"], "model-a")
        confirmed = intake.confirm(labelled, "person-1", [1])
        self.assertEqual(intake.usable(confirmed), ["b"])
        self.assertEqual(labelled[1]["status"], "unconfirmed")      # the input is not changed
        self.assertEqual(confirmed[1]["confirmed_by"], "person-1")

    def test_bad_input_is_refused(self):
        with self.assertRaises(ValueError):
            intake.label_examples(["a"], " ")
        with self.assertRaises(ValueError):
            intake.label_examples(["  "], "model-a")
        labelled = intake.label_examples(["a"], "model-a")
        for indexes in ([1], [-1], [True]):
            with self.assertRaises(ValueError):
                intake.confirm(labelled, "person-1", indexes)
        with self.assertRaises(ValueError):
            intake.confirm(labelled, "model-a", [0])
        with self.assertRaises(ValueError):
            intake.confirm(labelled, "", [0])

    def test_a_hand_made_label_without_a_confirming_person_is_not_usable(self):
        self.assertEqual(intake.usable([{"example": "x", "status": "confirmed_by_person", "confirmed_by": ""}]), [])


if __name__ == "__main__":
    unittest.main()
