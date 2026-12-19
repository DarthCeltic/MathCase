"""Query commands over a loaded index: reverse-cone, boundary-cut, axiom-trace, type-skeleton, find-skeleton.

They read the same SQLite schema whether the rows came from a kernel dump or from the static parser, open it read-only,
and put the index's fidelity into every answer so a static answer is never read as a kernel one.

Direction: an edge A -> B means "A's statement or proof text names B" (a reference read from the compiled declaration for
kernel rows, a name match in source text for static rows). "Reverse cone of B" = everything that reaches B along edges.
"""
from __future__ import annotations

import collections
import hashlib
import json
import re
import sqlite3

from .export import folded_edges, root_map
from . import schema

REF = ("type_ref", "proof_ref")
STANDARD_AXIOMS = ("propext", "Classical.choice", "Quot.sound")
WARNING_SKELETON = "A matching skeleton is a search hint, not evidence that a lemma applies."


class QueryError(Exception):
    def __init__(self, message: str, **extra):
        super().__init__(message)
        self.extra = extra


class Ctx:
    """One repository of one index, loaded once: folded reference edges, node facts, fidelity."""

    def __init__(self, conn: sqlite3.Connection, repo: str | None = None):
        repos = [r for (r,) in conn.execute("SELECT DISTINCT repo FROM nodes ORDER BY repo")]
        if repo is None:
            if len(repos) != 1:
                raise QueryError("the index holds several repositories; give --repo", repos=repos)
            repo = repos[0]
        if repo not in repos:
            raise QueryError("no such repository in the index", repos=repos)
        self.conn, self.repo = conn, repo
        cols = [c[1] for c in conn.execute("PRAGMA table_info(nodes)")]
        self.nodes = {}
        for row in conn.execute("SELECT * FROM nodes WHERE repo=?", (repo,)):
            d = dict(zip(cols, row))
            self.nodes[d["decl_id"]] = d
        self.roots = root_map(conn, repo)
        self.fwd: dict[str, set[str]] = collections.defaultdict(set)
        self.rev: dict[str, set[str]] = collections.defaultdict(set)
        for s, d, k in folded_edges(conn, repo):
            if k in REF:
                self.fwd[s].add(d)
                self.rev[d].add(s)
        fid = collections.Counter(n["fidelity"] for n in self.nodes.values() if not n["is_auxiliary"])
        self.fidelity = next(iter(fid)) if len(fid) == 1 else "mixed"
        self.fidelity_counts = dict(fid)
        self.modules = {m for (m,) in conn.execute("SELECT module FROM modules WHERE repo=?", (repo,))}

    def public(self, d: str) -> bool:
        n = self.nodes.get(d)
        return n is not None and not n["is_auxiliary"]

    def head(self, extra: dict) -> dict:
        meaning = ("references read from the compiled declarations as stored (nothing re-checked)" if self.fidelity == "kernel_olean"
                   else "static name matches in source text, not kernel facts" if self.fidelity == "static"
                   else "mixed: kernel references where a dump covered the declaration, static name matches elsewhere")
        return {"repo": self.repo, "fidelity": self.fidelity, "fidelity_counts": self.fidelity_counts,
                "edge_meaning": meaning, "direction": "A -> B means A's statement or proof text names B", **extra}

    def resolve(self, text: str) -> str:
        if text in self.nodes and self.public(text):
            return text
        hits = sorted(d for d, n in self.nodes.items() if not n["is_auxiliary"] and (n["display_name"] == text or d.endswith("." + text)))
        if len(hits) == 1:
            return hits[0]
        if not hits:
            raise QueryError("no declaration matches %r" % text)
        raise QueryError("%r matches %d declarations; give one of them in full" % (text, len(hits)), candidates=hits[:20])

    def side(self, text: str) -> tuple[str, set[str]]:
        """A declaration or a module on one side of a cut. A module is its whole set of declarations."""
        if text in self.modules and not (text in self.nodes):
            return "module", {d for d, n in self.nodes.items() if n["module"] == text and not n["is_auxiliary"]}
        return "declaration", {self.resolve(text)}

    def bfs(self, starts, adj, limit: int | None = None) -> dict[str, int]:
        dist = {s: 0 for s in starts}
        todo = list(starts)
        for u in todo:
            if limit is not None and dist[u] >= limit:
                continue
            for v in adj.get(u, ()):
                if v not in dist:
                    dist[v] = dist[u] + 1
                    todo.append(v)
        return dist

    def path(self, sources, targets, adj) -> list[str] | None:
        prev = {s: None for s in sources}
        todo = list(sources)
        for u in todo:
            if u in targets:
                out = [u]
                while prev[out[-1]] is not None:
                    out.append(prev[out[-1]])
                return out[::-1]
            for v in sorted(adj.get(u, ())):
                if v not in prev:
                    prev[v] = u
                    todo.append(v)
        return None

    def undirected(self) -> dict[str, set[str]]:
        adj: dict[str, set[str]] = collections.defaultdict(set)
        for s, ds in self.fwd.items():
            for d in ds:
                adj[s].add(d)
                adj[d].add(s)
        return adj

    def brief(self, d: str) -> dict:
        n = self.nodes.get(d)
        return {"id": d, "kind": n["kind"], "module": n["module"], "status": n["status"]} if n else {"id": d, "outside_index": True}


