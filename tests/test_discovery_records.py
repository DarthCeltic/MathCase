import os
import shutil
import tempfile
import unittest

from mathcase.discovery import records as R
from mathcase.discovery.contract import (
    Candidate, CriticReport, Decision, DecisionKind, Outcome, Proposal, Status, Verdict, digest,
)
from mathcase.discovery.ledger import FileLedger

HEX = "a" * 64


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.led = FileLedger(os.path.join(self.dir, "l.jsonl"), allowed_authorities={"judge"},
                              allow_promotion=True)

    def add(self, kind, rec):
        return self.led.append(kind, rec)

    def cand(self, body="123", proposer="p1", parents=(), problem="prob", rnd=1):
        c = Candidate(problem, body, proposer, rnd, tuple(parents))
        self.add("candidate", R.candidate_record(c, self.led))
        return c.id

    def evaluated(self, cid, outcome=Outcome.PASS_CANDIDATE, oracle="o1"):
        req = self.add("evaluation_request", R.evaluation_request_record(cid, oracle, self.led))
        res = self.add("evaluation_result", R.evaluation_result_record(
            req, Verdict(outcome, oracle, 1.0, ("f",), {"a": HEX}, "secret"), self.led))
        return req, res

    def decide(self, cid, kind, evals, authority="judge", reason="ok"):
        d = Decision(cid, kind, authority, reason, tuple(evals))
        return self.add("decision", R.decision_record(d, self.led, {"judge"}))


class TestShapes(Base):
    def test_every_builder_has_schema_and_kind(self):
        cid = self.cand()
        req, res = self.evaluated(cid)
        recs = [
            R.proposal_record(Proposal("p1", 1, 0.5, 3, "t"), self.led),
            R.note_record("hello"), R.goal_record("prob", "find one"),
            R.direction_record("prob", "try small"),
            R.claim_record("prob", "open question", Status.OPEN, self.led),
        ]
        for rec in recs:
            self.assertEqual(rec["schema"], "discovery/1")
            self.assertIn(rec["kind"], R.KINDS)
            self.assertEqual(set(rec) - {"schema", "kind"}, R.SHAPES[rec["kind"]])

    def test_records_are_deterministic(self):
        a = R.candidate_record(Candidate("prob", "x", "p1", 1), self.led)
        b = R.candidate_record(Candidate("prob", "x", "p1", 1), self.led)
        self.assertEqual(a, b)

    def test_unicode_in_record(self):
        rec = R.note_record("naïve ∑ \U0001f600")
        self.add("note", rec)
        self.assertEqual(self.led.records("note")[0]["text"], rec["text"])

    def test_extra_or_missing_field_refused(self):
        rec = R.note_record("x")
        rec["extra"] = 1
        with self.assertRaises(ValueError):
            R.check_record("note", rec, self.led)
        del rec["extra"], rec["text"]
        with self.assertRaises(ValueError):
            R.check_record("note", rec, self.led)

    def test_result_words_refused_in_free_text(self):
        for word in ("solved", "Proved", "VERIFIED"):
            with self.assertRaises(ValueError):
                R.note_record("this is " + word)
        with self.assertRaises(ValueError):
            R.claim_record("prob", "it is solved", Status.CANDIDATE, self.led)

    def test_proposal_bad_values(self):
        with self.assertRaises(ValueError):
            R.proposal_record(Proposal("p1", 1, float("nan"), 3, "t"), self.led)
        with self.assertRaises(ValueError):
            R.proposal_record(Proposal("", 1, 0.5, 3, "t"), self.led)


