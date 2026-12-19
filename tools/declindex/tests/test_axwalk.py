"""The axiom walk must equal brute-force reachability on graphs with cycles (inductives, mutual blocks, recursion)."""
from __future__ import annotations

import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from declindex import axwalk  # noqa: E402


def inductive_case():
    # I : Type uses axiom A in its type; ctors c1, c2 refer back to I; c2 also uses axiom B.
    # Walking I first and `user` (via c1) later is the order that exposes a sentinel-memo bug.
    return {
        "I": {"deps": ["c1", "c2", "A"]},
        "c1": {"deps": ["I"]},
        "c2": {"deps": ["I", "B"]},
        "A": {"deps": [], "axiom": True},
        "B": {"deps": [], "axiom": True},
        "user": {"deps": ["c1"]},
    }


def mutual_case():
    # J and K are one mutual block: each constructor's type mentions the other type.
    return {
        "J": {"deps": ["j1"]}, "K": {"deps": ["k1", "AX"]},
        "j1": {"deps": ["J", "K"]}, "k1": {"deps": ["K", "J"]},
        "AX": {"deps": [], "axiom": True},
        "user": {"deps": ["j1"]},
    }


class AxiomWalk(unittest.TestCase):
    def check(self, graph, roots):
        got = axwalk.walk_all(graph, roots)
        for r in roots:
            self.assertEqual(got[r], axwalk.reachable_axioms(graph, r), r)

    def test_inductive_and_constructors(self):
        g = inductive_case()
        self.check(g, ["user", "c1", "c2", "I"])
        self.check(g, ["c1", "user", "I", "c2"])                # other orders
        self.check(g, ["I", "user", "c1", "c2"])
        self.assertEqual(axwalk.walk_all(g, ["user"])["user"], frozenset({"A", "B"}))

    def test_mutual_inductives(self):
        g = mutual_case()
        self.check(g, ["user", "J", "K", "j1", "k1"])
        self.check(g, ["k1", "j1", "K", "J", "user"])
        self.assertEqual(axwalk.walk_all(g, ["user"])["user"], frozenset({"AX"}))

    def test_self_recursive_unsafe_definition(self):
        g = {"f": {"deps": ["f", "g"]}, "g": {"deps": ["f", "AX"]}, "AX": {"deps": [], "axiom": True}, "h": {"deps": ["g"]}}
        self.check(g, ["h", "g", "f"])

    def test_dropping_the_memo_between_roots_changes_no_result(self):
        for g, roots in ((inductive_case(), ["I", "user", "c1", "c2", "user"]), (mutual_case(), ["K", "user", "j1", "J", "k1"])):
            want = {r: axwalk.reachable_axioms(g, r) for r in roots}
            for cap in (0, 1, 3, None):
                self.assertEqual(axwalk.walk_all(g, roots, memo_cap=cap), want, cap)

    def test_the_rejected_rule_really_under_reports(self):
        g = inductive_case()
        wrong = axwalk.naive_sentinel_walk(g, ["I", "user"])["user"]     # I first: c1 is stored while I is a sentinel
        self.assertNotEqual(wrong, axwalk.reachable_axioms(g, "user"))   # proves the cases above can see the bug
        self.assertEqual(axwalk.walk_all(g, ["I", "user"])["user"], axwalk.reachable_axioms(g, "user"))

    def test_random_graphs_with_cycles_match_brute_force(self):
        rng = random.Random(20261217)
        for trial in range(300):
            n = rng.randint(2, 14)
            names = [f"n{i}" for i in range(n)]
            g = {nm: {"deps": rng.sample(names, rng.randint(0, min(4, n))), "axiom": rng.random() < 0.2} for nm in names}
            roots = names[:]
            rng.shuffle(roots)
            self.check(g, roots)


if __name__ == "__main__":
    unittest.main()
