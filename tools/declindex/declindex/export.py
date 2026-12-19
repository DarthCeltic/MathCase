"""Folded graph view and the neutral export (a plain nodes/edges JSONL)."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

DECL_EDGE_KINDS = ("type_ref", "proof_ref", "taxonomy_bridge")


def root_map(conn: sqlite3.Connection, repo: str) -> dict[str, str]:
    """decl_id -> the non-auxiliary declaration it folds into (itself when it has no present parent)."""
    parents = {d: p for d, p in conn.execute("SELECT decl_id, aux_parent FROM nodes WHERE repo=? AND is_auxiliary=1", (repo,))}
    present = {d for (d,) in conn.execute("SELECT decl_id FROM nodes WHERE repo=?", (repo,))}
    roots: dict[str, str] = {}
    for decl in present:
        cur, seen = decl, set()
        while cur in parents and parents[cur] in present and cur not in seen:
            seen.add(cur)
            cur = parents[cur]
        roots[decl] = cur
    return roots


def folded_edges(conn: sqlite3.Connection, repo: str, pairs_only: bool = False, attribute_to_parent: bool = True):
    """Edges between declarations written by the user, with every generated constant (`_proof_N`, `match_N`, `eq_N`, ...)
    contracted out of the graph. Self-loops are dropped and duplicates removed.

    Rules.
    1. Contraction: an edge into a generated constant `h` is replaced by the edges out of `h`, followed through further
       generated constants, so `A -> A._proof_1 -> B` gives `A -> B`, and `C -> A.match_1 -> D` gives `C -> D` (not `C -> A`).
       The kind of the edge is the kind of its first hop.
    2. Parent: with `attribute_to_parent` the edges out of a generated constant also count as edges of its non-generated
       parent (found by `aux_parent`, followed up through nested helpers), since the helper is part of what elaborating
       the parent produced: `A.eq_1 -> E` gives `A -> E`. A generated constant whose parent is not a declaration of this
       index (a helper of a library name realised in the repository) has no parent: it is only reached by contraction.
       With `attribute_to_parent=False` only rule 1 applies.
    Names that are not nodes of the index (library constants) are kept as edge ends, as before."""
    kind_of = {}
    parents: dict[str, str] = {}
    for d, a, p in conn.execute("SELECT decl_id, is_auxiliary, aux_parent FROM nodes WHERE repo=?", (repo,)):
        kind_of[d] = a
        if a and p:
            parents[d] = p
    roots = root_map(conn, repo)
    gen = {d for d, a in kind_of.items() if a}
    raw_gen: dict[str, list[str]] = {}
    for src, dst in conn.execute(
            "SELECT src, dst FROM edges WHERE repo=? AND src_type='decl' AND dst_type='decl' AND kind IN ('type_ref','proof_ref','taxonomy_bridge')", (repo,)):
        if src in gen:
            raw_gen.setdefault(src, []).append(dst)
    memo: dict[str, frozenset[str]] = {}

    def through(h: str) -> frozenset[str]:
        """Non-generated names (and library names) reached from generated `h` by chains of generated constants."""
        if h in memo:
            return memo[h]
        out, seen, stack = set(), {h}, [h]
        while stack:
            for t in raw_gen.get(stack.pop(), ()):
                if t in gen:
                    if t not in seen:
                        seen.add(t)
                        stack.append(t)
                else:
                    out.add(t)
        memo[h] = frozenset(out)
        return memo[h]

    seen_keys = set()
    for src, dst, kind in conn.execute(
            "SELECT src, dst, kind FROM edges WHERE repo=? AND src_type='decl' AND dst_type='decl'", (repo,)):
        if src not in kind_of:
            continue
        if src in gen:
            x = roots.get(src, src) if attribute_to_parent else src
            if x in gen:
                continue
        else:
            x = src
        for d in (through(dst) if dst in gen else (dst,)):
            if d == x:
                continue
            key = (x, d) if pairs_only else (x, d, kind)
            if key not in seen_keys:
                seen_keys.add(key)
                yield key


def export_neutral(conn: sqlite3.Connection, repo: str, out_dir: str | Path, include_external: bool = False) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    roots = root_map(conn, repo)
    sources = conn.execute("SELECT DISTINCT lean_version FROM sources WHERE repo=? AND fidelity='kernel_olean'", (repo,)).fetchall()
    versions = sorted(v for (v,) in sources if v)
    cols = [c[1] for c in conn.execute("PRAGMA table_info(nodes)")]
    folded: dict[str, dict] = {}
    for row in conn.execute("SELECT * FROM nodes WHERE repo=? ORDER BY decl_id", (repo,)):
        rec = dict(zip(cols, row))
        rec["axioms_used"] = json.loads(rec["axioms_used"] or "[]")
        rec["ind_block"] = json.loads(rec["ind_block"]) if rec.get("ind_block") else None
        # display prefers the readable source signature when the static parser saw the name; both are kept
        rec["display_sig"] = rec.get("type_sig_static") or rec.get("type_sig")
        rec["display_sig_form"] = "source_text" if rec.get("type_sig_static") else rec.get("type_sig_form")
        folded[rec["decl_id"]] = rec
    for decl_id, rec in folded.items():
        root = roots[decl_id]
        if root != decl_id:
            top = folded[root]
            for flag in ("uses_decide", "uses_native_decide", "uses_sorry"):
                top[flag] = int(bool(top.get(flag)) or bool(rec.get(flag)))
            top["axioms_used"] = sorted(set(top["axioms_used"]) | set(rec["axioms_used"]))
            top["folded_auxiliary"] = top.get("folded_auxiliary", 0) + 1
    nodes = [r for d, r in folded.items() if roots[d] == d]
    edges = [{"src": s, "dst": d, "kind": k} for s, d, k in folded_edges(conn, repo)]
    names = {n["decl_id"] for n in nodes}
    external = sorted({e["dst"] for e in edges if e["dst"] not in names})
    if include_external:
        nodes += [{"decl_id": e, "repo": repo, "fidelity": "external", "kind": None} for e in external]
    else:
        edges = [e for e in edges if e["dst"] in names]
    module_edges = [{"src": s, "dst": d, "kind": "module_import"} for s, d in conn.execute(
        "SELECT src, dst FROM edges WHERE repo=? AND kind='module_import' AND dst_in_repo=1 ORDER BY src, dst", (repo,))]
    meta = {"repo": repo, "lean_versions": versions, "node_count": len(nodes), "edge_count": len(edges),
            "module_edge_count": len(module_edges), "external_targets": len(external), "auxiliary_folded": sum(
                1 for d in roots if roots[d] != d), "format": "declindex-neutral-v1",
            "note": "kernel_olean rows record compiled-file content as stored; no proof was re-checked"}
    for name, rows in (("nodes.jsonl", nodes), ("edges.jsonl", edges + module_edges)):
        with open(out / name, "w", encoding="utf-8", newline="\n") as fh:
            for r in rows:
                fh.write(json.dumps(r, sort_keys=True) + "\n")
    (out / "export-meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return meta
