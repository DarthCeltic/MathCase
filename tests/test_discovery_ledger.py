import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from mathcase.discovery import records as R
from mathcase.discovery.contract import Candidate, Decision, DecisionKind, Outcome, Status, Verdict, canonical
from mathcase.discovery.ledger import FileLedger, LedgerCorrupt, LedgerLocked, ZERO

HEX = "b" * 64


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.path = os.path.join(self.dir, "l.jsonl")
        self.led = FileLedger(self.path, allowed_authorities={"judge"})

    def cand(self, body, problem="prob", proposer="p1", rnd=1):
        c = Candidate(problem, body, proposer, rnd)
        self.led.append("candidate", R.candidate_record(c, self.led))
        return c.id

    def accept(self, cid):
        req = self.led.append("evaluation_request", R.evaluation_request_record(cid, "o1", self.led))
        res = self.led.append("evaluation_result", R.evaluation_result_record(
            req, Verdict(Outcome.PASS_CANDIDATE, "o1", 1.0), self.led))
        return self.led.append("decision", R.decision_record(
            Decision(cid, DecisionKind.ACCEPT, "judge", "ok", (res,)), self.led, {"judge"}))

    def lines(self):
        with open(self.path, "rb") as h:
            return h.read().split(b"\n")


class TestChain(Base):
    def test_empty_ledger_verifies(self):
        self.assertTrue(self.led.verify())
        self.assertEqual(self.led.head(), ZERO)
        self.assertEqual(self.led.records(), [])
        open(self.path, "wb").close()
        self.assertTrue(self.led.verify())

    def test_append_and_read_back(self):
        a = self.led.append("note", R.note_record("one"))
        b = self.led.append("note", R.note_record("two"), meta={"clock": "t"})
        self.assertNotEqual(a, b)
        self.assertTrue(self.led.verify())
        ents = self.led.entries()
        self.assertEqual([e["seq"] for e in ents], [0, 1])
        self.assertEqual(ents[0]["prev"], ZERO)
        self.assertEqual(ents[0]["id"], a)
        self.assertEqual(ents[1]["meta"], {"clock": "t"})
        self.assertEqual([r["text"] for r in self.led.records("note")], ["one", "two"])

    def test_meta_is_outside_the_id(self):
        led2 = FileLedger(os.path.join(self.dir, "m.jsonl"))
        a = self.led.append("note", R.note_record("x"), meta={"a": 1})
        b = led2.append("note", R.note_record("x"), meta={"a": 2})
        self.assertEqual(a, b)

    def test_same_inputs_give_identical_files(self):
        led2 = FileLedger(os.path.join(self.dir, "m.jsonl"))
        for led in (self.led, led2):
            led.append("note", R.note_record("x"))
            led.append("goal", R.goal_record("p", "find one"))
        with open(self.path, "rb") as a, open(led2.path, "rb") as b:
            self.assertEqual(a.read(), b.read())

    def test_head_changes_and_is_stable(self):
        h0 = self.led.head()
        self.led.append("note", R.note_record("x"))
        h1 = self.led.head()
        self.assertNotEqual(h0, h1)
        self.assertEqual(h1, self.led.head())

    def test_unicode_round_trips(self):
        text = "café ∑ 中文 \U0001f600"
        self.led.append("note", R.note_record(text))
        self.assertTrue(self.led.verify())
        self.assertEqual(self.led.records("note")[0]["text"], text)
        with open(self.path, "rb") as h:
            self.assertIn("中文".encode("utf-8"), h.read())

    def test_bad_kind_and_bad_record_refused(self):
        for kind in ("", "Bad", "has space", 5):
            with self.assertRaises(ValueError):
                self.led.append(kind, {})
        with self.assertRaises(ValueError):
            self.led.append("free_form", {"x": float("nan")})
        with self.assertRaises(ValueError):
            self.led.append("free_form", {"x": object()})
        with self.assertRaises(ValueError):
            self.led.append("note", {"text": "x"})
        self.assertEqual(self.led.records(), [])

    def test_unknown_kind_with_plain_data_allowed(self):
        self.led.append("free_form", {"x": 1})
        self.assertEqual(self.led.records("free_form"), [{"x": 1}])


