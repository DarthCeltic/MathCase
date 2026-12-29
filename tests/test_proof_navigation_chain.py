"""Disclosed composition examples and near misses. Never a hidden benchmark."""

from types import SimpleNamespace
import sqlite3
import unittest

from scripts.proof_navigation.route import proof_chain
from scripts.proof_navigation.shifts import policy

EXAMPLES = [
    ("Nat", "a ∣ b", "b ∣ c", "c ∣ d", "a ∣ d"),
    ("Int", "a ∣ b", "b ∣ c", "c ∣ d", "a ∣ d"),
    ("Bool", "a ≤ b", "b < c", "c ≤ d", "a ≠ d"),
    ("Fin n", "a ≤ b", "b ≤ c", "c < d", "a < d"),
    ("Nat", "a ∣ b", "b ∣ c", "c ∣ a", "a = c"),
    ("Bool", "a ≤ b", "b ≤ c", "c ≤ a", "a = c"),
    ("Fin n", "a < b", "b ≤ c", "c ≤ d", "d ≠ a"),
]


def question(i, reverse=False):
    carrier, left, mid, right, goal = EXAMPLES[i]
    if reverse:
        mid = " ".join(reversed(mid.split()))
    xs = "a b c d" if "d" in goal else "a b c"
    extra = "(n : Nat) " if carrier == "Fin n" else ""
    return dict(
        id=f"disclosed-{i}-{int(reverse)}",
        domain="logic",
        binders=extra + f"({xs} : {carrier}) (h : {left}) (j : {mid}) (k : {right})",
        goal=goal,
        derive_steps=True,
    )


class Chain(unittest.TestCase):
    def setUp(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("create table node(id,statement,verified,method,anchor_sha)")
        self.sigs = {
            "lean:Nat.dvd_trans": "∀ {a b c : Nat}, a ∣ b → b ∣ c → a ∣ c",
            "lean:Int.dvd_trans": "∀ {a b c : Int}, a ∣ b → b ∣ c → a ∣ c",
        }
        for k, v in self.sigs.items():
            db.execute("insert into node values(?,?,1,'composition','mock')", (k, v))
        self.router = SimpleNamespace(
            db=db, exclusions=None, _signatures=lambda: self.sigs
        )
        self.item = question(0)
        self.state = policy(self.item["id"], [])

    def test_compose(self):
        chain = proof_chain(self.router, self.item, self.state)
        self.assertEqual(chain["steps"][0]["concludes"], "a ∣ c")
        self.assertEqual(chain["steps"][1]["uses"], ["a ∣ c", "c ∣ d"])
        self.assertFalse(chain["proof_credit"] or chain["dispatch_allowed"])
        self.assertIsNone(proof_chain(self.router, question(0, True), self.state))
        self.assertIsNone(proof_chain(self.router, self.item, self.state, depth=1))
        self.assertIsNone(proof_chain(self.router, self.item, self.state, max_checks=1))

    def test_literal_fin_uses_only_a_uniform_rule(self):
        key = "lean:Fin.le_trans"
        self.sigs[key] = "∀ {n : Nat} {a b c : Fin n}, a ≤ b → b ≤ c → a ≤ c"
        self.router.db.execute(
            "insert into node values(?,?,1,'composition','mock')", (key, self.sigs[key])
        )
        binders = "(a b c d : Fin 2) (h : a ≤ b) (j : b ≤ c) (k : c ≤ d)"
        item = dict(self.item, binders=binders, goal="a ≤ d")
        chain = proof_chain(self.router, item, self.state)
        self.assertEqual(chain["tactic"], "exact (Fin.le_trans (Fin.le_trans h j) k)")
        for bad in (
            binders.replace("a b c d : Fin 2", "a b : Fin 2) (c d : Fin 3"),
            binders.replace("b ≤ c", "c ≤ b"),
            binders.replace("Fin 2", "Fin 2 + 1"),
        ):
            self.assertIsNone(proof_chain(self.router, dict(item, binders=bad), self.state))
        self.sigs[key] = "∀ {a b c : Fin 3}, a ≤ b → b ≤ c → a ≤ c"
        self.router.db.execute(
            "update node set statement=? where id=?", (self.sigs[key], key)
        )
        self.assertIsNone(proof_chain(self.router, item, self.state))

    def test_decline(self):
        for goal in (
            "a ∣ a",
            "a ∣ b",
            "b ∣ a",
            "a = d",
            "a ∣ d\\n#check Nat",
            "a ∣ d → False",
        ):
            self.assertIsNone(
                proof_chain(self.router, dict(self.item, goal=goal), self.state)
            )
        self.assertIsNone(
            proof_chain(self.router, self.item, dict(self.state, ban=["composition"]))
        )
        self.router.db.execute(
            "update node set verified=0 where id='lean:Nat.dvd_trans'"
        )
        self.assertIsNone(proof_chain(self.router, self.item, self.state))
        self.router.exclusions = {}
        self.router._signatures = lambda: self.fail("consulted masked signatures")
        self.assertIsNone(proof_chain(self.router, self.item, self.state))
