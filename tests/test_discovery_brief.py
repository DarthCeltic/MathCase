import hashlib
import os
import shutil
import tempfile
import unittest

from mathcase.discovery import records as R
from mathcase.discovery.brief import LedgerBriefBuilder, lint_brief
from mathcase.discovery.contract import (
    MAX_BRIEF_CHARS, MAX_PUBLIC_FAILURE_CHARS, Candidate, Decision, DecisionKind, Outcome, Verdict, digest,
)
from mathcase.discovery.ledger import FileLedger

SECRET = "ANSWER-KEY-7731"


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.led = FileLedger(os.path.join(self.dir, "l.jsonl"), allowed_authorities={"judge"})

    def attempt(self, body, rnd, outcome, score, failures, proposer="p1", private=""):
        c = Candidate("prob", body, proposer, rnd)
        self.led.append("candidate", R.candidate_record(c, self.led))
        req = self.led.append("evaluation_request", R.evaluation_request_record(c.id, "o1", self.led))
        res = self.led.append("evaluation_result", R.evaluation_result_record(
            req, Verdict(outcome, "o1", score, tuple(failures), {}, private), self.led))
        return c.id, res

    def accept(self, cid, res):
        self.led.append("decision", R.decision_record(
            Decision(cid, DecisionKind.ACCEPT, "judge", "ok", (res,)), self.led, {"judge"}))


class TestLint(unittest.TestCase):
    def test_clean_text_passes(self):
        self.assertEqual(lint_brief("Colour the grid.", [SECRET]), [])

    def test_forbidden_string_and_digests(self):
        self.assertTrue(lint_brief("x " + SECRET + " y", [SECRET]))
        self.assertTrue(lint_brief("x " + SECRET.lower() + " y", [SECRET]))
        self.assertTrue(lint_brief("h " + digest(SECRET), [SECRET]))
        self.assertTrue(lint_brief("h " + hashlib.sha256(SECRET.encode()).hexdigest().upper(), [SECRET]))
        msg = " ".join(lint_brief("x " + SECRET, [SECRET]))
        self.assertNotIn(SECRET, msg)

    def test_empty_forbidden_items_ignored(self):
        self.assertEqual(lint_brief("hello", ["", None, 5]), [])

    def test_too_long(self):
        self.assertTrue(lint_brief("a" * (MAX_BRIEF_CHARS + 1), []))
        self.assertEqual(lint_brief("a" * MAX_BRIEF_CHARS, []), [])

    def test_path_and_key_like_tokens(self):
        drive = "see " + "C" + ":" + "\\" + "work" + "\\" + "file.txt"
        unc = "see " + "\\\\" + "host" + "\\" + "share"
        unix = "see " + "/" + "home" + "/" + "someone"
        block = "-----BEGIN " + "PRIVATE KEY-----"
        cred = "api_key = abc123"
        mail = "write to " + "someone" + "@" + "example.org"
        for text in (drive, unc, unix, block, cred, mail):
            self.assertTrue(lint_brief(text, []), text)

    def test_ordinary_slashes_and_times_are_fine(self):
        self.assertEqual(lint_brief("x/y and 3:4 and a/b/c", []), [])


