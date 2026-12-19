"""Load dumper JSONL (kernel_olean) and static-parser JSONL (static) into one SQLite file.

Rules enforced here:
- A kernel row is never overwritten by a static row; a kernel row replaces a static one for the same decl_id.
- One repo carries one Lean version; a dump from another version is refused.
- `status` is not a kernel fact: it is joined from a separate table and each status keeps its source.
- Flags are derived from the raw axiom lists and referenced names (see schema.py).
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Iterable

from . import schema


class LoadError(ValueError):
    pass


def connect(path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path))
    conn.executescript(schema.DDL)
    conn.execute("INSERT OR IGNORE INTO meta VALUES ('schema', ?)", (schema.SCHEMA_VERSION,))
    return conn


def connect_readonly(path: str | Path) -> sqlite3.Connection:
    """Open an existing index read-only and immutable: SQLite writes nothing (no journal, no lock file) beside it."""
    uri = Path(path).resolve().as_uri() + "?mode=ro&immutable=1"
    conn = sqlite3.connect(uri, uri=True)
    conn.execute("PRAGMA query_only = ON")
    return conn


def _read_jsonl(path: Path) -> tuple[list[dict], str]:
    raw = path.read_bytes()
    rows = []
    for number, line in enumerate(raw.decode("utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise LoadError(f"{path.name}:{number}: not JSON ({exc.msg})") from exc
    return rows, hashlib.sha256(raw).hexdigest()


def _bool(value) -> int | None:
    return None if value is None else int(bool(value))


def _repo_version(conn: sqlite3.Connection, repo: str) -> str | None:
    row = conn.execute(
        "SELECT lean_version FROM sources WHERE repo=? AND fidelity=? ORDER BY source_id LIMIT 1",
        (repo, schema.FIDELITY_KERNEL)).fetchone()
    return row[0] if row else None


def load_dump(conn: sqlite3.Connection, path: str | Path, strict: bool = True, allow_missing_values: bool = False) -> dict:
    """Load one dumper output file. Returns counts."""
    path = Path(path)
    rows, digest = _read_jsonl(path)
    if not rows or rows[0].get("record") != "header":
        raise LoadError(f"{path.name}: first line is not a header")
    header = rows[0]
    if header.get("schema") != schema.DUMP_SCHEMA:
        raise LoadError(f"{path.name}: unknown dump schema {header.get('schema')!r}")
    if rows[-1].get("record") != "footer":
        raise LoadError(f"{path.name}: no footer (truncated dump)")
    repo, version = header["repo"], header.get("lean_version")
    if not repo or not version:
        raise LoadError(f"{path.name}: header must name the repo and the Lean version")
    known = _repo_version(conn, repo)
    if known is not None and known != version:
        raise LoadError(f"repo {repo!r} already holds Lean {known}; refusing a dump from {version}")
    decls = [r for r in rows if r.get("record") == "decl"]
    if rows[-1].get("decl_count") != len(decls):
        raise LoadError(f"{path.name}: footer count {rows[-1].get('decl_count')} != {len(decls)} decl lines")
    if any("has_value" not in r for r in decls):
        raise LoadError(f"{path.name}: decl lines lack has_value (dump from an older dumper); re-run the dumper")
    footer = rows[-1]
    with_value = sum(1 for r in decls if r["kind"] == "theorem" and r["has_value"])
    without = [r["name"] for r in decls if r["kind"] == "theorem" and not r["has_value"]]
    for key, got in (("theorems_with_value", with_value), ("theorems_without_value", len(without))):
        if key in footer and footer[key] != got:
            raise LoadError(f"{path.name}: footer {key}={footer[key]} but the decl lines give {got}")
    flagged = sorted(m["module"] for m in rows if m.get("record") == "module" and m.get("bodies_loaded") is False)
    if (without or flagged) and not allow_missing_values:
        bad_modules = sorted({r["module"] for r in decls if r["kind"] == "theorem" and not r["has_value"]} | set(flagged))
        raise LoadError(
            f"{path.name}: {len(without)} theorem(s) have no value (e.g. {without[:3]}) in {len(bad_modules)} module(s) "
            f"(e.g. {bad_modules[:3]}); the dumper marked bodies_loaded=false for {len(flagged)}; proof bodies were not loaded, "
            "so references and axioms would be under-reported. Check is_module on the module lines and the import level.")
    cur = conn.execute(
        "INSERT INTO sources (repo, fidelity, lean_version, lean_githash, file_sha256, row_count, note) VALUES (?,?,?,?,?,?,?)",
        (repo, schema.FIDELITY_KERNEL, version, header.get("lean_githash"), digest, len(decls),
         "attrs_checked=%s" % bool(header.get("attrs_checked"))))
    source_id = cur.lastrowid
    inductives = frozenset(r["name"] for r in decls if r["kind"] == "inductive")
    constructors = frozenset(r["name"] for r in decls if r["kind"] == "constructor")
    for mod in (r for r in rows if r.get("record") == "module"):
        conn.execute("INSERT OR REPLACE INTO modules (repo, module, fidelity, lean_version, source_id, is_module, bodies_loaded) VALUES (?,?,?,?,?,?,?)",
                     (repo, mod["module"], schema.FIDELITY_KERNEL, version, source_id, int(bool(mod.get("is_module"))),
                      None if mod.get("bodies_loaded") is None else int(bool(mod["bodies_loaded"]))))
        for imp in mod.get("imports", []):
            conn.execute("INSERT OR REPLACE INTO edges VALUES (?,?,?,?,?,?,?,?,?)",
                         (repo, mod["module"], "module", imp, "module", "module_import", 0,
                          schema.FIDELITY_KERNEL, None))
    checks = {"cross_checked": 0, "disagreements": []}
    unique, repeated = _dedupe_decls(path, decls)
    for r in repeated:
        conn.execute("INSERT OR REPLACE INTO repeated_decls VALUES (?,?,?,?)", (repo, r["name"], r["module"], source_id))
    for r in unique:
        _upsert_kernel_decl(conn, repo, version, source_id, (inductives, constructors), r, bool(header.get("attrs_checked")), checks)
    _finish(conn, repo)
    result = {"repo": repo, "lean_version": version, "decls": len(decls), "repeated_decl_lines": len(repeated), "sha256": digest,
              "theorems_without_value": len(without),
              "modules_with_module_keyword": sum(1 for m in rows if m.get("record") == "module" and m.get("is_module")),
              "cross_checked": checks["cross_checked"], "kind_disagreements": len(checks["disagreements"])}
    _raise_on_errors(conn, checks, strict, result)
    return result


_SAME_FIELDS = ("kind", "type_sig", "type_sig_len", "type_refs", "proof_refs", "axioms", "has_value", "ind_all",
                "is_unsafe", "is_partial", "is_private")


def _own_private_prefix_removed(refs, module):
    """Lean names a private auxiliary of a module `M` as `_private.M.0.<name>`. A theorem realised in several
    modules refers to the copy of the auxiliary that belongs to the module it was realised in, so the references
    differ only by that module name. Only the prefix of the row's own module is removed; a reference to a
    private name of any other module is compared as it is."""
    head = "_private." + module + ".0."
    return [("_private.0." + x[len(head):] if x.startswith(head) else x) for x in refs]


def _field_for_compare(r, f):
    v = r.get(f)
    if f in ("type_refs", "proof_refs") and v:
        return _own_private_prefix_removed(v, r["module"])
    return v


def _dedupe_decls(path, decls):
    """A constant can appear in the constants of several modules: Lean realises auxiliary theorems such as
    `f.eq_1` in each module that unfolds `f`, under the same name. Keep the first line (its module is the node's
    module) and record the others; lines with the same name but different content are a hard error, so two
    different declarations can never be merged silently. References to the row's own module's private auxiliaries
    (`_private.<module>.0.…`) are compared without the module name, since each realising module has its own copy."""
    first: dict[str, dict] = {}
    repeated = []
    for r in decls:
        seen = first.get(r["name"])
        if seen is None:
            first[r["name"]] = r
            continue
        for f in _SAME_FIELDS:
            if _field_for_compare(seen, f) != _field_for_compare(r, f):
                raise LoadError(f"{Path(path).name}: {r['name']} appears in {seen['module']} and {r['module']} with different "
                                f"{f}; refusing to merge two different declarations under one name")
        repeated.append(r)
    return list(first.values()), repeated


def _upsert_kernel_decl(conn, repo, version, source_id, ind_ctor, r, attrs_checked, checks):
    inductives, constructors = ind_ctor
    name = r["name"]
    axioms = sorted(r.get("axioms", []))
    type_refs, proof_refs = r.get("type_refs", []), r.get("proof_refs", [])
    parent = None if r["kind"] == "constructor" else schema.aux_parent(name, inductives, constructors)
    conn.execute("DELETE FROM edges WHERE repo=? AND src=? AND src_type='decl' AND kind IN ('type_ref','proof_ref')",
                 (repo, name))
    prev = conn.execute("SELECT fidelity, kind, type_sig, type_sig_static, status, status_source FROM nodes WHERE repo=? AND decl_id=?",
                        (repo, name)).fetchone()
    static_sig = None
    status = status_source = None
    if prev:
        status, status_source = prev[4], prev[5]
        if prev[0] == schema.FIDELITY_STATIC:
            static_sig = prev[2]
            _record_kind_check(conn, repo, name, r["kind"], prev[1], r.get("has_value"), checks)
        else:
            static_sig = prev[3]
    conn.execute(
        "INSERT OR REPLACE INTO nodes (repo, decl_id, display_name, module, kind, fidelity, status, status_source,"
        " axioms_used, axioms_complete, uses_decide, uses_native_decide, native_tactic, uses_sorry, type_sig,"
        " type_sig_form, is_auxiliary, aux_parent, is_private, is_unsafe, is_partial, extern_attr, implemented_by,"
        " source_id, type_sig_static, has_value, ind_block, type_sig_len) VALUES (?,?,?,?,?,?,?,?,?,1,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (repo, name, schema.private_user_name(name), r["module"], r["kind"], schema.FIDELITY_KERNEL, status, status_source,
         json.dumps(axioms), int(schema.uses_decide(proof_refs)), int(schema.uses_native_decide(axioms)),
         schema.native_tactic(axioms), int(schema.uses_sorry(axioms)), r.get("type_sig"), "kernel_expr",
         int(parent is not None), parent, int(bool(r.get("is_private"))), _bool(r.get("is_unsafe")),
         _bool(r.get("is_partial")), _bool(r.get("extern")) if attrs_checked else None,
         r.get("implemented_by") if attrs_checked else None, source_id, static_sig, _bool(r.get("has_value")),
         json.dumps(r["ind_all"]) if r.get("ind_all") else None, r.get("type_sig_len")))
    for kind, refs in (("type_ref", type_refs), ("proof_ref", proof_refs)):
        for dst in sorted(set(refs)):
            if dst != name:
                conn.execute("INSERT OR REPLACE INTO edges VALUES (?,?,?,?,?,?,?,?,?)",
                             (repo, name, "decl", dst, "decl", kind, 0, schema.FIDELITY_KERNEL, None))


def load_static(conn: sqlite3.Connection, path: str | Path, strict: bool = True) -> dict:
    """Load static-parser output. Static rows never replace kernel rows."""
    path = Path(path)
    rows, digest = _read_jsonl(path)
    if not rows or rows[0].get("record") != "header" or rows[0].get("fidelity") != schema.FIDELITY_STATIC:
        raise LoadError(f"{path.name}: not a static-parser file")
    repo = rows[0]["repo"]
    decls = [r for r in rows if r.get("record") == "decl"]
    cur = conn.execute(
        "INSERT INTO sources (repo, fidelity, lean_version, lean_githash, file_sha256, row_count, note) VALUES (?,?,?,?,?,?,?)",
        (repo, schema.FIDELITY_STATIC, None, None, digest, len(decls), rows[0].get("note")))
    source_id = cur.lastrowid
    taken, skipped = 0, 0
    checks = {"cross_checked": 0, "disagreements": []}
    for mod in (r for r in rows if r.get("record") == "module"):
        conn.execute("INSERT OR IGNORE INTO modules (repo, module, fidelity, lean_version, source_id) VALUES (?,?,?,?,?)",
                     (repo, mod["module"], schema.FIDELITY_STATIC, None, source_id))
        for imp in mod.get("imports", []):
            conn.execute("INSERT OR IGNORE INTO edges VALUES (?,?,?,?,?,?,?,?,?)",
                         (repo, mod["module"], "module", imp, "module", "module_import", 0, schema.FIDELITY_STATIC, None))
    for r in decls:
        name = r["name"]
        existing = conn.execute("SELECT fidelity, kind, has_value FROM nodes WHERE repo=? AND decl_id=?", (repo, name)).fetchone()
        if existing and existing[0] == schema.FIDELITY_KERNEL:
            skipped += 1
            _record_kind_check(conn, repo, name, existing[1], r["kind"], existing[2], checks)
            conn.execute("UPDATE nodes SET type_sig_static=? WHERE repo=? AND decl_id=?", (r.get("type_sig"), repo, name))
            continue
        conn.execute("DELETE FROM edges WHERE repo=? AND src=? AND src_type='decl' AND kind IN ('type_ref','proof_ref')",
                     (repo, name))
        axioms = sorted(r.get("axioms", []))
        conn.execute(
            "INSERT OR REPLACE INTO nodes (repo, decl_id, display_name, module, kind, fidelity, axioms_used, axioms_complete,"
            " uses_decide, uses_native_decide, native_tactic, uses_sorry, type_sig, type_sig_form, is_auxiliary, aux_parent,"
            " is_private, source_id) VALUES (?,?,?,?,?,?,?,0,?,?,?,?,?,?,?,?,?,?)",
            (repo, name, schema.private_user_name(name), r["module"], r["kind"], schema.FIDELITY_STATIC,
             json.dumps(axioms), _bool(r.get("uses_decide")), _bool(r.get("uses_native_decide")),
             r.get("native_tactic"), _bool(r.get("uses_sorry")), r.get("type_sig"), "source_text",
             int(bool(r.get("is_auxiliary"))), r.get("aux_parent"), int(bool(r.get("is_private"))), source_id))
        for kind, refs in (("type_ref", r.get("type_refs", [])), ("proof_ref", r.get("proof_refs", []))):
            for dst in sorted(set(refs)):
                if dst != name:
                    conn.execute("INSERT OR REPLACE INTO edges VALUES (?,?,?,?,?,?,?,?,?)",
                                 (repo, name, "decl", dst, "decl", kind, 0, schema.FIDELITY_STATIC, None))
        taken += 1
    _finish(conn, repo)
    result = {"repo": repo, "static_rows_taken": taken, "static_rows_skipped_kernel_wins": skipped, "sha256": digest,
              "cross_checked": checks["cross_checked"], "kind_disagreements": len(checks["disagreements"])}
    _raise_on_errors(conn, checks, strict, result)
    return result


def _record_kind_check(conn, repo, decl_id, kernel_kind, static_kind, has_value, checks) -> None:
    """Both parsers saw this name: count the comparison and keep any disagreement in a table (the kernel row stays)."""
    checks["cross_checked"] += 1
    found = schema.kind_disagreement(kernel_kind, static_kind)
    if found is None:
        conn.execute("DELETE FROM kind_disagreements WHERE repo=? AND decl_id=?", (repo, decl_id))
        return
    severity, note = found
    conn.execute("INSERT OR REPLACE INTO kind_disagreements VALUES (?,?,?,?,?,?,?)",
                 (repo, decl_id, kernel_kind, static_kind, _bool(has_value), severity, note))
    checks["disagreements"].append((decl_id, severity))


def _raise_on_errors(conn, checks, strict, result) -> None:
    errors = [d for d, sev in checks["disagreements"] if sev == "error"]
    conn.commit()                                       # the table is kept even when the load then fails loudly
    if errors and strict:
        raise LoadError(f"{len(errors)} declaration(s) are axioms in the kernel row but theorems or defs in the source "
                        f"(e.g. {errors[:3]}); see kind_disagreements. Proof bodies may be missing from the loaded modules.")


def load_status(conn: sqlite3.Connection, repo: str, path: str | Path) -> dict:
    """Join statuses from a JSONL table: {decl_id, status, source}. Nothing is inferred."""
    rows, _ = _read_jsonl(Path(path))
    unknown = []
    for r in rows:
        if r["status"] not in schema.STATUS_VALUES:
            raise LoadError(f"status {r['status']!r} for {r['decl_id']!r} is not one of {schema.STATUS_VALUES}")
        if not r.get("source"):
            raise LoadError(f"status for {r['decl_id']!r} has no source")
        conn.execute("INSERT OR REPLACE INTO status_table VALUES (?,?,?,?)", (repo, r["decl_id"], r["status"], r["source"]))
    conn.execute(
        "UPDATE nodes SET status=(SELECT status FROM status_table s WHERE s.repo=nodes.repo AND s.decl_id=nodes.decl_id),"
        " status_source=(SELECT source FROM status_table s WHERE s.repo=nodes.repo AND s.decl_id=nodes.decl_id)"
        " WHERE repo=?", (repo,))
    for r in rows:
        if not conn.execute("SELECT 1 FROM nodes WHERE repo=? AND decl_id=?", (repo, r["decl_id"])).fetchone():
            unknown.append(r["decl_id"])
    return {"status_rows": len(rows), "status_ids_without_node": sorted(unknown)}


def load_overlay(conn: sqlite3.Connection, repo: str, path: str | Path) -> dict:
    """Load a small hand-kept overlay: lines {"kind": "refuted", "decl_id", "refuted_by", "note"?} and
    {"kind": "note", "decl_id", "note", "refuted_by"?}. A refuted statement takes status `refuted` and its source names the
    refuting theorem, which must exist in the index as a theorem (otherwise the load fails). A note is free text kept beside
    the declaration and never changes its status. Run this after the status join so `refuted` replaces `open`."""
    rows, _ = _read_jsonl(Path(path))
    refuted, notes, replaced_open = 0, 0, []
    for r in rows:
        decl = conn.execute("SELECT status FROM nodes WHERE repo=? AND decl_id=?", (repo, r["decl_id"])).fetchone()
        if decl is None:
            raise LoadError(f"overlay names {r['decl_id']!r}, which is not in the index")
        by = r.get("refuted_by")
        if by is not None:
            kind = conn.execute("SELECT kind FROM nodes WHERE repo=? AND decl_id=?", (repo, by)).fetchone()
            if kind is None or kind[0] != "theorem":
                raise LoadError(f"{r['decl_id']!r}: refuting declaration {by!r} is not a theorem in the index")
        if r["kind"] == "refuted":
            if by is None:
                raise LoadError(f"{r['decl_id']!r}: a refuted status needs refuted_by (the refuting theorem)")
            if decl[0] == "open":
                replaced_open.append(r["decl_id"])
            conn.execute("INSERT OR REPLACE INTO status_table VALUES (?,?,?,?)", (repo, r["decl_id"], "refuted", f"refuted by theorem {by}"))
            conn.execute("UPDATE nodes SET status='refuted', status_source=? WHERE repo=? AND decl_id=?",
                         (f"refuted by theorem {by}", repo, r["decl_id"]))
            refuted += 1
        elif r["kind"] == "note":
            conn.execute("INSERT OR REPLACE INTO notes VALUES (?,?,?,?)", (repo, r["decl_id"], r["note"],
                         f"theorem {by}" if by else r.get("source", "overlay")))
            notes += 1
        else:
            raise LoadError(f"unknown overlay kind {r['kind']!r}")
    conn.commit()
    return {"refuted": refuted, "notes": notes, "replaced_open_status": sorted(replaced_open)}


def load_bridge(conn: sqlite3.Connection, repo: str, rows: Iterable[dict]) -> int:
    """Adapter hook for taxonomy_bridge edges: rows are {src, dst, source}. The taxonomy's real format is not fixed yet."""
    count = 0
    for r in rows:
        conn.execute("INSERT OR REPLACE INTO edges VALUES (?,?,?,?,?,?,?,?,?)",
                     (repo, r["src"], "decl", r["dst"], r.get("dst_type", "decl"), "taxonomy_bridge", 0,
                      r.get("fidelity", "static"), r.get("source")))
        count += 1
    _finish(conn, repo)
    return count