class TestLineage(Base):
    def test_parent_must_exist(self):
        with self.assertRaises(ValueError):
            R.candidate_record(Candidate("prob", "b", "p1", 1, ("f" * 64,)), self.led)

    def test_parent_in_ledger_ok(self):
        a = self.cand("a")
        b = self.cand("b", parents=(a,))
        self.assertNotEqual(a, b)

    def test_self_parent_refused(self):
        c = Candidate("prob", "self", "p1", 1)
        bad = Candidate("prob", "self", "p1", 1, (c.id,))
        with self.assertRaises(ValueError):
            R.candidate_record(bad, self.led)

    def test_cycle_refused(self):
        a = self.cand("a")
        b = self.cand("b", parents=(a,))
        # Re-recording a with b as parent would close a loop a -> b -> a.
        with self.assertRaises(ValueError):
            R.candidate_record(Candidate("prob", "a", "p1", 1, (b,)), self.led)

    def test_duplicate_parent_and_cross_problem_refused(self):
        a = self.cand("a")
        with self.assertRaises(ValueError):
            R.candidate_record(Candidate("prob", "z", "p1", 1, (a, a)), self.led)
        with self.assertRaises(ValueError):
            R.candidate_record(Candidate("other", "z", "p1", 1, (a,)), self.led)

    def test_tampered_candidate_id_refused(self):
        rec = R.candidate_record(Candidate("prob", "a", "p1", 1), self.led)
        rec["candidate_id"] = HEX
        with self.assertRaises(ValueError):
            self.add("candidate", rec)


class TestEvaluation(Base):
    def test_request_needs_candidate(self):
        with self.assertRaises(ValueError):
            R.evaluation_request_record(HEX, "o1", self.led)

    def test_result_needs_request(self):
        with self.assertRaises(ValueError):
            R.evaluation_result_record(HEX, Verdict(Outcome.FAIL, "o1"), self.led)

    def test_result_oracle_must_match_request(self):
        cid = self.cand()
        req = self.add("evaluation_request", R.evaluation_request_record(cid, "o1", self.led))
        with self.assertRaises(ValueError):
            R.evaluation_result_record(req, Verdict(Outcome.FAIL, "o2"), self.led)

    def test_result_has_no_decision_field_and_no_private_text(self):
        cid = self.cand()
        _, res = self.evaluated(cid)
        rec = self.led.records("evaluation_result")[0]
        self.assertNotIn("decision", rec)
        self.assertTrue(rec["has_private"])
        self.assertNotIn("secret", repr(rec))
        bad = dict(rec, decision="accept")
        with self.assertRaises(ValueError):
            R.check_record("evaluation_result", bad, self.led)

    def test_failures_bounded_per_item_with_markers(self):
        from mathcase.discovery.contract import MAX_PUBLIC_FAILURES, MAX_PUBLIC_FAILURE_CHARS
        cid = self.cand()
        req = self.add("evaluation_request", R.evaluation_request_record(cid, "o1", self.led))
        rec = R.evaluation_result_record(
            req, Verdict(Outcome.FAIL, "o1", 0.0, ("x" * 5000,) + ("y",) * 14), self.led)
        self.assertEqual(len(rec["failures"]), MAX_PUBLIC_FAILURES)
        self.assertEqual(len(rec["failures"][0]), MAX_PUBLIC_FAILURE_CHARS)
        self.assertTrue(rec["failures"][0].endswith("[truncated]"))
        self.assertIn("6 more failures omitted", rec["failures"][-1])
        big = MAX_PUBLIC_FAILURE_CHARS
        ok = R.evaluation_result_record(req, Verdict(Outcome.FAIL, "o1", 0.0, ("z" * big,) * 10), self.led)
        self.assertEqual(ok["failures"], ["z" * big] * 10)       # per item, not in total
        raw = dict(rec, failures=["x"] * 11)
        with self.assertRaises(ValueError):
            R.check_record("evaluation_result", raw, self.led)
        raw = dict(rec, failures=["x" * (big + 1)])
        with self.assertRaises(ValueError):
            R.check_record("evaluation_result", raw, self.led)

    def test_score_and_evidence_validated(self):
        cid = self.cand()
        req = self.add("evaluation_request", R.evaluation_request_record(cid, "o1", self.led))
        with self.assertRaises(ValueError):
            R.evaluation_result_record(req, Verdict(Outcome.FAIL, "o1", 1.5), self.led)
        with self.assertRaises(ValueError):
            R.evaluation_result_record(req, Verdict(Outcome.FAIL, "o1", 0.5, (), {"a": "nothex"}), self.led)

    def test_critic_report(self):
        cid = self.cand()
        with self.assertRaises(ValueError):
            R.critic_report_record(CriticReport("c1", HEX, False), self.led)
        with self.assertRaises(ValueError):
            R.critic_report_record(CriticReport("c1", cid, True, ()), self.led)
        rec = R.critic_report_record(CriticReport("c1", cid, True, ("bad",)), self.led)
        self.assertTrue(rec["refuted"])