def reverse_cone(ctx: Ctx, target: str, depth: int | None = None, theorems_only: bool = False, by_module: bool = False) -> dict:
    root = ctx.resolve(target)
    dist = ctx.bfs([root], ctx.rev, depth)
    dist.pop(root)
    members = [(d, h) for d, h in dist.items() if ctx.public(d) and (not theorems_only or ctx.nodes[d]["kind"] == "theorem")]
    members.sort(key=lambda t: (t[1], t[0]))
    out = ctx.head({"command": "reverse-cone", "target": root, "depth_limit": depth, "theorems_only": theorems_only,
                    "count": len(members), "max_hops": max((h for _, h in members), default=0),
                    "modules": len({ctx.nodes[d]["module"] for d, _ in members})})
    if by_module:
        groups: dict[str, list] = collections.defaultdict(list)
        for d, h in members:
            groups[ctx.nodes[d]["module"]].append({"id": d, "hops": h})
        out["by_module"] = {m: v for m, v in sorted(groups.items())}
    else:
        out["members"] = [{**ctx.brief(d), "hops": h} for d, h in members]
    return out


def boundary_cut(ctx: Ctx, a: str, b: str, frontier_size: int = 20) -> dict:
    ka, A = ctx.side(a)
    kb, B = ctx.side(b)
    out = ctx.head({"command": "boundary-cut", "a": {"text": a, "kind": ka, "declarations": len(A)},
                    "b": {"text": b, "kind": kb, "declarations": len(B)}})
    ab = ctx.path(sorted(A), B, ctx.fwd)
    ba = ctx.path(sorted(B), A, ctx.fwd)
    out["a_names_b"] = {"path_exists": ab is not None, "shortest_path": ab, "hops": len(ab) - 1 if ab else None}
    out["b_names_a"] = {"path_exists": ba is not None, "shortest_path": ba, "hops": len(ba) - 1 if ba else None}
    cone_a = {d: h for d, h in ctx.bfs(sorted(A), ctx.rev).items() if d not in A}
    cone_b = {d: h for d, h in ctx.bfs(sorted(B), ctx.rev).items() if d not in B}
    out["cone_sizes"] = {"a": len(cone_a), "b": len(cone_b)}
    both = sorted(set(cone_a) & set(cone_b))
    out["names_both"] = {"count": len(both), "declarations": both[:frontier_size]}
    if not (ab or ba):
        adj = ctx.undirected()
        to_b = ctx.bfs(sorted(B), adj)
        to_a = ctx.bfs(sorted(A), adj)

        def nearest(cone, dist_to_other):
            ranked = sorted(((dist_to_other.get(d), d) for d in cone if d in dist_to_other), key=lambda t: (t[0], t[1]))
            if not ranked:
                return {"distance": None, "declarations": [], "note": "no path of any kind (ignoring direction) reaches the other side"}
            best = ranked[0][0]
            return {"distance": best, "declarations": [d for dist, d in ranked if dist == best][:frontier_size]}
        out["frontier_of_a_cone_nearest_b"] = nearest(cone_a, to_b)
        out["frontier_of_b_cone_nearest_a"] = nearest(cone_b, to_a)
        out["frontier_distance_note"] = "distance counts reference edges ignoring direction; it can pass up and down through other declarations"
    return out


