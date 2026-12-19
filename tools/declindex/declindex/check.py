"""Regression checklist for a loaded index (see CHECKLIST.md). Every dump should pass it before anyone uses the numbers.

Each item returns PASS, FAIL, NOT RUN (the input it needs was not given) or N/A (the index holds no kernel rows, so a
kernel-only check cannot apply). The command exits non-zero when any item FAILs; NOT RUN is reported, never counted as a pass.
"""
from __future__ import annotations

import collections
import json
import re
import sqlite3
from pathlib import Path

from . import axcheck, schema
from .export import folded_edges

STANDARD_AXIOMS = ("propext", "Classical.choice", "Quot.sound")

def load_edges(path):
    """Read a required-edges file: {"namespace": "A.B.", "edges": [{"source": "x.y", "targets": ["z"]}]}.
    Names are written relative to the namespace, which may be empty. Returns (namespace, [(source, [targets])])."""
    import json
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    namespace = doc.get("namespace", "")
    edges = []
    for item in doc["edges"]:
        if not isinstance(item.get("source"), str) or not item.get("targets"):
            raise ValueError("each edge needs a source name and a non-empty list of targets")
        edges.append((item["source"], list(item["targets"])))
    return namespace, edges


class Result:
    def __init__(self, item: str, title: str):
        self.item, self.title, self.state, self.lines = item, title, "PASS", []

    def fail(self, text: str):
        self.state = "FAIL"
        self.lines.append(text)

    def say(self, text: str):
        self.lines.append(text)

    def mark(self, state: str, text: str):
        self.state = state
        self.lines.append(text)


def _kernel_rows(conn, repo) -> int:
    return conn.execute("SELECT COUNT(*) FROM nodes WHERE repo=? AND fidelity='kernel_olean'", (repo,)).fetchone()[0]


def item_a(conn, repo) -> Result:
    r = Result("a", "Completeness")
    if not _kernel_rows(conn, repo):
        r.mark("N/A", "no kernel_olean rows in this index")
        return r
    expected = conn.execute("SELECT COALESCE(SUM(row_count),0) FROM sources WHERE repo=? AND fidelity='kernel_olean'", (repo,)).fetchone()[0]
    loaded = _kernel_rows(conn, repo)
    repeated = conn.execute("SELECT COUNT(*) FROM repeated_decls WHERE repo=?", (repo,)).fetchone()[0]
    names = conn.execute("SELECT COUNT(DISTINCT decl_id) FROM repeated_decls WHERE repo=?", (repo,)).fetchone()[0]
    r.say("declarations the dump footers promised: %d; kernel rows loaded: %d; further lines of the same name in other modules "
          "(identical content, checked at load): %d lines for %d names" % (expected, loaded, repeated, names))
    if expected != loaded + repeated:
        r.fail("count mismatch")
    bad = [d for (d,) in conn.execute("SELECT decl_id FROM nodes WHERE repo=? AND fidelity='kernel_olean' AND kind='theorem' AND COALESCE(has_value,0)=0", (repo,))]
    r.say("theorems without a value: %d" % len(bad))
    if bad:
        r.fail("theorems without a value, e.g. %s" % bad[:3])
    gen = conn.execute("SELECT COUNT(*) FROM nodes WHERE repo=? AND fidelity='kernel_olean' AND is_auxiliary=1", (repo,)).fetchone()[0]
    parentless = [d for (d,) in conn.execute(
        "SELECT decl_id FROM nodes n WHERE repo=? AND fidelity='kernel_olean' AND is_auxiliary=1 AND "
        "(aux_parent IS NULL OR NOT EXISTS (SELECT 1 FROM nodes p WHERE p.repo=n.repo AND p.decl_id=n.aux_parent))", (repo,))]
    if gen:
        r.say("generated constants (by name structure): %d; user-declared: %d; generated constants whose parent is not a declaration of this index: %d%s"
              % (gen, conn.execute("SELECT COUNT(*) FROM nodes WHERE repo=? AND fidelity='kernel_olean' AND is_auxiliary=0", (repo,)).fetchone()[0],
                 len(parentless), (" (e.g. %s)" % ", ".join(parentless[:3])) if parentless else ""))
    sev = conn.execute("SELECT severity, COUNT(*) FROM kind_disagreements WHERE repo=? GROUP BY severity", (repo,)).fetchall()
    r.say("kind disagreements by severity: %s" % (dict(sev) or "none"))
    for decl, kk, sk, severity, note in conn.execute("SELECT decl_id, kernel_kind, static_kind, severity, note FROM kind_disagreements WHERE repo=?", (repo,)):
        r.say("- %s: kernel %s, source %s, %s: %s" % (decl, kk, sk, severity, note))
        if severity == "error":
            r.fail("severe disagreement on %s is not explained away" % decl)
    return r


