"""On-demand index: which modules still need a kernel dump, and in which batches (no Lean is run here).

A repository can be indexed with the static parser alone (every module, imports, declarations at `static` fidelity).
A module gets kernel rows only when a dump of it is loaded. `need` answers: for these declarations, modules or prefixes,
which modules have no kernel rows yet, and how should they be dumped so that one process never exceeds the memory
ceiling. The `cache` table records what each earlier dump process cost, so the plan can avoid repeating a failure.

Memory model (measured, not derived): a process pays for loading the imports once, about 6.5 GB for a Mathlib-based
repository before it writes a line, so ten modules in one process cost little more than one. The ceiling is about 12 GB of
private bytes per process. A batch that trips a stop is retried one module per process; a single module that trips a stop
is logged `too_big` and never retried unless the caller asks (`include_too_big`).
"""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import threading
import time
from collections import deque
from dataclasses import asdict, dataclass

from . import schema

GIB = 1024 ** 3

# status of one (module, process) row
OK, KILLED_BATCH, TOO_BIG, FAILED, ABORTED = "ok", "killed_batch", "too_big", "failed", "aborted"
STATUSES = (OK, KILLED_BATCH, TOO_BIG, FAILED, ABORTED)


@dataclass(frozen=True)
class Limits:
    batch_size: int = 10
    max_private_bytes: int = 12 * GIB       # stop a process above this
    c_free_floor_mib: int = 32768           # stop when free space on C falls under this
    avail_floor_bytes: int = int(1.5 * GIB)  # stop when available memory falls under this
    start_avail_bytes: int = 13 * GIB       # start a process only with this much available


def stop_reason(private_bytes: int, c_free_mib: int, avail_bytes: int | None, limits: Limits = Limits()) -> str | None:
    """The reason a running dump process must be stopped, or None. Pure, so the runner and the tests share it."""
    if private_bytes > limits.max_private_bytes:
        return "private bytes %d > %d GB" % (private_bytes, limits.max_private_bytes // GIB)
    if c_free_mib < limits.c_free_floor_mib:
        return "C free %d MiB < %d MiB" % (c_free_mib, limits.c_free_floor_mib)
    if avail_bytes is not None and avail_bytes < limits.avail_floor_bytes:
        return "available memory %d < %d bytes" % (avail_bytes, limits.avail_floor_bytes)
    return None


def may_start(avail_bytes: int | None, c_free_mib: int, limits: Limits = Limits()) -> bool:
    if c_free_mib < limits.c_free_floor_mib:
        return False
    return avail_bytes is None or avail_bytes >= limits.start_avail_bytes


def connect_cache(conn: sqlite3.Connection) -> None:
    conn.executescript(schema.CACHE_DDL)


# ---- the cache table ----------------------------------------------------------------------------------------------

def classify(entry: dict) -> str:
    """Status of one batch-log entry. A stopped multi-module batch is `killed_batch` (its modules are retried one by one);
    a stopped single module is `too_big`; any other non-zero exit is `failed`."""
    if entry.get("status") in STATUSES:        # the live runner has already decided (environment stop, load failure)
        return entry["status"]
    n = len(entry["modules"])
    if entry.get("stopped"):
        return KILLED_BATCH if n > 1 else TOO_BIG
    if entry.get("exit", 0) != 0:
        return FAILED
    return OK


def import_batch_log(conn: sqlite3.Connection, repo: str, entries: list[dict]) -> dict:
    """Load a runner's batch log (a JSON list of {modules, exit, secs, peak_private, c_free_start, c_free_low, avail_low,
    stopped, batch, ...}) into `cache`, one row per module per process. Existing rows with the same key are replaced."""
    connect_cache(conn)
    counts = {s: 0 for s in STATUSES}
    for e in entries:
        status = classify(e)
        batch = str(e["batch"])
        for m in e["modules"]:
            conn.execute("INSERT OR REPLACE INTO cache VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (repo, m, batch, status, len(e["modules"]), e.get("exit"), e.get("secs"), e.get("peak_private"),
                          e.get("c_free_start"), e.get("c_free_low"), e.get("avail_low"), e.get("stopped"),
                          e.get("note") or ("skipped" if e.get("skipped") else None)))
            counts[status] += 1
    conn.commit()
    return {"rows": sum(counts.values()), **counts}