def _resolve_aux_parents(conn: sqlite3.Connection, repo: str) -> dict:
    """Point a generated constant at the declaration it belongs to when the name-derived parent is not a node.

    In a module-system build the helpers of a public declaration `X` are private: `_private.M.0.X._proof_1`, whose
    name-derived parent `_private.M.0.X` does not exist; the parent is `X`. A helper realised in one module for a
    private declaration of another has the parent `_private.N.0.X`. Both are found by the user-visible name: the public
    form first, then the single other node with the same user-visible name. A helper whose parent is still not found
    (a helper of a library constant, for example `List.any.eq_1`) keeps its name-derived parent and is counted by the checklist."""
    ids = {d for (d,) in conn.execute("SELECT decl_id FROM nodes WHERE repo=?", (repo,))}
    by_user: dict[str, list[str]] = {}
    for d in ids:
        by_user.setdefault(schema.private_user_name(d), []).append(d)
    fixed = {"public_form": 0, "single_twin": 0, "unresolved": 0}
    for decl_id, parent in list(conn.execute("SELECT decl_id, aux_parent FROM nodes WHERE repo=? AND is_auxiliary=1", (repo,))):
        if not parent or parent in ids:
            continue
        user = schema.private_user_name(parent)
        if user != parent and user in ids:
            new, how = user, "public_form"
        else:
            twins = [x for x in by_user.get(user, ()) if x != decl_id]
            new, how = (twins[0], "single_twin") if len(twins) == 1 else (None, "unresolved")
        fixed[how] += 1
        if new:
            conn.execute("UPDATE nodes SET aux_parent=? WHERE repo=? AND decl_id=?", (new, repo, decl_id))
    return fixed