class TestBuilder(Base):
    def builder(self, **kw):
        return LedgerBriefBuilder("Colour the grid with no mono rectangle.", self.led,
                                  kw.pop("forbidden", [SECRET]), **kw)

    def test_round_one_has_only_the_statement(self):
        text = self.builder().build("prob", 1)
        self.assertIn("Colour the grid", text)
        self.assertNotIn("CLOSEST", text)
        self.assertEqual(lint_brief(text, [SECRET]), [])

    def test_statement_with_forbidden_string_refused(self):
        with self.assertRaises(ValueError):
            LedgerBriefBuilder("The key is " + SECRET, self.led, [SECRET])
        with self.assertRaises(ValueError):
            LedgerBriefBuilder("  ", self.led)

    def test_wrong_problem_refused(self):
        with self.assertRaises(ValueError):
            self.builder(problem_id="prob").build("other", 1)

    def test_last_round_failures_only_and_best_first(self):
        self.attempt("old body", 1, Outcome.FAIL, 0.9, ["round one failure"])
        self.attempt("body two", 2, Outcome.FAIL, 0.5, ["worse failure"])
        self.attempt("body three", 2, Outcome.FAIL, 0.8, ["better failure", "second line"])
        text = self.builder().build("prob", 3)
        self.assertIn("ROUND 2", text)
        self.assertLess(text.index("better failure"), text.index("worse failure"))
        self.assertNotIn("round one failure", text)
        self.assertNotIn("body two", text)         # raw proposer output never appears
        self.assertNotIn("body three", text)
        text1 = self.builder().build("prob", 2)
        self.assertIn("round one failure", text1)
        self.assertNotIn("better failure", text1)

    def test_private_text_never_appears(self):
        self.attempt("b", 1, Outcome.FAIL, 0.5, ["public"], private="internal-detail-xyz")
        text = self.builder().build("prob", 2)
        self.assertIn("public", text)
        self.assertNotIn("internal-detail-xyz", text)

    def test_forbidden_failure_lines_dropped(self):
        self.attempt("b", 1, Outcome.FAIL, 0.5, ["leaks " + SECRET, "fine line"])
        text = self.builder().build("prob", 2)
        self.assertIn("fine line", text)
        self.assertNotIn(SECRET, text)

    def test_infrastructure_outcomes_not_shown(self):
        self.attempt("b", 1, Outcome.BLOCKED_ENVIRONMENT, 0.0, ["toolchain missing"])
        self.assertNotIn("toolchain", self.builder().build("prob", 2))

    def test_accepted_examples_shown_unaccepted_not(self):
        cid, res = self.attempt("accepted-body", 1, Outcome.PASS_CANDIDATE, 1.0, [])
        self.attempt("rejected-body", 1, Outcome.FAIL, 0.1, ["x"])
        self.assertNotIn("accepted-body", self.builder().build("prob", 2))
        self.accept(cid, res)
        text = self.builder().build("prob", 2)
        self.assertIn("accepted-body", text)
        self.assertNotIn("rejected-body", text)

    def test_example_containing_forbidden_string_skipped(self):
        cid, res = self.attempt("body " + SECRET, 1, Outcome.PASS_CANDIDATE, 1.0, [])
        self.accept(cid, res)
        self.assertNotIn(SECRET, self.builder().build("prob", 2))

    def test_forbidden_string_cannot_reach_the_text(self):
        for i in range(5):
            self.attempt("b%d" % i, 1, Outcome.FAIL, 0.1 * i, ["row %d " % i + SECRET.lower()])
        text = self.builder().build("prob", 2)
        self.assertEqual(lint_brief(text, [SECRET]), [])

    def test_failure_length_bounded(self):
        self.attempt("b", 1, Outcome.FAIL, 0.5, ["a" * MAX_PUBLIC_FAILURE_CHARS])
        text = self.builder().build("prob", 2)
        self.assertLessEqual(len(text), MAX_BRIEF_CHARS)

    def test_oversize_statement_refused(self):
        b = LedgerBriefBuilder("s " * (MAX_BRIEF_CHARS // 2), self.led)
        with self.assertRaises(ValueError):
            b.build("prob", 1)

    def test_deterministic(self):
        self.attempt("b", 1, Outcome.FAIL, 0.5, ["f"])
        self.assertEqual(self.builder().build("prob", 2), self.builder().build("prob", 2))

    def test_unicode_statement(self):
        b = LedgerBriefBuilder("Find ∑ with café \U0001f600", self.led)
        self.assertIn("∑", b.build("prob", 1))


if __name__ == "__main__":
    unittest.main()
