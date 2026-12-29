"""Offline unit tests, synthetic inputs only. No model, solver or GPU needed."""

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from scripts.proof_navigation.catalogue import SCHEMA
from scripts.proof_navigation.graph import distance
from scripts.proof_navigation.records import digest, read, save
from scripts.proof_navigation.route import (
    aligned_field,
    discovery,
    observed_operation,
    reference_checks,
    transfer,
)
from scripts.proof_navigation.shapes import quota, signature
from scripts.proof_navigation.shifts import policy, validate
from scripts.proof_navigation.station import norm, station, tournament


def rec(name="proof", method="induction"):
    return dict(id=name, method=method, anchor_sha="a" * 64, verified=1)


def receipt(tag):
    obj = {
        "tag": tag,
        "decision": "verified-obstruction",
        "scope": "q",
        "state_slice": "root",
        "evidence": [1, 2, 4],
        "evidence_sha256": digest([1, 2, 4]),
    }
    return {"data": obj, "sha256": digest(obj)}


class Checks(unittest.TestCase):
    def test_residual_substitution(self):
        from scripts.proof_navigation.route import arithmetic_tree, instance_of

        law = "∀ (a b c : Nat), a + b + c = a + (b + c)"
        tree = arithmetic_tree("g x + 3 * k + 1 = g x + (3 * k + 1)")
        self.assertTrue(instance_of(law, tree, {"Nat"}))
        self.assertFalse(instance_of(law, tree, {"Int"}))
        for goal in (
            "g x + 3 * k + 1 = g y + (3 * k + 1)",
            "g x + 3 * k + 1 = g x + 3 * k + 1",
            "g x + 3 * k + 1 = g x + (3 * k + 1",
            "∀ x, g x + 1 = g x",
        ):
            self.assertFalse(instance_of(law, arithmetic_tree(goal), {"Nat"}))
        self.assertFalse(instance_of(law.replace(", ", ", a > 0 → "), tree, {"Nat"}))
        self.assertFalse(instance_of(law.replace("a b c", "a b c d"), tree, {"Nat"}))

    def test_lateral(self):
        for h in ["z = y+x+y", "x+y+y=z", "z=x+2*y"]:
            self.assertEqual(
                station("x+2*y=z", h, rec(), distance=[5, 0])["graft_leverage"], 0
            )
        self.assertNotEqual(norm("a - b = c"), norm("a = b+c"))
        self.assertEqual(station("a=b", "c=d", rec())["graft_leverage"], 0)
        self.assertEqual(
            station("a=b", "c=d", rec(), distance=[2, 1])["graft_leverage"], 1
        )

    def test_shape(self):
        self.assertEqual(signature("Torus x = Ising x"), signature("Tree n = Walk n"))
        self.assertNotEqual(signature("f x = f y"), signature("f x = g y"))

    def test_quota(self):
        rows = [dict(domain=x) for x in ["x", "x", "x", "unknown", "y", "z", "y"]]
        self.assertEqual(
            [x["domain"] for x in quota(rows, "x", 5)], ["x", "x", "y", "z", "y"]
        )
        self.assertEqual(quota(rows[:3], "x", 5), [])
        self.assertEqual(len(quota(rows, "x", 1)), 1)
        with self.assertRaises(ValueError):
            quota(rows, "x", 101)

    def test_receipts(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "t"
            save(f, {"x": 5})
            self.assertEqual(read(f), {"x": 5})
            f.write_text(f.read_text().replace('"x": 5', '"x": 6'))
            with self.assertRaises(ValueError):
                read(f)

    def test_shift(self):
        for t, b, h in [
            ("LINEAR_FARKAS_BLOCKED", "envelope", "spectral_l4"),
            ("SINGLE_BIT_PARITY_COLLAPSE", "single_bit_xor", "relative_entropy"),
            ("LOCAL_WINDOW_SATURATED", "bounded_window", "half_plane"),
            ("RATE_ONLY_MIXING_BLOCKED", "transition_rate", "ancestry"),
        ]:
            y = receipt(t)
            p = policy("q", [validate(y)])
            self.assertIn(h, p["boost"])
            a = dict(rec(), features=[b])
            self.assertEqual(
                station("a=b", "a≤b", a, p["ban"])["denied"], ["obstruction"]
            )
            self.assertEqual(policy("other", [validate(y)])["ban"], [])
            self.assertEqual(policy("q", [validate(y)], state_slice="other")["ban"], [])
            y["data"]["tag"] = "changed"
            with self.assertRaises(ValueError):
                validate(y)

    def test_graph(self):
        with sqlite3.connect(":memory:") as db:
            self.addCleanup(db.close)
            db.executescript(SCHEMA)
            db.execute(
                "insert into node(id,domain,kind,verified) values('z','d','Std',1)"
            )
            db.executemany(
                "insert into edge values(?,?,?)",
                [("a", "b", "proof"), ("b", "z", "proof"), ("c", "z", "uses")],
            )
            self.assertEqual(distance(db, "a"), 2)
            self.assertIsNone(distance(db, "c"))

    def test_tournament(self):
        a = [
            station("a=b", str(i) + "≤z", rec(str(i), m))
            for i, m in enumerate(
                ["cases", "induction", "composition", "direct", "rewrite"]
            )
        ]
        self.assertEqual(len(tournament(a)["duels"]), 10)
        self.assertEqual(tournament(a)["winner"], tournament(a[::-1])["winner"])
        with self.assertRaises(ValueError):
            tournament(a[:2])
        with self.assertRaises(ValueError):
            tournament(a + [a[0]])
        with self.assertRaises(ValueError):
            tournament([a[0], a[1], a[1]])


class TransferChecks(unittest.TestCase):
    def setUp(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript(SCHEMA)
        self.router = SimpleNamespace(db=db, exclusions=None)
        self.item = dict(
            id="sample",
            domain="algebra",
            state_slice="root",
            binders="(t : Tree)",
            goal="t.flip.measure = t.measure",
        )
        self.sources = ["sum_flip", "prod_flip"]
        for f, op in [("sum", "+"), ("prod", "*")]:
            for suffix, prop in [
                ("flip", f"∀ (x : Tree), x.flip.{f} = x.{f}"),
                ("join", f"∀ (x y : Tree), (join x y).{f} = x.{f} {op} y.{f}"),
                ("sym", f"∀ (x y : Nat), x {op} y = y {op} x"),
            ]:
                db.execute(
                    "insert into node(id,domain,kind,statement,method,verified,anchor_sha) values(?, 'a','Std',?,'direct',1,?)",
                    (f + "_" + suffix, prop, digest(prop)),
                )
            for target in ("join", "sym"):
                db.execute(
                    "insert into edge values(?,?,'proof')",
                    (f + "_flip", f + "_" + target),
                )

    def suggestions(self, tried=(), evidence=()):
        return transfer(
            self.router,
            self.item,
            self.sources,
            policy(self.item["id"], evidence, state_slice=self.item["state_slice"]),
            set(tried),
        )

    def test_unseen_measure(self):
        leads, patterns = self.suggestions()
        self.assertEqual(
            [s["subgoal"] for s in leads],
            [
                "∀ (x y : Tree), (join x y).measure = x.measure + y.measure",
                "∀ (x y : Tree), (join x y).measure = x.measure * y.measure",
            ],
        )
        self.assertEqual(
            patterns[0]["pattern"],
            "∀ (x y : Tree), (join x y).measure = x.measure ⟨op⟩ y.measure",
        )
        self.assertEqual(
            patterns[0]["also_check"][0]["pattern"],
            "∀ (x y : Nat), x ⟨op⟩ y = y ⟨op⟩ x",
        )
        for lead in leads + patterns:
            self.assertFalse(lead["proof_credit"] or lead["dispatch_allowed"])
        self.assertEqual(self.suggestions([leads[0]["id"]]), (leads[1:], []))
        self.item["state_slice"] = "other"
        self.assertEqual(len(self.suggestions([leads[0]["id"]])[0]), 2)

    def test_no_loose_match(self):
        for ty in [
            "∀ (x : Set), x.flip.prod = x.prod",
            "∀ (x : Tree), x.flip.prod = x.sum",
            "∀ (x : Tree), x.prod = x.flip.prod",
            "∀ (x : Tree), x.flip.prod ≠ x.prod",
            "∀ (x : Tree), x.flip.measure = x.measure",
        ]:
            self.assertIsNone(aligned_field(ty, self.item))

    def test_missing_reference_is_only_a_lookup(self):
        db = self.router.db
        db.execute(
            "insert into node(id,domain,kind,statement,method,verified,anchor_sha) values(?, 'a','Std',?,'direct',1,?)",
            (
                "lean:Finite.chain",
                "∀ {n : Nat} {a b c : Finite n}, a < b → b ≤ c → a < c",
                "f" * 64,
            ),
        )
        db.execute(
            "insert into edge values('lean:Finite.chain','lean:Size.chain','proof')"
        )
        item = dict(
            self.item, binders="(x y z : Size) (s : x < y) (u : y ≤ z)", goal="x < z"
        )

        def query(q):
            return reference_checks(self.router, q, policy("sample", []))

        answer = query(item)
        self.assertEqual([r["check"] for r in answer], ["#check Size.chain"])
        self.assertFalse(answer[0]["dispatch_allowed"] or answer[0]["proof_credit"])
        self.assertEqual(query(dict(item, goal="x ≤ z")), [])
        self.assertEqual(
            query(dict(item, binders="(x y z : Size) (s : x < y) (u : z ≤ y)")), []
        )
        self.assertEqual(query(dict(item, binders="(x y z : Size) (s : x < y)")), [])
        self.router.exclusions = {"blocked": []}
        self.assertEqual(query(item), [])
        self.router.exclusions = None
        db.execute("update edge set kind='uses' where dst='lean:Size.chain'")
        self.assertEqual(query(item), [])

    def test_proof_origin_and_masks(self):
        self.router.exclusions = {"blocked": ["prod_sym"]}
        self.assertEqual(self.suggestions()[1][0]["also_check"], [])
        self.router.exclusions = {"blocked": ["prod_join", "sum_flip"]}
        self.assertEqual(self.suggestions(), ([], []))
        self.router.exclusions = None
        self.router.db.execute("update edge set kind='mentions' where src='sum_flip'")
        self.router.db.execute("update node set verified=0 where id='prod_join'")
        self.assertEqual(self.suggestions(), ([], []))

    def test_masked_discovery(self):
        self.router.index = SimpleNamespace(same_signature=lambda _: self.sources)
        self.router.exclusions = {"blocked": []}
        state = policy("sample", [])
        winner = {"bridge": "sum_flip"}
        result = discovery(self.router, self.item, [], state, winner, None)
        self.assertEqual((len(result["lead_ids"]), len(result["contrasts"])), (2, 1))
        self.assertNotIn("measure", result["hint"])
        self.assertFalse(result["proof_credit"])
        self.router.exclusions = {"blocked": ["sum_flip", "prod_flip"]}
        self.assertFalse(
            discovery(self.router, self.item, [], state, winner, None)["lead_ids"]
        )

    def test_dependency_requires_both_ends_in_retrieval(self):
        self.router.index = SimpleNamespace(same_signature=lambda _: [])
        hits = [
            dict(id=k, statement=s, match=10)
            for k, s in self.router.db.execute(
                "select id,statement from node where id in ('sum_flip','sum_join') order by id"
            )
        ]
        state = policy("sample", [])
        winner = {"bridge": "sum_flip"}
        self.assertTrue(
            discovery(self.router, self.item, hits, state, winner, None)["lead_ids"]
        )
        # An analogue takes precedence. A different goal exercises the dependency fallback.
        item = dict(self.item, binders="(t u : Tree)", goal="t = u")

        def query(h):
            return discovery(self.router, item, h, state, winner, "t.sum = u.sum")

        self.assertEqual(query(hits)["proof_use"], ["sum_flip", "sum_join"])
        self.assertNotIn("proof_use", query(hits[:1]))
        self.assertNotIn("proof_use", query(hits[1:]))
        self.router.db.execute("update edge set kind='mentions'")
        self.assertNotIn("proof_use", query(hits))

    def test_no_foreign_veto(self):
        shared = dict(tag="LINEAR_FARKAS_BLOCKED", state_slice="root")
        a = dict(
            shared,
            scope="sample",
            evidence={"mechanisms": {"prod_join": ["linear_scalar"]}},
        )
        b = dict(
            shared,
            scope="other",
            evidence={"mechanisms": {"sum_join": ["linear_scalar"]}},
        )
        leads, patterns = self.suggestions(evidence=[a, b])
        self.assertEqual([s["sources"][0]["uses"] for s in leads], ["sum_join"])
        self.assertEqual(patterns, [])

    def test_observations(self):
        rows = [[1, 1, 0], [0, 1, 1], [1, 0, 1], [0, 0, 0]]
        self.assertEqual(observed_operation(rows)["table"], sorted(rows))
        self.assertEqual(
            observed_operation(rows + [[1, 1, 1]])["conflict_rows"], [0, 4]
        )
        self.assertEqual(
            observed_operation([[1, 0, 0], [0, 1, 1]])["reversed_pair_disagreement"],
            [0, 1],
        )
        self.assertEqual(observed_operation([[1, 1, 0]] * 256)["table"], [[1, 1, 0]])
        for bad in [
            [],
            [[1, 0]],
            [[0, 1, True]],
            [[0, 1, 1.0]],
            [[0, 0, 2**63]],
            [[0, 0, 1]] * 257,
        ]:
            with self.assertRaises(ValueError):
                observed_operation(bad)


class CommandChecks(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)

    def run_tool(self, tool, *args, success=True):
        import subprocess
        import sys

        script = (
            Path(__file__).resolve().parents[1]
            / "scripts"
            / "proof_navigation"
            / (tool + ".py")
        )
        result = subprocess.run(
            [sys.executable, "-IB", "-X", "utf8", str(script), "index.sqlite", *args],
            cwd=self.path,
            capture_output=True,
            text=True,
            encoding="utf8",
            timeout=30,
        )
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return result.stdout

    def test_source_flow(self):
        import hashlib

        def seal(data):
            # Independent canonicalization for the CLI interface.
            encoded = json.dumps(
                data, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode()
            return hashlib.sha256(encoded).hexdigest()

        self.run_tool("graph", "--empty")
        self.run_tool("graph", "--empty", success=False)
        self.run_tool("versions", "init")
        record = {"id": "sample", "domain": "logic", "statement": "a ≤ b"}
        data = {"source": "notes", "revision": "1", "records": [record]}
        file = self.path / "notes.json"
        file.write_text(json.dumps(dict(data, sha256=seal(data))), encoding="utf8")
        result = json.loads(self.run_tool("versions", "sync", "notes.json"))
        self.assertEqual(result["changed"], 1)
        self.assertTrue(
            json.loads(self.run_tool("versions", "sync", "notes.json"))["reused"]
        )
        request = {
            "id": "example",
            "domain": "functions",
            "binders": "(x : Nat)",
            "goal": "x = x",
        }
        (self.path / "request.json").write_text(json.dumps(request), encoding="utf8")
        self.run_tool("route", "request.json", "result.json", "--require-current")
        answer = read(self.path / "result.json")
        self.assertEqual([row["statement"] for row in answer["context"]], ["a ≤ b"])
        self.assertFalse(answer["proof_credit"] or answer["dispatch_allowed"])
        self.assertEqual(answer["context"][0]["verified"], 0)
        self.assertEqual(answer["current_memory"]["token"], result["token"])
        source = json.loads(
            self.run_tool("versions", "source", "manifest:notes", "--at", "1")
        )
        self.assertEqual(source["payload"]["records"], [record])
        data["records"] = []
        data["revision"] = "2"
        file.write_text(json.dumps(dict(data, sha256="0" * 64)), encoding="utf8")
        self.run_tool("versions", "sync", "notes.json", success=False)
        self.assertEqual(json.loads(self.run_tool("versions", "head"))["edition"], 1)
        file.write_text(json.dumps(dict(data, sha256=seal(data))), encoding="utf8")
        self.run_tool(
            "route", "request.json", "empty.json", "--source-manifest", "notes.json"
        )
        refreshed = read(self.path / "empty.json")
        self.assertEqual(refreshed["context"], [])
        self.assertEqual(refreshed["current_memory"]["edition"], 2)
        event = json.loads(self.run_tool("versions", "source", "manifest:notes"))
        self.assertEqual(
            refreshed["current_memory"]["source_receipt"], event["receipt"]
        )
        self.run_tool(
            "route",
            "request.json",
            "missing.json",
            "--source-manifest",
            "gone.json",
            success=False,
        )
        self.assertFalse((self.path / "missing.json").exists())
        key = "manifest:notes:" + seal(["notes", "sample"])
        self.assertEqual(
            json.loads(self.run_tool("versions", "current", key))["status"], "deleted"
        )
        self.assertEqual(
            json.loads(self.run_tool("versions", "history", key))[1]["record"][
                "statement"
            ],
            "a ≤ b",
        )

    def test_export_is_separate_and_does_not_overwrite(self):
        row = dict(
            id="Nat.fixture",
            type="∀ n : Nat, n = n",
            shape="mock",
            method="direct",
            deps=[],
            axioms=["unexpected"],
        )
        exported = self.path / "fixture.jsonl"
        exported.write_text(json.dumps(row), encoding="utf8")
        self.run_tool("graph", "--export", "fixture.jsonl", success=False)
        db = self.path / "index.sqlite"
        self.assertFalse(db.exists())
        row["axioms"] = []
        exported.write_text(json.dumps(row), encoding="utf8")
        self.run_tool("graph", "--export", "fixture.jsonl")
        saved = db.read_bytes()
        self.run_tool("graph", "--export", "fixture.jsonl", success=False)
        self.assertEqual(saved, db.read_bytes())

    def test_catalogue_cannot_create_proof_edges(self):
        import hashlib

        root = self.path / "library" / "catalogue"
        root.mkdir(parents=True)
        package = self.path / "external" / "packages" / "pi-base"
        package.mkdir(parents=True)

        def write(path, data):
            raw = json.dumps(data).encode()
            path.write_bytes(raw)
            return hashlib.sha256(raw).hexdigest()

        tags = write(
            root / "demo.jsonl", {"id": "sample", "kind": "claim", "areas": ["logic"]}
        )
        write(root / "OVERVIEW.json", {"collections": {"demo": {"no_area": 0}}})
        group = {"name": "demo", "store": "repo", "entries": 1, "sha256": tags}
        write(root / "COLLECTIONS.json", {"collections": [group]})
        source = package / "part.jsonl"
        content = {
            "id": "sample",
            "statement": {"text": "a ≤ b"},
            "relations": [{"to": "lean:Nat.fixture", "type": "proof"}],
        }
        part = {"name": source.name, "lines": 1, "sha256": write(source, content)}
        spec = {"name": "pi-base", "records": 1, "files": [part]}
        write(root / "PACKAGES.json", {"packages": [spec]})
        write(source, dict(content, statement={"text": "x = y"}))
        self.run_tool("graph", "--catalogue", ".", success=False)
        self.assertFalse((self.path / "index.sqlite").exists())
        write(source, content)
        self.run_tool("graph", "--catalogue", ".")
        self.run_tool("versions", "init")
        row = json.loads(self.run_tool("versions", "current", "sample"))
        self.assertEqual(row["record"]["verified"], 0)
        self.assertEqual(row["record"]["statement"], "a ≤ b")
        db = sqlite3.connect(self.path / "index.sqlite")
        self.addCleanup(db.close)
        self.assertEqual(
            db.execute("SELECT kind FROM edge").fetchall(), [("catalogue:proof",)]
        )