def _closure_flags(ctx: Ctx, root: str) -> dict:
    members = [d for d, r in ctx.roots.items() if r == root]
    axioms: set[str] = set()
    flags = {"uses_decide": False, "uses_native_decide": False, "uses_sorry": False}
    tactic = None
    for d in members:
        n = ctx.nodes[d]
        axioms |= set(json.loads(n["axioms_used"] or "[]"))
        for f in flags:
            flags[f] = flags[f] or bool(n[f])
        tactic = tactic or n["native_tactic"]
    return {"axioms": sorted(axioms), **flags, "native_tactic": tactic}


def axiom_trace(ctx: Ctx, target: str) -> dict:
    root = ctx.resolve(target)
    node = ctx.nodes[root]
    if node["fidelity"] != schema.FIDELITY_KERNEL:
        raise QueryError("not available at static fidelity: axioms and the decide / native / sorry flags are kernel facts "
                         "(the static parser sees only text). Load a kernel dump for this declaration.",
                         available=False, fidelity=node["fidelity"], target=root)
    info = _closure_flags(ctx, root)
    reach = ctx.bfs([root], ctx.fwd)
    witnesses = []
    for a in info["axioms"]:
        path = ctx.path([root], {a}, ctx.fwd) if a in reach else None
        witnesses.append({"axiom": a, "standard": a in STANDARD_AXIOMS or a.startswith("Classical."),
                          "witness_path": path,
                          "witness_note": None if path else "reached through constants outside the index (a library lemma), "
                                                              "so no path of in-index declarations exists; the axiom list itself "
                                                              "comes from the dumper's closure walk"})
    return ctx.head({"command": "axiom-trace", "target": root, "available": True, "has_value": bool(node["has_value"]),
                     "axioms": witnesses, "uses_decide": info["uses_decide"], "uses_native_decide": info["uses_native_decide"],
                     "native_tactic": info["native_tactic"], "uses_sorry": info["uses_sorry"],
                     "axioms_complete": bool(node["axioms_complete"])})


# ---- type skeleton -------------------------------------------------------------------------------------------------

TOKEN = re.compile(r"[^\W\d][\w.'!?₀-₉ᵢ]*|\d+(?:\.\d+)?|[^\s\w]", re.UNICODE)
BINDER = re.compile(r"[({\[⦃]\s*((?:[^\s:(){}\[\]⦃⦄,]+\s+)*[^\s:(){}\[\]⦃⦄,]+)\s*:")
QUANT = re.compile(r"(?:∀|∃|λ|Π|Σ|\bfun\b|\bforall\b|\bexists\b)\s+((?:[^\s:(){}\[\],=⟨⟩]+\s+)*[^\s:(){}\[\],=⟨⟩]+)\s*(?=[:,]|=>|→)")
KEYWORDS = {"fun", "forall", "exists", "Type", "Prop", "Sort", "let", "in", "at", "from", "by", "with", "if", "then", "else", "match", "where"}


