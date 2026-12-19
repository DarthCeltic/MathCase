"""Harder checks of the ledger head, byte-exact files, real writer races, the matrix
ceiling and resume, the ladder, the sampler probe and the inbox proposer."""
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from mathcase.discovery import records as R
from mathcase.discovery.contract import Candidate, MAX_SAMPLES_PER_ROUND, Outcome, Proposal, Verdict
from mathcase.discovery.ledger import FileLedger, LedgerLocked, ZERO
from mathcase.discovery.matrix import FrozenCorpus, run_matrix
from mathcase.discovery.proposers import (CallableProposer, InboxProposer, Ladder,
                                          ScriptedProposer, probe_sampler, sample_round)

ROOT = Path(__file__).resolve().parents[1]
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class TempBase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.path = os.path.join(self.dir, "run.ledger.jsonl")


class LedgerHeadTests(TempBase):
    def fill(self, count=4):
        ledger = FileLedger(self.path)
        for number in range(count):
            ledger.append("note", R.note_record(f"entry {number}"))
        return ledger

    def test_lines_cut_off_the_end_still_verify_without_a_head_but_not_with_one(self):
        ledger = self.fill(4)
        recorded = ledger.head()
        with open(self.path, "rb") as handle:
            lines = handle.read().split(b"\n")
        with open(self.path, "wb") as handle:
            handle.write(b"\n".join(lines[:2]) + b"\n")
        self.assertTrue(ledger.verify())
        self.assertTrue(ledger.verify(None))
        self.assertFalse(ledger.verify(expected_head=recorded))
        self.assertIn("head does not match", " ".join(ledger.problems(recorded)))

    def test_matching_head_verifies_and_a_longer_ledger_does_not_match_an_older_head(self):
        ledger = self.fill(3)
        old = ledger.head()
        self.assertTrue(ledger.verify(expected_head=old))
        ledger.append("note", R.note_record("later"))
        self.assertFalse(ledger.verify(expected_head=old))
        self.assertTrue(ledger.verify(expected_head=ledger.head()))

    def test_empty_ledger_has_the_zero_head_and_a_missing_file_is_empty(self):
        ledger = FileLedger(self.path)
        self.assertTrue(ledger.verify(expected_head=ZERO))
        self.assertFalse(ledger.verify(expected_head="1" * 64))

    def test_a_malformed_expected_head_is_an_error_not_a_pass(self):
        ledger = self.fill(1)
        for bad in ("", "abc", "Z" * 64, "A" * 64, 12):
            with self.assertRaises(ValueError):
                ledger.verify(expected_head=bad)

    def test_a_damaged_chain_is_reported_before_the_head_comparison(self):
        ledger = self.fill(3)
        head = ledger.head()
        data = Path(self.path).read_bytes().replace(b"entry 1", b"entry X")
        Path(self.path).write_bytes(data)
        problems = ledger.problems(head)
        self.assertTrue(problems)
        self.assertNotIn("head does not match", " ".join(problems))


