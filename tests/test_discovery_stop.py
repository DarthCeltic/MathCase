import unittest

from mathcase.discovery.contract import MAX_ROUNDS, RoundSummary
from mathcase.discovery.stop import StallDetector, TrendStop


def rs(r, score=0.0, new=1, proposals=4, passes=0, infra=0, cost=0.0):
    return RoundSummary(r, proposals, new, score, passes, infra, cost)


def feed(stop, summaries):
    last = None
    for s in summaries:
        last = stop.observe(s)
        if last.stop:
            return last
    return last


class RuleTests(unittest.TestCase):
    def test_pass(self):
        d = TrendStop().observe(rs(1, 1.0, passes=1))
        self.assertTrue(d.stop)
        self.assertEqual(d.reason, "pass")

    def test_infrastructure_alone(self):
        s = TrendStop()
        self.assertFalse(s.observe(rs(1, 0.0, new=0, infra=4)).stop)
        d = s.observe(rs(2, 0.0, new=0, infra=4))
        self.assertEqual(d.reason, "infrastructure")
        self.assertIn("environment", d.note)
        self.assertNotEqual(d.reason, "plateau")

    def test_infrastructure_run_must_be_consecutive(self):
        s = TrendStop(infra_rounds=2, no_new_rounds=9, patience=9)
        self.assertFalse(s.observe(rs(1, 0.1, infra=4)).stop)
        self.assertFalse(s.observe(rs(2, 0.2, infra=3)).stop)
        self.assertFalse(s.observe(rs(3, 0.3, infra=4)).stop)

    def test_mixed_round_is_not_infrastructure(self):
        s = TrendStop(patience=9, min_rounds=9)
        for r in (1, 2, 3):
            self.assertFalse(s.observe(rs(r, 0.1 * r, infra=3)).stop)

    def test_no_new_alone(self):
        s = TrendStop(patience=99, min_rounds=99)
        self.assertFalse(s.observe(rs(1, 0.5, new=0)).stop)
        d = s.observe(rs(2, 0.6, new=0))
        self.assertEqual(d.reason, "no_new")

    def test_no_new_resets(self):
        s = TrendStop(patience=99, min_rounds=99)
        s.observe(rs(1, 0.5, new=0))
        self.assertFalse(s.observe(rs(2, 0.6, new=1)).stop)
        self.assertFalse(s.observe(rs(3, 0.7, new=0)).stop)

    def test_plateau_alone(self):
        s = TrendStop(min_rounds=99)
        out = [s.observe(rs(r, 0.5)) for r in range(1, 6)]
        self.assertEqual([d.stop for d in out], [False, False, False, False, True])
        self.assertEqual(out[-1].reason, "plateau")

    def test_plateau_epsilon(self):
        s = TrendStop(min_rounds=99, patience=2, epsilon=0.01)
        s.observe(rs(1, 0.5))
        s.observe(rs(2, 0.505))
        self.assertEqual(s.observe(rs(3, 0.509)).reason, "plateau")

    def test_projection_alone(self):
        s = TrendStop(patience=99)
        d = feed(s, [rs(1, 0.010), rs(2, 0.011), rs(3, 0.012)])
        self.assertEqual(d.reason, "projection")
        self.assertIn("too slowly", d.note)

    def test_projection_not_before_min_rounds(self):
        s = TrendStop(patience=99)
        self.assertFalse(s.observe(rs(1, 0.010)).stop)
        self.assertFalse(s.observe(rs(2, 0.011)).stop)

    def test_projection_not_for_fast_progress(self):
        s = TrendStop(patience=99)
        d = feed(s, [rs(1, 0.2), rs(2, 0.4), rs(3, 0.6), rs(4, 0.8)])
        self.assertFalse(d.stop)

    def test_budget_alone(self):
        s = TrendStop(budget=10.0, patience=99, min_rounds=99)
        self.assertFalse(s.observe(rs(1, 0.1, cost=6.0)).stop)
        self.assertFalse(s.observe(rs(2, 0.2, cost=4.0)).stop)  # equal, not above
        self.assertEqual(s.observe(rs(3, 0.3, cost=0.5)).reason, "budget")

    def test_no_budget_means_no_limit(self):
        s = TrendStop(patience=99, min_rounds=99)
        self.assertFalse(s.observe(rs(1, 0.1, cost=1e9)).stop)

    def test_cap_alone(self):
        s = TrendStop(cap=3, patience=99, min_rounds=99)
        self.assertFalse(s.observe(rs(1, 0.1)).stop)
        self.assertFalse(s.observe(rs(2, 0.2)).stop)
        self.assertEqual(s.observe(rs(3, 0.3)).reason, "cap")

    def test_cap_cannot_exceed_contract(self):
        with self.assertRaises(ValueError):
            TrendStop(cap=MAX_ROUNDS + 1)
        TrendStop(cap=MAX_ROUNDS)

    def test_default_cap_is_contract_maximum(self):
        s = TrendStop(patience=999, min_rounds=999, no_new_rounds=999)
        d = None
        for r in range(1, MAX_ROUNDS + 1):
            d = s.observe(rs(r, min(0.9, r / 100.0)))
        self.assertEqual(d.reason, "cap")

    def test_order_pass_beats_everything(self):
        s = TrendStop(budget=0.0, cap=1)
        self.assertEqual(s.observe(rs(1, 1.0, passes=1, cost=5.0, new=0)).reason, "pass")

    def test_order_infrastructure_beats_no_new(self):
        s = TrendStop()
        s.observe(rs(1, 0.0, new=0, infra=4))
        self.assertEqual(s.observe(rs(2, 0.0, new=0, infra=4)).reason, "infrastructure")