def too_big_modules(conn: sqlite3.Connection, repo: str) -> set[str]:
    try:
        return {m for (m,) in conn.execute("SELECT module FROM cache WHERE repo=? AND status=?", (repo, TOO_BIG))}
    except sqlite3.OperationalError:      # an index written before the cache table existed, opened read-only
        return set()


# ---- the live runner ----------------------------------------------------------------------------------------------
# One dump process at a time. A watchdog thread samples the process every `interval` seconds and kills it the moment
# `stop_reason` says so. A batch stopped for its memory is retried one module per process; a single module stopped for its
# memory is `too_big` and is not retried. A stop for the environment (C free, available memory) ends the whole run: retrying
# would not help and the modules stay planned.

def stop_kind(reason: str | None) -> str | None:
    """'memory' for a process that grew past its ceiling, 'environment' for a machine-wide floor, None for no stop."""
    if reason is None:
        return None
    return "memory" if reason.startswith("private bytes") else "environment"


def run_process(spawn, sampler, limits: Limits = Limits(), interval: float = 5.0, clock=time.monotonic) -> dict:
    """Run one process under the watchdog. `spawn()` returns an object with `pid`, `wait() -> int` and `kill()`;
    `sampler.sample(pid)` returns (private_bytes, c_free_mib, available_bytes or None). Returns the batch-log fields."""
    t0 = clock()
    c_start = sampler.system()[0]
    proc = spawn()
    state = {"peak": 0, "c_low": c_start, "avail_low": None, "stopped": None}
    done = threading.Event()

    def watch() -> None:
        while True:
            private, c_free, avail = sampler.sample(proc.pid)
            state["peak"] = max(state["peak"], private)
            state["c_low"] = c_free if state["c_low"] is None else min(state["c_low"], c_free)
            if avail is not None:
                state["avail_low"] = avail if state["avail_low"] is None else min(state["avail_low"], avail)
            reason = stop_reason(private, c_free, avail, limits)
            if reason:
                state["stopped"] = reason
                proc.kill()
                return
            if done.wait(interval):
                return

    thread = threading.Thread(target=watch, daemon=True, name="declindex-watchdog")
    thread.start()
    rc = proc.wait()
    done.set()
    thread.join()
    return {"exit": rc, "secs": round(clock() - t0, 1), "peak_private": state["peak"], "c_free_start": c_start,
            "c_free_low": state["c_low"], "avail_low": state["avail_low"], "stopped": state["stopped"]}


def dump_command(lean_exe: str, dumper: str, repo: str, modules: list[str], paths=(), sig_max: int | None = None) -> list[str]:
    """The exact command line of one dump process (the same toolchain that wrote the .olean files)."""
    cmd = [lean_exe, "--run", dumper, "--", "--repo", repo, "--target", ",".join(modules), "--progress"]
    for p in paths:
        cmd += ["--path", p]
    if sig_max is not None:
        cmd += ["--sig-max", str(sig_max)]
    return cmd + list(modules)


def run_plan(plan_doc: dict, spawn_for, sampler, record, load, limits: Limits = Limits(), interval: float = 5.0,
             log=print) -> dict:
    """Run every planned batch in order, one process at a time.
    `spawn_for(batch)` -> spawn callable; `record(entry)` stores one cache entry; `load(batch, entry)` loads a finished
    dump into the index (an exception there makes the entry `failed`). Returns the entries and what is left over."""
    queue = deque(plan_doc["batches"])
    entries: list[dict] = []
    aborted = None
    while queue:
        batch = queue.popleft()
        c_free, avail = sampler.system()
        if not may_start(avail, c_free, limits):
            aborted = "not started: C free %d MiB, available %s bytes" % (c_free, avail)
            queue.appendleft(batch)
            break
        entry = run_process(spawn_for(batch), sampler, limits, interval)
        entry.update(batch=batch["batch"], modules=list(batch["modules"]))
        kind = stop_kind(entry["stopped"])
        if kind == "environment":
            entry.update(status=ABORTED, note=entry["stopped"])
        status = classify(entry)
        if status == OK:
            try:
                load(batch, entry)
            except Exception as exc:                       # a cut-off or refused dump is a failure, never a silent success
                entry.update(status=FAILED, note="load: %s" % exc)
                status = FAILED
        record(entry)
        entries.append(entry)
        log("%s %s: %s, peak %.1f GB, %.0f s%s" % (entry["batch"], ",".join(batch["modules"][:2]) + ("..." if len(batch["modules"]) > 2 else ""),
            status, entry["peak_private"] / GIB, entry["secs"], " (" + entry["stopped"] + ")" if entry["stopped"] else ""))
        if status == ABORTED:
            aborted = entry["stopped"]
            break
        if status == KILLED_BATCH:
            queue.extendleft(reversed(retry_after(entry, batch["batch"])))
    return {"entries": entries, "aborted": aborted, "left": [m for b in queue for m in b["modules"]]}