class ByteExactTests(TempBase):
    def test_converted_line_ends_fail_and_the_message_says_why(self):
        ledger = FileLedger(self.path)
        ledger.append("note", R.note_record("one"))
        ledger.append("note", R.note_record("two"))
        data = Path(self.path).read_bytes()
        Path(self.path).write_bytes(data.replace(b"\n", b"\r\n"))
        self.assertFalse(ledger.verify())
        self.assertIn("carriage return", " ".join(ledger.problems()))
        with self.assertRaises(Exception):
            ledger.append("note", R.note_record("three"))

    def test_the_repository_marks_ledgers_as_not_text(self):
        attributes = (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
        self.assertIn("*.ledger.jsonl -text", attributes)
        self.assertIn("*.ledger.jsonl.head -text", attributes)


class WriterRaceTests(TempBase):
    WORKER = textwrap.dedent('''
        import sys, time
        from mathcase.discovery import records as R
        from mathcase.discovery.ledger import FileLedger, LedgerLocked
        path, tag, count = sys.argv[1], sys.argv[2], int(sys.argv[3])
        ledger = FileLedger(path)
        done = 0
        while done < count:
            try:
                ledger.append("note", R.note_record(f"{tag} {done}"))
                done += 1
            except LedgerLocked:
                time.sleep(0.002)
    ''')

    def test_two_processes_append_without_interleaving_or_loss(self):
        env = dict(os.environ, PYTHONPATH=str(ROOT))
        workers = [subprocess.Popen([sys.executable, "-B", "-c", self.WORKER, self.path, tag, "25"],
                                    cwd=str(ROOT), env=env, creationflags=NO_WINDOW,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                   for tag in ("a", "b")]
        errors = [w.communicate(timeout=120)[1].decode("utf-8", "replace") for w in workers]
        self.assertEqual([w.returncode for w in workers], [0, 0], errors)
        ledger = FileLedger(self.path)
        self.assertTrue(ledger.verify())
        texts = [r["text"] for r in ledger.records("note")]
        self.assertEqual(len(texts), 50)
        for tag in ("a", "b"):
            own = [int(t.split()[1]) for t in texts if t.startswith(tag + " ")]
            self.assertEqual(own, list(range(25)))        # each writer's lines stay in order
        self.assertFalse(os.path.exists(ledger.lock_path))

    def test_a_held_lock_refuses_a_second_process_by_name(self):
        ledger = FileLedger(self.path)
        code = ("from mathcase.discovery import records as R\n"
                "from mathcase.discovery.ledger import FileLedger, LedgerLocked\n"
                f"l = FileLedger({self.path!r})\n"
                "try:\n    l.append('note', R.note_record('x'))\n"
                "except LedgerLocked as e:\n    print('LOCKED', e)\n")
        with ledger.exclusive():
            done = subprocess.run([sys.executable, "-B", "-c", code], cwd=str(ROOT),
                                  env=dict(os.environ, PYTHONPATH=str(ROOT)), capture_output=True,
                                  text=True, creationflags=NO_WINDOW, timeout=60)
        self.assertIn("LOCKED", done.stdout, done.stderr)
        self.assertIn("running process", done.stdout)


class MatrixHardTests(unittest.TestCase):
    class Ledger:
        def __init__(self):
            self.rows = []

        def append(self, kind, record):
            self.rows.append({"kind": kind, "record": dict(record)})
            return str(len(self.rows))

        def records(self, kind=None):
            return [r for r in self.rows if kind is None or r["kind"] == kind]

        def verify(self):
            return True

    class Oracle:
        oracle_id = "o"

        def __init__(self, problem):
            self.problem_id = problem["problem_id"]

        def parse(self, proposal):
            return Candidate(self.problem_id, proposal.text, proposal.proposer_id, proposal.round)

        def evaluate(self, candidate):
            return Verdict(Outcome.FAIL, self.oracle_id, 0.1)

        def known_good(self):
            return ["g"]

        def known_bad(self):
            return ["b"]

    def corpus(self, count=3):
        return FrozenCorpus([{"problem_id": f"p{i}", "statement": f"s{i}"} for i in range(count)])

    def proposer(self, cost=1.0, tag="p"):
        return CallableProposer(tag, lambda brief, temperature, seed: f"{brief} {seed}", 1, cost)

    def test_a_cell_that_exactly_fits_the_ceiling_runs_and_one_unit_less_does_not(self):
        fits = run_matrix(self.corpus(1), [self.proposer()], self.Oracle, 2, 2, 4.0, self.Ledger())
        self.assertFalse(fits["stopped"])
        self.assertEqual(fits["cost_units"], 4.0)
        short = run_matrix(self.corpus(1), [self.proposer()], self.Oracle, 2, 2, 3.999, self.Ledger())
        self.assertTrue(short["stopped"])
        self.assertEqual((short["reason"], short["cost_units"]), ("budget", 0.0))

    def test_the_ceiling_counts_cost_already_in_the_ledger_from_earlier_runs(self):
        ledger = self.Ledger()
        run_matrix(self.corpus(1), [self.proposer()], self.Oracle, 1, 1, None, ledger)
        spent = run_matrix(self.corpus(1), [self.proposer()], self.Oracle, 1, 1, None, ledger)["cost_units"]
        self.assertEqual(spent, 1.0)
        more = run_matrix(self.corpus(2), [self.proposer()], self.Oracle, 1, 1, 1.5, ledger)
        self.assertTrue(more["stopped"])          # p0 is done (1.0); p1 would reach 2.0 > 1.5
        self.assertEqual(more["cost_units"], 1.0)

    def test_a_cell_interrupted_before_its_end_note_is_run_again_and_charged_again(self):
        ledger = self.Ledger()
        first = run_matrix(self.corpus(1), [self.proposer()], self.Oracle, 2, 1, None, ledger)
        ledger.rows = [r for r in ledger.rows if '"type":"matrix_cell"' not in r["record"].get("text", "")]
        again = run_matrix(self.corpus(1), [self.proposer()], self.Oracle, 2, 1, None, ledger)
        self.assertEqual(first["cost_units"], 2.0)
        self.assertEqual(again["cost_units"], 4.0)     # conservative: the lost cell is paid for twice

    def test_a_finished_cell_is_not_run_again_and_adds_no_cost_even_with_a_zero_ceiling(self):
        ledger = self.Ledger()
        run_matrix(self.corpus(1), [self.proposer()], self.Oracle, 1, 1, None, ledger)
        before = len(ledger.rows)
        again = run_matrix(self.corpus(1), [self.proposer()], self.Oracle, 1, 1, 0, ledger)
        self.assertFalse(again["stopped"])
        self.assertEqual(len(ledger.rows), before)

    def test_a_capped_run_refuses_a_proposer_that_declares_no_cost(self):
        class Silent:
            proposer_id, cost_tier = "silent", 0

            def propose(self, brief, temperature, seed, round):
                return Proposal("silent", round, temperature, seed, text="x")
        result = run_matrix(self.corpus(1), [Silent()], self.Oracle, 1, 1, 100, self.Ledger())
        self.assertEqual((result["stopped"], result["reason"]), (True, "unknown_cost"))

    def test_a_proposer_that_charges_more_than_it_declared_stops_the_run(self):
        class Greedy(CallableProposer):
            def propose(self, brief, temperature, seed, round):
                proposal = super().propose(brief, temperature, seed, round)
                return Proposal(proposal.proposer_id, round, temperature, seed, text=proposal.text,
                                cost_units=self.cost_per_call * 3)
        greedy = Greedy("g", lambda b, t, s: f"{b} {s}", 1, 1.0)
        result = run_matrix(self.corpus(2), [greedy], self.Oracle, 2, 2, 100, self.Ledger())
        self.assertEqual((result["stopped"], result["reason"]), (True, "cost_bound_exceeded"))

    def test_k_and_rounds_are_bounded_and_two_proposers_may_not_share_an_id(self):
        for k in (0, MAX_SAMPLES_PER_ROUND + 1, True, 2.0):
            with self.assertRaises(ValueError):
                run_matrix(self.corpus(1), [self.proposer()], self.Oracle, k, 1, None, self.Ledger())
        for rounds in (0, 41, True):
            with self.assertRaises(ValueError):
                run_matrix(self.corpus(1), [self.proposer()], self.Oracle, 1, rounds, None, self.Ledger())
        with self.assertRaises(ValueError):
            run_matrix(self.corpus(1), [self.proposer(), self.proposer()], self.Oracle, 1, 1, None, self.Ledger())

    def test_a_provider_that_always_errors_is_reported_in_its_own_column_not_as_a_failure(self):
        def boom(brief, temperature, seed):
            raise RuntimeError("secret detail")
        result = run_matrix(self.corpus(1), [CallableProposer("e", boom, 1, 0.5)], self.Oracle, 3, 1, None,
                            self.Ledger())
        cell = result["cells"]["e"]["p0"]
        self.assertEqual(cell["counts"], {})
        self.assertEqual(cell["infrastructure"], {"not_attempted": 3})
        self.assertNotIn("secret", repr(result))


class ProposerHardTests(TempBase):
    def test_inbox_files_use_the_round_and_seed_and_the_brief_is_written_with_unix_line_ends(self):
        inbox = Path(self.dir) / "inbox"
        proposer = InboxProposer("person", inbox, 2)
        first = proposer.propose("line one\nline two", 0.5, 3, 7)
        self.assertEqual(first.error, "no proposal")
        self.assertEqual((inbox / "7-3.brief.md").read_bytes(), b"line one\nline two")
        (inbox / "7-3.proposal.txt").write_text("0102", encoding="utf-8")
        self.assertEqual(proposer.propose("line one\nline two", 0.5, 3, 7).text, "0102")
        self.assertEqual(proposer.propose("x", 0.5, 4, 7).error, "no proposal")   # other seed, other file

    def test_inbox_unreadable_or_unwritable_places_become_named_errors_not_exceptions(self):
        inbox = Path(self.dir) / "inbox"
        inbox.mkdir()
        (inbox / "1-0.proposal.txt").write_bytes(b"\xff\xfe\x00bad")
        self.assertEqual(InboxProposer("p", inbox, 0).propose("b", 0.0, 0, 1).error, "UnicodeDecodeError")
        blocker = Path(self.dir) / "file"
        blocker.write_text("not a folder", encoding="utf-8")
        self.assertTrue(InboxProposer("p", blocker / "sub", 0).propose("b", 0.0, 0, 1).error)

    def test_an_empty_inbox_proposal_counts_as_nothing_not_as_an_answer(self):
        inbox = Path(self.dir) / "inbox"
        inbox.mkdir()
        (inbox / f"1-{1 * MAX_SAMPLES_PER_ROUND}.proposal.txt").write_text("", encoding="utf-8")
        batch, new = sample_round([InboxProposer("p", inbox, 0)], "brief", 1, 1, set())
        self.assertEqual(new, set())                      # nothing new to remember
        self.assertEqual([state for _, state in batch.attempts], ["error"])

    def test_probe_calls_the_source_four_times_and_reports_one_sample_wide_sources(self):
        calls = []

        def constant(brief, temperature, seed):
            calls.append((temperature, seed))
            return "same"
        self.assertFalse(probe_sampler(CallableProposer("c", constant, 0, 0.0)))
        self.assertEqual(sorted(calls), [(0.0, 0), (0.0, 1), (1.0, 0), (1.0, 1)])
        self.assertTrue(probe_sampler(CallableProposer("t", lambda b, t, s: f"{t}", 0, 0.0)))
        self.assertTrue(probe_sampler(CallableProposer("s", lambda b, t, s: f"{s}", 0, 0.0)))

    def test_probe_of_a_source_that_fails_or_raises_is_not_a_wide_sample(self):
        def fail(brief, temperature, seed):
            raise RuntimeError("x")
        self.assertFalse(probe_sampler(CallableProposer("f", fail, 0, 0.0)))
        self.assertFalse(probe_sampler(ScriptedProposer("s", [])))

    def test_ladder_keeps_tiers_in_order_stops_at_the_top_and_records_each_move(self):
        a, b, c = (ScriptedProposer(name, [], tier) for name, tier in (("a", 0), ("b", 2), ("c", 1)))
        ladder = Ladder([b, a, c])
        self.assertEqual([p.proposer_id for p in ladder.current], ["a"])
        self.assertTrue(ladder.escalate("plateau"))
        self.assertEqual(ladder.tier, 1)
        self.assertTrue(ladder.escalate())
        self.assertFalse(ladder.escalate())
        self.assertEqual(ladder.tier, 2)
        self.assertEqual([m["reason"] for m in ladder.history], ["plateau", "no_score"])
        self.assertEqual([(m["from"], m["to"]) for m in ladder.history], [(0, 1), (1, 2)])
        with self.assertRaises(ValueError):
            ladder.escalate("because")
        with self.assertRaises(ValueError):
            Ladder([a, ScriptedProposer("a", [], 5)])

    def test_an_empty_ladder_has_no_tier_and_cannot_escalate(self):
        ladder = Ladder([])
        self.assertEqual((ladder.current, ladder.tier, ladder.escalate()), ((), None, False))


if __name__ == "__main__":
    unittest.main()