class TestTamper(Base):
    def fill(self):
        for i in range(3):
            self.led.append("note", R.note_record("entry %d" % i), meta={"m": i})
        self.assertTrue(self.led.verify())

    def test_any_byte_change_in_any_line_breaks_verify(self):
        self.fill()
        with open(self.path, "rb") as h:
            original = h.read()
        starts = [0]
        for i, b in enumerate(original):
            if b == 10 and i + 1 < len(original):
                starts.append(i + 1)
        last_start = starts[-1]
        tail = original[last_start:]
        meta_lo = last_start + tail.index(b'"meta":') + len(b'"meta":')
        meta_hi = last_start + tail.index(b',"prev"')
        for pos in range(len(original) - 1):          # the final line end is a separate case
            mutated = bytearray(original)
            mutated[pos] = (mutated[pos] + 1) % 256
            with open(self.path, "wb") as h:
                h.write(bytes(mutated))
            if meta_lo <= pos < meta_hi:
                continue                              # only the last line's meta is outside the chain
            self.assertFalse(self.led.verify(), "undetected change at byte %d" % pos)
        with open(self.path, "wb") as h:
            h.write(original)
        self.assertTrue(self.led.verify())

    def test_last_line_meta_change_shows_in_head(self):
        self.fill()
        head = self.led.head()
        with open(self.path, "rb") as h:
            data = h.read()
        with open(self.path, "wb") as h:
            h.write(data.replace(b'"m":2', b'"m":9'))
        self.assertNotEqual(self.led.head(), head)

    def test_changed_record_text_breaks(self):
        self.fill()
        with open(self.path, "rb") as h:
            data = h.read()
        with open(self.path, "wb") as h:
            h.write(data.replace(b"entry 0", b"entry X"))
        self.assertFalse(self.led.verify())
        self.assertTrue(self.led.problems())

    def test_removed_or_swapped_or_added_line_breaks(self):
        self.fill()
        lines = self.lines()[:-1]
        for variant in (lines[1:], [lines[1], lines[0], lines[2]], lines[:1] + lines[2:], lines + [lines[0]]):
            with open(self.path, "wb") as h:
                h.write(b"\n".join(variant) + b"\n")
            self.assertFalse(self.led.verify())

    def test_reformatted_line_breaks(self):
        self.fill()
        lines = self.lines()[:-1]
        spaced = json.dumps(json.loads(lines[1]), indent=1).encode()
        with open(self.path, "wb") as h:
            h.write(b"\n".join([lines[0], spaced.replace(b"\n", b" "), lines[2]]) + b"\n")
        self.assertFalse(self.led.verify())

    def test_crlf_and_blank_lines_break(self):
        self.fill()
        with open(self.path, "rb") as h:
            data = h.read()
        for variant in (data.replace(b"\n", b"\r\n"), data + b"\n"):
            with open(self.path, "wb") as h:
                h.write(variant)
            self.assertFalse(self.led.verify())

    def test_truncated_last_line_detected_and_not_repaired(self):
        self.fill()
        with open(self.path, "rb") as h:
            data = h.read()
        cut = data[:-15]
        with open(self.path, "wb") as h:
            h.write(cut)
        self.assertFalse(self.led.verify())
        self.assertTrue(any("truncated" in p for p in self.led.problems()))
        with self.assertRaises(LedgerCorrupt):
            self.led.append("note", R.note_record("more"))
        with self.assertRaises(LedgerCorrupt):
            self.led.records()
        with self.assertRaises(LedgerCorrupt):
            self.led.head()
        with open(self.path, "rb") as h:
            self.assertEqual(h.read(), cut)               # never repaired
        self.assertFalse(os.path.exists(self.led.lock_path))

    def test_truncation_inside_first_line(self):
        self.fill()
        first = self.lines()[0][:20]
        with open(self.path, "wb") as h:
            h.write(first)
        self.assertFalse(self.led.verify())

    def test_garbage_and_non_utf8(self):
        for data in (b"not json\n", b"\xff\xfe\n", b"[]\n", b"{}\n"):
            with open(self.path, "wb") as h:
                h.write(data)
            self.assertFalse(self.led.verify())


class TestLock(Base):
    def test_second_writer_refused_while_first_holds_lock(self):
        other = FileLedger(self.path)
        with self.led.exclusive():
            self.assertTrue(os.path.exists(self.led.lock_path))
            with self.assertRaises(LedgerLocked) as ctx:
                other.append("note", R.note_record("x"))
            self.assertIn("running process", str(ctx.exception))
            self.led.append("note", R.note_record("mine"))      # re-entrant for the holder
        self.assertFalse(os.path.exists(self.led.lock_path))
        other.append("note", R.note_record("now ok"))
        self.assertEqual(len(other.records()), 2)
        self.assertTrue(other.verify())

    def test_lock_released_after_failed_append(self):
        with self.assertRaises(ValueError):
            self.led.append("note", {"bad": 1})
        self.assertFalse(os.path.exists(self.led.lock_path))

    def test_stale_lock_reported_not_removed(self):
        kw = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
        proc = subprocess.Popen([sys.executable, "-I", "-c", "pass"], **kw)
        proc.wait()
        with open(self.led.lock_path, "wb") as h:
            h.write(canonical({"pid": proc.pid}))
        with self.assertRaises(LedgerLocked) as ctx:
            self.led.append("note", R.note_record("x"))
        self.assertIn("stale", str(ctx.exception))
        self.assertIn(str(proc.pid), str(ctx.exception))
        self.assertTrue(os.path.exists(self.led.lock_path))
        self.assertFalse(os.path.exists(self.path))

    def test_unreadable_lock_reported(self):
        with open(self.led.lock_path, "wb") as h:
            h.write(b"garbage")
        with self.assertRaises(LedgerLocked) as ctx:
            self.led.append("note", R.note_record("x"))
        self.assertIn("cannot be read", str(ctx.exception))
        self.assertTrue(os.path.exists(self.led.lock_path))


