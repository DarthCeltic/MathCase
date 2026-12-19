"""Reference model of the axiom walk in lean/Dump.lean (`axiomsOf`), used only to test the algorithm.

Why not a plain per-constant memo: a constant reached while one of its ancestors is still being visited
sees that ancestor as empty (the cycle guard). If that short result were stored as final, any later declaration
reaching the constant first would inherit it and under-report axioms. Cycles are real: an inductive type and its
constructors refer to each other, mutual inductives refer to each other, and unsafe definitions can recurse.

Rule: each in-progress constant has a depth. A result is final (memoised) only if no constant strictly shallower
than it was hit while computing it; otherwise it is returned but not stored. The root of a cycle (the shallowest
hit) is final because it unions everything reachable from its members.
"""
from __future__ import annotations

Graph = dict[str, dict]     # name -> {"deps": [names], "axiom": bool}


def walk_all(graph: Graph, roots: list[str], memo_cap: int | None = None) -> dict[str, frozenset]:
    """With `memo_cap`, the memo is dropped before a root whenever it holds more than that many constants (as Dump.lean
    does with --memo-cap). Only time changes, never a result."""
    final: dict[str, frozenset] = {}
    on_stack: dict[str, int] = {}

    def go(c: str, depth: int) -> tuple[frozenset, int | None]:
        if c in final:
            return final[c], None
        if c in on_stack:
            return frozenset(), on_stack[c]
        on_stack[c] = depth
        acc: set[str] = set()
        low: int | None = None
        node = graph.get(c)
        if node is not None:
            if node.get("axiom"):
                acc.add(c)
            for dep in node["deps"]:
                sub, hit = go(dep, depth + 1)
                acc |= sub
                if hit is not None:
                    low = hit if low is None else min(low, hit)
        del on_stack[c]
        result = frozenset(acc)
        if low is not None and low < depth:
            return result, low          # provisional: depends on a constant still in progress above us
        final[c] = result
        return result, None

    out: dict[str, frozenset] = {}
    for r in roots:
        if memo_cap is not None and len(final) > memo_cap:
            final.clear()
        out[r] = go(r, 0)[0]
    return out


def reachable_axioms(graph: Graph, root: str) -> frozenset:
    """Brute-force truth: axioms among everything reachable from `root` (including itself)."""
    seen, todo, out = set(), [root], set()
    while todo:
        c = todo.pop()
        if c in seen:
            continue
        seen.add(c)
        node = graph.get(c)
        if node is None:
            continue
        if node.get("axiom"):
            out.add(c)
        todo.extend(node["deps"])
    return frozenset(out)


def naive_sentinel_walk(graph: Graph, roots: list[str]) -> dict[str, frozenset]:
    """The rejected rule (per-node memo with an empty sentinel), kept to show the test can see the bug."""
    memo: dict[str, frozenset] = {}

    def go(c: str) -> frozenset:
        if c in memo:
            return memo[c]
        memo[c] = frozenset()
        node = graph.get(c)
        acc: set[str] = set()
        if node is not None:
            if node.get("axiom"):
                acc.add(c)
            for dep in node["deps"]:
                acc |= go(dep)
        memo[c] = frozenset(acc)
        return memo[c]

    return {r: go(r) for r in roots}
