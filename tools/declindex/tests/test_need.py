"""On-demand index tests (no Lean).

They use small fixtures and fake processes; no dump file and no Lean toolchain is needed."""
from __future__ import annotations

import gzip
import json
import os
import sqlite3
import sys
import tempfile
import threading
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from declindex import loader, need, schema  # noqa: E402


def db(tmp):
    conn = loader.connect(Path(tmp) / "n.sqlite")
    return conn


def add_module(conn, repo, module, imports=(), kernel=False, bodies=1):
    conn.execute("INSERT OR REPLACE INTO modules (repo, module, fidelity, bodies_loaded) VALUES (?,?,?,?)",
                 (repo, module, schema.FIDELITY_KERNEL if kernel else schema.FIDELITY_STATIC, bodies if kernel else None))
    for i in imports:
        conn.execute("INSERT OR REPLACE INTO edges VALUES (?,?,?,?,?,?,?,?,?)",
                     (repo, module, "module", i, "module", "module_import", 0, schema.FIDELITY_STATIC, None))


def add_decl(conn, repo, name, module):
    conn.execute("INSERT OR REPLACE INTO nodes (repo, decl_id, display_name, module, kind, fidelity, axioms_complete)"
                 " VALUES (?,?,?,?,?,?,0)", (repo, name, name, module, "theorem", schema.FIDELITY_STATIC))


def small(conn):
    add_module(conn, "r", "P.A", ["Mathlib.X"], kernel=True)
    add_module(conn, "r", "P.B", ["P.A", "Mathlib.X"])
    add_module(conn, "r", "P.C", ["P.B", "Mathlib.Y"])
    add_module(conn, "r", "Q.D", ["Mathlib.Y"])
    add_module(conn, "r", "Q.E", ["Mathlib.Y"])
    add_decl(conn, "r", "P.c_thm", "P.C")
    add_decl(conn, "r", "Q.d_thm", "Q.D")
    conn.commit()