class SystemSampler:
    """Private bytes of the process and its children, free space on the system drive, available memory (psutil)."""
    def __init__(self, drive: str | None = None):
        import psutil
        self._ps, self._drive = psutil, drive or os.environ.get("SystemDrive", "C:") + os.sep

    def system(self) -> tuple[int, int | None]:
        import shutil
        return shutil.disk_usage(self._drive).free // (1024 * 1024), self._ps.virtual_memory().available

    def sample(self, pid: int) -> tuple[int, int, int | None]:
        total = 0
        try:
            root = self._ps.Process(pid)
            for pr in [root] + root.children(recursive=True):
                try:
                    mi = pr.memory_info()
                    total += getattr(mi, "private", None) or mi.rss        # `private` exists on Windows only
                except self._ps.Error:
                    pass
        except self._ps.Error:
            pass
        c_free, avail = self.system()
        return total, c_free, avail


class RealProcess:
    """A dump process with its output going to files; kill() ends the whole process tree."""
    def __init__(self, cmd: list[str], out_path: str, err_path: str, env: dict | None = None):
        self._out, self._err = open(out_path, "xb"), open(err_path, "xb")
        self._p = subprocess.Popen(cmd, stdout=self._out, stderr=self._err, env=env)
        self.pid = self._p.pid

    def wait(self) -> int:
        try:
            return self._p.wait()
        finally:
            self._out.close()
            self._err.close()

    def kill(self) -> None:
        import psutil
        try:
            root = psutil.Process(self.pid)
            for pr in root.children(recursive=True) + [root]:
                try:
                    pr.kill()
                except psutil.Error:
                    pass
        except psutil.Error:
            pass


# ---- what is cached, what a target needs -------------------------------------------------------------------------

def cached_modules(conn: sqlite3.Connection, repo: str) -> set[str]:
    """Modules with kernel rows whose proof bodies were loaded."""
    return {m for (m,) in conn.execute(
        "SELECT module FROM modules WHERE repo=? AND fidelity=? AND COALESCE(bodies_loaded,1)=1",
        (repo, schema.FIDELITY_KERNEL))}


def known_modules(conn: sqlite3.Connection, repo: str) -> set[str]:
    return {m for (m,) in conn.execute("SELECT module FROM modules WHERE repo=?", (repo,))}


def _imports(conn: sqlite3.Connection, repo: str) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for src, dst in conn.execute("SELECT src, dst FROM edges WHERE repo=? AND kind='module_import'", (repo,)):
        out.setdefault(src, set()).add(dst)
    return out


def import_closure(imports: dict[str, set[str]], module: str, in_repo: set[str]) -> tuple[set[str], set[str]]:
    """(in-repo modules reachable from `module` by imports, excluding itself; direct imports outside the repository
    of module and of everything reachable)."""
    seen: set[str] = set()
    external: set[str] = set()
    stack = [module]
    while stack:
        cur = stack.pop()
        for dst in imports.get(cur, ()):
            if dst in in_repo:
                if dst not in seen and dst != module:
                    seen.add(dst)
                    stack.append(dst)
            else:
                external.add(dst)
    return seen, external


