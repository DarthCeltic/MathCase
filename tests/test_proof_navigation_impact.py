"""Offline proof-use regression tests. No production corpus or model access."""

import json
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase

from scripts.proof_navigation.catalogue import SCHEMA
from scripts.proof_navigation.dependency_audit import inspect_edges
from scripts.proof_navigation.graph import register
from scripts.proof_navigation import shapes
from scripts.proof_navigation.versions import Editions, digest
from scripts.proof_navigation.records import save
from scripts.proof_navigation.dependency_audit import inventory


class Trace(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "tiny.db"
        with closing(sqlite3.connect(path)) as db:
            db.executescript(SCHEMA)
            edges = [
                ("a", ["d"]),
                ("b", ["a"]),
                ("c", ["a"]),
                ("d", ["b", "c"]),
                ("unrelated", []),
            ]
            register(
                db,
                (
                    json.dumps(
                        dict(
                            id=name,
                            type="∀ x : Nat, x = x",
                            shape="mock",
                            method="direct",
                            deps=deps,
                            axioms=[],
                        )
                    )
                    for name, deps in edges
                ),
                set(),
            )
            db.execute("INSERT INTO edge VALUES ('lean:unrelated','lean:a','cites')")
            shapes.build(db)
        self.store = Editions(path, initialize=True)

    def publish(self, key, rev):
        self.store.publish(
            self.store.head()["token"],
            [dict(id="lean:" + key, revision=rev, delete=True)],
        )

    def test_invalidation_paths(self):
        self.assertEqual(self.store.impact("lean:a")["suspended"], 0)
        self.publish("a", "1")
        evidence = self.store.impact("lean:a")
        self.assertEqual(evidence["source_status"], "deleted")
        self.assertEqual(evidence["suspended"], 3)
        self.assertEqual(evidence["rows"][-1]["path"], ["lean:d", "lean:b", "lean:a"])
        self.assertFalse(evidence["proof_credit"])
        for row in evidence["rows"]:
            self.assertEqual(self.store.current(row["id"])["status"], row["status"])
        self.assertEqual(self.store.current("lean:unrelated")["status"], "present")
        self.assertEqual(len(self.store.impact("lean:a", limit=1)["rows"]), 1)
        self.assertTrue(self.store.impact("lean:a", limit=1)["truncated"])
        self.publish("b", "2")
        record = self.store.impact("lean:a")
        self.assertEqual((record["suspended"], record["superseded"]), (2, 1))
        self.assertEqual(record["current"], self.store.head()["token"])

    def test_unknown_is_not_zero(self):
        for bad in [True, 0, -1, 1001, 2.2]:
            with self.assertRaises(ValueError):
                self.store.impact("lean:a", limit=bad)
        with self.assertRaises(ValueError):
            self.store.impact("absent")

    def test_bound_external_reference_never_promotes_a_leaf(self):
        path = self.store.base.with_name("reference.db")
        with closing(sqlite3.connect(path)) as db:
            db.executescript(SCHEMA)
            register(
                db,
                [
                    json.dumps(
                        dict(
                            id="Example",
                            type="True",
                            shape="mock",
                            method="direct",
                            deps=["Outside"],
                            axioms=[],
                        )
                    )
                ],
                set(),
            )
            shapes.build(db)
            _, edges = inventory(db)
            data = dict(
                usable_for_routing=False,
                proof_credit=False,
                index_metadata_sha=digest(dict(db.execute("SELECT * FROM metadata"))),
                original_edges_sha=digest({k: sorted(v) for k, v in edges.items()}),
                endpoints=[dict(id="lean:Outside", registered=False)],
            )
        mem = Editions(path, initialize=True)
        receipt = path.with_suffix(".json")
        save(receipt, data)
        info = mem.impact("lean:Outside", references=receipt)
        self.assertEqual(info["source_status"], "reference_only")
        self.assertEqual(info["rows"][0]["path"], ["lean:Example", "lean:Outside"])
        self.assertEqual(mem.current("lean:Outside")["status"], "absent")
        with self.assertRaises(ValueError):
            self.store.impact("lean:Outside", references=receipt)
        receipt.write_text(receipt.read_text().replace("Outside", "Wrong"))
        with self.assertRaises(ValueError):
            mem.impact("lean:Outside", references=receipt)

    def test_missing_edges_and_false_imports(self):
        def inspect(*rows):
            return inspect_edges(
                {"lean:a": "True"},
                {"lean:a": {"lean:b"}},
                [json.dumps(row) for row in rows],
            )

        a = dict(
            name="a", module="Std", type="True", deps=["b"], axioms=[], internal=False
        )
        b = dict(a, name="b", deps=[])
        self.assertEqual(inspect(a)["unresolved"], ["lean:b"])
        self.assertEqual(inspect(a, b)["resolved_edges"], 1)
        self.assertFalse(inspect(a, b)["usable_for_routing"])
        for bad in [
            dict(a, axioms=["sorryAx"]),
            dict(a, module="Else"),
            dict(a, deps=[]),
            dict(a, type="False"),
            dict(a, name="absent"),
        ]:
            with self.assertRaises(ValueError):
                inspect(bad, b)
        with self.assertRaises(ValueError):
            inspect(a, b, b)
