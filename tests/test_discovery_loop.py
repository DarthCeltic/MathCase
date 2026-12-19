"""Exercise the loop with local scripted proposals and a real ledger."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

from mathcase.discovery.brief import LedgerBriefBuilder, lint_brief
from mathcase.discovery.contract import CriticReport, Outcome, Proposal, Verdict
from mathcase.discovery.ledger import FileLedger
from mathcase.discovery.loop import Config, run
from mathcase.discovery.oracle_health import check_health, lint_oracle
from mathcase.discovery.problems.sumfree import SumFree
from mathcase.discovery.stop import StallDetector, TrendStop


class Script:
    proposer_id = "script"
    cost_tier = 0

    def __init__(self, bodies):
        self.bodies = iter(bodies)

    def propose(self, brief, temperature, seed, round):
        body = next(self.bodies, None)
        return Proposal(self.proposer_id, round, temperature, seed,
                        text=body or "", error=None if body else "unavailable")


class Reject:
    critic_id = "critic"

    def attack(self, candidate, verdict):
        return CriticReport(self.critic_id, candidate.id, True, ("Check again.",))


class Broken(SumFree):
    def evaluate(self, candidate):
        return Verdict(Outcome.PASS_CANDIDATE, self.oracle_id, 1.0)


class LoopTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "ledger.jsonl"
        self.ledger = FileLedger(self.path)
        self.oracle = SumFree(4, 3)

    def execute(self, bodies, *, oracle=None, critics=(), stop=None, config=None,
                forbidden=()):
        oracle = oracle or self.oracle
        builder = LedgerBriefBuilder("Colour four integers without equal sums.",
                                     self.ledger, problem_id=oracle.problem_id)
        result = run(oracle.problem_id, [Script(bodies)], oracle, critics,
                     self.ledger, builder, stop or TrendStop(cap=8),
                     config or Config(rounds=8, forbidden=forbidden),
                     check_health=check_health, lint_oracle=lint_oracle,
                     lint_brief=lint_brief, stall_detector=StallDetector())
        self.assertTrue(self.ledger.verify())
        self.assertEqual(result.ledger_head, self.ledger.head())
        return result

    def test_pass_in_round_three(self):
        report = self.execute(["0000", "0011", "0102"])
        self.assertEqual(report.reason, "pass")
        self.assertEqual(len(report.rounds), 3)
        self.assertEqual(len(report.candidate_ids), 1)
        self.assertEqual(len(self.ledger.records("decision")), 0)
        self.assertEqual(self.ledger.records("claim")[0]["status"], "candidate")

    def test_plateau(self):
        report = self.execute(["0000", "1111", "2222"], stop=TrendStop(patience=2, cap=8))
        self.assertEqual(report.reason, "plateau")
        self.assertTrue(report.untried)
        self.assertEqual(report.candidate_ids, ())

    def test_untried_tiers_exclude_sampled_proposers(self):
        proposers = [Script(["0000", "2222"]), Script(["1111", "0000"]), Script([])]
        for i, proposer in enumerate(proposers):
            proposer.proposer_id = f"script-{i}"
            proposer.cost_tier = i
        builder = LedgerBriefBuilder("Colour four integers without equal sums.",
                                     self.ledger, problem_id=self.oracle.problem_id)
        report = run(self.oracle.problem_id, proposers, self.oracle, (), self.ledger,
                     builder, TrendStop(patience=1, cap=8), Config(k=2, rounds=8),
                     check_health=check_health, lint_oracle=lint_oracle, lint_brief=lint_brief)
        self.assertEqual(report.reason, "plateau")
        self.assertIn("proposer tier 2", report.untried)
        self.assertNotIn("proposer tier 1", report.untried)
        self.assertTrue(self.ledger.verify())

    def test_provider_failure_is_infrastructure(self):
        report = self.execute([], stop=TrendStop(infra_rounds=2, cap=8))
        self.assertEqual(report.reason, "infrastructure")
        self.assertEqual(report.infrastructure, 2)
        self.assertEqual(report.tallies.get("fail", 0), 0)
        self.assertEqual(report.tallies["not_attempted"], 2)

    def test_broken_oracle_refused(self):
        report = self.execute(["0102"], oracle=Broken(4, 3))
        self.assertEqual(report.reason, "infrastructure")
        self.assertEqual(report.rounds, ())
        self.assertEqual(self.ledger.records("proposal"), [])
        self.assertIn("blocked_environment", self.ledger.records("note")[0]["text"])

    def test_critic_refutes_pass(self):
        report = self.execute(["0102"], critics=[Reject()], stop=TrendStop(cap=1))
        self.assertEqual(report.reason, "cap")
        self.assertEqual(report.candidate_ids, ())
        self.assertTrue(self.ledger.records("critic_report")[0]["refuted"])
        self.assertEqual(self.ledger.records("claim"), [])
        self.assertEqual(self.ledger.records("decision"), [])

    def test_duplicate_and_lint(self):
        report = self.execute(["0000", "0000", "0000"], stop=TrendStop(no_new_rounds=2, cap=8))
        self.assertEqual(report.reason, "no_new")
        self.assertEqual(len(self.ledger.records("candidate")), 1)
        self.assertEqual(len(self.ledger.records("proposal")), 3)

    def test_forbidden_brief_withheld(self):
        report = self.execute(["0102"], forbidden=("Colour four",))
        self.assertEqual(report.reason, "infrastructure")
        self.assertEqual(self.ledger.records("proposal"), [])

    def test_empty_error_still_means_not_attempted(self):
        class ErrorScript(Script):
            def propose(self, brief, temperature, seed, round):
                return Proposal(self.proposer_id, round, temperature, seed,
                                text="0102", error="")
        builder = LedgerBriefBuilder("Colour four integers without equal sums.",
                                     self.ledger, problem_id=self.oracle.problem_id)
        report = run(self.oracle.problem_id, [ErrorScript([])], self.oracle, (),
                     self.ledger, builder, TrendStop(infra_rounds=2), Config(),
                     check_health=check_health, lint_oracle=lint_oracle, lint_brief=lint_brief)
        self.assertEqual(report.reason, "infrastructure")
        self.assertEqual(report.tallies.get("not_attempted"), 2)
        self.assertEqual(self.ledger.records("candidate"), [])
        self.assertTrue(self.ledger.verify())

    def test_oracle_fault_after_health(self):
        class Fault(SumFree):
            def evaluate(self, candidate):
                if candidate.proposer_id == "script":
                    raise RuntimeError("private detail")
                return super().evaluate(candidate)
        report = self.execute(["0102", "0011"], oracle=Fault(4, 3),
                              stop=TrendStop(infra_rounds=2, cap=8))
        self.assertEqual(report.reason, "infrastructure")
        self.assertEqual(report.infrastructure, 2)
        self.assertNotIn("private detail", self.path.read_text(encoding="utf-8"))

    def test_cli(self):
        names = ("mathcase.discovery.proposers", "mathcase.discovery.stop", "mathcase.discovery.ledger",
                 "mathcase.discovery.brief", "mathcase.discovery.oracle_health")
        if any(importlib.util.find_spec(name) is None for name in names):
            self.skipTest("other discovery modules are still being installed")
        from mathcase.discovery.cli import main
        script = Path(self.temp.name) / "script.json"
        script.write_text(json.dumps(["0102"]), encoding="utf-8")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main(["run", "--problem", "sumfree", "--n", "4", "--k", "3",
                                   "--script", str(script), "--ledger", str(self.path)]), 0)
        self.assertEqual(json.loads(output.getvalue())["reason"], "pass")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main(["report", "--ledger", str(self.path)]), 0)
        self.assertIn(self.oracle.problem_id, json.loads(output.getvalue())["problems"])
        self.assertTrue(self.ledger.verify())