class FloorTests(unittest.TestCase):
    def test_healthy_descent_not_stopped_at_floor(self):
        s = TrendStop(rounds=6)
        scores = [0.30, 0.50, 0.65, 0.75, 0.85, 0.92]
        for r, sc in enumerate(scores, 1):
            d = s.observe(rs(r, sc))
            self.assertFalse(d.stop, (r, d))

    def test_flat_scores_give_plateau_not_projection(self):
        s = TrendStop()
        res = [s.observe(rs(r, 0.5)) for r in range(1, 6)]
        self.assertEqual(res[-1].reason, "plateau")
        self.assertFalse(any(d.stop for d in res[:-1]))

    def test_floor_delays_plateau_but_is_not_a_cap(self):
        s = TrendStop(rounds=6, min_rounds=99)
        res = [s.observe(rs(r, 0.5)) for r in range(1, 7)]
        self.assertEqual([d.stop for d in res], [False] * 5 + [True])
        self.assertEqual(res[-1].reason, "plateau")

    def test_floor_delays_projection(self):
        s = TrendStop(rounds=5, patience=99)
        res = [s.observe(rs(r, 0.01 + 0.001 * r)) for r in range(1, 6)]
        self.assertEqual([d.stop for d in res], [False] * 4 + [True])
        self.assertEqual(res[-1].reason, "projection")

    def test_floor_does_not_delay_pass_or_infrastructure(self):
        s = TrendStop(rounds=10)
        self.assertEqual(s.observe(rs(1, 1.0, passes=1)).reason, "pass")
        s = TrendStop(rounds=10)
        s.observe(rs(1, 0.0, new=0, infra=4))
        self.assertEqual(s.observe(rs(2, 0.0, new=0, infra=4)).reason, "infrastructure")


class EdgeTests(unittest.TestCase):
    def test_single_round_continues(self):
        d = TrendStop().observe(rs(1, 0.4))
        self.assertFalse(d.stop)
        self.assertEqual(d.reason, "continue")

    def test_empty_round(self):
        d = TrendStop().observe(rs(1, 0.0, new=0, proposals=0))
        self.assertFalse(d.stop)

    def test_infrastructure_rounds_leave_score_history_alone(self):
        s = TrendStop(infra_rounds=5, no_new_rounds=9, patience=2, min_rounds=99)
        s.observe(rs(1, 0.5))
        for r in (2, 3, 4):
            self.assertFalse(s.observe(rs(r, 0.0, infra=4)).stop)

    def test_bad_scores_rejected(self):
        for sc in (-0.01, 1.01, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                TrendStop().observe(rs(1, sc))

    def test_bad_counts_rejected(self):
        with self.assertRaises(ValueError):
            TrendStop().observe(rs(1, 0.1, passes=5, proposals=4))
        with self.assertRaises(ValueError):
            TrendStop().observe(rs(1, 0.1, infra=9, proposals=4))
        with self.assertRaises(ValueError):
            TrendStop().observe(rs(1, 0.1, new=-1))
        with self.assertRaises(ValueError):
            TrendStop().observe(rs(1, 0.1, cost=-1.0))

    def test_round_order_enforced(self):
        s = TrendStop()
        s.observe(rs(2, 0.1))
        with self.assertRaises(ValueError):
            s.observe(rs(2, 0.2))

    def test_stop_is_sticky(self):
        s = TrendStop()
        d1 = s.observe(rs(1, 1.0, passes=1))
        d2 = s.observe(rs(2, 0.0))
        self.assertEqual(d1, d2)

    def test_bad_configuration_rejected(self):
        for kw in ({"patience": 0}, {"window": 1}, {"horizon": 0}, {"epsilon": -1.0},
                   {"budget": -1.0}, {"rounds": -1}, {"infra_rounds": 0},
                   {"cap": 0}, {"patience": True}):
            with self.assertRaises(ValueError, msg=str(kw)):
                TrendStop(**kw)

    def test_deterministic(self):
        seq = [rs(r, 0.01 * r) for r in range(1, 8)]
        a = [TrendStop().observe(x) for x in seq[:1]]
        s1, s2 = TrendStop(), TrendStop()
        self.assertEqual([s1.observe(x) for x in seq], [s2.observe(x) for x in seq])
        self.assertEqual(len(a), 1)


class StallTests(unittest.TestCase):
    def test_fires_after_threshold(self):
        d = StallDetector()
        self.assertEqual([d.seen("a") for _ in range(4)], [False, False, False, True])

    def test_distinct_digests_do_not_stall(self):
        d = StallDetector(threshold=1)
        self.assertFalse(d.seen("a"))
        self.assertFalse(d.seen("b"))
        self.assertTrue(d.seen("a"))
        self.assertEqual(d.count("a"), 2)

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            StallDetector().seen("")
        with self.assertRaises(ValueError):
            StallDetector(threshold=0)


if __name__ == "__main__":
    unittest.main()
