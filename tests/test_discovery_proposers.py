import tempfile
import unittest
from pathlib import Path

from mathcase.discovery.contract import MAX_SAMPLES_PER_ROUND, digest
from mathcase.discovery.proposers import (CallableProposer, InboxProposer, Ladder,
                                 ScriptedProposer, probe_sampler, sample_round,
                                 temperatures)


class ProposerTests(unittest.TestCase):
    def test_script_sequence_and_exhaustion(self):
        p = ScriptedProposer("p", ["a", "b"])
        self.assertEqual(p.propose("", 0, 1, 1).text, "a")
        self.assertEqual(p.propose("", 0, 2, 1).text, "b")
        self.assertEqual(p.propose("", 0, 3, 1).error, "script exhausted")
        self.assertEqual(p.fresh().propose("", 0, 1, 1).text, "a")

    def test_script_function_uses_round_and_seed(self):
        p = ScriptedProposer("p", lambda r, s: f"{r}/{s}")
        self.assertEqual(p.propose("", 0, 9, 3).text, "3/9")
        self.assertEqual(ScriptedProposer("p", [42]).propose("", 0, 0, 0).error,
                         "TypeError")

    def test_callable_hides_exception_and_records_cost(self):
        def fail(*args):
            raise RuntimeError("sensitive detail")
        p = CallableProposer("p", fail, 1, 0.25)
        result = p.propose("brief", 0.5, 8, 2)
        self.assertEqual(result.error, "RuntimeError")
        self.assertEqual(result.cost_units, 0.25)
        self.assertNotIn("sensitive", str(result))
        good = CallableProposer("q", lambda b, t, s: f"{b}:{s}", 0, 0)
        self.assertEqual(good.propose("hi", 0, 4, 1).text, "hi:4")
        self.assertEqual(CallableProposer("q", lambda *a: None, 0, 0)
                         .propose("", 0, 0, 0).error, "TypeError")
        with self.assertRaises(ValueError):
            CallableProposer("q", str, 0, float("nan"))

    def test_inbox_never_waits(self):
        with tempfile.TemporaryDirectory() as folder:
            p = InboxProposer("p", folder, 1)
            self.assertEqual(p.propose("brief", 0, 7, 2).error, "no proposal")
            self.assertEqual((Path(folder) / "2-7.brief.md").read_text(encoding="utf-8"),
                             "brief")
            (Path(folder) / "2-7.proposal.txt").write_text("answer", encoding="utf-8")
            self.assertEqual(p.propose("brief", 0, 7, 2).text, "answer")

    def test_temperature_ranges(self):
        self.assertEqual(temperatures(0), [])
        self.assertEqual(temperatures(1), [0.0])
        self.assertEqual(temperatures(3), [0.0, 0.5, 1.0])
        self.assertEqual(temperatures(3, hot_only=True), [0.5, 0.75, 1.0])
        with self.assertRaises(ValueError):
            temperatures(2, 1, 0)

    def test_round_robin_and_cap(self):
        a = ScriptedProposer("a", lambda r, s: f"a{s}")
        b = ScriptedProposer("b", lambda r, s: f"b{s}")
        batch, keys = sample_round([a, b], "brief", MAX_SAMPLES_PER_ROUND + 5, 2, set())
        self.assertEqual(batch.calls, MAX_SAMPLES_PER_ROUND)
        self.assertEqual([p.proposer_id for p in batch[:4]], ["a", "b", "a", "b"])
        self.assertEqual(len(keys), MAX_SAMPLES_PER_ROUND)
        self.assertEqual(batch[0].seed, 2 * MAX_SAMPLES_PER_ROUND)
        self.assertEqual(batch[-1].temperature, 1.0)

    def test_duplicates_counted_across_rounds(self):
        p = ScriptedProposer("p", lambda r, s: "same")
        first, keys = sample_round([p], "", 3, 1, set())
        self.assertEqual(len(first), 1)
        self.assertEqual(first.duplicates, 2)
        self.assertEqual(keys, {digest("same")})
        second, new = sample_round([p], "", 2, 2, keys)
        self.assertEqual(len(second), 0)
        self.assertEqual(second.duplicates, 2)
        self.assertEqual(new, set())
        self.assertEqual(len(second.attempts), 2)

    def test_failed_calls_remain_visible(self):
        class Broken:
            proposer_id = "p"
            cost_per_call = 0.5
            def propose(self, *args):
                raise LookupError("detail")
        batch, keys = sample_round([Broken()], "", 2, 1, set())
        self.assertEqual([p.error for p in batch], ["LookupError", "LookupError"])
        self.assertEqual(keys, set())
        self.assertEqual([p.cost_units for p in batch], [0.5, 0.5])
        self.assertEqual([s for _, s in batch.attempts], ["error", "error"])

    def test_probe_detects_constant_and_variable_sources(self):
        self.assertFalse(probe_sampler(ScriptedProposer("p", lambda r, s: "same")))
        self.assertTrue(probe_sampler(ScriptedProposer("p", lambda r, s: str(s))))
        self.assertFalse(probe_sampler(ScriptedProposer("p", [])))

    def test_ladder_orders_and_records_moves(self):
        a = ScriptedProposer("a", [], 2)
        b = ScriptedProposer("b", [], 0)
        c = ScriptedProposer("c", [], 0)
        ladder = Ladder([a, [b, c]])
        self.assertEqual(ladder.current, (b, c))
        self.assertTrue(ladder.escalate("plateau"))
        self.assertEqual(ladder.current, (a,))
        self.assertEqual(ladder.history, [{"from": 0, "to": 2, "reason": "plateau"}])
        self.assertFalse(ladder.escalate())
        with self.assertRaises(ValueError):
            ladder.escalate("pass")


if __name__ == "__main__":
    unittest.main()
