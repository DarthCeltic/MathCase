"""Command line: python -m declindex <static|load-dump|load-static|load-status|need|cache-import|export> ... (run from tools/declindex)."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys

from pathlib import Path

from . import axcheck, check, commands, export, loader, need, static_lean


def _run_command(args) -> int:
    conn = loader.connect_readonly(args.db)
    try:
        ctx = commands.Ctx(conn, args.repo)
        if args.cmd == "reverse-cone":
            res = commands.reverse_cone(ctx, args.target, args.depth, args.theorems_only, args.by_module)
        elif args.cmd == "boundary-cut":
            res = commands.boundary_cut(ctx, args.a, args.b)
        elif args.cmd == "axiom-trace":
            res = commands.axiom_trace(ctx, args.target)
        elif args.cmd == "type-skeleton":
            res = commands.type_skeleton(ctx, args.target)
        else:
            others = []
            for path in args.others:
                oc = loader.connect_readonly(path)
                try:
                    for repo in [r for (r,) in oc.execute("SELECT DISTINCT repo FROM nodes")]:
                        others.append((Path(path).name, commands.Ctx(oc, repo)))
                finally:
                    pass
            res = commands.find_skeleton(ctx, args.target, others)
        code = 0
    except commands.QueryError as e:
        res = {"error": str(e), **e.extra}
        code = 3 if e.extra.get("available") is False else 2
    finally:
        conn.close()
    text = commands.to_markdown(res) if args.md and "error" not in res else json.dumps(res, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
    sys.stdout.buffer.write(text.encode("utf-8"))
    return code


def _run_need(args) -> int:
    """`need --run`: plan, then run each batch under the watchdog and load what finished. `--dry-run` only prints."""
    import os
    for flag in ("lean", "dumper", "out_dir"):
        if not getattr(args, flag):
            print("need --run needs --lean, --dumper and --out-dir", file=sys.stderr)
            return 2
    limits = need.Limits(batch_size=args.batch_size)
    conn = loader.connect_readonly(args.db) if args.dry_run else loader.connect(args.db)
    try:
        doc = need.plan(conn, args.repo, args.decl, args.module, args.prefix, args.closure, limits, args.include_too_big)
        if doc["unknown_modules"] or doc["unresolved_declarations"]:
            sys.stdout.buffer.write(need.to_json(doc).encode("utf-8"))
            return 2
        env = dict(os.environ)
        if args.lean_sysroot:
            env["LEAN_SYSROOT"] = args.lean_sysroot

        def command(b):
            return need.dump_command(args.lean, args.dumper, args.repo, b["modules"], args.lean_path, args.sig_max)

        if args.dry_run:
            print("dry run: nothing is started, written or loaded; %d modules in %d batches; skipped as too_big: %d"
                  % (sum(len(b["modules"]) for b in doc["batches"]), len(doc["batches"]), len(doc["skipped_too_big"])))
            print("environment: LEAN_SYSROOT=%s" % (args.lean_sysroot or "(inherited)"))
            print("limits: private bytes %d, C free %d MiB, available %d bytes, start with %d bytes, every %.0f s; "
                  "a killed batch is retried one module per process" % (limits.max_private_bytes, limits.c_free_floor_mib,
                                                                      limits.avail_floor_bytes, limits.start_avail_bytes, args.interval))
            for b in doc["batches"]:
                print("%s> %s  (stdout %s, stderr %s)" % (b["batch"], subprocess.list2cmdline(command(b)),
                      os.path.join(args.out_dir, b["batch"] + ".jsonl"), os.path.join(args.out_dir, b["batch"] + ".err")))
            return 0
        if os.path.exists(args.out_dir):     # a run never mixes with an earlier one
            print("--out-dir exists: %s" % args.out_dir, file=sys.stderr)
            return 2
        need.connect_cache(conn)

        def spawn_for(b):
            def spawn():
                os.makedirs(args.out_dir, exist_ok=True)      # made at the first start, so a refused start leaves nothing behind
                return need.RealProcess(command(b), os.path.join(args.out_dir, b["batch"] + ".jsonl"),
                                        os.path.join(args.out_dir, b["batch"] + ".err"), env)
            return spawn

        def load(b, entry):
            path = os.path.join(args.out_dir, b["batch"] + ".jsonl")
            loader.load_dump(conn, path)
            if args.delete_dumps:
                os.remove(path)

        def record(entry):
            need.import_batch_log(conn, args.repo, [entry])

        result = need.run_plan(doc, spawn_for, need.SystemSampler(), record, load, limits, args.interval)
    finally:
        conn.close()
    print(json.dumps({"entries": len(result["entries"]), "aborted": result["aborted"], "left": result["left"],
                      "statuses": sorted({need.classify(e) for e in result["entries"]})}, sort_keys=True))
    bad = result["aborted"] or any(need.classify(e) != need.OK for e in result["entries"])
    return 3 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="declindex", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("static", help="parse a .lean tree into static JSONL")
    p.add_argument("root"); p.add_argument("--repo", required=True); p.add_argument("--out", required=True)
    p.add_argument("--exclude", action="append", default=[], help="path relative to root (forward slashes) to leave out; repeatable")
    for name, helptext in (("load-dump", "load dumper JSONL (kernel_olean)"), ("load-static", "load static JSONL")):
        p = sub.add_parser(name, help=helptext)
        p.add_argument("db"); p.add_argument("jsonl")
        p.add_argument("--no-strict", action="store_true", help="record kernel-vs-source kind errors instead of failing")
        if name == "load-dump":
            p.add_argument("--allow-missing-values", action="store_true", help="load a dump whose theorems have no value")
    p = sub.add_parser("axcheck-probe", help="write a Lean file of #print axioms commands for a sample of declarations")
    p.add_argument("db"); p.add_argument("--repo", required=True); p.add_argument("--n", type=int, default=20)
    p.add_argument("--out", required=True)
    p = sub.add_parser("axcheck-compare", help="compare the output of that Lean file with the stored axiom lists")
    p.add_argument("db"); p.add_argument("--repo", required=True); p.add_argument("lean_output")
    p = sub.add_parser("load-status", help="join statuses from a JSONL of {decl_id, status, source}")
    p.add_argument("db"); p.add_argument("--repo", required=True); p.add_argument("jsonl")
    p = sub.add_parser("load-overlay", help="load refuted statuses (with the refuting theorem) and notes from a small JSONL overlay")
    p.add_argument("db"); p.add_argument("--repo", required=True); p.add_argument("file")
    p = sub.add_parser("tags", help="static tag pass: the tags a source tree carries (path, header, attributes) plus table statuses, into the `tags` table")
    p.add_argument("db"); p.add_argument("--repo", required=True); p.add_argument("--root", required=True)
    p.add_argument("--paper-id-regex", help="regex over the module path with / separators; group 1 (or the match) becomes `paper_id`")
    p.add_argument("--no-tables", action="store_true", help="do not copy statuses from the index tables")
    p = sub.add_parser("need", help="read-only: which modules still need a kernel dump for these targets, in batches (no Lean is run)")
    p.add_argument("db"); p.add_argument("--repo", required=True)
    p.add_argument("--decl", action="append", default=[], help="declaration id or display name (repeatable)")
    p.add_argument("--module", action="append", default=[], help="module name (repeatable)")
    p.add_argument("--prefix", action="append", default=[], help="every known module under this prefix (repeatable)")
    p.add_argument("--closure", action="store_true", help="also need the in-repo imports of each target")
    p.add_argument("--batch-size", type=int, default=need.Limits.batch_size)
    p.add_argument("--include-too-big", action="store_true", help="plan modules earlier recorded as too_big again")
    p.add_argument("--out", help="write the plan here (written once)")
    p.add_argument("--run", action="store_true", help="run the planned dumps, one process at a time, under the watchdog (needs --lean, --dumper, --out-dir)")
    p.add_argument("--dry-run", action="store_true", help="with --run: print the exact commands and touch nothing")
    p.add_argument("--lean", help="the lean executable of the toolchain that wrote the .olean files")
    p.add_argument("--dumper", help="path of lean/Dump.lean")
    p.add_argument("--out-dir", help="new folder for the dump files and their error logs")
    p.add_argument("--lean-path", action="append", default=[], help="library folder holding .olean files (repeatable; passed as --path)")
    p.add_argument("--lean-sysroot", help="LEAN_SYSROOT for the dump process (must match --lean)")
    p.add_argument("--interval", type=float, default=5.0, help="watchdog sampling period in seconds")
    p.add_argument("--delete-dumps", action="store_true", help="delete a dump file once it is loaded")
    p.add_argument("--sig-max", type=int, default=20000, help="characters of each statement the dumper keeps (its own default, 400, cuts most statements)")
    p = sub.add_parser("cache-import", help="load a runner's batch log (JSON list) into the `cache` table, one row per module per process")
    p.add_argument("db"); p.add_argument("--repo", required=True); p.add_argument("batch_log")
    p = sub.add_parser("check", help="run the dump checklist (CHECKLIST.md) over a loaded index; exit 1 if any item fails")
    p.add_argument("db"); p.add_argument("--repo", required=True)
    p.add_argument("--prefix", action="append", default=[], help="top-level name of the repository (repeatable), to tell its names from library names")
    p.add_argument("--edges", help="JSON file of edges that must be present (see CHECKLIST.md, item c)")
    p.add_argument("--axcheck-output", help="Lean output of the file written by axcheck-probe")
    p.add_argument("--overlay", help="the overlay file whose refuted statements must not show as open")
    p.add_argument("--source-root", help="folder with the .lean files, for the module-system check"); p.add_argument("--out")
    for name, helptext, extra in (
            ("reverse-cone", "everything that names a declaration, with hop distance", ["target"]),
            ("boundary-cut", "is there a directed path between two declarations or modules; if not, the two frontiers", ["a", "b"]),
            ("axiom-trace", "axioms in a declaration's closure with a witness path each (kernel fidelity only)", ["target"]),
            ("type-skeleton", "a normalised shape of the statement, a search hint across repositories", ["target"]),
            ("find-skeleton", "declarations in other indexes with the same skeleton (a hint, not evidence)", ["target"])):
        p = sub.add_parser(name, help=helptext + "; read-only")
        p.add_argument("db")
        for e in extra:
            p.add_argument(e)
        p.add_argument("--repo"); p.add_argument("--md", action="store_true", help="a short Markdown table instead of compact JSON")
        if name == "reverse-cone":
            p.add_argument("--depth", type=int); p.add_argument("--theorems-only", action="store_true"); p.add_argument("--by-module", action="store_true")
        if name == "find-skeleton":
            p.add_argument("--in", dest="others", nargs="+", required=True, help="other index files to search (read-only)")
    p = sub.add_parser("export", help="write the neutral nodes/edges export")
    p.add_argument("db"); p.add_argument("--repo", required=True); p.add_argument("out_dir")
    p.add_argument("--include-external", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "static":
        records = static_lean.parse_tree(args.root, args.repo, tuple(args.exclude))
        static_lean.write_jsonl(records, args.out)
        print(json.dumps(records[-1], sort_keys=True))
        return 0
    if args.cmd in ("reverse-cone", "boundary-cut", "axiom-trace", "type-skeleton", "find-skeleton"):
        return _run_command(args)
    if args.cmd == "need" and args.run:
        return _run_need(args)
    if args.cmd == "need":
        conn = loader.connect_readonly(args.db)
        try:
            result = need.plan(conn, args.repo, args.decl, args.module, args.prefix, args.closure,
                               need.Limits(batch_size=args.batch_size), args.include_too_big)
        finally:
            conn.close()
        text = need.to_json(result)
        sys.stdout.buffer.write(text.encode("utf-8"))
        if args.out:
            with open(args.out, "x", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        return 0 if not result["unknown_modules"] and not result["unresolved_declarations"] else 2
    if args.cmd == "tags":
        from . import tags
        rows, stats = tags.collect(args.root, args.repo, args.paper_id_regex)
        conn = loader.connect(args.db)
        try:
            done = tags.write(conn, args.repo, rows, not args.no_tables)
            summ = tags.summary(conn, args.repo)
        finally:
            conn.close()
        print(json.dumps({**stats, **done}, sort_keys=True))
        for source, key, n, distinct in summ:
            print("%-17s %-16s rows %-7d distinct values %d" % (source, key, n, distinct))
        return 0
    if args.cmd == "check":
        conn = loader.connect_readonly(args.db)
        refuted = []
        if args.overlay:
            refuted = [json.loads(l)["decl_id"] for l in Path(args.overlay).read_text(encoding="utf-8").splitlines()
                       if l.strip() and json.loads(l).get("kind") == "refuted"]
        try:
            text, code = check.run(conn, args.repo, args.prefix, check.load_edges(args.edges) if args.edges else None,
                               args.axcheck_output, refuted, args.source_root)
        finally:
            conn.close()
        sys.stdout.buffer.write(text.encode("utf-8"))
        if args.out:
            with open(args.out, "x", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        return code
    conn = loader.connect(args.db)
    if args.cmd == "load-dump":
        print(json.dumps(loader.load_dump(conn, args.jsonl, not args.no_strict, args.allow_missing_values), sort_keys=True))
    elif args.cmd == "load-static":
        print(json.dumps(loader.load_static(conn, args.jsonl, not args.no_strict), sort_keys=True))
    elif args.cmd == "cache-import":
        print(json.dumps(need.import_batch_log(conn, args.repo, json.loads(Path(args.batch_log).read_text(encoding="utf-8"))), sort_keys=True))
    elif args.cmd == "load-overlay":
        print(json.dumps(loader.load_overlay(conn, args.repo, args.file), sort_keys=True))
    elif args.cmd == "axcheck-probe":
        text, chosen = axcheck.make_probe(conn, args.repo, args.n)
        Path(args.out).write_text(text, encoding="utf-8", newline="\n")
        print(json.dumps({"declarations": len(chosen), "mutual_inductives": sum(1 for c in chosen if c[1] == "mutual"),
                          "inductives": sum(1 for c in chosen if c[1] in ("inductive", "mutual"))}, sort_keys=True))
    elif args.cmd == "axcheck-compare":
        result = axcheck.compare(conn, args.repo, Path(args.lean_output).read_text(encoding="utf-8"))
        print(json.dumps(result, sort_keys=True))
        return 0 if not result["mismatches"] and not result["missing"] else 1
    elif args.cmd == "load-status":
        print(json.dumps(loader.load_status(conn, args.repo, args.jsonl), sort_keys=True))
    else:
        print(json.dumps(export.export_neutral(conn, args.repo, args.out_dir, args.include_external), sort_keys=True))
    conn.commit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