def skeleton_of(ctx: Ctx, decl: str) -> dict:
    n = ctx.nodes[decl]
    kernel = n["fidelity"] == schema.FIDELITY_KERNEL
    text = n["type_sig"] if kernel else (n["type_sig_static"] or n["type_sig"])
    if not text:
        raise QueryError("%s has no stored statement text" % decl, target=decl)
    form = "kernel_expr_text" if kernel else "source_token_approximation"
    binders: list[str] = []
    for rx in (BINDER, QUANT):
        for m in rx.finditer(text):
            for name in m.group(1).split():
                if name not in binders and name not in KEYWORDS and not name.startswith("_"):
                    binders.append(name)
    own_refs = set()
    for d in (x for x, r in ctx.roots.items() if r == decl):
        for t in ctx.conn.execute("SELECT dst FROM edges WHERE repo=? AND src=? AND kind='type_ref'", (ctx.repo, d)):
            own_refs.add(t[0])
    local_names = {t for t in own_refs if t in ctx.nodes}
    placeholder: dict[str, str] = {}
    out = []
    for tok in TOKEN.findall(text):
        if tok in binders:
            out.append("_b%d" % binders.index(tok))
        elif "." in tok and tok.split(".", 1)[0] in binders:                       # field access on a bound name: c.next.next
            out.append("_b%d.%s" % (binders.index(tok.split(".", 1)[0]), tok.split(".", 1)[1]))
        elif tok in local_names or any(l.endswith("." + tok) for l in local_names):
            out.append(placeholder.setdefault(tok, "<L%d>" % len(placeholder)))
        else:
            out.append(tok)
    skeleton = " ".join(out)
    cut = bool(kernel and (n.get("type_sig_len") or 0) > len(text))
    return {"decl": decl, "skeleton": skeleton, "skeleton_sha256": hashlib.sha256(skeleton.encode("utf-8")).hexdigest(),
            "form": form, "binders_erased": len(binders), "local_constants_replaced": len(placeholder),
            "kept_as_library_or_unresolved": sum(1 for t in out if re.match(r"[^\W\d]", t) and not t.startswith(("_b", "<L"))),
            "fidelity": n["fidelity"], "statement_truncated_by_dumper": cut,
            "stored_statement_chars": len(text), "full_statement_chars": n.get("type_sig_len")}


def type_skeleton(ctx: Ctx, target: str) -> dict:
    root = ctx.resolve(target)
    sk = skeleton_of(ctx, root)
    how = ("From a kernel dump: the statement text of the compiled declaration with bound names erased (_b0, _b1 in order of first "
           "appearance), repository-local constants replaced by placeholders (<L0>, <L1> in order of first appearance) and library "
           "constants kept by name." if sk["form"] == "kernel_expr_text" else
           "From static source text, a token-level approximation: bound names found in binders and quantifiers are erased, names "
           "that match a declaration in the tree are replaced by placeholders, everything else is kept as written. It cannot tell a "
           "library constant from an unresolved local name.")
    warning = WARNING_SKELETON
    if sk["statement_truncated_by_dumper"]:
        warning = ("TRUNCATED: the dumper stored only the first %d of %d characters of this statement (its --sig-max), so this skeleton "
                   "describes a prefix and is not comparable with other skeletons. Dump again with a larger --sig-max. " % (
                       sk["stored_statement_chars"], sk["full_statement_chars"])) + WARNING_SKELETON
    return ctx.head({"command": "type-skeleton", "target": root, **{k: v for k, v in sk.items() if k != "decl"}, "how": how,
                     "warning": warning})