class Plan(unittest.TestCase):
    def conn(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        c = db(tmp.name)
        self.addCleanup(c.close)
        small(c)
        return c

    def test_cached_module_needs_nothing(self):
        p = need.plan(self.conn(), "r", modules=["P.A"])
        self.assertEqual(p["batches"], [])
        self.assertEqual(p["already_cached"], ["P.A"])

    def test_declaration_resolves_to_its_module_and_closure_is_optional(self):
        c = self.conn()
        p = need.plan(c, "r", decls=["P.c_thm"])
        self.assertEqual([b["modules"] for b in p["batches"]], [["P.C"]])
        p = need.plan(c, "r", decls=["P.c_thm"], with_closure=True)
        self.assertEqual(sorted(m for b in p["batches"] for m in b["modules"]), ["P.B", "P.C"])   # P.A is cached
        self.assertEqual(p["already_cached"], ["P.A"])

    def test_unknown_names_are_reported_not_planned(self):
        p = need.plan(self.conn(), "r", decls=["nope"], modules=["Zzz"])
        self.assertEqual(p["unresolved_declarations"], ["nope"])
        self.assertEqual(p["unknown_modules"], ["Zzz"])
        self.assertEqual(p["batches"], [])

    def test_prefix_and_batch_size(self):
        p = need.plan(self.conn(), "r", prefixes=["P", "Q"], limits=need.Limits(batch_size=2))
        got = [b["modules"] for b in p["batches"]]
        self.assertTrue(all(len(b) <= 2 for b in got))
        self.assertEqual(sorted(m for b in got for m in b), ["P.B", "P.C", "Q.D", "Q.E"])
        # modules that share imports sit together: Q.D and Q.E have identical closures
        self.assertTrue(any(set(b) == {"Q.D", "Q.E"} for b in got))

    def test_prefix_does_not_match_a_longer_component(self):
        c = self.conn()
        add_module(c, "r", "PX.Z")
        p = need.plan(c, "r", prefixes=["P"])
        self.assertNotIn("PX.Z", [m for b in p["batches"] for m in b["modules"]])

    def test_too_big_is_skipped_unless_asked(self):
        c = self.conn()
        need.import_batch_log(c, "r", [{"modules": ["Q.D"], "exit": 1, "secs": 201, "peak_private": 14653026304,
                                         "stopped": "private bytes 14653026304 > 12 GB", "batch": "x-single01", "skipped": True}])
        p = need.plan(c, "r", modules=["Q.D", "Q.E"])
        self.assertEqual(p["skipped_too_big"], ["Q.D"])
        self.assertEqual([m for b in p["batches"] for m in b["modules"]], ["Q.E"])
        p = need.plan(c, "r", modules=["Q.D", "Q.E"], include_too_big=True)
        self.assertEqual(p["skipped_too_big"], [])
        self.assertEqual(sorted(m for b in p["batches"] for m in b["modules"]), ["Q.D", "Q.E"])

    def test_plan_works_on_a_read_only_index_without_a_cache_table(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            path = Path(tmp) / "old.sqlite"
            c = sqlite3.connect(path)
            c.executescript(schema.DDL.replace(schema.CACHE_DDL, ""))
            small(c)
            c.commit(); c.close()
            ro = loader.connect_readonly(path)
            try:
                self.assertEqual(need.plan(ro, "r", modules=["P.C"])["batches"][0]["modules"], ["P.C"])
            finally:
                ro.close()

    def test_a_dump_load_marks_modules_cached(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            c = db(tmp)
            try:
                loader.load_dump(c, HERE / "fixtures" / "mini_dump.jsonl")
                repo = c.execute("SELECT DISTINCT repo FROM modules").fetchone()[0]
                mods = sorted(m for (m,) in c.execute("SELECT module FROM modules WHERE repo=?", (repo,)))
                p = need.plan(c, repo, modules=mods)
                self.assertEqual(p["batches"], [])
                self.assertEqual(p["already_cached"], mods)
            finally:
                c.close()


class Policy(unittest.TestCase):
    def test_stop_reasons(self):
        L = need.Limits()
        gib = need.GIB
        self.assertIsNone(need.stop_reason(6 * gib, 40000, 10 * gib, L))
        self.assertIn("private bytes", need.stop_reason(12 * gib + 1, 40000, 10 * gib, L))
        self.assertIsNone(need.stop_reason(12 * gib, 40000, 10 * gib, L))                # at the ceiling is still allowed
        self.assertIn("C free", need.stop_reason(gib, 32767, 10 * gib, L))
        self.assertIsNone(need.stop_reason(gib, 32768, 10 * gib, L))
        self.assertIn("available", need.stop_reason(gib, 40000, int(1.4 * gib), L))
        self.assertIsNone(need.stop_reason(gib, 40000, None, L))                         # unknown availability is not a stop

    def test_start_gate(self):
        gib = need.GIB
        self.assertTrue(need.may_start(13 * gib, 40000))
        self.assertFalse(need.may_start(13 * gib - 1, 40000))
        self.assertFalse(need.may_start(20 * gib, 30000))

    def test_classify_and_retry(self):
        ten = {"modules": ["M%d" % i for i in range(10)], "exit": 1, "stopped": "private bytes > 12 GB", "batch": "01"}
        one = {"modules": ["M0"], "exit": 1, "stopped": "private bytes > 12 GB", "batch": "01-single00"}
        ok = {"modules": ["M1"], "exit": 0, "stopped": None, "batch": "01-single01"}
        crashed = {"modules": ["M2"], "exit": 3, "stopped": None, "batch": "x"}
        self.assertEqual([need.classify(e) for e in (ten, one, ok, crashed)],
                         [need.KILLED_BATCH, need.TOO_BIG, need.OK, need.FAILED])
        singles = need.retry_after(ten, "b01")
        self.assertEqual([s["modules"] for s in singles], [[m] for m in ten["modules"]])
        self.assertEqual(need.retry_after(one, "b01"), [])
        self.assertEqual(need.retry_after(ok, "b01"), [])

    def test_import_batch_log_rows_and_replace(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            c = db(tmp)
            try:
                log = [{"modules": ["A", "B"], "exit": 1, "secs": 56, "peak_private": 13430898688, "c_free_start": 40811,
                        "c_free_low": 40458, "avail_low": 7878672384, "stopped": "private bytes > 12 GB", "batch": "01"},
                       {"modules": ["A"], "exit": 0, "secs": 10, "peak_private": 2896015360, "stopped": None, "batch": "01-single00"}]
                self.assertEqual(need.import_batch_log(c, "r", log), {"rows": 3, "ok": 1, "killed_batch": 2, "too_big": 0, "failed": 0, "aborted": 0})
                self.assertEqual(need.import_batch_log(c, "r", log)["rows"], 3)          # a second import replaces, never doubles
                self.assertEqual(c.execute("SELECT COUNT(*) FROM cache").fetchone()[0], 3)
                self.assertEqual(c.execute("SELECT batch_size, peak_private_bytes FROM cache WHERE module='B'").fetchone(),
                                 (2, 13430898688))
            finally:
                c.close()


def _open(path):
    return gzip.open(path, "rt", encoding="utf-8") if str(path).endswith(".gz") else open(path, encoding="utf-8")


def module_records(path):
    with _open(path) as fh:
        for line in fh:
            if '"record":"module"' in line.replace(" ", "") or '"record": "module"' in line:
                r = json.loads(line)
                if r.get("record") == "module":
                    yield r


def closure_by_hand(imports, root, in_repo):
    seen, stack = set(), [root]
    while stack:
        for d in imports.get(stack.pop(), ()):
            if d in in_repo and d not in seen and d != root:
                seen.add(d)
                stack.append(d)
    return seen


class FakeWorld:
    """No Lean. Each batch (a tuple of modules) has a behaviour: `samples`, a list of (private, c_free_mib, avail) tuples the
    watchdog reads in turn, and `natural`: True means the process exits 0 once the samples are used up, False means it runs
    until killed. The last sample repeats."""
    def __init__(self, behaviours, start=(500000, 64 * need.GIB)):
        self.behaviours, self.start, self.runs, self.procs = behaviours, start, [], {}
        self.next_pid = 100

    def system(self):
        return self.start

    def sample(self, pid):
        proc = self.procs[pid]
        i = min(proc.reads, len(proc.samples) - 1)
        proc.reads += 1
        if proc.natural and proc.reads > len(proc.samples):
            proc.finish.set()
        return proc.samples[i]

    def spawn_for(self, batch):
        key = tuple(batch["modules"])

        def spawn():
            b = self.behaviours[key]
            self.next_pid += 1
            proc = FakeProc(self.next_pid, b["samples"], b.get("natural", False), b.get("rc", 0))
            self.procs[proc.pid] = proc
            self.runs.append(key)
            return proc
        return spawn


class FakeProc:
    def __init__(self, pid, samples, natural, rc):
        self.pid, self.samples, self.natural, self.rc, self.reads = pid, samples, natural, rc, 0
        self.finish, self.killed = threading.Event(), False

    def wait(self):
        self.finish.wait(10)
        return -9 if self.killed else self.rc

    def kill(self):
        self.killed = True
        self.finish.set()


G = need.GIB
OKSAMPLE = [(2 * G, 60000, 20 * G), (3 * G, 60000, 20 * G)]


def batch_doc(*batches):
    return {"batches": [{"batch": "b%02d" % (i + 1), "modules": list(b)} for i, b in enumerate(batches)]}


class Runner(unittest.TestCase):
    def run_it(self, world, doc, load=lambda b, e: None):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        conn = db(tmp.name)
        self.addCleanup(conn.close)
        need.connect_cache(conn)
        result = need.run_plan(doc, world.spawn_for, world, lambda e: need.import_batch_log(conn, "r", [e]), load,
                               need.Limits(), 0.001, lambda *_: None)
        rows = {(m, b): (s, n) for m, b, s, n in conn.execute("SELECT module, batch, status, note FROM cache")}
        return result, rows, conn

    def test_watchdog_kills_over_twelve_gigabytes_and_records_the_peak(self):
        w = FakeWorld({("A",): {"samples": [(2 * G, 60000, 20 * G), (13 * G, 60000, 20 * G)]}})
        result, rows, conn = self.run_it(w, batch_doc(["A"]))
        e = result["entries"][0]
        self.assertTrue(w.procs[101].killed)
        self.assertEqual(e["peak_private"], 13 * G)
        self.assertTrue(e["stopped"].startswith("private bytes"))
        self.assertEqual(rows[("A", "b01")][0], need.TOO_BIG)          # a single module stopped for memory
        (peak, secs) = conn.execute("SELECT peak_private_bytes, secs FROM cache").fetchone()
        self.assertEqual(peak, 13 * G)
        self.assertIsNotNone(secs)

    def test_watchdog_stops_when_c_free_or_available_memory_falls_under_the_floor(self):
        for sample, text in (((2 * G, 32767, 20 * G), "C free"), ((2 * G, 60000, int(1.4 * G)), "available memory")):
            w = FakeWorld({("A",): {"samples": [(2 * G, 60000, 20 * G), sample]}})
            result, rows, _ = self.run_it(w, batch_doc(["A"]))
            self.assertIn(text, result["entries"][0]["stopped"])
            self.assertTrue(w.procs[101].killed)

    def test_exactly_at_the_limits_does_not_stop(self):
        w = FakeWorld({("A",): {"samples": [(12 * G, 32768, int(1.5 * G))], "natural": True}})
        result, rows, _ = self.run_it(w, batch_doc(["A"]))
        self.assertIsNone(result["entries"][0]["stopped"])
        self.assertEqual(rows[("A", "b01")][0], need.OK)

    def test_normal_exit_is_loaded_and_recorded_ok_with_its_peak(self):
        loaded = []
        w = FakeWorld({("A", "B"): {"samples": OKSAMPLE, "natural": True}})
        result, rows, _ = self.run_it(w, batch_doc(["A", "B"]), lambda b, e: loaded.append(b["batch"]))
        self.assertEqual(loaded, ["b01"])
        self.assertEqual(result["entries"][0]["peak_private"], 3 * G)
        self.assertEqual({k: v[0] for k, v in rows.items()}, {("A", "b01"): "ok", ("B", "b01"): "ok"})

    def test_a_killed_batch_is_retried_as_singles_in_order_and_a_big_single_is_skipped(self):
        big = [(2 * G, 60000, 20 * G), (12 * G + 1, 60000, 20 * G)]
        w = FakeWorld({("A", "B", "C"): {"samples": big},
                       ("A",): {"samples": OKSAMPLE, "natural": True},
                       ("B",): {"samples": big},
                       ("C",): {"samples": OKSAMPLE, "natural": True}})
        result, rows, _ = self.run_it(w, batch_doc(["A", "B", "C"]))
        self.assertEqual(w.runs, [("A", "B", "C"), ("A",), ("B",), ("C",)])      # one process at a time, singles in order
        self.assertEqual(rows[("A", "b01")][0], need.KILLED_BATCH)
        self.assertEqual(rows[("A", "b01-single00")][0], need.OK)
        self.assertEqual(rows[("B", "b01-single01")][0], need.TOO_BIG)
        self.assertEqual(rows[("C", "b01-single02")][0], need.OK)
        self.assertEqual(result["left"], [])
        self.assertIsNone(result["aborted"])

    def test_a_too_big_single_is_never_retried(self):
        w = FakeWorld({("B",): {"samples": [(13 * G, 60000, 20 * G)]}})
        result, rows, _ = self.run_it(w, batch_doc(["B"]))
        self.assertEqual(w.runs, [("B",)])
        self.assertEqual(rows[("B", "b01")][0], need.TOO_BIG)

    def test_an_environment_stop_ends_the_run_and_retries_nothing(self):
        w = FakeWorld({("A", "B"): {"samples": [(2 * G, 20000, 20 * G)]}, ("C",): {"samples": OKSAMPLE, "natural": True}})
        result, rows, _ = self.run_it(w, batch_doc(["A", "B"], ["C"]))
        self.assertEqual(w.runs, [("A", "B")])
        self.assertEqual(result["left"], ["C"])
        self.assertIn("C free", result["aborted"])
        self.assertEqual(rows[("A", "b01")][0], need.ABORTED)             # not too_big: a later run may plan it again

    def test_a_run_does_not_start_without_room(self):
        for start in ((30000, 64 * G), (60000, 12 * G)):
            w = FakeWorld({("A",): {"samples": OKSAMPLE, "natural": True}}, start)
            result, rows, _ = self.run_it(w, batch_doc(["A"]))
            self.assertEqual(w.runs, [])
            self.assertEqual(result["left"], ["A"])
            self.assertIn("not started", result["aborted"])
            self.assertEqual(rows, {})

    def test_a_failed_exit_and_a_failed_load_are_failures_not_retries(self):
        w = FakeWorld({("A", "B"): {"samples": OKSAMPLE, "natural": True, "rc": 2}, ("C",): {"samples": OKSAMPLE, "natural": True}})

        def refuse(b, e):
            raise loader.LoadError("footer count differs")
        result, rows, _ = self.run_it(w, batch_doc(["A", "B"], ["C"]), refuse)
        self.assertEqual(rows[("A", "b01")][0], need.FAILED)
        self.assertEqual(rows[("C", "b02")][0], need.FAILED)
        self.assertIn("footer count differs", rows[("C", "b02")][1])
        self.assertEqual(w.runs, [("A", "B"), ("C",)])

    def test_the_real_sampler_and_process_stop_a_python_child_that_grows(self):
        try:
            import psutil  # noqa: F401
        except ImportError:
            self.skipTest("psutil not installed")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            out, err = Path(tmp) / "o", Path(tmp) / "e"
            code = "import time\nx = bytearray(400 * 2**20)\nfor i in range(0, len(x), 4096): x[i] = 1\ntime.sleep(30)"
            limits = need.Limits(max_private_bytes=150 * 2**20, c_free_floor_mib=1, avail_floor_bytes=1, start_avail_bytes=1)
            entry = need.run_process(lambda: need.RealProcess([sys.executable, "-c", code], str(out), str(err)),
                                     need.SystemSampler(tmp), limits, 0.2)
            self.assertTrue(entry["stopped"].startswith("private bytes"), entry)
            self.assertGreater(entry["peak_private"], 150 * 2**20)
            self.assertLess(entry["secs"], 20)
            self.assertNotEqual(entry["exit"], 0)

    def test_sig_max_defaults_to_20000_and_a_refused_start_leaves_no_out_dir(self):
        import contextlib
        import io
        from declindex import __main__ as cli
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            conn = db(tmp)
            small(conn)
            conn.commit()
            conn.close()
            dbfile, outdir = Path(tmp) / "n.sqlite", Path(tmp) / "out"
            base = ["need", str(dbfile), "--repo", "r", "--prefix", "P", "--run", "--lean", "lean", "--dumper", "Dump.lean", "--out-dir", str(outdir)]
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                cli.main(base + ["--dry-run"])
                cli.main(base + ["--dry-run", "--sig-max", "500"])
            self.assertIn("--sig-max 20000", buf.getvalue())
            self.assertIn("--sig-max 500", buf.getvalue())

            class Low:                                  # a machine with too little room: the gate must refuse
                def system(self):
                    return 100, 1
            real, need.SystemSampler = need.SystemSampler, Low
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    rc = cli.main(base)
            finally:
                need.SystemSampler = real
            self.assertEqual(rc, 3)
            self.assertFalse(outdir.exists())            # a refused start leaves nothing behind
            outdir.mkdir()
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main(base), 2)      # an existing out-dir is refused up front

    def test_the_command_line_spawns_a_stand_in_for_lean_and_records_the_failed_load(self):
        import contextlib
        import io
        import stat
        from declindex import __main__ as cli
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            conn = db(tmp)
            small(conn)
            conn.commit()
            conn.close()
            fake = Path(tmp) / ("lean.cmd" if os.name == "nt" else "lean")
            fake.write_text("@echo off\r\necho not a dump\r\n" if os.name == "nt" else "#!/bin/sh\necho not a dump\n")
            fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
            dbfile, outdir = Path(tmp) / "n.sqlite", Path(tmp) / "out"

            class Roomy:
                def system(self):
                    return 60000, 64 * need.GIB

                def sample(self, pid):
                    return 1, 60000, 64 * need.GIB
            real, need.SystemSampler = need.SystemSampler, Roomy
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    rc = cli.main(["need", str(dbfile), "--repo", "r", "--prefix", "P", "--run", "--lean", str(fake),
                                   "--dumper", "Dump.lean", "--out-dir", str(outdir), "--interval", "0.01"])
            finally:
                need.SystemSampler = real
            self.assertEqual(rc, 3)                       # the stand-in wrote no valid dump: a failure, not a success
            self.assertTrue((outdir / "b01.jsonl").exists())
            conn = loader.connect_readonly(dbfile)
            rows = conn.execute("SELECT status, note FROM cache").fetchall()
            conn.close()
            self.assertTrue(rows and all(s == "failed" and n.startswith("load:") for s, n in rows), rows)

    def test_dump_command_is_exact(self):
        cmd = need.dump_command("lean", "Dump.lean", "r", ["P.A", "P.B"], ["lib1", "lib2"], 5000)
        self.assertEqual(cmd, ["lean", "--run", "Dump.lean", "--", "--repo", "r", "--target", "P.A,P.B", "--progress",
                               "--path", "lib1", "--path", "lib2", "--sig-max", "5000", "P.A", "P.B"])

    def test_dry_run_prints_the_commands_and_touches_nothing(self):
        import contextlib
        import io
        from declindex import __main__ as cli
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            conn = db(tmp)
            small(conn)
            conn.commit()
            conn.close()
            dbfile = Path(tmp) / "n.sqlite"
            before = dbfile.read_bytes()
            outdir = Path(tmp) / "out"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli.main(["need", str(dbfile), "--repo", "r", "--prefix", "P", "--run", "--dry-run", "--lean", "lean",
                               "--dumper", "Dump.lean", "--out-dir", str(outdir), "--lean-path", "lib", "--lean-sysroot", "sys"])
            text = buf.getvalue()
            self.assertEqual(rc, 0)
            self.assertIn("dry run: nothing is started", text)
            self.assertIn("LEAN_SYSROOT=sys", text)
            self.assertIn("--run Dump.lean", text)
            self.assertFalse(outdir.exists())
            self.assertEqual(dbfile.read_bytes(), before)




if __name__ == "__main__":
    unittest.main()