def _finish(conn: sqlite3.Connection, repo: str) -> None:
    """Recompute dst_in_repo and the degree columns (folded for ordinary nodes, raw for auxiliary ones)."""
    _resolve_aux_parents(conn, repo)
    conn.execute("UPDATE edges SET dst_in_repo = CASE WHEN dst_type='module' THEN "
                 "EXISTS(SELECT 1 FROM modules m WHERE m.repo=edges.repo AND m.module=edges.dst) ELSE "
                 "EXISTS(SELECT 1 FROM nodes n WHERE n.repo=edges.repo AND n.decl_id=edges.dst) END WHERE repo=?", (repo,))
    from .export import folded_edges
    nodes = {r[0]: r[1] for r in conn.execute("SELECT decl_id, aux_parent FROM nodes WHERE repo=?", (repo,))}
    out_deg: dict[str, set] = {}
    in_deg: dict[str, set] = {}
    for src, dst in folded_edges(conn, repo, pairs_only=True):
        out_deg.setdefault(src, set()).add(dst)
        if dst in nodes:
            in_deg.setdefault(dst, set()).add(src)
    for decl_id in nodes:
        conn.execute("UPDATE nodes SET in_degree=?, out_degree=? WHERE repo=? AND decl_id=?",
                     (len(in_deg.get(decl_id, ())), len(out_deg.get(decl_id, ())), repo, decl_id))
    conn.commit()
