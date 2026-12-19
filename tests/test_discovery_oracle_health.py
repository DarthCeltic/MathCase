import unittest

from mathcase.discovery.contract import (MAX_PUBLIC_FAILURE_CHARS, MAX_PUBLIC_FAILURES,
                                Candidate, Outcome, Proposal, Verdict)
from mathcase.discovery.oracle_health import HealthReport, check_health, lint_oracle


class Fake:
    """Accepts bodies in `accept`; everything else fails."""
    oracle_id = "fake"
    problem_id = "prob"

    def __init__(self, good=("g1", "g2"), bad=("b1", "b2"), accept=None,
                 raise_on=(), score=0.5, failures=(), private="", flip=False,
                 empty_ok=False, good_raises=False):
        self._good, self._bad = list(good), list(bad)
        self.accept = set(good) if accept is None else set(accept)
        self.raise_on = set(raise_on)
        self.score, self.failures, self.private = score, tuple(failures), private
        self.flip, self.empty_ok, self.good_raises = flip, empty_ok, good_raises
        self.calls = 0

    def parse(self, proposal):
        return Candidate(self.problem_id, proposal.text, proposal.proposer_id, proposal.round)

    def known_good(self):
        if self.good_raises:
            raise RuntimeError("boom")
        return self._good

    def known_bad(self):
        return self._bad

    def evaluate(self, candidate):
        self.calls += 1
        if candidate.body in self.raise_on:
            raise RuntimeError("tool missing")
        ok = candidate.body in self.accept or (self.empty_ok and candidate.body == "")
        score = self.score
        if self.flip:
            score = 0.1 if self.calls % 2 else 0.9
        return Verdict(Outcome.PASS_CANDIDATE if ok else Outcome.FAIL, self.oracle_id,
                       score, self.failures, {}, self.private)


class HealthTests(unittest.TestCase):
    def test_healthy(self):
        r = check_health(Fake())
        self.assertTrue(r.healthy)
        self.assertFalse(r.vacuous)
        self.assertEqual(r.problems, ())

    def test_no_known_bad_is_vacuous(self):
        r = check_health(Fake(bad=()))
        self.assertTrue(r.vacuous)
        self.assertFalse(r.healthy)

    def test_accepts_everything_is_vacuous(self):
        r = check_health(Fake(accept={"g1", "g2", "b1", "b2"}))
        self.assertTrue(r.vacuous)
        self.assertFalse(r.healthy)

    def test_accepts_one_bad_is_vacuous(self):
        r = check_health(Fake(accept={"g1", "g2", "b2"}))
        self.assertTrue(r.vacuous)

    def test_accepts_empty_body_is_vacuous(self):
        r = check_health(Fake(empty_ok=True))
        self.assertTrue(r.vacuous)
        self.assertFalse(r.healthy)

    def test_rejects_known_good(self):
        r = check_health(Fake(accept={"g1"}))
        self.assertFalse(r.healthy)
        self.assertFalse(r.vacuous)

    def test_no_known_good_is_unhealthy(self):
        r = check_health(Fake(good=(), accept=set()))
        self.assertFalse(r.healthy)

    def test_oracle_that_raises_is_unhealthy(self):
        r = check_health(Fake(raise_on={"g1"}))
        self.assertFalse(r.healthy)
        self.assertTrue(any("raise" in p for p in r.problems))

    def test_known_good_listing_raises(self):
        r = check_health(Fake(good_raises=True))
        self.assertFalse(r.healthy)

    def test_empty_body_raising_is_not_acceptance(self):
        r = check_health(Fake(raise_on={""}))
        self.assertTrue(r.healthy)

    def test_bad_score_is_unhealthy(self):
        for s in (-0.5, 2.0, float("nan")):
            self.assertFalse(check_health(Fake(score=s)).healthy)

    def test_report_is_frozen_and_typed(self):
        r = check_health(Fake())
        self.assertIsInstance(r, HealthReport)
        self.assertIsInstance(r.problems, tuple)
        with self.assertRaises(Exception):
            r.healthy = False  # type: ignore[misc]

    def test_vacuous_implies_not_healthy(self):
        for o in (Fake(bad=()), Fake(accept={"g1", "g2", "b1", "b2"}), Fake(empty_ok=True)):
            r = check_health(o)
            self.assertTrue(r.vacuous and not r.healthy)

    def test_non_text_case_is_unhealthy(self):
        self.assertFalse(check_health(Fake(good=("g1", 7), accept={"g1"})).healthy)


class LintTests(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(lint_oracle(Fake()), [])

    def test_no_good(self):
        self.assertTrue(any("known-good" in s for s in lint_oracle(Fake(good=(), accept=set()))))

    def test_no_bad(self):
        self.assertTrue(any("known-bad" in s for s in lint_oracle(Fake(bad=()))))

    def test_both_lists(self):
        out = lint_oracle(Fake(good=("a", "b"), bad=("b", "c"), accept={"a", "b"}))
        self.assertTrue(any("both" in s for s in out))

    def test_evaluate_raises(self):
        out = lint_oracle(Fake(raise_on={"b1"}))
        self.assertTrue(any("raised" in s for s in out))

    def test_nondeterministic(self):
        out = lint_oracle(Fake(flip=True))
        self.assertTrue(any("differs" in s for s in out))

    def test_too_many_failures(self):
        out = lint_oracle(Fake(failures=["x"] * (MAX_PUBLIC_FAILURES + 1)))
        self.assertTrue(any("more than" in s for s in out))

    def test_failure_too_long(self):
        out = lint_oracle(Fake(failures=["y" * (MAX_PUBLIC_FAILURE_CHARS + 1)]))
        self.assertTrue(any("longer than" in s for s in out))

    def test_failures_at_bounds_ok(self):
        out = lint_oracle(Fake(failures=["y" * MAX_PUBLIC_FAILURE_CHARS] * MAX_PUBLIC_FAILURES))
        self.assertEqual(out, [])

    def test_private_leak(self):
        out = lint_oracle(Fake(failures=["row 3 equals SECRETKEY here"], private="SECRETKEY"))
        self.assertTrue(any("Private" in s for s in out))

    def test_private_without_leak_ok(self):
        self.assertEqual(lint_oracle(Fake(failures=["row 3"], private="SECRETKEY")), [])

    def test_score_out_of_range(self):
        self.assertTrue(any("outside" in s for s in lint_oracle(Fake(score=1.5))))

    def test_returns_plain_list_of_text(self):
        out = lint_oracle(Fake(bad=()))
        self.assertIsInstance(out, list)
        self.assertTrue(all(isinstance(s, str) for s in out))


class RefusalTests(unittest.TestCase):
    def test_vacuous_oracle_may_not_pass(self):
        from mathcase.discovery import outcomes
        outcomes.reset_health()
        o = Fake(accept={"g1", "g2", "b1", "b2"})
        report = check_health(o)
        outcomes.note_health(o.oracle_id, report)
        v = o.evaluate(Candidate("prob", "b1", "p", 1))
        self.assertEqual(v.outcome, Outcome.PASS_CANDIDATE)
        p = Proposal("p", 1, 0.0, 1, text="b1")
        self.assertEqual(outcomes.classify(p, Candidate("prob", "b1", "p", 1), v),
                         Outcome.BLOCKED_ENVIRONMENT)
        outcomes.reset_health()


if __name__ == "__main__":
    unittest.main()
