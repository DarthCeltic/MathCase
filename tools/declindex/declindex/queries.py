"""Read-only questions over a loaded index: reverse-dependency cones and nearest labelled module.

Edges used are the folded type_ref/proof_ref edges. For a static-only index those are name matches, not kernel facts.
"""
from __future__ import annotations

import collections
import sqlite3

from .export import folded_edges


def _reverse_adjacency(conn: sqlite3.Connection, repo: str, kinds=("type_ref", "proof_ref")):
    rev: dict[str, set[str]] = collections.defaultdict(set)
    for src, dst, kind in folded_edges(conn, repo):
        if kind in kinds:
            rev[dst].add(src)
    return rev


def find_decls(conn: sqlite3.Connection, repo: str, short_name: str) -> list[str]:
    """decl_ids whose last name component (user-facing) equals `short_name`, or that equal it exactly."""
    out = []
    for decl_id, display in conn.execute("SELECT decl_id, display_name FROM nodes WHERE repo=? AND is_auxiliary=0", (repo,)):
        if display == short_name or display.rsplit(".", 1)[-1] == short_name:
            out.append(decl_id)
    return sorted(out)


def reverse_cone(conn: sqlite3.Connection, repo: str, root: str, kinds=("type_ref", "proof_ref")) -> dict:
    """Everything that reaches `root` through the chosen edge kinds (the root itself excluded)."""
    rev = _reverse_adjacency(conn, repo, kinds)
    seen, todo = set(), [root]
    while todo:
        cur = todo.pop()
        for parent in rev.get(cur, ()):
            if parent not in seen and parent != root:
                seen.add(parent)
                todo.append(parent)
    info = {d: (k, m) for d, k, m in conn.execute("SELECT decl_id, kind, module FROM nodes WHERE repo=?", (repo,))}
    kinds_count = collections.Counter(info[d][0] for d in seen if d in info)
    modules = {info[d][1] for d in seen if d in info}
    return {"root": root, "declarations": len(seen), "theorems": kinds_count.get("theorem", 0),
            "modules": len(modules), "module_names": sorted(modules), "members": seen}


def module_graph(conn: sqlite3.Connection, repo: str) -> dict[str, set[str]]:
    """Undirected module adjacency from reference edges that cross modules (imports are not used)."""
    mod = {d: m for d, m in conn.execute("SELECT decl_id, module FROM nodes WHERE repo=?", (repo,))}
    adj: dict[str, set[str]] = collections.defaultdict(set)
    for src, dst, _ in folded_edges(conn, repo):
        a, b = mod.get(src), mod.get(dst)
        if a and b and a != b:
            adj[a].add(b)
            adj[b].add(a)
    return adj


def nearest_label_sets(adj: dict[str, set[str]], labels: dict[str, str], unplaced: list[str]) -> dict[str, tuple[int | None, set[str]]]:
    """For each unplaced module: (distance, set of labels at that shortest distance); (None, empty) when no labelled
    module can be reached. More than one label in the set means the module is tied."""
    result = {}
    for start in unplaced:
        seen, frontier, dist = {start}, [start], 0
        found: set[str] = set()
        while frontier and not found:
            dist += 1
            nxt = []
            for m in frontier:
                for n in adj.get(m, ()):
                    if n in seen:
                        continue
                    seen.add(n)
                    if n in labels:
                        found.add(labels[n])
                    else:
                        nxt.append(n)
            frontier = nxt
        result[start] = (dist, found) if found else (None, set())
    return result


def nearest_label(adj: dict[str, set[str]], labels: dict[str, str], unplaced: list[str]) -> dict[str, tuple[str | None, int | None, bool]]:
    """For each unplaced module: (label, distance, tied) of the nearest labelled module by shortest path over `adj`.
    `tied` is true when more than one different label is at the same shortest distance (then label is None)."""
    out = {}
    for m, (dist, found) in nearest_label_sets(adj, labels, unplaced).items():
        out[m] = (None, None, False) if not found else ((next(iter(found)), dist, False) if len(found) == 1 else (None, dist, True))
    return out