def item_b(conn, repo, prefixes) -> Result:
    r = Result("b", "Edges resolve across modules")
    modules = {m for (m,) in conn.execute("SELECT module FROM modules WHERE repo=?", (repo,))}
    nodes = {d for (d,) in conn.execute("SELECT decl_id FROM nodes WHERE repo=?", (repo,))}
    prefixes = tuple(prefixes)
    dangling, belonging = collections.Counter(), 0

    def belongs(name: str) -> bool:
        m = re.match(r"_private\.(.+?)\.0\.", name)
        if m:
            return m.group(1) in modules or m.group(1).startswith(prefixes)
        return bool(prefixes) and name.startswith(tuple(p if p.endswith(".") else p + "." for p in prefixes))

    for src, dst in conn.execute("SELECT src, dst FROM edges WHERE repo=? AND src_type='decl' AND dst_type='decl'", (repo,)):
        if belongs(dst):
            belonging += 1
            if dst not in nodes:
                dangling[dst] += 1
    mod_dangling = [d for (d,) in conn.execute("SELECT DISTINCT dst FROM edges WHERE repo=? AND kind='module_import'", (repo,))
                    if prefixes and d.startswith(tuple(p if p.endswith(".") else p + "." for p in prefixes)) and d not in modules]
    r.say("edge targets that belong to the repository (names under %s, or private names of its modules): %d edges; "
          "dangling targets: %d (%d distinct)" % (", ".join(prefixes) or "(no prefix given)", belonging, sum(dangling.values()), len(dangling)))
    r.say("module imports of repository modules that are not in the index: %d" % len(mod_dangling))
    if not prefixes:
        r.mark("NOT RUN", "give --prefix (the repository's top-level name) so in-repository targets can be told from library ones")
    elif dangling or mod_dangling:
        r.fail("dangling: %s %s" % (list(dangling)[:5], mod_dangling[:5]))
    return r


def _find(conn, repo, decl_id):
    row = conn.execute("SELECT decl_id FROM nodes WHERE repo=? AND decl_id=?", (repo, decl_id)).fetchone()
    return row[0] if row else None


def item_c(conn, repo, edges) -> Result:
    r = Result("c", "Required edges")
    if not edges:
        r.mark("NOT RUN", "pass --edges FILE to require named edges")
        return r
    namespace, required = edges
    present = {(s, d) for s, d, k in folded_edges(conn, repo) if k in ("type_ref", "proof_ref")}
    for src, targets in required:
        s = namespace + src
        if _find(conn, repo, s) is None:
            r.fail("%s: source declaration missing from the index" % src)
            continue
        for t in targets:
            ok = (s, namespace + t) in present
            r.say("%s %s -> %s" % ("present" if ok else "MISSING", src, t))
            if not ok:
                r.fail("missing edge %s -> %s" % (src, t))
    return r


