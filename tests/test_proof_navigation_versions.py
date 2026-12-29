"""Never touches a real index. Exercise the same plan and proof lookup as route.py."""

import json
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.proof_navigation import shapes
from scripts.proof_navigation.catalogue import SCHEMA
from scripts.proof_navigation.graph import register
from scripts.proof_navigation.versions import Editions, _file_hash, digest


class TimeLayers(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "fixture.sqlite"
        self.request = dict(
            id="demo",
            binders="(a b : Nat)",
            goal="a < b → b ≠ a",
            domain="functions",
            k=10,
        )
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript(SCHEMA)
            for key, text in [
                ("test-gone", "Fixture A = 7319"),
                ("test-version", "Fixture B = 4811"),
            ]:
                db.execute(
                    "INSERT INTO node(id,domain,kind,statement) VALUES(?,'logic','fixture',?)",
                    (key, text),
                )
            records = [
                dict(
                    id=k,
                    type="∀ n : Nat, n + 0 = n",
                    method="direct",
                    shape="mock",
                    deps=deps,
                    axioms=[],
                )
                for k, deps in [
                    ("Nat.child", []),
                    ("Nat.parent", ["Nat.child"]),
                    ("Nat.grandparent", ["Nat.parent"]),
                ]
            ]
            register(db, map(json.dumps, records), set())
            shapes.build(db)
        self.sha = _file_hash(self.path)
        self.mem = Editions(self.path, initialize=True)
        self.token = self.mem.head()["token"]
        self.batch = [
            dict(id="test-gone", revision="2", delete=True),
            dict(
                id="test-version",
                revision="2",
                domain="logic",
                statement="Fixture B = 9427",
            ),
        ]

    def test_source_detection_replay_and_restore(self):
        def seal(rev, items):
            manifest = dict(
                source="sample",
                revision=rev,
                records=[dict(id=i, statement=t, domain="logic") for i, t in items],
            )
            return dict(manifest, sha256=digest(manifest))

        first = seal("A", [("a", "a = 101"), ("b", "b = 205")])
        second = seal("B", [("a", "a = 103")])
        a = self.mem.sync(first)
        b = self.mem.sync(second)
        self.assertEqual((a["changed"], b["changed"], b["embedded"]), (2, 2, 0))
        self.assertTrue(self.mem.sync(second)["reused"])
        self.assertEqual(self.mem.head()["token"], b["token"])
        self.assertEqual(
            self.mem.source("manifest:sample", a["edition"])["payload"], first
        )

        def key(x):
            return "manifest:sample:" + digest(["sample", x])

        self.assertEqual(self.mem.current(key("b"))["status"], "deleted")
        self.assertEqual(self.mem.diff(key("a"))["diff"][-2:], ["-a = 101", "+a = 103"])
        with self.assertRaises(ValueError):
            self.mem.sync(seal("A", [("a", "a = 0")]))
        for name in ("a", "b"):
            with self.assertRaises(ValueError):
                self.mem.publish(
                    b["token"],
                    [
                        dict(
                            id=key(name),
                            revision="X",
                            statement="a = 222",
                            domain="logic",
                        )
                    ],
                )
        self.assertEqual(self.mem.sync(first)["changed"], 2)
        self.assertEqual(self.mem.current(key("b"))["record"]["verified"], 0)
        for bad in (
            dict(first, records=[]),
            seal("A", []),
            seal("C", [("a", "a"), ("a", "b")]),
        ):
            with self.assertRaises(ValueError):
                self.mem.sync(bad)
        self.assertEqual(self.mem.head()["edition"], 3)

    def test_legacy_journal_checks_historical_revisions_and_receipts(self):
        def manifest(revision, text):
            data = dict(
                source="legacy",
                revision=revision,
                records=[dict(id="entry", domain="logic", statement=text)],
            )
            return dict(data, sha256=digest(data))

        a = manifest("a", "n = 12")
        b = manifest("b", "n = 13")
        self.mem.sync(a)
        self.mem.sync(b)
        old = self.mem.head()
        # Reproduce a journal written before source_revision existed.
        with closing(sqlite3.connect(self.mem.file)) as db, db:
            db.execute("DROP TABLE source_revision")
        with self.assertRaisesRegex(ValueError, "revision changed"):
            self.mem.sync(manifest("a", "n = 14"))
        self.assertEqual(self.mem.head(), old)
        self.assertTrue(self.mem.sync(b)["reused"])
        with closing(sqlite3.connect(self.mem.file)) as db, db:
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM source_revision").fetchone(), (2,)
            )
            db.execute("DROP TABLE source_revision")
            db.execute("UPDATE observation SET fingerprint='broken' WHERE seq=1")
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            self.mem.sync(manifest("c", "n = 15"))
        self.assertEqual(self.mem.head(), old)
        with closing(sqlite3.connect(self.mem.file)) as db:
            self.assertIsNone(
                db.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='source_revision'"
                ).fetchone()
            )

    def test_live_plan_detects_manifest_changes(self):
        path = self.path.parent / "input.json"

        def update(rev, records):
            doc = dict(source="papers", revision=rev, records=records)
            path.write_text(json.dumps(dict(doc, sha256=digest(doc))), encoding="utf8")
            return self.mem.plan(self.request, manifest=path)

        a = update("A", [dict(id="item", statement="n = 934", domain="logic")])
        self.assertIn("n = 934", json.dumps(a["context"]))
        b = update("B", [])
        self.assertNotIn("n = 934", json.dumps(b))
        self.assertNotEqual(a["cache_key"], b["cache_key"])
        self.assertEqual(b, update("B", []))
        for records in ([None], [{}], ["n"]):
            with self.assertRaises(ValueError):
                update("C", records)
        self.assertEqual(self.mem.head()["edition"], 2)

    def test_bootstrap_and_receipt_are_atomic(self):
        before = {"example": dict(statement="n = 314", domain="logic")}
        with self.assertRaises(ValueError):
            self.mem.observe(
                self.token,
                "test",
                {},
                before,
                {"example": dict(statement="", domain="logic")},
            )
        self.assertEqual(self.mem.head()["edition"], 0)
        self.assertIsNone(self.mem.source("test"))
        result = self.mem.observe(self.token, "test", {"pin": "b"}, before, {})
        self.assertEqual(result["seeded"], 1)
        self.assertEqual(
            self.mem.diff("example")["before"]["record"]["statement"], "n = 314"
        )
        self.assertEqual(self.mem.current("example")["status"], "deleted")
        with self.assertRaises(ValueError):
            self.mem.observe(result["token"], "test", {"pin": "c"}, before, {})
        self.assertEqual(self.mem.source("test")["receipt"], result["receipt"])
        with self.assertRaises(ValueError):
            self.mem.observe(self.token, "test", {}, before, {})

    def test_current_and_cold(self):
        a = self.mem.plan(self.request)
        pub = self.mem.publish(self.token, self.batch)
        self.assertEqual(
            pub["embedded"], 0
        )  # Same structural signature, changed value.
        b = self.mem.plan(self.request)
        self.assertNotEqual(a["cache_key"], b["cache_key"])
        self.assertEqual(
            {
                h["id"]: h["statement"]
                for h in a["context"]
                if h["id"].startswith("test-")
            },
            {"test-gone": "Fixture A = 7319", "test-version": "Fixture B = 4811"},
        )
        self.assertIn("Fixture B = 9427", json.dumps(b))
        self.assertNotIn("test-gone", json.dumps(b))
        self.assertNotIn("4811", [r["statement"].split()[-1] for r in b["context"]])
        self.assertEqual(_file_hash(self.path), self.sha)
        m = Editions(self.path)
        d = m.diff("test-version")
        self.assertEqual(d["diff"][-2:], ["-Fixture B = 4811", "+Fixture B = 9427"])
        self.assertEqual(m.diff("test-gone")["after"]["status"], "deleted")
        self.assertIsNone(m.current("test-gone")["record"])
        self.assertEqual(
            m.current("test-version")["record"]["statement"], "Fixture B = 9427"
        )
        self.assertFalse(d["proof_credit"])

    def test_revoked_dependency_and_replacement(self):
        change = dict(
            id="lean:Nat.child",
            revision="replacement",
            statement="∀ n : Nat, n=0",
            domain="number_theory",
        )
        self.mem.publish(self.token, [change])
        with self.mem._transaction() as db, closing(sqlite3.connect(":memory:")) as mem:
            self.mem._snapshot(db, mem)
            self.assertEqual(
                mem.execute(
                    "SELECT id,verified FROM node WHERE id LIKE 'lean:%'"
                ).fetchall(),
                [("lean:Nat.child", 0)],
            )
            self.assertEqual(mem.execute("SELECT * FROM edge").fetchall(), [])
            self.assertFalse(
                mem.execute("SELECT 1 FROM vector WHERE id LIKE '%parent'").fetchone()
            )
        self.assertEqual(self.mem.history("lean:Nat.child")[0]["record"]["verified"], 1)
        self.assertEqual(
            self.mem.current("lean:Nat.grandparent")["status"], "suspended"
        )
        self.assertIsNone(self.mem.current("lean:Nat.parent")["record"])
        self.assertIsNotNone(self.mem.history("lean:Nat.parent")[0]["record"])

    def test_atomic_conflict_and_explicit_restore(self):
        bad = dict(self.batch[1], verified=True)
        with self.assertRaises(ValueError):
            self.mem.publish(self.token, [self.batch[0], bad])
        self.assertEqual(self.mem.head()["edition"], 0)
        v = self.mem.publish(self.token, self.batch)
        with self.assertRaises(ValueError):
            self.mem.publish(self.token, self.batch)
        restore = dict(
            id="test-gone", revision="3", statement="∃ n : Nat, n=71", domain="logic"
        )
        rec = self.mem.publish(v["token"], [restore])
        self.assertEqual(rec["embedded"], 1)
        self.assertEqual(self.mem.diff("test-gone")["before"]["status"], "deleted")
        self.assertEqual(
            self.mem.diff("test-gone", 0, 2)["before"]["record"]["statement"],
            "Fixture A = 7319",
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.mem.publish(rec["token"], [dict(restore, statement="new")])
        self.assertEqual(self.mem.head()["token"], rec["token"])
        self.assertEqual(len(self.mem.history("test-gone")), 3)

    def test_missing_or_changed_snapshot_fails_closed(self):
        self.path.touch()
        with self.assertRaises(ValueError):
            self.mem.head()
        old = self.mem.file.with_suffix(".save")
        self.mem.file.rename(old)
        with self.assertRaises(sqlite3.OperationalError):
            Editions(self.path)
        self.assertFalse(self.mem.file.exists())
