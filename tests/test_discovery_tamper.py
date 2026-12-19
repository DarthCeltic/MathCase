"""Two ways to tamper with a kept run: cut the ledger's tail and rewrite the head file beside it, and
drop a proposal file into a round that is already closed."""
import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from mathcase.discovery.cli import main
from mathcase.discovery.proposers import InboxProposer


class HeadOutsideTheRunFolderTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.run_dir = self.root / "run"
        self.run_dir.mkdir()
        self.keep = self.root / "kept"
        self.keep.mkdir()
        self.ledger = self.run_dir / "demo.ledger.jsonl"
        self.script = self.root / "script.json"
        self.script.write_text(json.dumps(["0102", "0120"]), encoding="utf-8")

    def call(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = main(list(args))
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def run_demo(self, *extra, script=None):
        return self.call("run", "--problem", "sumfree", "--n", "4", "--k", "3",
                         "--script", str(script or self.script), "--ledger", str(self.ledger), *extra)

    def cut_the_tail_and_rewrite_the_head_beside_the_ledger(self):
        lines = self.ledger.read_bytes().split(b"\n")
        self.ledger.write_bytes(b"\n".join(lines[:-3]) + b"\n")
        from mathcase.discovery.ledger import FileLedger
        new_head = FileLedger(self.ledger).head()
        self.ledger.with_name(self.ledger.name + ".head").write_text(new_head + "\n", encoding="utf-8", newline="\n")

    def test_a_head_out_inside_the_run_folder_is_refused_before_anything_runs(self):
        code, _, err = self.run_demo("--head-out", str(self.run_dir / "elsewhere.head"))
        self.assertNotEqual(code, 0)
        self.assertIn("outside the run folder", err)
        self.assertFalse(self.ledger.exists())
        code, _, err = self.run_demo("--head-out", str(self.run_dir / "sub" / ".." / "x.head"))
        self.assertNotEqual(code, 0)
        self.assertFalse(self.ledger.exists())

    def test_a_head_file_inside_the_run_folder_is_refused_for_report_and_for_run(self):
        self.assertEqual(self.run_demo("--head-out", str(self.keep / "demo.head"))[0], 0)
        inside = self.run_dir / "copy.head"
        shutil.copy(self.keep / "demo.head", inside)
        code, _, err = self.call("report", "--ledger", str(self.ledger), "--head-file", str(inside))
        self.assertNotEqual(code, 0)
        self.assertIn("outside the run folder", err)
        before = self.ledger.read_bytes()
        code, _, err = self.run_demo("--head-file", str(inside))
        self.assertNotEqual(code, 0)
        self.assertIn("outside the run folder", err)
        self.assertEqual(self.ledger.read_bytes(), before)

    def test_the_head_written_outside_matches_the_one_the_run_printed_and_the_report_accepts_it(self):
        code, out, _ = self.run_demo("--head-out", str(self.keep / "demo.head"))
        self.assertEqual(code, 0)
        head = json.loads(out)["ledger_head"]
        self.assertEqual((self.keep / "demo.head").read_bytes(), (head + "\n").encode("ascii"))
        code, out, _ = self.call("report", "--ledger", str(self.ledger), "--head-file", str(self.keep / "demo.head"))
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["head_source"], "external file")
        self.assertTrue(data["head_checked"])
        self.assertNotIn("head_note", data)

    def test_a_tail_cut_with_the_head_beside_it_rewritten_passes_the_old_check_and_fails_the_outside_head(self):
        self.run_demo("--head-out", str(self.keep / "demo.head"))
        self.cut_the_tail_and_rewrite_the_head_beside_the_ledger()
        code, out, _ = self.call("report", "--ledger", str(self.ledger))
        self.assertEqual(code, 0)
        self.assertIn("head_note", json.loads(out))
        code, _, err = self.call("report", "--ledger", str(self.ledger), "--head-file", str(self.keep / "demo.head"))
        self.assertNotEqual(code, 0)
        self.assertIn("does not match the recorded head", err)

    def test_a_run_on_a_cut_ledger_is_refused_when_the_outside_head_is_given(self):
        self.run_demo("--head-out", str(self.keep / "demo.head"))
        self.cut_the_tail_and_rewrite_the_head_beside_the_ledger()
        cut = self.ledger.read_bytes()
        code, _, err = self.run_demo("--head-file", str(self.keep / "demo.head"))
        self.assertNotEqual(code, 0)
        self.assertIn("does not match the head given", err)
        self.assertEqual(self.ledger.read_bytes(), cut)

    def test_a_head_file_that_is_not_one_head_is_refused(self):
        self.run_demo()
        bad = self.keep / "bad.head"
        for content in (b"", b"abc\n", b"G" * 64 + b"\n", (b"a" * 64) + b"\r\n", (b"a" * 64) + b"\n\n"):
            bad.write_bytes(content)
            code, _, err = self.call("report", "--ledger", str(self.ledger), "--head-file", str(bad))
            self.assertNotEqual(code, 0, content)
            self.assertIn("does not hold one 64-character", err)
        code, _, err = self.call("report", "--ledger", str(self.ledger), "--head-file", str(self.keep / "missing.head"))
        self.assertNotEqual(code, 0)

    def test_expect_head_and_head_file_together_are_refused(self):
        self.run_demo("--head-out", str(self.keep / "demo.head"))
        code, _, err = self.call("report", "--ledger", str(self.ledger), "--head-file", str(self.keep / "demo.head"),
                                 "--expect-head", "a" * 64)
        self.assertNotEqual(code, 0)
        self.assertIn("not both", err)


class ClosedRoundProposalTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.inbox = self.dir / "inbox"
        self.proposer = InboxProposer("person", self.inbox, 0)

    def serve(self, round, seed, text=None):
        if text is not None:
            self.inbox.mkdir(exist_ok=True)
            (self.inbox / f"{round}-{seed}.proposal.txt").write_text(text, encoding="utf-8")
        return self.proposer.propose("brief", 0.0, seed, round)

    def test_a_file_dropped_into_a_closed_round_is_an_error_that_names_it(self):
        self.assertEqual(self.serve(1, 4).error, "no proposal")
        (self.inbox / "1-4.proposal.txt").write_text("0102", encoding="utf-8")
        reply = self.serve(2, 8)
        self.assertIn("1-4.proposal.txt", reply.error)
        self.assertIn("closed round", reply.error)
        self.assertEqual(self.proposer.late_files(2), ["1-4.proposal.txt"])

    def test_a_file_read_in_its_own_round_is_not_late_but_a_changed_one_is(self):
        self.assertEqual(self.serve(1, 4, "0102").text, "0102")
        self.assertEqual(self.serve(2, 8).error, "no proposal")
        self.assertEqual(self.proposer.late_files(2), [])
        (self.inbox / "1-4.proposal.txt").write_text("0120", encoding="utf-8")
        self.assertEqual(self.proposer.late_files(3), ["1-4.proposal.txt"])

    def test_a_file_for_a_closed_round_that_was_never_served_is_late_and_a_future_one_is_not(self):
        self.inbox.mkdir()
        (self.inbox / "1-5.proposal.txt").write_text("0102", encoding="utf-8")
        (self.inbox / "9-72.proposal.txt").write_text("0102", encoding="utf-8")
        self.assertEqual(self.proposer.late_files(3), ["1-5.proposal.txt"])
        self.assertEqual(self.proposer.late_files(1), [])

    def test_each_late_file_is_reported_once_and_at_most_three_are_named(self):
        for seed in range(5):
            self.serve(1, seed)
        for seed in range(5):
            (self.inbox / f"1-{seed}.proposal.txt").write_text("0102", encoding="utf-8")
        first = self.serve(2, 8)
        self.assertEqual(first.error.count(".proposal.txt"), 3)
        self.assertIn("and 2 more", first.error)
        self.assertEqual(len(self.proposer.late_files(2)), 5)
        self.assertEqual(self.serve(2, 9).error, "no proposal")

    def test_unrelated_files_and_names_are_left_alone(self):
        self.serve(1, 4)
        for name in ("notes.txt", "1-4.brief.md", "x-y.proposal.txt", "1-4.proposal.txt.bak"):
            (self.inbox / name).write_text("x", encoding="utf-8")
        self.assertEqual(self.proposer.late_files(2), [])
        self.assertEqual(self.serve(2, 8).error, "no proposal")

    def test_a_proposal_file_that_is_not_utf8_still_gets_a_named_error_and_a_marker(self):
        self.inbox.mkdir()
        (self.inbox / "1-4.proposal.txt").write_bytes(b"\xff\xfe\x00bad")
        self.assertEqual(self.proposer.propose("b", 0.0, 4, 1).error, "UnicodeDecodeError")
        self.assertEqual(self.proposer.late_files(2), [])


if __name__ == "__main__":
    unittest.main()