class TestDecision(Base):
    def test_accept_ok(self):
        cid = self.cand()
        _, res = self.evaluated(cid)
        self.decide(cid, DecisionKind.ACCEPT, [res])
        self.assertEqual(self.led.records("decision")[0]["decision_kind"], "accept")

    def test_self_decision_by_proposer_refused(self):
        cid = self.cand(proposer="judge")
        _, res = self.evaluated(cid)
        with self.assertRaises(ValueError):
            self.decide(cid, DecisionKind.ACCEPT, [res])

    def test_decision_by_oracle_or_critic_refused(self):
        cid = self.cand()
        _, res = self.evaluated(cid, oracle="judge")
        with self.assertRaises(ValueError):
            self.decide(cid, DecisionKind.ACCEPT, [res])
        cid2 = self.cand("other")
        _, res2 = self.evaluated(cid2)
        self.add("critic_report", R.critic_report_record(CriticReport("judge", cid2, False), self.led))
        with self.assertRaises(ValueError):
            self.decide(cid2, DecisionKind.ACCEPT, [res2])

    def test_authority_must_be_allowed(self):
        cid = self.cand()
        _, res = self.evaluated(cid)
        d = Decision(cid, DecisionKind.ACCEPT, "stranger", "ok", (res,))
        with self.assertRaises(ValueError):
            R.decision_record(d, self.led, {"judge"})
        with self.assertRaises(ValueError):
            R.decision_record(Decision(cid, DecisionKind.ACCEPT, "judge", "ok", (res,)), self.led, ())

    def test_unknown_candidate_refused(self):
        with self.assertRaises(ValueError):
            R.decision_record(Decision(HEX, DecisionKind.REJECT, "judge", "no"), self.led, {"judge"})

    def test_accept_needs_passing_cited_evaluation(self):
        cid = self.cand()
        with self.assertRaises(ValueError):
            self.decide(cid, DecisionKind.ACCEPT, [])
        _, failed = self.evaluated(cid, Outcome.FAIL)
        with self.assertRaises(ValueError):
            self.decide(cid, DecisionKind.ACCEPT, [failed])
        with self.assertRaises(ValueError):
            self.decide(cid, DecisionKind.ACCEPT, [HEX])

    def test_accept_refused_after_refutation(self):
        cid = self.cand()
        _, res = self.evaluated(cid)
        self.add("critic_report", R.critic_report_record(CriticReport("c1", cid, True, ("bad",)), self.led))
        with self.assertRaises(ValueError):
            self.decide(cid, DecisionKind.ACCEPT, [res])

    def test_reject_allowed_without_evidence_and_words_refused(self):
        cid = self.cand()
        self.decide(cid, DecisionKind.REJECT, [])
        with self.assertRaises(ValueError):
            self.decide(cid, DecisionKind.DEFER, [], reason="already solved")

    def test_ledger_without_authorities_refuses_decisions(self):
        led = FileLedger(os.path.join(self.dir, "other.jsonl"))
        c = Candidate("prob", "1", "p1", 1)
        led.append("candidate", R.candidate_record(c, led))
        rec = R.decision_record(Decision(c.id, DecisionKind.REJECT, "judge", "no"), led, {"judge"})
        with self.assertRaises(ValueError):
            led.append("decision", rec)