def resolve_targets(conn: sqlite3.Connection, repo: str, decls=(), modules=(), prefixes=()) -> tuple[set[str], list[str]]:
    """Modules that hold the named declarations, plus the given modules and every known module under a prefix.
    Returns (modules, names that could not be resolved)."""
    mods: set[str] = set(modules)
    unresolved: list[str] = []
    for d in decls:
        row = conn.execute("SELECT module FROM nodes WHERE repo=? AND decl_id=?", (repo, d)).fetchone()
        if row is None:
            row = conn.execute("SELECT module FROM nodes WHERE repo=? AND display_name=? ORDER BY decl_id LIMIT 1", (repo, d)).fetchone()
        if row is None:
            unresolved.append(d)
        else:
            mods.add(row[0])
    if prefixes:
        for (m,) in conn.execute("SELECT module FROM modules WHERE repo=?", (repo,)):
            if any(m == p or m.startswith(p + ".") for p in prefixes):
                mods.add(m)
    return mods, unresolved


def _jaccard(a: frozenset, b: frozenset) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def group_batches(shapes: dict[str, frozenset], batch_size: int) -> list[list[str]]:
    """Order modules so neighbours share an import closure (greedy nearest neighbour on Jaccard similarity, ties by
    name, start at the module with the smallest closure), then cut the order into batches of at most `batch_size`."""
    left = sorted(shapes, key=lambda m: (len(shapes[m]), m))
    order: list[str] = []
    while left:
        if not order:
            nxt = left[0]
        else:
            last = shapes[order[-1]]
            nxt = min(left, key=lambda m: (-_jaccard(last, shapes[m]), m))
        left.remove(nxt)
        order.append(nxt)
    return [order[i:i + batch_size] for i in range(0, len(order), batch_size)]


def plan(conn: sqlite3.Connection, repo: str, decls=(), modules=(), prefixes=(), with_closure: bool = False,
         limits: Limits = Limits(), include_too_big: bool = False) -> dict:
    """What must be dumped so that every target module has kernel rows. Reads only; no Lean is run.

    With `with_closure` the in-repo imports of each target are needed too (a cone over kernel edges that crosses a module
    boundary needs the kernel rows on both sides)."""
    in_repo = known_modules(conn, repo)
    cached = cached_modules(conn, repo)
    imports = _imports(conn, repo)
    targets, unresolved = resolve_targets(conn, repo, decls, modules, prefixes)
    unknown = sorted(m for m in targets if m not in in_repo)
    targets -= set(unknown)
    wanted = set(targets)
    shapes: dict[str, frozenset] = {}
    closure_of: dict[str, tuple[set[str], set[str]]] = {}
    for m in sorted(targets):
        closure_of[m] = import_closure(imports, m, in_repo)
        if with_closure:
            wanted |= closure_of[m][0]
    for m in sorted(wanted):
        if m not in closure_of:
            closure_of[m] = import_closure(imports, m, in_repo)
    big = too_big_modules(conn, repo)
    skipped_big = sorted(m for m in wanted if m in big and m not in cached) if not include_too_big else []
    need = sorted(m for m in wanted if m not in cached and m not in skipped_big)
    for m in need:
        inside, outside = closure_of[m]
        shapes[m] = frozenset(inside) | frozenset("ext:" + x for x in outside) | {m}
    batches = group_batches(shapes, limits.batch_size)
    return {
        "repo": repo,
        "limits": asdict(limits),
        "targets": len(targets), "wanted": len(wanted),
        "already_cached": sorted(m for m in wanted if m in cached),
        "unknown_modules": unknown, "unresolved_declarations": sorted(unresolved),
        "skipped_too_big": skipped_big,
        "batches": [{"batch": "b%02d" % (i + 1), "modules": b, "dumper_args": {"target": ",".join(b), "modules": b}}
                    for i, b in enumerate(batches)],
        "retry_policy": "a batch stopped by a limit is retried one module per process; a single module stopped by a limit "
                        "is recorded `too_big` and skipped, never retried silently",
    }


def retry_after(entry: dict, batch_id: str) -> list[dict]:
    """The follow-up batches after one process ended: singles for every module of a killed batch, nothing otherwise."""
    status = classify(entry)
    if status != KILLED_BATCH:
        return []
    return [{"batch": "%s-single%02d" % (batch_id, i), "modules": [m], "dumper_args": {"target": m, "modules": [m]}}
            for i, m in enumerate(entry["modules"])]


def to_json(obj: dict) -> str:
    return json.dumps(obj, sort_keys=True, indent=1, ensure_ascii=False) + "\n"
