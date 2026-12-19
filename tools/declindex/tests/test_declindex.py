"""Unit tests (no Lean needed): schema rules, static parser, loader, folding and export.

Run from tools/declindex:  python -m unittest discover -s tests
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from declindex import axcheck, check, commands, export, loader, queries, schema, static_lean  # noqa: E402

FIX = HERE / "fixtures"
DUMP = FIX / "mini_dump.jsonl"


def node(conn, decl_id, repo="mini"):
    cur = conn.execute("SELECT * FROM nodes WHERE repo=? AND decl_id=?", (repo, decl_id))
    row = cur.fetchone()
    return dict(zip([c[0] for c in cur.description], row)) if row else None


class SchemaRules(unittest.TestCase):
    def test_native_axiom_rules_cover_both_namings(self):
        self.assertTrue(schema.uses_native_decide(["Lean.ofReduceBool"]))
        self.assertTrue(schema.uses_native_decide(["Lean.trustCompiler", "propext"]))
        self.assertTrue(schema.uses_native_decide(["Foo.bar._native.native_decide.ax_1"]))
        self.assertTrue(schema.uses_native_decide(["Foo._native.bv_decide.ax_2"]))
        self.assertEqual(schema.native_tactic(["Foo._native.bv_decide.ax_2"]), "bv_decide")
        self.assertEqual(schema.native_tactic(["Lean.ofReduceBool"]), "legacy")
        self.assertFalse(schema.uses_native_decide(["propext", "Classical.choice", "Quot.sound"]))
        self.assertFalse(schema.uses_native_decide(["Foo.native_decide_helper"]))

    def test_sorry_and_decide_rules(self):
        self.assertTrue(schema.uses_sorry(["sorryAx"]))
        self.assertFalse(schema.uses_sorry(["propext"]))
        self.assertTrue(schema.uses_decide(["Eq.refl", "of_decide_eq_true"]))
        self.assertTrue(schema.uses_decide(["Decidable.decide"]))
        self.assertFalse(schema.uses_decide(["Nat.decEq"]))

    def test_private_names(self):
        self.assertEqual(schema.private_user_name("_private.Mini.Basic.0.Mini.hidden"), "Mini.hidden")
        self.assertEqual(schema.private_user_name("Mini.double"), "Mini.double")

    def test_auxiliary_parent(self):
        ind = frozenset({"Mini.Color"})
        self.assertEqual(schema.aux_parent("Mini.double_two._proof_1"), "Mini.double_two")
        self.assertEqual(schema.aux_parent("Mini.Color.next.match_1"), "Mini.Color.next")
        self.assertEqual(schema.aux_parent("Mini.f.eq_2"), "Mini.f")
        self.assertEqual(schema.aux_parent("Mini.f._sunfold"), "Mini.f")
        self.assertEqual(schema.aux_parent("Mini.Color.casesOn", ind), "Mini.Color")
        self.assertEqual(schema.aux_parent("Mini.Color.noConfusionType", ind), "Mini.Color")
        self.assertIsNone(schema.aux_parent("Mini.Color.casesOn"))      # not known to be an inductive helper
        self.assertIsNone(schema.aux_parent("Mini.Color.red", ind))
        self.assertIsNone(schema.aux_parent("Mini.double"))
        # found on a large real dump: nested matches, constructor helpers, inductive `ctorIdx` helpers
        self.assertEqual(schema.aux_parent("_private.Mini.Basic.0.Mini.g.match_1_1"), "_private.Mini.Basic.0.Mini.g")
        self.assertEqual(schema.aux_parent("Mini.f.match_2_3"), "Mini.f")
        self.assertIsNone(schema.aux_parent("Mini.f.match_a_1"))
        self.assertEqual(schema.aux_parent("Mini.Color.ctorIdx", ind), "Mini.Color")
        self.assertEqual(schema.aux_parent("Mini.Color.ctorElim", ind), "Mini.Color")
        ctors = frozenset({"Mini.T.mk"})
        self.assertEqual(schema.aux_parent("Mini.T.mk.noConfusion", ind, ctors), "Mini.T.mk")
        self.assertEqual(schema.aux_parent("Mini.T.mk.injEq", ind, ctors), "Mini.T.mk")
        self.assertEqual(schema.aux_parent("Mini.T.mk.elim", ind, ctors), "Mini.T.mk")
        self.assertIsNone(schema.aux_parent("Mini.T.mk.elim", ind))     # not known to be a constructor helper
        self.assertIsNone(schema.aux_parent("Mini.T.mk.value", ind, ctors))
        self.assertEqual(schema.aux_parent("Mini.Color.brecOn.eq", ind), "Mini.Color")
        self.assertEqual(schema.aux_parent("Mini.Color.ofNat_ctorIdx", ind), "Mini.Color")
        self.assertEqual(schema.aux_parent("Mini.f.hcongr_8"), "Mini.f")
        self.assertEqual(schema.aux_parent("_private.Mini.Basic.0.Mini.g.match_1"), "_private.Mini.Basic.0.Mini.g")


class StaticParser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = static_lean.parse_tree(FIX / "mini", "mini")
        cls.by = {r["name"]: r for r in cls.records if r["record"] == "decl"}
        cls.footer = cls.records[-1]

    def test_comments_and_strings_are_removed(self):
        text = 'def a := "decide sorry" /- sorry /- nested -/ native_decide -/ -- sorry\ndef b := 1\n'
        clean = static_lean.strip_comments(text)
        self.assertNotIn("sorry", clean)
        self.assertNotIn("native_decide", clean)
        self.assertEqual(clean.count("\n"), text.count("\n"))

    def test_declared_names_and_kinds(self):
        by = self.by
        self.assertEqual(by["Mini.open_claim"]["kind"], "axiom")
        self.assertEqual(by["Mini.double"]["kind"], "def")
        self.assertEqual(by["Mini.double_two"]["kind"], "theorem")
        self.assertEqual(by["Mini.Color"]["kind"], "inductive")
        self.assertEqual(by["Mini.Color.red"]["kind"], "constructor")
        self.assertEqual(by["Mini.Color.green"]["kind"], "constructor")
        self.assertEqual(by["Mini.Pair"]["kind"], "inductive")
        self.assertEqual(by["Mini.Pair.mk"]["kind"], "constructor")
        self.assertEqual(by["Facts.next_next"]["module"], "Mini.Facts")
        self.assertIn("Facts.evenQ", by)
        self.assertIn("Facts.oddQ", by)

    def test_private_names_use_the_kernel_shape(self):
        hidden = "_private.Mini.Basic.0.Mini.hidden_helper"
        self.assertIn(hidden, self.by)
        self.assertTrue(self.by[hidden]["is_private"])
        self.assertIn(hidden, self.by["Mini.uses_hidden"]["proof_refs"])

    def test_flags_from_code_only(self):
        by = self.by
        self.assertFalse(by["Mini.double"]["uses_decide"])
        self.assertTrue(by["Mini.double_two"]["uses_decide"])
        self.assertTrue(by["Mini.double_two_kernel"]["uses_decide"])
        self.assertTrue(by["Mini.bad_native"]["uses_native_decide"])
        self.assertEqual(by["Mini.bad_native"]["native_tactic"], "native_decide")
        self.assertTrue(by["Mini.skipped_proof"]["uses_sorry"])
        self.assertIn("sorryAx", by["Mini.skipped_proof"]["axioms"])
        self.assertFalse(by["Mini.double_two"]["uses_sorry"])      # word only appears inside a comment
        self.assertFalse(by["Mini.double_two"]["uses_native_decide"])

    def test_axiom_closure_is_over_resolved_references(self):
        self.assertEqual(self.by["Mini.uses_axiom"]["axioms"], ["Mini.open_claim"])
        self.assertEqual(self.by["Mini.double"]["axioms"], [])

    def test_resolution_uses_namespace_and_open(self):
        by = self.by
        self.assertNotIn("Mini.Color.next", by["Facts.next_next"]["type_refs"])   # field notation on a local is not resolved
        self.assertIn("Mini.Color", by["Facts.next_eq"]["type_refs"])
        self.assertIn("Mini.double_two", by["Facts.double_chain"]["proof_refs"])
        self.assertIn("Mini.double", by["Facts.double_chain"]["type_refs"])
        self.assertIn("Facts.oddQ", by["Facts.evenQ"]["proof_refs"])
        self.assertIn("Facts.evenQ", by["Facts.oddQ"]["proof_refs"])

    def test_edges_are_split_into_signature_and_body(self):
        two = self.by["Mini.double_two"]
        self.assertIn("Mini.double", two["type_refs"])
        self.assertNotIn("Mini.double", two["proof_refs"])

    def test_footer_lists_what_is_not_resolved(self):
        self.assertEqual(self.footer["anonymous_instances_skipped"], 1)
        self.assertGreaterEqual(self.footer["variable_commands_not_applied"], 0)
        self.assertGreater(self.footer["tokens_not_resolved_in_tree"], 0)
        self.assertEqual(self.footer["decl_count"], len(self.by))
        self.assertEqual(self.records[0]["fidelity"], "static")

    def test_imports_recorded(self):
        mods = {r["module"]: r["imports"] for r in self.records if r["record"] == "module"}
        self.assertEqual(mods["Mini.Facts"], ["Mini.Basic"])


class Queries(unittest.TestCase):
    def setUp(self):
        self.conn = loader.connect(":memory:")
        loader.load_dump(self.conn, DUMP)

    def test_reverse_cone_follows_chains_and_folds_helpers(self):
        cone = queries.reverse_cone(self.conn, "mini", "Mini.double")
        self.assertIn("Facts.double_chain", cone["members"])
        self.assertIn("Mini.double_two", cone["members"])                  # directly, and through its folded helper
        self.assertNotIn("Mini.double_two._proof_1", cone["members"])
        self.assertNotIn("Mini.double", cone["members"])
        self.assertEqual(cone["modules"], 2)
        deeper = queries.reverse_cone(self.conn, "mini", "Mini.double_two")
        self.assertEqual(deeper["members"], {"Facts.double_chain"})

    def test_find_decls_by_short_name(self):
        self.assertEqual(queries.find_decls(self.conn, "mini", "double"), ["Mini.double"])
        self.assertEqual(queries.find_decls(self.conn, "mini", "Mini.double"), ["Mini.double"])

    def test_nearest_label_distance_ties_and_unreachable(self):
        adj = {"A": {"B"}, "B": {"A", "C", "D"}, "C": {"B"}, "D": {"B"}, "X": set()}
        got = queries.nearest_label(adj, {"A": "one", "C": "one", "D": "two"}, ["B", "X"])
        self.assertEqual(got["B"], (None, 1, True))                        # one and two both at distance 1
        self.assertEqual(got["X"], (None, None, False))
        got = queries.nearest_label(adj, {"A": "one"}, ["D"])
        self.assertEqual(got["D"], ("one", 2, False))




class QueryCommands(unittest.TestCase):
    def _kernel(self):
        conn = loader.connect(":memory:")
        loader.load_dump(conn, DUMP)
        return commands.Ctx(conn, "mini")

    def _static(self):
        conn = loader.connect(":memory:")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.jsonl"
            static_lean.write_jsonl(static_lean.parse_tree(FIX / "mini", "mini"), path)
            loader.load_static(conn, path)
        return commands.Ctx(conn, "mini")

    def test_every_answer_carries_the_fidelity(self):
        k, s = self._kernel(), self._static()
        for ctx, fid, word in ((k, "kernel_olean", "compiled declarations"), (s, "static", "name matches")):
            res = commands.reverse_cone(ctx, "double")
            self.assertEqual(res["fidelity"], fid)
            self.assertIn(word, res["edge_meaning"])
            self.assertIn("names B", res["direction"])

    def test_reverse_cone_hops_depth_theorems_and_modules(self):
        ctx = self._kernel()
        res = commands.reverse_cone(ctx, "Mini.double")
        hops = {m["id"]: m["hops"] for m in res["members"]}
        self.assertEqual(hops["Mini.double_two"], 1)
        self.assertEqual(hops["Facts.double_chain"], 1)
        self.assertNotIn("Mini.double", hops)
        self.assertNotIn("Mini.double_two._proof_1", hops)                       # auxiliary constants are folded away
        deep = commands.reverse_cone(ctx, "Mini.double_two")
        self.assertEqual({m["id"] for m in deep["members"]}, {"Facts.double_chain"})
        self.assertEqual(commands.reverse_cone(ctx, "Mini.double", depth=0)["count"], 0)
        thm = commands.reverse_cone(ctx, "Mini.double", theorems_only=True)
        self.assertTrue(all(m["kind"] == "theorem" for m in thm["members"]))
        grouped = commands.reverse_cone(ctx, "Mini.double", by_module=True)
        self.assertIn("Mini.Basic", grouped["by_module"])
        with self.assertRaises(commands.QueryError):
            commands.reverse_cone(ctx, "no_such_name")

    def test_ambiguous_short_name_lists_candidates(self):
        ctx = self._kernel()
        ctx.nodes["Other.double"] = dict(ctx.nodes["Mini.double"], decl_id="Other.double")
        try:
            ctx.resolve("double")
        except commands.QueryError as e:
            self.assertIn("candidates", e.extra)
        else:
            self.fail("expected an ambiguity or a miss")

    def test_boundary_cut_directed_path_and_frontiers(self):
        ctx = self._kernel()
        res = commands.boundary_cut(ctx, "Facts.double_chain", "Mini.double")
        self.assertTrue(res["a_names_b"]["path_exists"])
        self.assertEqual(res["a_names_b"]["shortest_path"], ["Facts.double_chain", "Mini.double"])
        self.assertFalse(res["b_names_a"]["path_exists"])
        self.assertNotIn("frontier_of_a_cone_nearest_b", res)                    # a path exists: no frontier needed
        res = commands.boundary_cut(ctx, "Mini.uses_axiom", "Facts.next_next")
        self.assertFalse(res["a_names_b"]["path_exists"] or res["b_names_a"]["path_exists"])
        self.assertIn("frontier_of_a_cone_nearest_b", res)
        self.assertIn("frontier_of_b_cone_nearest_a", res)
        both = commands.boundary_cut(ctx, "Mini.double", "Mini.double_two")
        self.assertIn("Facts.double_chain", both["names_both"]["declarations"])  # names both ends

    def test_boundary_cut_accepts_a_module_on_either_side(self):
        ctx = self._kernel()
        res = commands.boundary_cut(ctx, "Mini.Facts", "Mini.Basic")
        self.assertEqual(res["a"]["kind"], "module")
        self.assertTrue(res["a_names_b"]["path_exists"])
        self.assertFalse(res["b_names_a"]["path_exists"])

    def test_axiom_trace_witness_flags_and_outside_paths(self):
        ctx = self._kernel()
        res = commands.axiom_trace(ctx, "Mini.uses_axiom")
        self.assertEqual([a["axiom"] for a in res["axioms"]], ["Mini.open_claim"])
        self.assertEqual(res["axioms"][0]["witness_path"], ["Mini.uses_axiom", "Mini.open_claim"])
        nat = commands.axiom_trace(ctx, "Mini.bad_native")
        self.assertTrue(nat["uses_native_decide"] and nat["native_tactic"] == "native_decide")
        legacy = commands.axiom_trace(ctx, "Mini.legacy_native")
        self.assertEqual(legacy["axioms"][0]["axiom"], "Lean.ofReduceBool")
        self.assertTrue(legacy["uses_native_decide"])
        self.assertTrue(commands.axiom_trace(ctx, "Mini.skipped_proof")["uses_sorry"])
        two = commands.axiom_trace(ctx, "Mini.double_two")
        self.assertTrue(two["uses_decide"])                                       # from the folded proof helper
        self.assertEqual(two["axioms"], [])
        self.assertTrue(two["available"])

    def test_axiom_trace_refuses_at_static_fidelity(self):
        ctx = self._static()
        with self.assertRaises(commands.QueryError) as cm:
            commands.axiom_trace(ctx, "Mini.uses_axiom")
        self.assertIn("not available at static fidelity", str(cm.exception))
        self.assertIs(cm.exception.extra["available"], False)

    def test_cli_exit_codes_and_json_shape(self):
        import contextlib, io
        from declindex import __main__ as cli
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "s.sqlite"
            conn = loader.connect(db)
            path = Path(tmp) / "s.jsonl"
            static_lean.write_jsonl(static_lean.parse_tree(FIX / "mini", "mini"), path)
            loader.load_static(conn, path)
            conn.commit(); conn.close()

            def run(*argv):
                buf = io.BytesIO()
                real = sys.stdout
                wrapper = io.TextIOWrapper(buf, encoding="utf-8")
                sys.stdout = wrapper
                try:
                    code = cli.main(list(argv))
                    wrapper.flush()
                    data = buf.getvalue().decode("utf-8")
                finally:
                    sys.stdout = real
                    wrapper.detach()
                return code, data

            code, out = run("axiom-trace", str(db), "Mini.uses_axiom")
            self.assertEqual(code, 3)
            self.assertIn("not available at static fidelity", json.loads(out)["error"])
            code, out = run("reverse-cone", str(db), "Mini.double", "--md")
            self.assertEqual(code, 0)
            self.assertIn("fidelity **static**", out)
            code, out = run("reverse-cone", str(db), "Mini.double")
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["fidelity"], "static")
            code, out = run("reverse-cone", str(db), "nope")
            self.assertEqual(code, 2)

    def test_type_skeleton_static_approximation(self):
        ctx = self._static()
        res = commands.type_skeleton(ctx, "Facts.next_next")
        self.assertEqual(res["form"], "source_token_approximation")
        self.assertIn("_b0", res["skeleton"])
        self.assertNotIn(" c ", " %s " % res["skeleton"])                          # the bound name is erased
        self.assertIn("<L0>", res["skeleton"])                                     # Color is a declaration in the tree
        self.assertIn("search hint, not evidence", res["warning"])
        self.assertIn("token-level approximation", res["how"])

    def test_type_skeleton_kernel_erases_binders_and_keeps_library_names(self):
        ctx = self._kernel()
        ctx.conn.execute("UPDATE nodes SET type_sig='∀ (n : Nat), Eq Nat (Mini.double n) n' WHERE decl_id='Mini.double_two'")
        ctx.nodes["Mini.double_two"]["type_sig"] = "∀ (n : Nat), Eq Nat (Mini.double n) n"
        res = commands.type_skeleton(ctx, "Mini.double_two")
        self.assertEqual(res["form"], "kernel_expr_text")
        self.assertEqual(res["skeleton"], "∀ ( _b0 : Nat ) , Eq Nat ( <L0> _b0 ) _b0")
        # the same statement with other names and another local constant gives the same skeleton
        ctx.nodes["Mini.double_chain"] = ctx.nodes.get("Mini.double_chain", ctx.nodes["Facts.double_chain"])
        ctx.nodes["Facts.double_chain"]["type_sig"] = "∀ (k : Nat), Eq Nat (Mini.double k) k"
        again = commands.type_skeleton(ctx, "Facts.double_chain")
        self.assertEqual(again["skeleton_sha256"], res["skeleton_sha256"])

    def test_truncated_statement_is_flagged_and_not_searched(self):
        ctx = self._kernel()
        n = ctx.nodes["Mini.double_two"]
        n["type_sig"] = "forall ( n : Nat ) , Eq Nat ( Mini.double n"
        n["type_sig_len"] = 400
        res = commands.type_skeleton(ctx, "Mini.double_two")
        self.assertTrue(res["statement_truncated_by_dumper"])
        self.assertIn("TRUNCATED", res["warning"])
        found = commands.find_skeleton(ctx, "Mini.double_two", [("other", self._kernel())])
        self.assertTrue(found["truncated"])
        self.assertEqual(found["matches"], 0)
        other = self._kernel()
        other.nodes["Mini.double_two"]["type_sig"] = "x"
        other.nodes["Mini.double_two"]["type_sig_len"] = 999
        ok = self._kernel()
        ok.nodes["Mini.double_two"]["type_sig"] = "Eq Nat 1 1"
        res = commands.find_skeleton(ok, "Mini.double_two", [("o", other)])
        self.assertGreaterEqual(res["skipped_truncated"], 1)

    def test_find_skeleton_across_indexes_and_a_miss(self):
        a, b = self._kernel(), self._kernel()
        for ctx in (a, b):
            ctx.nodes["Mini.double_two"]["type_sig"] = "∀ (n : Nat), Eq Nat (Mini.double n) n"
        res = commands.find_skeleton(a, "Mini.double_two", [("other", b)])
        self.assertGreaterEqual(res["matches"], 1)
        self.assertTrue(any(f["decl"] == "Mini.double_two" for f in res["found"]))
        self.assertIn("not evidence", res["warning"])
        b.nodes["Mini.double_two"]["type_sig"] = "∀ (n : Nat), Eq Nat n n"
        self.assertFalse(any(f["decl"] == "Mini.double_two" for f in commands.find_skeleton(a, "Mini.double_two", [("other", b)])["found"]))


class OverlayAndChecklist(unittest.TestCase):
    def _loaded(self):
        conn = loader.connect(":memory:")
        loader.load_dump(conn, DUMP)
        # A real dump also has a row for the per-use axiom constant that native_decide creates; the hand-written fixture
        # does not, so a placeholder row (not counted as a kernel row) stands in for it. Without it item b rightly fails.
        conn.execute("INSERT INTO nodes (repo, decl_id, display_name, module, kind, fidelity, axioms_complete, is_auxiliary)"
                     " VALUES ('mini','Mini.bad_native._native.native_decide.ax_1','x','Mini.Basic','axiom','static',0,1)")
        return conn

    def test_a_missing_native_axiom_row_is_what_item_b_catches(self):
        conn = loader.connect(":memory:")
        loader.load_dump(conn, DUMP)
        text, _ = check.run(conn, "mini", prefixes=["Mini"])
        self.assertIn("dangling targets: 1", text)
        self.assertIn("native_decide.ax_1", text)

    def _overlay(self, rows):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "o.jsonl"
        path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        return path

    def test_refuted_replaces_open_names_its_theorem_and_notes_keep_status(self):
        conn = self._loaded()
        conn.execute("UPDATE nodes SET status='open', status_source='table' WHERE decl_id='Mini.open_claim'")
        path = self._overlay([{"kind": "refuted", "decl_id": "Mini.open_claim", "refuted_by": "Mini.double_two"},
                              {"kind": "note", "decl_id": "Mini.double", "note": "only an instance is refuted", "refuted_by": "Mini.double_two"}])
        out = loader.load_overlay(conn, "mini", path)
        self.assertEqual(out["replaced_open_status"], ["Mini.open_claim"])
        self.assertEqual(node(conn, "Mini.open_claim")["status"], "refuted")
        self.assertEqual(node(conn, "Mini.open_claim")["status_source"], "refuted by theorem Mini.double_two")
        self.assertIsNone(node(conn, "Mini.double")["status"])                       # a note never sets a status

    def test_overlay_refuses_a_refuter_that_is_not_a_theorem_or_an_unknown_name(self):
        conn = self._loaded()
        with self.assertRaises(loader.LoadError):
            loader.load_overlay(conn, "mini", self._overlay([{"kind": "refuted", "decl_id": "Mini.open_claim", "refuted_by": "Mini.double"}]))
        with self.assertRaises(loader.LoadError):
            loader.load_overlay(conn, "mini", self._overlay([{"kind": "refuted", "decl_id": "Mini.nope", "refuted_by": "Mini.double_two"}]))
        with self.assertRaises(loader.LoadError):
            loader.load_overlay(conn, "mini", self._overlay([{"kind": "refuted", "decl_id": "Mini.open_claim"}]))

    def _states(self, conn, **kw):
        text, code = check.run(conn, "mini", **kw)
        states = dict(re.findall(r"^\| ([a-f]) \| [^|]+ \| ([A-Z/ ]+) \|$", text, re.M))
        return text, code, states

    def test_clean_kernel_index_passes_what_it_can_and_says_what_it_did_not_run(self):
        text, code, st = self._states(self._loaded(), prefixes=["Mini"])
        self.assertEqual((st["a"], st["b"], st["c"], st["d"], st["f"]), ("PASS", "PASS", "NOT RUN", "NOT RUN", "NOT RUN"))
        self.assertEqual(code, 0)
        for name in ("sorryAx", "Lean.ofReduceBool", "Lean.trustCompiler", "Mini.bad_native._native.native_decide.ax_1", "Mini.open_claim"):
            self.assertIn("`%s`" % name, text)                                       # explicit rows and non-standard axioms are named
        self.assertIn("Result: 0 failed", text)

    def test_item_a_fails_on_a_theorem_without_value_or_a_missing_row(self):
        conn = self._loaded()
        conn.execute("UPDATE nodes SET has_value=0 WHERE decl_id='Mini.double_two'")
        _, code, st = self._states(conn, prefixes=["Mini"])
        self.assertEqual((st["a"], code), ("FAIL", 1))
        conn = self._loaded()
        conn.execute("DELETE FROM nodes WHERE decl_id='Facts.double_chain'")
        _, code, st = self._states(conn, prefixes=["Mini"])
        self.assertEqual(st["a"], "FAIL")

    def test_item_b_fails_on_an_in_repo_target_that_is_not_a_node(self):
        conn = self._loaded()
        conn.execute("INSERT INTO edges VALUES ('mini','Mini.double_two','decl','Mini.ghost','decl','proof_ref',0,'kernel_olean',NULL)")
        text, code, st = self._states(conn, prefixes=["Mini"])
        self.assertEqual((st["b"], code), ("FAIL", 1))
        self.assertIn("Mini.ghost", text)
        _, _, st = self._states(conn, prefixes=[])
        self.assertEqual(st["b"], "NOT RUN")

    def test_item_d_compares_with_print_axioms_output(self):
        conn = self._loaded()
        probe, names = axcheck.make_probe(conn, "mini", 20)
        good = "\n".join("'%s' %s" % (n, ("does not depend on any axioms" if not json.loads(conn.execute(
            "SELECT axioms_used FROM nodes WHERE decl_id=?", (n,)).fetchone()[0]) else "depends on axioms: [%s]" % ", ".join(
            json.loads(conn.execute("SELECT axioms_used FROM nodes WHERE decl_id=?", (n,)).fetchone()[0])))) for n, _ in names)
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        f = Path(tmp.name) / "out.txt"; f.write_text(good, encoding="utf-8")
        _, _, st = self._states(conn, prefixes=["Mini"], axcheck_output=str(f))
        self.assertEqual(st["d"], "PASS" if len(names) >= 20 else "FAIL")            # the fixture has fewer than 20 declarations
        f.write_text(good.replace("does not depend on any axioms", "depends on axioms: [propext]", 1), encoding="utf-8")
        _, code, st = self._states(conn, prefixes=["Mini"], axcheck_output=str(f))
        self.assertEqual((st["d"], code), ("FAIL", 1))

    def test_item_e_fails_when_a_refuted_statement_is_still_open(self):
        conn = self._loaded()
        conn.execute("UPDATE nodes SET status='open' WHERE decl_id='Mini.open_claim'")
        _, code, st = self._states(conn, prefixes=["Mini"], refuted_ids=["Mini.open_claim"])
        self.assertEqual((st["e"], code), ("FAIL", 1))
        conn.execute("UPDATE nodes SET status='refuted' WHERE decl_id='Mini.open_claim'")
        _, _, st = self._states(conn, prefixes=["Mini"], refuted_ids=["Mini.open_claim"])
        self.assertEqual(st["e"], "PASS")

    def _edges_file(self, doc):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "edges.json"
        path.write_text(json.dumps(doc), encoding="utf-8")
        return check.load_edges(path)

    def test_item_c_is_not_run_without_an_edge_list(self):
        _, code, st = self._states(self._loaded(), prefixes=["Mini"])
        self.assertEqual((st["c"], code), ("NOT RUN", 0))

    def test_item_c_passes_when_every_required_edge_is_present(self):
        edges = self._edges_file({"namespace": "Mini.", "edges": [{"source": "uses_axiom", "targets": ["open_claim"]}]})
        text, code, st = self._states(self._loaded(), prefixes=["Mini"], edges=edges)
        self.assertEqual((st["c"], code), ("PASS", 0))
        self.assertIn("present uses_axiom -> open_claim", text)

    def test_item_c_reports_a_missing_edge_and_a_missing_source(self):
        edges = self._edges_file({"namespace": "Mini.", "edges": [{"source": "double_two", "targets": ["open_claim"]}]})
        text, code, st = self._states(self._loaded(), prefixes=["Mini"], edges=edges)
        self.assertEqual((st["c"], code), ("FAIL", 1))
        self.assertIn("MISSING double_two -> open_claim", text)
        edges = self._edges_file({"namespace": "Mini.", "edges": [{"source": "no_such_declaration", "targets": ["open_claim"]}]})
        text, code, st = self._states(self._loaded(), prefixes=["Mini"], edges=edges)
        self.assertEqual((st["c"], code), ("FAIL", 1))
        self.assertIn("source declaration missing", text)

    def test_the_edge_list_must_name_sources_and_targets(self):
        with self.assertRaises(ValueError):
            self._edges_file({"edges": [{"source": "a", "targets": []}]})
        with self.assertRaises(ValueError):
            self._edges_file({"edges": [{"targets": ["a"]}]})

    def test_item_f_module_system_source_form_and_bodies(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        good = "module\n\npublic import Mini.Basic\nimport all Mini.Facts\n\n@[expose] public section\nend\n"
        Path(tmp.name, "A.lean").write_text(good, encoding="utf-8")
        text, code, st = self._states(self._loaded(), prefixes=["Mini"], source_root=tmp.name)
        self.assertEqual(st["f"], "PASS")
        self.assertIn("`import all`", text)
        Path(tmp.name, "B.lean").write_text("import Mini.Basic\n\ntheorem x : True := trivial\n", encoding="utf-8")
        _, code, st = self._states(self._loaded(), prefixes=["Mini"], source_root=tmp.name)
        self.assertEqual((st["f"], code), ("FAIL", 1))
        conn = self._loaded()
        conn.execute("UPDATE nodes SET has_value=0 WHERE module='Mini.Basic' AND kind='theorem'")
        _, _, st = self._states(conn, prefixes=["Mini"], source_root=tmp.name)
        self.assertEqual(st["f"], "FAIL")


class StaticRelativeOpen(unittest.TestCase):
    """`open X` inside `namespace A.B` names A.X or A.B.X; module-system files use this form."""

    def _tree(self):
        tree = static_lean.Tree("rel")
        tree.add_source("R.Prize", "namespace R.Prize\ndef Problem2 : Prop := True\ndef blackCount (n : Nat) : Nat := n\nend R.Prize\n")
        tree.add_source("R.Jen", "namespace R.Jen\ndef cell : Nat := 0\ndef rule : Nat := 1\nend R.Jen\n")
        tree.add_source("R.Diag", "namespace R.Diag\ndef diag : Nat := 0\nend R.Diag\n")
        tree.add_source("R.Energy", "namespace R\nnamespace Energy\n\nopen Prize\n\n"
                        "theorem problem2_of_source_energy (h : True) : Problem2 := trivial\n"
                        "theorem problem2_of_total_energy (h : True) : Problem2 :=\n  problem2_of_source_energy h\nend Energy\nend R\n")
        tree.add_source("R.Bridge", "namespace R\nnamespace Bridge\nopen Jen\nopen Jen Prize Diag open Jen\n"
                        "theorem problem2_iff_x : Problem2 ↔ True := sorry\nend Bridge\nend R\n")
        tree.add_source("R.Growth", "namespace R.Growth\nopen Jen Prize\n"
                        "theorem log_le_blackCount (j N : Nat) : j + 1 ≤ blackCount N := sorry\nend R.Growth\n")
        tree.add_source("R.CenterRuns", "namespace R.CenterRuns\nopen R\nopen Jen Prize Diag\n"
                        "theorem blackCount_pow_two : ∀ m, m + 1 ≤ blackCount (2 ^ m) := sorry\nend R.CenterRuns\n")
        tree.add_source("R.Sel", "namespace R.Sel\nopen Prize (blackCount)\ntheorem uses_cell : cell = 0 := sorry\nend R.Sel\n")
        tree.add_source("R.NoOpen", "namespace R.NoOpen\ntheorem not_opened : Problem2 := sorry\nend R.NoOpen\n")
        return {r["name"]: r for r in tree.finish() if r["record"] == "decl"}

    def test_the_five_failing_shapes_now_resolve(self):
        rows = self._tree()
        refs = lambda n: set(rows[n]["type_refs"]) | set(rows[n]["proof_refs"])
        self.assertIn("R.Prize.Problem2", refs("R.Energy.problem2_of_source_energy"))
        self.assertIn("R.Prize.Problem2", refs("R.Energy.problem2_of_total_energy"))
        self.assertIn("R.Energy.problem2_of_source_energy", refs("R.Energy.problem2_of_total_energy"))
        self.assertIn("R.Prize.Problem2", refs("R.Bridge.problem2_iff_x"))                     # several namespaces, `open` twice on one line
        self.assertIn("R.Prize.blackCount", refs("R.Growth.log_le_blackCount"))
        self.assertIn("R.Prize.blackCount", refs("R.CenterRuns.blackCount_pow_two"))           # open R, then open Prize relative to R

    def test_own_namespace_beats_an_opened_one_including_private_names(self):
        tree = static_lean.Tree("prio")
        tree.add_source("R.Jen", "namespace R.Jen\ndef strip : Nat := 0\nend R.Jen\n")
        tree.add_source("R.User", "namespace R.User\nopen Jen\nprivate def strip : Nat := 1\ntheorem t : strip = 1 := rfl\nend R.User\n")
        rows = {r["name"]: r for r in tree.finish() if r["record"] == "decl"}
        self.assertEqual(rows["R.User.t"]["type_refs"], ["_private.R.User.0.R.User.strip"])

    def test_not_opened_names_stay_unresolved(self):
        rows = self._tree()
        self.assertEqual(rows["R.NoOpen.not_opened"]["type_refs"], [])
        self.assertNotIn("R.Jen.cell", rows["R.Sel.uses_cell"]["type_refs"])                  # only Prize was opened there

    def test_absolute_open_still_works_and_unknown_namespace_adds_nothing(self):
        tree = static_lean.Tree("abs")
        tree.add_source("A", "namespace X.Y\ndef f : Nat := 0\nend X.Y\n")
        tree.add_source("B", "namespace Z\nopen X.Y\nopen Nothing.Here\ntheorem t : f = 0 := rfl\nend Z\n")
        rows = {r["name"]: r for r in tree.finish() if r["record"] == "decl"}
        self.assertEqual(rows["Z.t"]["type_refs"], ["X.Y.f"])


class StaticAttributes(unittest.TestCase):
    def test_attribute_prefixed_declarations_are_read(self):
        tree = static_lean.Tree("attr")
        tree.add_source("M", "namespace A\n@[simp] theorem t1 : 1 = 1 := rfl\n"
                             "@[simp, grind =>]\nprivate theorem t2 : 1 = 1 := rfl\n"
                             "@[inline] def d1 := 1\n@[expose] public section\ntheorem t3 : 1 = 1 := rfl\nend\nend A\n")
        names = {r["name"] for r in tree.finish() if r["record"] == "decl"}
        self.assertEqual(names, {"A.t1", "_private.M.0.A.t2", "A.d1", "A.t3"})

    def test_local_scoped_and_meta_modifiers(self):
        tree = static_lean.Tree("mods")
        tree.add_source("M", "local instance inst1 : Inhabited Nat := ⟨0⟩\nscoped instance inst2 : Inhabited Nat := ⟨1⟩\n"
                             "meta def m1 : Nat := 1\nprivate meta def m2 : Nat := 2\n")
        names = {r["name"] for r in tree.finish() if r["record"] == "decl"}
        self.assertEqual(names, {"inst1", "inst2", "m1", "_private.M.0.m2"})

    def test_strip_attrs_nested_brackets(self):
        self.assertEqual(static_lean._strip_attrs("@[a [b] c] @[d] theorem x"), "theorem x")


class StaticDuplicates(unittest.TestCase):
    def test_same_name_in_two_files_keeps_the_first_and_says_so(self):
        tree = static_lean.Tree("dup")
        tree.add_source("A", "def x := 1\n")
        tree.add_source("B", "def x := 2\n")
        records = tree.finish()
        rows = [r for r in records if r["record"] == "decl"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["module"], "A")
        self.assertEqual(rows[0]["also_in_modules"], ["B"])
        self.assertEqual(records[-1]["duplicate_decl_ids_dropped"], 1)


class StaticFixtureLayout(unittest.TestCase):
    def test_module_names_follow_the_path_under_the_root(self):
        # parse_tree(root) names modules relative to root: the fixture tree is rooted at mini/, so
        # Mini/Basic.lean -> Mini.Basic and Mini/Facts.lean -> Mini.Facts.
        recs = static_lean.parse_tree(FIX / "mini", "mini")
        mods = {r["module"] for r in recs if r["record"] == "module"}
        self.assertEqual(mods, {"Mini.Basic", "Mini.Facts"})


class Loader(unittest.TestCase):
    def setUp(self):
        self.conn = loader.connect(":memory:")
        self.summary = loader.load_dump(self.conn, DUMP)

    def test_counts_and_source_record(self):
        self.assertEqual(self.summary["decls"], 25)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0], 25)
        src = self.conn.execute("SELECT fidelity, lean_version, file_sha256 FROM sources").fetchone()
        self.assertEqual(src[0], "kernel_olean")
        self.assertIn("4.35.0", src[1])
        self.assertEqual(len(src[2]), 64)

    def test_flags_come_from_kernel_facts(self):
        n = lambda d: node(self.conn, d)
        self.assertEqual(n("Mini.bad_native")["uses_native_decide"], 1)
        self.assertEqual(n("Mini.bad_native")["native_tactic"], "native_decide")
        self.assertEqual(n("Mini.legacy_native")["uses_native_decide"], 1)
        self.assertEqual(n("Mini.skipped_proof")["uses_sorry"], 1)
        self.assertEqual(n("Mini.double_two_kernel")["uses_decide"], 1)
        self.assertEqual(n("Mini.double_two_kernel")["uses_native_decide"], 0)   # decide +kernel adds no axiom
        self.assertEqual(json.loads(n("Mini.double_two_kernel")["axioms_used"]), [])
        self.assertEqual(n("Mini.uses_axiom")["uses_sorry"], 0)
        self.assertEqual(n("Mini.fast_loop")["extern_attr"], 1)
        self.assertEqual(n("Mini.double")["kind"], "def")
        self.assertEqual(n("Mini.double")["type_sig_form"], "kernel_expr")

    def test_status_is_null_until_joined(self):
        self.assertIsNone(node(self.conn, "Mini.open_claim")["status"])

    def test_status_join_keeps_sources_and_reports_unknown_ids(self):
        result = loader.load_status(self.conn, "mini", FIX / "mini_status.jsonl")
        self.assertEqual(result["status_ids_without_node"], ["Mini.not_a_decl"])
        row = node(self.conn, "Mini.open_claim")
        self.assertEqual((row["status"], row["status_source"]), ("open", "fixture-status-table"))
        self.assertEqual(node(self.conn, "Mini.double_two")["status"], "proved")
        self.assertIsNone(node(self.conn, "Mini.double")["status"])

    def test_status_rejects_unknown_values_and_missing_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "s.jsonl"
            bad.write_text('{"decl_id":"Mini.double","status":"maybe","source":"x"}\n', encoding="utf-8")
            with self.assertRaises(loader.LoadError):
                loader.load_status(self.conn, "mini", bad)
            bad.write_text('{"decl_id":"Mini.double","status":"open","source":""}\n', encoding="utf-8")
            with self.assertRaises(loader.LoadError):
                loader.load_status(self.conn, "mini", bad)

    def test_auxiliary_marking(self):
        n = lambda d: node(self.conn, d)
        self.assertEqual((n("Mini.double_two._proof_1")["is_auxiliary"], n("Mini.double_two._proof_1")["aux_parent"]), (1, "Mini.double_two"))
        self.assertEqual(n("Mini.Color.casesOn")["aux_parent"], "Mini.Color")
        self.assertEqual(n("Mini.Color.rec")["aux_parent"], "Mini.Color")
        self.assertEqual(n("Mini.Color.next.match_1")["aux_parent"], "Mini.Color.next")
        self.assertEqual(n("Mini.Color.red")["is_auxiliary"], 0)
        self.assertEqual(n("Mini.double")["is_auxiliary"], 0)

    def test_private_names_keep_kernel_id_and_show_user_name(self):
        row = node(self.conn, "_private.Mini.Basic.0.Mini.hidden_helper")
        self.assertEqual((row["display_name"], row["is_private"], row["is_auxiliary"]), ("Mini.hidden_helper", 1, 0))

    def test_edges_dst_in_repo_and_kinds(self):
        edge = self.conn.execute("SELECT dst_in_repo FROM edges WHERE src='Mini.double_two' AND dst='Mini.double' AND kind='type_ref'").fetchone()
        self.assertEqual(edge[0], 1)
        ext = self.conn.execute("SELECT dst_in_repo FROM edges WHERE src='Mini.double' AND dst='Nat.add'").fetchone()
        self.assertEqual(ext[0], 0)
        kinds = {k for (k,) in self.conn.execute("SELECT DISTINCT kind FROM edges")}
        self.assertEqual(kinds, {"type_ref", "proof_ref", "module_import"})
        imp = self.conn.execute("SELECT dst_in_repo FROM edges WHERE kind='module_import' AND src='Mini.Facts'").fetchone()
        self.assertEqual(imp[0], 1)

    def test_degrees_are_folded_for_ordinary_nodes(self):
        two = node(self.conn, "Mini.double_two")
        # distinct targets after folding the helper proof into its parent: Eq, Mini.double, of_decide_eq_true, Nat.decEq, Eq.refl
        self.assertEqual(two["out_degree"], 5)
        self.assertGreaterEqual(node(self.conn, "Mini.double")["in_degree"], 3)

    def test_refuses_a_different_toolchain_for_the_same_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            other = Path(tmp) / "other.jsonl"
            lines = DUMP.read_text(encoding="utf-8").splitlines()
            head = json.loads(lines[0]); head["lean_version"] = "Lean (version 4.34.0)"
            other.write_text("\n".join([json.dumps(head)] + lines[1:]) + "\n", encoding="utf-8")
            with self.assertRaises(loader.LoadError):
                loader.load_dump(self.conn, other)

    def test_refuses_truncated_and_miscounted_dumps(self):
        lines = DUMP.read_text(encoding="utf-8").splitlines()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.jsonl"
            fresh = loader.connect(":memory:")
            path.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
            with self.assertRaises(loader.LoadError):
                loader.load_dump(fresh, path)
            foot = json.loads(lines[-1]); foot["decl_count"] += 1
            path.write_text("\n".join(lines[:-1] + [json.dumps(foot)]) + "\n", encoding="utf-8")
            with self.assertRaises(loader.LoadError):
                loader.load_dump(fresh, path)

    def test_header_must_name_toolchain(self):
        lines = DUMP.read_text(encoding="utf-8").splitlines()
        head = json.loads(lines[0]); head["lean_version"] = ""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "h.jsonl"
            path.write_text("\n".join([json.dumps(head)] + lines[1:]) + "\n", encoding="utf-8")
            with self.assertRaises(loader.LoadError):
                loader.load_dump(loader.connect(":memory:"), path)


def edited_dump(tmp, mutate):
    """Write a copy of the fixture dump after `mutate(rows)`; footer counts are left alone unless mutate changes them."""
    rows = [json.loads(l) for l in DUMP.read_text(encoding="utf-8").splitlines()]
    mutate(rows)
    path = Path(tmp) / "edited.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


def decl_row(rows, name):
    return next(r for r in rows if r.get("name") == name)


class MissingBodies(unittest.TestCase):
    def test_theorem_without_a_value_fails_loudly(self):
        def mutate(rows):
            decl_row(rows, "Mini.double_two")["has_value"] = False
            rows[-1]["theorems_with_value"] -= 1
            rows[-1]["theorems_without_value"] += 1
        with tempfile.TemporaryDirectory() as tmp:
            conn = loader.connect(":memory:")
            with self.assertRaisesRegex(loader.LoadError, "no value"):
                loader.load_dump(conn, edited_dump(tmp, mutate))
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0], 0)
            result = loader.load_dump(conn, edited_dump(tmp, mutate), allow_missing_values=True)
            self.assertEqual(result["theorems_without_value"], 1)

    def test_dump_without_has_value_is_refused(self):
        def mutate(rows):
            del decl_row(rows, "Mini.double")["has_value"]
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(loader.LoadError, "has_value"):
                loader.load_dump(loader.connect(":memory:"), edited_dump(tmp, mutate))

    def test_footer_counts_must_agree_with_the_lines(self):
        def mutate(rows):
            rows[-1]["theorems_with_value"] += 3
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(loader.LoadError, "footer"):
                loader.load_dump(loader.connect(":memory:"), edited_dump(tmp, mutate))

    def test_axiom_in_kernel_but_theorem_in_source_is_an_error(self):
        def mutate(rows):
            row = decl_row(rows, "Mini.double_two")
            row["kind"], row["has_value"] = "axiom", False
            rows[-1]["theorems_with_value"] -= 1
        with tempfile.TemporaryDirectory() as tmp:
            conn = loader.connect(":memory:")
            loader.load_dump(conn, edited_dump(tmp, mutate))
            static = Path(tmp) / "static.jsonl"
            static_lean.write_jsonl(static_lean.parse_tree(FIX / "mini", "mini"), static)
            with self.assertRaisesRegex(loader.LoadError, "axioms in the kernel row"):
                loader.load_static(conn, static)
            row = conn.execute("SELECT kernel_kind, static_kind, severity, kernel_has_value FROM kind_disagreements WHERE decl_id='Mini.double_two'").fetchone()
            self.assertEqual(row, ("axiom", "theorem", "error", 0))        # the table survives the failure
            result = loader.load_static(conn, static, strict=False)         # the same load, recorded without failing
            self.assertGreaterEqual(result["kind_disagreements"], 1)


class CrossCheck(unittest.TestCase):
    def test_agreeing_kinds_are_counted_and_not_listed(self):
        conn = loader.connect(":memory:")
        loader.load_dump(conn, DUMP)
        with tempfile.TemporaryDirectory() as tmp:
            static = Path(tmp) / "static.jsonl"
            static_lean.write_jsonl(static_lean.parse_tree(FIX / "mini", "mini"), static)
            result = loader.load_static(conn, static)
        self.assertGreater(result["cross_checked"], 10)
        rows = conn.execute("SELECT decl_id, severity FROM kind_disagreements").fetchall()
        # the fixture dump models Mini.fast_loop and Mini.legacy_native, which the source tree does not declare;
        # every name both parsers saw has the same kind
        self.assertEqual(rows, [])

    def test_disagreement_is_recorded_and_kernel_row_is_kept(self):
        def mutate(rows):
            decl_row(rows, "Mini.double")["kind"] = "opaque"
        with tempfile.TemporaryDirectory() as tmp:
            conn = loader.connect(":memory:")
            loader.load_dump(conn, edited_dump(tmp, mutate))
            static = Path(tmp) / "static.jsonl"
            static_lean.write_jsonl(static_lean.parse_tree(FIX / "mini", "mini"), static)
            loader.load_static(conn, static)
            self.assertEqual(node(conn, "Mini.double")["kind"], "opaque")
            self.assertEqual(conn.execute("SELECT severity FROM kind_disagreements WHERE decl_id='Mini.double'").fetchone()[0], "info")

    def test_static_first_then_kernel_also_cross_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = loader.connect(":memory:")
            static = Path(tmp) / "static.jsonl"
            static_lean.write_jsonl(static_lean.parse_tree(FIX / "mini", "mini"), static)
            loader.load_static(conn, static)
            result = loader.load_dump(conn, DUMP)
        self.assertGreater(result["cross_checked"], 10)
        self.assertEqual(result["kind_disagreements"], 0)

    def test_both_signatures_are_kept_and_export_shows_the_source_one(self):
        conn = loader.connect(":memory:")
        loader.load_dump(conn, DUMP)
        with tempfile.TemporaryDirectory() as tmp:
            static = Path(tmp) / "static.jsonl"
            static_lean.write_jsonl(static_lean.parse_tree(FIX / "mini", "mini"), static)
            loader.load_static(conn, static)
            row = node(conn, "Mini.double")
            self.assertEqual(row["type_sig"], "T")
            self.assertEqual(row["type_sig_form"], "kernel_expr")
            self.assertEqual(row["type_sig_static"], "(n : Nat) : Nat")
            export.export_neutral(conn, "mini", Path(tmp) / "out")
            nodes = [json.loads(l) for l in (Path(tmp) / "out" / "nodes.jsonl").read_text(encoding="utf-8").splitlines()]
        double = next(n for n in nodes if n["decl_id"] == "Mini.double")
        self.assertEqual((double["display_sig"], double["display_sig_form"]), ("(n : Nat) : Nat", "source_text"))
        self.assertEqual(double["type_sig"], "T")                       # kernel form is still there


class InductiveBlocksAndProbe(unittest.TestCase):
    def setUp(self):
        self.conn = loader.connect(":memory:")
        loader.load_dump(self.conn, DUMP)

    def test_mutual_block_members_are_stored(self):
        self.assertEqual(json.loads(node(self.conn, "Mini.Tree")["ind_block"]), ["Mini.Tree", "Mini.Forest"])
        self.assertEqual(json.loads(node(self.conn, "Mini.Color")["ind_block"]), ["Mini.Color"])
        self.assertIsNone(node(self.conn, "Mini.double")["ind_block"])

    def test_probe_includes_a_mutual_and_a_plain_inductive(self):
        text, chosen = axcheck.make_probe(self.conn, "mini", n=20)
        labels = dict(chosen)
        self.assertEqual(sum(1 for v in labels.values() if v == "mutual"), 1)
        self.assertIn(next(k for k, v in labels.items() if v == "mutual"), ("Mini.Tree", "Mini.Forest"))
        self.assertEqual(labels["Mini.Color"], "inductive")
        self.assertIn("#print axioms " + next(k for k, v in labels.items() if v == "mutual"), text)
        self.assertIn("import Mini.Basic", text)
        self.assertLessEqual(len(chosen), 20)
        self.assertNotIn("_private", text)                             # private and auxiliary names are not probed
        self.assertNotIn("_proof_", text)

    def test_compare_reads_lean_messages(self):
        output = (
            "Mini/Probe.lean:3:0: info: 'Mini.uses_axiom' depends on axioms: [Mini.open_claim]\n"
            "Mini/Probe.lean:4:0: info: 'Mini.double' does not depend on any axioms\n"
            "Mini/Probe.lean:5:0: info: 'Mini.skipped_proof' depends on axioms: [propext]\n"
            "Mini/Probe.lean:6:0: info: 'Not.There' does not depend on any axioms\n")
        result = axcheck.compare(self.conn, "mini", output)
        self.assertEqual((result["compared"], result["matched"]), (4, 2))
        self.assertEqual(result["missing"], ["Not.There"])
        self.assertEqual(result["mismatches"][0]["decl_id"], "Mini.skipped_proof")
        self.assertEqual(result["mismatches"][0]["stored"], ["sorryAx"])


class KernelWins(unittest.TestCase):
    def static_file(self, tmp):
        path = Path(tmp) / "static.jsonl"
        static_lean.write_jsonl(static_lean.parse_tree(FIX / "mini", "mini"), path)
        return path

    def test_static_after_kernel_never_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = loader.connect(":memory:")
            loader.load_dump(conn, DUMP)
            before = node(conn, "Mini.double")
            result = loader.load_static(conn, self.static_file(tmp))
            self.assertGreater(result["static_rows_skipped_kernel_wins"], 0)
            after = node(conn, "Mini.double")
            self.assertEqual(after["type_sig_static"], "(n : Nat) : Nat")       # the only change: a separate display column
            self.assertEqual({k: v for k, v in after.items() if k != "type_sig_static"},
                             {k: v for k, v in before.items() if k != "type_sig_static"})
            self.assertEqual(node(conn, "Mini.Pair")["fidelity"], "static")        # absent from the dump, so taken
            self.assertEqual(node(conn, "Mini.double_two")["fidelity"], "kernel_olean")

    def test_kernel_after_static_replaces_the_row_and_its_edges(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = loader.connect(":memory:")
            loader.load_static(conn, self.static_file(tmp))
            self.assertEqual(node(conn, "Mini.double")["fidelity"], "static")
            loader.load_dump(conn, DUMP)
            self.assertEqual(node(conn, "Mini.double")["fidelity"], "kernel_olean")
            fids = {f for (f,) in conn.execute("SELECT DISTINCT fidelity FROM edges WHERE src='Mini.double' AND kind!='module_import'")}
            self.assertEqual(fids, {"kernel_olean"})


class Export(unittest.TestCase):
    def test_fold_and_neutral_export(self):
        conn = loader.connect(":memory:")
        loader.load_dump(conn, DUMP)
        with tempfile.TemporaryDirectory() as tmp:
            meta = export.export_neutral(conn, "mini", tmp)
            nodes = [json.loads(l) for l in (Path(tmp) / "nodes.jsonl").read_text(encoding="utf-8").splitlines()]
            edges = [json.loads(l) for l in (Path(tmp) / "edges.jsonl").read_text(encoding="utf-8").splitlines()]
        ids = {n["decl_id"] for n in nodes}
        self.assertNotIn("Mini.double_two._proof_1", ids)
        self.assertNotIn("Mini.Color.casesOn", ids)
        self.assertNotIn("Mini.Color.next.match_1", ids)
        self.assertIn("Mini.Color.red", ids)
        top = next(n for n in nodes if n["decl_id"] == "Mini.double_two")
        self.assertEqual(top["uses_decide"], 1)                  # inherited from the folded proof helper
        self.assertEqual(top["folded_auxiliary"], 1)
        pairs = {(e["src"], e["dst"], e["kind"]) for e in edges}
        self.assertFalse(any(s == d for s, d, _ in pairs))
        self.assertIn(("Mini.Color.next", "Mini.Color", "type_ref"), pairs)
        self.assertIn(("Mini.Facts", "Mini.Basic", "module_import"), pairs)
        self.assertNotIn(("Mini.Basic", "Init", "module_import"), pairs)
        self.assertTrue(all(d in ids or k == "module_import" for _, d, k in pairs))
        self.assertIn("4.35.0", meta["lean_versions"][0])
        self.assertIn("no proof was re-checked", meta["note"])
        self.assertGreater(meta["auxiliary_folded"], 0)

    def test_include_external_adds_stub_nodes(self):
        conn = loader.connect(":memory:")
        loader.load_dump(conn, DUMP)
        with tempfile.TemporaryDirectory() as tmp:
            export.export_neutral(conn, "mini", tmp, include_external=True)
            nodes = [json.loads(l) for l in (Path(tmp) / "nodes.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertIn("Nat.add", {n["decl_id"] for n in nodes if n["fidelity"] == "external"})






class RepeatedDeclarations(unittest.TestCase):
    """A large real dump repeats auxiliary theorems (`f.eq_1`) in every module that unfolds `f`."""

    def _with_repeat(self, tmp, change=None, first_change=None):
        rows = [json.loads(l) for l in DUMP.read_text(encoding="utf-8").splitlines() if l.strip()]
        decls = [r for r in rows if r.get("record") == "decl"]
        if first_change:
            next(r for r in decls if r["name"] == "Mini.double_two").update(first_change)
        twin = dict(next(r for r in decls if r["name"] == "Mini.double_two"))
        twin["module"] = "Mini.Facts"
        if change:
            twin.update(change)
        rows.insert(len(rows) - 1, twin)
        for r in rows:
            if r.get("record") == "footer":
                r["decl_count"] += 1
                r["theorems_with_value"] += 1
        path = Path(tmp) / "repeat.jsonl"
        path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        return path

    def test_identical_repeat_is_kept_once_and_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = loader.connect(":memory:")
            res = loader.load_dump(conn, self._with_repeat(tmp))
            self.assertEqual(res["repeated_decl_lines"], 1)
            self.assertEqual(conn.execute("SELECT module FROM nodes WHERE decl_id='Mini.double_two'").fetchone()[0], "Mini.Basic")
            self.assertEqual(conn.execute("SELECT module FROM repeated_decls WHERE decl_id='Mini.double_two'").fetchone()[0], "Mini.Facts")
            text, _ = check.run(conn, "mini", prefixes=["Mini"])
            self.assertRegex(text, r"\| a \| Completeness \| PASS \|")
            self.assertIn("1 lines for 1 names", text)

    def test_same_name_with_different_content_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = loader.connect(":memory:")
            with self.assertRaises(loader.LoadError) as cm:
                loader.load_dump(conn, self._with_repeat(tmp, {"type_sig": "something else"}))
            self.assertIn("different type_sig", str(cm.exception))

    def test_own_module_private_auxiliary_names_do_not_make_a_repeat_differ(self):
        # a large real dump: `f.eq_def` realised in two modules refers to `_private.<that module>.0.f.match_1.splitter`
        with tempfile.TemporaryDirectory() as tmp:
            conn = loader.connect(":memory:")
            base = [x for x in json.loads(next(l for l in DUMP.read_text(encoding="utf-8").splitlines()
                                              if '"Mini.double_two"' in l and '"decl"' in l))["proof_refs"]]
            path = self._with_repeat(tmp, {"proof_refs": base + ["_private.Mini.Facts.0.Mini.double_two.match_1.splitter"]},
                                     {"proof_refs": base + ["_private.Mini.Basic.0.Mini.double_two.match_1.splitter"]})
            res = loader.load_dump(conn, path, strict=False)
            self.assertEqual(res["repeated_decl_lines"], 1)

    def test_a_private_name_of_another_module_still_counts_as_a_difference(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = loader.connect(":memory:")
            path = self._with_repeat(tmp, {"proof_refs": ["_private.Mini.Other.0.x"]}, {"proof_refs": ["_private.Mini.Basic.0.x"]})
            with self.assertRaises(loader.LoadError) as cm:
                loader.load_dump(conn, path, strict=False)
            self.assertIn("different proof_refs", str(cm.exception))

    def test_a_count_gap_without_a_recorded_repeat_still_fails(self):
        conn = loader.connect(":memory:")
        loader.load_dump(conn, DUMP)
        conn.execute("UPDATE sources SET row_count = row_count + 1")
        text, code = check.run(conn, "mini", prefixes=["Mini"])
        self.assertRegex(text, r"\| a \| Completeness \| FAIL \|")


class ContractedGraph(unittest.TestCase):
    """Edges that pass through a generated constant are contracted, not dropped."""

    def _db(self, tmp):
        def d(name, kind, tr=(), pr=()):
            return {"axioms": [], "extern": None, "has_value": True, "implemented_by": None, "is_partial": False,
                    "is_private": False, "is_unsafe": False, "kind": kind, "module": "K.M", "name": name,
                    "proof_refs": list(pr), "record": "decl", "type_refs": list(tr), "type_sig": "T", "type_sig_len": 1}
        rows = [{"attrs_checked": True, "lean_githash": "0", "lean_version": "4.35.0", "record": "header", "repo": "k",
                 "schema": "declindex-dump-v1", "sig_max": 400, "targets": ["K"]},
                {"imports": ["Init"], "is_module": False, "module": "K.M", "record": "module"},
                d("K.B", "def"), d("K.D", "def"), d("K.E", "def"),
                d("K.A", "theorem", pr=["K.A._proof_1"]), d("K.A._proof_1", "theorem", pr=["K.B"]),
                d("K.A.match_1", "def", pr=["K.D"]),
                d("K.C", "theorem", pr=["K.A.match_1"]),
                d("K.A.eq_1", "theorem", tr=["K.A", "K.E"]),
                d("K.F", "theorem", pr=["K.A.eq_1"]),
                d("K.Lib.congr_simp", "theorem", pr=["K.B"]), d("K.G", "theorem", pr=["K.Lib.congr_simp"]),
                d("K.H", "def"), d("_private.K.M.0.K.A._proof_2", "theorem", pr=["K.H"]),
                {"decl_count": 13, "record": "footer", "theorems_with_value": 8, "theorems_without_value": 0}]
        path = Path(tmp) / "c.jsonl"
        path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        conn = loader.connect(":memory:")
        loader.load_dump(conn, path)
        return conn

    def _pairs(self, conn, **kw):
        return {(s, d) for s, d, k in export.folded_edges(conn, "k", **kw) if d.startswith("K.")}

    def test_a_reference_through_the_parents_own_helper_reaches_what_the_helper_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = self._db(tmp)
            for flag in (True, False):
                self.assertIn(("K.A", "K.B"), self._pairs(conn, attribute_to_parent=flag))
                self.assertNotIn(("K.A", "K.A._proof_1"), self._pairs(conn, attribute_to_parent=flag))

    def test_a_helper_shared_by_another_declaration_is_contracted_to_what_it_names_not_to_its_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = self._db(tmp)
            for flag in (True, False):
                got = self._pairs(conn, attribute_to_parent=flag)
                self.assertIn(("K.C", "K.D"), got)
                self.assertNotIn(("K.C", "K.A"), got)

    def test_unreferenced_helper_edges_go_to_the_parent_only_with_attribution(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = self._db(tmp)
            self.assertIn(("K.A", "K.E"), self._pairs(conn, attribute_to_parent=True))
            self.assertNotIn(("K.A", "K.E"), self._pairs(conn, attribute_to_parent=False))
            # a reference to the equation lemma still reaches what it names, either way
            for flag in (True, False):
                got = self._pairs(conn, attribute_to_parent=flag)
                self.assertIn(("K.F", "K.A"), got)
                self.assertIn(("K.F", "K.E"), got)

    def test_a_private_helper_of_a_public_declaration_is_attributed_to_the_public_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = self._db(tmp)
            row = conn.execute("SELECT aux_parent FROM nodes WHERE repo='k' AND decl_id='_private.K.M.0.K.A._proof_2'").fetchone()
            self.assertEqual(row[0], "K.A")
            self.assertIn(("K.A", "K.H"), self._pairs(conn, attribute_to_parent=True))
            self.assertNotIn(("K.A", "K.H"), self._pairs(conn, attribute_to_parent=False))

    def test_a_helper_with_no_parent_in_the_index_is_only_reached_by_contraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = self._db(tmp)
            row = conn.execute("SELECT is_auxiliary, aux_parent FROM nodes WHERE repo='k' AND decl_id='K.Lib.congr_simp'").fetchone()
            self.assertEqual(row, (1, "K.Lib"))
            for flag in (True, False):
                got = self._pairs(conn, attribute_to_parent=flag)
                self.assertIn(("K.G", "K.B"), got)
                self.assertFalse(any(s == "K.Lib.congr_simp" for s, d in got))


class BodiesLoaded(unittest.TestCase):
    def _flagged_dump(self, tmp):
        rows = [json.loads(l) for l in DUMP.read_text(encoding="utf-8").splitlines() if l.strip()]
        for r in rows:
            if r.get("record") == "module":
                r["bodies_loaded"] = r["module"] != "Mini.Facts"
        path = Path(tmp) / "flagged.jsonl"
        path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        return path

    def test_module_flagged_without_bodies_is_refused_by_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = loader.connect(":memory:")
            with self.assertRaises(loader.LoadError) as cm:
                loader.load_dump(conn, self._flagged_dump(tmp))
            self.assertIn("bodies_loaded=false", str(cm.exception))

    def test_checklist_fails_a_module_whose_bodies_were_not_loaded(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = loader.connect(":memory:")
            loader.load_dump(conn, self._flagged_dump(tmp), allow_missing_values=True)
            self.assertEqual(conn.execute("SELECT bodies_loaded FROM modules WHERE module='Mini.Facts'").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT bodies_loaded FROM modules WHERE module='Mini.Basic'").fetchone()[0], 1)
            text, code = check.run(conn, "mini", prefixes=["Mini"])
            self.assertEqual(code, 1)
            self.assertRegex(text, r"\| f \| Module system \| FAIL \|")

    def test_dumper_marks_modules_and_exits_non_zero_when_bodies_are_missing(self):
        text = (HERE.parent / "lean" / "Dump.lean").read_text(encoding="utf-8")
        for needle in ("bodies_loaded", "theorems_with_value", "all_bodies_loaded", "(level := .private)",
                       "ci.value? (allowOpaque := true)", "IO.eprintln", "return (if someMissing then 2 else 0)"):
            self.assertIn(needle, text)


class DumperContract(unittest.TestCase):
    """The Lean file cannot run in these tests; check that it emits the keys the loader reads."""

    def test_dump_lean_emits_every_key_the_loader_needs(self):
        text = (HERE.parent / "lean" / "Dump.lean").read_text(encoding="utf-8")
        for key in ("record", "schema", "repo", "lean_version", "lean_githash", "attrs_checked", "module", "imports",
                    "name", "kind", "type_sig", "type_refs", "proof_refs", "axioms", "is_private", "extern",
                    "implemented_by", "decl_count", "has_value", "ind_all", "theorems_with_value",
                    "theorems_without_value", "is_module"):
            self.assertIn(f'("{key}"', text, key)
        self.assertIn(schema.DUMP_SCHEMA, text)
        self.assertIn("v4.35.0", text)
        self.assertNotIn("import Mathlib", text)

    def test_no_machine_paths_or_names_in_kept_files(self):
        pattern = re.compile("[A-Za-z]:" + chr(92) * 2 + "|/" + "Users/|/" + "home/|@[a-z0-9-]+" + r"\.(com|org)", re.I)
        self.assertIsNotNone(pattern.search("C:" + chr(92) + "some" + chr(92) + "dir"))
        for path in HERE.parent.rglob("*"):
            if path.is_file() and path.suffix in {".py", ".md", ".lean", ".jsonl"} and "__pycache__" not in path.parts:
                self.assertIsNone(pattern.search(path.read_text(encoding="utf-8")), str(path.name))


if __name__ == "__main__":
    unittest.main()