class TestPromotion(Base):
    def test_refused_by_default(self):
        cid = self.cand()
        _, res = self.evaluated(cid)
        self.decide(cid, DecisionKind.ACCEPT, [res])
        with self.assertRaises(ValueError):
            R.promotion_record(cid, self.led)
        with self.assertRaises(ValueError):
            R.promotion_record(cid, self.led, allow_promotion=False)

    def test_ledger_default_refuses_promotion(self):
        cid = self.cand()
        _, res = self.evaluated(cid)
        self.decide(cid, DecisionKind.ACCEPT, [res])
        rec = R.promotion_record(cid, self.led, allow_promotion=True)
        strict = FileLedger(self.led.path, allowed_authorities={"judge"})
        with self.assertRaises(ValueError):
            strict.append("promotion", rec)

    def test_needs_accept(self):
        cid = self.cand()
        with self.assertRaises(ValueError):
            R.promotion_record(cid, self.led, allow_promotion=True)
        self.decide(cid, DecisionKind.REJECT, [])
        with self.assertRaises(ValueError):
            R.promotion_record(cid, self.led, allow_promotion=True)

    def test_latest_decision_must_be_accept(self):
        cid = self.cand()
        _, res = self.evaluated(cid)
        self.decide(cid, DecisionKind.ACCEPT, [res])
        self.decide(cid, DecisionKind.REJECT, [], reason="found a flaw")
        with self.assertRaises(ValueError):
            R.promotion_record(cid, self.led, allow_promotion=True)

    def test_ok_when_enabled(self):
        cid = self.cand()
        _, res = self.evaluated(cid)
        self.decide(cid, DecisionKind.ACCEPT, [res])
        rec = R.promotion_record(cid, self.led, allow_promotion=True, target="registry")
        self.add("promotion", rec)
        self.assertEqual(self.led.records("promotion")[0]["target"], "registry")


class TestClaim(Base):
    def accepted(self):
        cid = self.cand()
        _, res = self.evaluated(cid)
        return cid, self.decide(cid, DecisionKind.ACCEPT, [res])

    def test_strong_status_needs_evidence_digest(self):
        cid, dec = self.accepted()
        for status in (Status.PROVED, Status.RULED_OUT):
            with self.assertRaises(ValueError):
                R.claim_record("prob", "s", status, self.led, decision_id=dec)
            with self.assertRaises(ValueError):
                R.claim_record("prob", "s", status, self.led, evidence_digest="short", decision_id=dec)

    def test_strong_status_needs_accept_decision(self):
        cid, dec = self.accepted()
        for status in (Status.PROVED, Status.RULED_OUT):
            with self.assertRaises(ValueError):
                R.claim_record("prob", "s", status, self.led, evidence_digest=HEX)
            with self.assertRaises(ValueError):
                R.claim_record("prob", "s", status, self.led, evidence_digest=HEX, decision_id=HEX)
            rec = R.claim_record("prob", "s", status, self.led, evidence_digest=HEX, decision_id=dec,
                                 candidate_ids=(cid,))
            self.add("claim", rec)

    def test_weak_statuses_need_nothing(self):
        for status in (Status.OPEN, Status.CANDIDATE, Status.UNCHECKED, Status.BLOCKED):
            self.add("claim", R.claim_record("prob", "s", status, self.led))

    def test_claim_with_unknown_candidate_refused(self):
        with self.assertRaises(ValueError):
            R.claim_record("prob", "s", Status.OPEN, self.led, candidate_ids=(HEX,))

    def test_superseded_accept_cannot_back_a_claim(self):
        cid, dec = self.accepted()
        self.decide(cid, DecisionKind.REJECT, [], reason="flaw found")
        with self.assertRaises(ValueError):
            R.claim_record("prob", "s", Status.PROVED, self.led, evidence_digest=HEX, decision_id=dec)


if __name__ == "__main__":
    unittest.main()