def find_skeleton(ctx: Ctx, target: str, others: list[tuple[str, Ctx]]) -> dict:
    root = ctx.resolve(target)
    sk = skeleton_of(ctx, root)
    found = []
    skipped = 0
    if sk["statement_truncated_by_dumper"]:
        return ctx.head({"command": "find-skeleton", "target": root, "skeleton": sk["skeleton"], "form": sk["form"], "matches": 0,
                         "found": [], "truncated": True, "warning": "the target's stored statement is truncated by the dumper; "
                         "no search was made. Dump again with a larger --sig-max. " + WARNING_SKELETON})
    for label, other in others:
        for d, n in other.nodes.items():
            if n["is_auxiliary"] or not (n["type_sig"] or n["type_sig_static"]):
                continue
            if other is ctx and d == root:
                continue
            try:
                cand = skeleton_of(other, d)
                if cand["statement_truncated_by_dumper"]:
                    skipped += 1
                    continue
                if cand["skeleton_sha256"] == sk["skeleton_sha256"]:
                    found.append({"index": label, "repo": other.repo, "decl": d, "fidelity": n["fidelity"], "module": n["module"]})
            except QueryError:
                continue
    return ctx.head({"command": "find-skeleton", "target": root, "skeleton": sk["skeleton"], "form": sk["form"],
                     "matches": len(found), "found": found[:50], "skipped_truncated": skipped, "warning": WARNING_SKELETON,
                     "note": "a match with a different form (kernel vs static) compares text that was produced differently; treat it as weaker"})


# ---- markdown ------------------------------------------------------------------------------------------------------

def to_markdown(result: dict) -> str:
    cmd = result.get("command")
    what = result.get("target") or "%s  vs  %s" % (result.get("a", {}).get("text", ""), result.get("b", {}).get("text", ""))
    head = "**%s** `%s`; fidelity **%s** (%s)\n\n" % (cmd, what, result["fidelity"], result["edge_meaning"])
    if cmd == "reverse-cone":
        if "by_module" in result:
            rows = ["| module | declarations |", "|---|---:|"] + ["| %s | %d |" % (m, len(v)) for m, v in result["by_module"].items()]
        else:
            rows = ["| declaration | kind | hops |", "|---|---|---:|"] + [
                "| %s | %s | %d |" % (m["id"], m["kind"], m["hops"]) for m in result["members"][:200]]
        return head + "%d declarations in %d modules (max %d hops).\n\n" % (result["count"], result["modules"], result["max_hops"]) + "\n".join(rows) + "\n"
    if cmd == "boundary-cut":
        lines = ["A names B: %s" % ("yes, %d hops: %s" % (result["a_names_b"]["hops"], " -> ".join(result["a_names_b"]["shortest_path"]))
                                    if result["a_names_b"]["path_exists"] else "no directed path"),
                 "B names A: %s" % ("yes, %d hops: %s" % (result["b_names_a"]["hops"], " -> ".join(result["b_names_a"]["shortest_path"]))
                                    if result["b_names_a"]["path_exists"] else "no directed path"),
                 "declarations naming both: %d" % result["names_both"]["count"]]
        for key, label in (("frontier_of_a_cone_nearest_b", "A's cone nearest B"), ("frontier_of_b_cone_nearest_a", "B's cone nearest A")):
            if key in result:
                f = result[key]
                lines.append("%s: distance %s; %s" % (label, f["distance"], ", ".join(f["declarations"][:8]) or f.get("note", "")))
        return head + "\n".join("- " + l for l in lines) + "\n"
    if cmd == "axiom-trace":
        rows = ["| axiom | witness path |", "|---|---|"] + ["| %s | %s |" % (a["axiom"], " -> ".join(a["witness_path"]) if a["witness_path"] else "outside the index") for a in result["axioms"]]
        flags = "decide: %s; native: %s (%s); sorry: %s" % (result["uses_decide"], result["uses_native_decide"], result["native_tactic"], result["uses_sorry"])
        return head + flags + "\n\n" + "\n".join(rows) + "\n"
    if cmd == "type-skeleton":
        return head + "`%s`\n\n%s\n\n%s\n" % (result["skeleton"], result["how"], result["warning"])
    if cmd == "find-skeleton":
        rows = ["| index | repo | declaration | fidelity |", "|---|---|---|---|"] + ["| %s | %s | %s | %s |" % (f["index"], f["repo"], f["decl"], f["fidelity"]) for f in result["found"]]
        return head + "`%s`\n\n%d matches. %s\n\n" % (result["skeleton"], result["matches"], result["warning"]) + "\n".join(rows) + "\n"
    return head + json.dumps(result, indent=1, sort_keys=True)