class TestNeighbours(Base):
    def test_unverified_candidate_never_retrieved(self):
        a = self.cand("1 2 3 4")
        self.cand("1 2 3 5")
        self.assertEqual(self.led.verified_neighbours("prob", "1 2 3 4"), [])
        self.accept(a)
        got = self.led.verified_neighbours("prob", "1 2 3 4")
        self.assertEqual([g["candidate_id"] for g in got], [a])

    def test_rejected_after_accept_not_returned(self):
        a = self.cand("x y")
        self.accept(a)
        self.led.append("decision", R.decision_record(
            Decision(a, DecisionKind.REJECT, "judge", "flaw"), self.led, {"judge"}))
        self.assertEqual(self.led.verified_neighbours("prob", "x y"), [])

    def test_same_problem_only_and_k_and_ranking(self):
        far = self.cand("alpha beta")
        near = self.cand("red green blue")
        mid = self.cand("red green")
        other = self.cand("red green blue", problem="other")
        for c in (far, near, mid, other):
            self.accept(c)
        got = self.led.verified_neighbours("prob", "red green blue", k=2)
        self.assertEqual([g["candidate_id"] for g in got], [near, mid])
        self.assertEqual(len(self.led.verified_neighbours("prob", "x", k=5)), 3)
        self.assertEqual(self.led.verified_neighbours("prob", "x", k=0), [])
        self.assertEqual(self.led.verified_neighbours("none", "x"), [])

    def test_ties_break_by_ledger_order(self):
        a = self.cand("aa")
        b = self.cand("bb")
        self.accept(b)
        self.accept(a)
        got = self.led.verified_neighbours("prob", "zz", k=2)
        self.assertEqual([g["candidate_id"] for g in got], [a, b])


class TestGapReport(Base):
    def build(self, led):
        self.led = led
        a = self.cand("good")
        b = self.cand("bad")
        c = self.cand("untested")
        self.accept(a)
        req = led.append("evaluation_request", R.evaluation_request_record(b, "o1", led))
        led.append("evaluation_result", R.evaluation_result_record(
            req, Verdict(Outcome.FAIL, "o1", 0.2, ("x",)), led))
        led.append("claim", R.claim_record("prob", "an open question", Status.OPEN, led))
        return a, b, c

    def test_statuses(self):
        a, b, c = self.build(self.led)
        rep = self.led.gap_report()
        cands = {x["candidate_id"]: x["status"] for x in rep["problems"]["prob"]["candidates"]}
        self.assertEqual(cands, {a: "proved", b: "open", c: "unchecked"})
        self.assertEqual(rep["problems"]["prob"]["claims"][0]["status"], "open")
        self.assertEqual(rep["problems"]["prob"]["counts"], {"proved": 1, "open": 2, "unchecked": 1})

    def test_pass_without_decision_is_candidate_only(self):
        a = self.cand("p")
        req = self.led.append("evaluation_request", R.evaluation_request_record(a, "o1", self.led))
        self.led.append("evaluation_result", R.evaluation_result_record(
            req, Verdict(Outcome.PASS_CANDIDATE, "o1", 1.0), self.led))
        rep = self.led.gap_report()
        self.assertEqual(rep["problems"]["prob"]["candidates"][0]["status"], "candidate")

    def test_blocked_environment(self):
        a = self.cand("p")
        req = self.led.append("evaluation_request", R.evaluation_request_record(a, "o1", self.led))
        self.led.append("evaluation_result", R.evaluation_result_record(
            req, Verdict(Outcome.BLOCKED_ENVIRONMENT, "o1"), self.led))
        self.assertEqual(self.led.gap_report()["problems"]["prob"]["candidates"][0]["status"], "blocked")

    def test_byte_identical_across_two_builds(self):
        other = FileLedger(os.path.join(self.dir, "second.jsonl"), allowed_authorities={"judge"})
        self.build(self.led)
        self.build(other)
        self.assertEqual(canonical(self.led.gap_report()), canonical(other.gap_report()))
        self.assertEqual(canonical(self.led.gap_report()), canonical(self.led.gap_report()))

    def test_problem_filter(self):
        self.cand("x")
        self.cand("y", problem="other")
        self.assertEqual(list(self.led.gap_report(["other"])["problems"]), ["other"])
        self.assertEqual(list(self.led.gap_report(["missing"])["problems"]), ["missing"])

    def test_empty_ledger_report(self):
        self.assertEqual(self.led.gap_report()["problems"], {})


if __name__ == "__main__":
    unittest.main()
