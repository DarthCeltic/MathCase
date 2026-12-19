import unittest

from mathcase.discovery.contract import (INFRASTRUCTURE, Candidate, Outcome, Proposal,
                                Verdict)
from mathcase.discovery import outcomes as oc


def prop(text="x", error=None):
    return Proposal("p", 1, 0.5, 1, text=text, error=error)


def cand():
    return Candidate("prob", "body", "p", 1)


class FakeOracle:
    oracle_id = "o1"
    problem_id = "prob"

    def __init__(self, exc=None):
        self.exc = exc

    def evaluate(self, candidate):
        if self.exc:
            raise self.exc
        return Verdict(Outcome.FAIL, self.oracle_id)


class ClassifyTests(unittest.TestCase):
    def setUp(self):
        oc.reset_health()

    def tearDown(self):
        oc.reset_health()

    def test_error_is_not_attempted(self):
        v = Verdict(Outcome.PASS_CANDIDATE, "o1", 1.0)
        self.assertEqual(oc.classify(prop(error="Timeout"), cand(), v), Outcome.NOT_ATTEMPTED)

    def test_empty_text_is_not_attempted(self):
        self.assertEqual(oc.classify(prop(text=""), None, None), Outcome.NOT_ATTEMPTED)
        self.assertEqual(oc.classify(prop(text="  \n"), None, None), Outcome.NOT_ATTEMPTED)

    def test_unparsed_is_invalid(self):
        self.assertEqual(oc.classify(prop(), None, None), Outcome.INVALID)

    def test_verdict_passes_through(self):
        for o in (Outcome.PASS_CANDIDATE, Outcome.FAIL, Outcome.UNPROVED_NEGATIVE,
                  Outcome.BLOCKED_ENVIRONMENT, Outcome.INVALID,
                  Outcome.NEGATIVE_CANDIDATE):
            self.assertEqual(oc.classify(prop(), cand(), Verdict(o, "o1", 0.5)), o)

    def test_fail_with_failed_health_is_blocked(self):
        oc.note_health("o1", False)
        v = Verdict(Outcome.FAIL, "o1", 0.2)
        self.assertEqual(oc.classify(prop(), cand(), v), Outcome.BLOCKED_ENVIRONMENT)

    def test_pass_with_failed_health_is_blocked(self):
        oc.note_health("o1", False)
        v = Verdict(Outcome.PASS_CANDIDATE, "o1", 1.0)
        self.assertEqual(oc.classify(prop(), cand(), v), Outcome.BLOCKED_ENVIRONMENT)

    def test_health_of_another_oracle_does_not_matter(self):
        oc.note_health("other", False)
        v = Verdict(Outcome.FAIL, "o1", 0.2)
        self.assertEqual(oc.classify(prop(), cand(), v), Outcome.FAIL)

    def test_health_recovers(self):
        oc.note_health("o1", False)
        oc.note_health("o1", True)
        self.assertEqual(oc.classify(prop(), cand(), Verdict(Outcome.FAIL, "o1")), Outcome.FAIL)

    def test_health_argument(self):
        v = Verdict(Outcome.FAIL, "o1")
        self.assertEqual(oc.classify(prop(), cand(), v, healthy=False), Outcome.BLOCKED_ENVIRONMENT)

    def test_health_report_object_recorded(self):
        from mathcase.discovery.oracle_health import HealthReport
        oc.note_health("o1", HealthReport(True, True, ()))
        self.assertIs(oc.last_health("o1"), False)
        oc.note_health("o1", HealthReport(True, False, ()))
        self.assertIs(oc.last_health("o1"), True)

    def test_missing_verdict_is_blocked(self):
        self.assertEqual(oc.classify(prop(), cand(), None), Outcome.BLOCKED_ENVIRONMENT)

    def test_bad_scores_are_blocked(self):
        for s in (-0.1, 1.5, float("nan"), float("inf")):
            v = Verdict(Outcome.FAIL, "o1", s)
            self.assertEqual(oc.classify(prop(), cand(), v), Outcome.BLOCKED_ENVIRONMENT, s)

    def test_boundary_scores_ok(self):
        for s in (0.0, 1.0):
            self.assertEqual(oc.classify(prop(), cand(), Verdict(Outcome.FAIL, "o1", s)), Outcome.FAIL)

    def test_infrastructure_never_becomes_fail(self):
        for o in INFRASTRUCTURE:
            self.assertNotEqual(oc.classify(prop(), cand(), Verdict(o, "o1")), Outcome.FAIL)

    def test_oracle_that_raises_is_blocked_not_fail(self):
        v = oc.evaluate_safely(FakeOracle(RuntimeError("secret detail")), cand())
        self.assertEqual(v.outcome, Outcome.BLOCKED_ENVIRONMENT)
        self.assertNotIn("secret", v.private)
        self.assertEqual(oc.classify(prop(), cand(), v), Outcome.BLOCKED_ENVIRONMENT)

    def test_evaluate_safely_passthrough(self):
        self.assertEqual(oc.evaluate_safely(FakeOracle(), cand()).outcome, Outcome.FAIL)


class TallyTests(unittest.TestCase):
    def test_empty(self):
        t = oc.tally([])
        self.assertEqual(t["total"], 0)
        self.assertEqual(t["infrastructure"], 0)
        self.assertEqual(len(t["counts"]), len(Outcome))

    def test_infrastructure_is_not_charged(self):
        t = oc.tally([Outcome.NOT_ATTEMPTED, Outcome.BLOCKED_ENVIRONMENT,
                      Outcome.FAIL, Outcome.PASS_CANDIDATE, Outcome.INVALID])
        self.assertEqual(t["infrastructure"], 2)
        self.assertEqual(t["attributable"], 3)
        self.assertEqual(t["against_proposer"], 2)
        self.assertEqual(t["total"], 5)

    def test_all_infrastructure_run_has_no_failures(self):
        t = oc.tally([Outcome.NOT_ATTEMPTED] * 6)
        self.assertEqual(t["counts"]["fail"], 0)
        self.assertEqual(t["against_proposer"], 0)
        self.assertEqual(t["attributable"], 0)

    def test_negative_candidate_own_key_not_charged(self):
        t = oc.tally([Outcome.NEGATIVE_CANDIDATE, Outcome.FAIL])
        self.assertEqual(t["counts"]["negative_candidate"], 1)
        self.assertEqual(t["against_proposer"], 1)
        self.assertFalse(oc.counts_against_proposer(Outcome.NEGATIVE_CANDIDATE))

    def test_negative_candidate_blocked_when_unhealthy(self):
        v = Verdict(Outcome.NEGATIVE_CANDIDATE, "o1")
        self.assertEqual(oc.classify(prop(), cand(), v, healthy=False), Outcome.BLOCKED_ENVIRONMENT)

    def test_accepts_strings_and_rejects_unknown(self):
        self.assertEqual(oc.tally(["fail"])["counts"]["fail"], 1)
        with self.assertRaises(ValueError):
            oc.tally(["nonsense"])

    def test_counts_against_proposer(self):
        self.assertTrue(oc.counts_against_proposer(Outcome.FAIL))
        for o in INFRASTRUCTURE:
            self.assertFalse(oc.counts_against_proposer(o))


if __name__ == "__main__":
    unittest.main()