def item_d(conn, repo, axcheck_output: str | None) -> Result:
    r = Result("d", "Axiom footprints")
    if not _kernel_rows(conn, repo):
        r.mark("N/A", "no kernel_olean rows (a static index only approximates axioms)")
        return r
    counts: collections.Counter = collections.Counter()
    users: dict[str, list[str]] = collections.defaultdict(list)
    for decl, axioms in conn.execute("SELECT decl_id, axioms_used FROM nodes WHERE repo=? AND fidelity='kernel_olean' AND is_auxiliary=0", (repo,)):
        for a in json.loads(axioms or "[]"):
            counts[a] += 1
            users[a].append(decl)
    r.say("distinct axioms across the repository (declarations that use each, auxiliary constants folded into their parent):")
    for a, n in sorted(counts.items(), key=lambda t: (-t[1], t[0])):
        r.say("- `%s`: %d" % (a, n))
    if not counts:
        r.say("- none (no declaration depends on any axiom)")
    watch = ["sorryAx", "Lean.ofReduceBool", "Lean.trustCompiler"]
    native = sorted(a for a in counts if schema.NATIVE_COMPONENT in a.split("."))
    other = sorted(a for a in counts if a not in STANDARD_AXIOMS and a not in watch and a not in native)
    for label, names in (("explicit rows", watch), ("per-use native axioms (a `_native` name component)", native), ("axioms outside the three standard ones", other)):
        r.say("%s:" % label)
        if not names:
            r.say("- none")
        for a in names:
            deps = users.get(a, [])
            r.say("- `%s`: %d declarations%s" % (a, len(deps), (": " + ", ".join(deps[:10]) + (" ..." if len(deps) > 10 else "")) if deps else ""))
    if axcheck_output is None:
        r.mark("NOT RUN", "the `#print axioms` comparison needs the Lean output file (--axcheck-output); build the probe with `axcheck-probe`")
    else:
        res = axcheck.compare(conn, repo, Path(axcheck_output).read_text(encoding="utf-8"))
        r.say("`#print axioms` comparison: compared %d, matched %d, mismatches %d, not in index %d" % (
            res["compared"], res["matched"], len(res["mismatches"]), len(res["missing"])))
        if res["compared"] < 20:
            r.fail("fewer than 20 declarations were compared")
        if res["mismatches"] or res["missing"]:
            r.fail("axiom lists differ from `#print axioms`: %s" % (res["mismatches"][:2] or res["missing"][:3]))
    return r


def item_e(conn, repo, refuted_ids) -> Result:
    r = Result("e", "Status overlay: refuted statements never show as open")
    bad = []
    for d in refuted_ids:
        row = conn.execute("SELECT status, status_source FROM nodes WHERE repo=? AND decl_id=?", (repo, d)).fetchone()
        if row is None:
            bad.append("%s is not in the index" % d)
        elif row[0] != "refuted":
            bad.append("%s has status %r" % (d, row[0]))
    rows = conn.execute("SELECT decl_id, status_source FROM nodes WHERE repo=? AND status='refuted' ORDER BY decl_id", (repo,)).fetchall()
    r.say("refuted statements: %d" % len(rows))
    for d, src in rows:
        r.say("- %s (%s)" % (d, src))
    notes = conn.execute("SELECT decl_id, note FROM notes WHERE repo=? ORDER BY decl_id", (repo,)).fetchall()
    for d, n in notes:
        r.say("note on %s: %s" % (d, n))
    still_open = [d for d in refuted_ids if (conn.execute("SELECT status FROM nodes WHERE repo=? AND decl_id=?", (repo, d)).fetchone() or [None])[0] == "open"]
    if bad or still_open:
        r.fail("; ".join(bad) or "still open: %s" % still_open)
    if not refuted_ids:
        r.mark("NOT RUN", "no list of refuted statements was given (--refuted-ids / the overlay file)")
    return r


def _module_header(text: str) -> dict:
    code = re.sub(r"/-.*?-/", "", text, flags=re.S)
    code = re.sub(r"--[^\n]*", "", code)
    lines = [l.strip() for l in code.splitlines() if l.strip()]
    return {"starts_with_module": bool(lines) and lines[0] == "module",
            "public_imports": sum(1 for l in lines if l.startswith("public import ")),
            "plain_imports": sum(1 for l in lines if re.match(r"import\s+(?!all\b)", l)),
            "import_all": sum(1 for l in lines if re.match(r"import\s+all\b", l)),
            "expose_public_section": any(l.startswith("@[expose] public section") for l in lines)}


def item_f(conn, repo, source_root: str | None) -> Result:
    r = Result("f", "Module system")
    kernel = _kernel_rows(conn, repo)
    if kernel:
        per = conn.execute(
            "SELECT m.module, m.is_module, SUM(n.kind='theorem'), SUM(n.kind='theorem' AND COALESCE(n.has_value,0)=1), m.bodies_loaded "
            "FROM modules m LEFT JOIN nodes n ON n.repo=m.repo AND n.module=m.module AND n.fidelity='kernel_olean' WHERE m.repo=? GROUP BY m.module", (repo,)).fetchall()
        mods = sum(1 for p in per if p[1])
        short = [p[0] for p in per if (p[2] or 0) > (p[3] or 0) or p[4] == 0]
        r.say("modules with the `module` keyword: %d of %d; modules whose theorems all carry a value: %d of %d" % (
            mods, len(per), len(per) - len(short), len(per)))
        if short:
            r.fail("modules with theorems that have no value (proof bodies not loaded): %s" % short[:5])
    else:
        r.say("no kernel rows: per-module body loading cannot be checked")
    if source_root is None:
        r.mark("NOT RUN" if not r.state == "FAIL" else "FAIL", "pass --source-root to check that each source file starts with `module`, uses `public import` and `@[expose] public section`")
        return r
    files = [p for p in sorted(Path(source_root).rglob("*.lean")) if ".lake" not in p.parts]
    heads = {p: _module_header(p.read_text(encoding="utf-8")) for p in files}
    not_module = [p.name for p, h in heads.items() if not h["starts_with_module"]]
    plain = [p.name for p, h in heads.items() if h["plain_imports"]]
    no_expose = [p.name for p, h in heads.items() if not h["expose_public_section"]]
    import_all = [p.name for p, h in heads.items() if h["import_all"]]
    r.say("source files: %d; start with `module`: %d; with a plain private `import X`: %d; with `@[expose] public section`: %d" % (
        len(files), len(files) - len(not_module), len(plain), len(files) - len(no_expose)))
    r.say("files using `import all` (a deliberate form that reads private bodies; allowed, listed here): %d%s" % (
        len(import_all), (": " + ", ".join(import_all[:12]) + (" ..." if len(import_all) > 12 else "")) if import_all else ""))
    if not_module or plain or no_expose:
        r.fail("files not in module-system form: no `module` %s, plain import %s, no expose %s" % (not_module[:3], plain[:3], no_expose[:3]))
    return r


def run(conn: sqlite3.Connection, repo: str, prefixes=(), edges=None, axcheck_output: str | None = None,
        refuted_ids=(), source_root: str | None = None) -> tuple[str, int]:
    results = [item_a(conn, repo), item_b(conn, repo, prefixes), item_c(conn, repo, edges), item_d(conn, repo, axcheck_output),
               item_e(conn, repo, list(refuted_ids)), item_f(conn, repo, source_root)]
    out = ["# Dump checklist for `%s`" % repo, "", "| item | check | result |", "|---|---|---|"]
    out += ["| %s | %s | %s |" % (x.item, x.title, x.state) for x in results]
    for x in results:
        out += ["", "## %s. %s: %s" % (x.item, x.title, x.state), ""] + (["%s" % l if l.startswith("- ") else l for l in x.lines] or ["(nothing to report)"])
    failed = sum(1 for x in results if x.state == "FAIL")
    out += ["", "Result: %d failed, %d not run, %d not applicable." % (
        failed, sum(1 for x in results if x.state == "NOT RUN"), sum(1 for x in results if x.state == "N/A"))]
    return "\n".join(out) + "\n", (1 if failed else 0)
