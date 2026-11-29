"""Neutral-order bounded CSP search for a five-coloring of 1..208."""

from __future__ import annotations

import argparse
import itertools
import json
import time
from collections import deque
from pathlib import Path


def verify(colors: list[int]) -> int:
    conflicts = 0
    for a, b in itertools.combinations(range(1, len(colors)), 2):
        if a + b < len(colors) and colors[a] == colors[b] == colors[a + b]:
            conflicts += 1
    return conflicts


def search(n: int, node_cap: int) -> dict:
    watchers = [[] for _ in range(n + 1)]
    for c in range(3, n + 1):
        for a in range(1, (c + 1) // 2):
            b = c - a
            watchers[a].append((b, c))
            watchers[b].append((a, c))
            watchers[c].append((a, b))
    nodes = 0
    max_fixed = 0

    class Limit(Exception):
        pass

    def propagate(domains: list[int], queue: deque[int]) -> bool:
        while queue:
            x = queue.popleft()
            color = domains[x]
            for y, z in watchers[x]:
                if domains[y] == color:
                    other = z
                elif domains[z] == color:
                    other = y
                else:
                    continue
                if not domains[other] & color:
                    continue
                domains[other] &= ~color
                if not domains[other]:
                    return False
                if domains[other].bit_count() == 1:
                    queue.append(other)
        return True

    def solve(domains: list[int], queue: deque[int]):
        nonlocal nodes, max_fixed
        if nodes >= node_cap:
            raise Limit
        nodes += 1
        if not propagate(domains, queue):
            return None
        free = [i for i in range(1, n + 1) if domains[i].bit_count() > 1]
        max_fixed = max(max_fixed, n - len(free))
        if not free:
            coloring = [0] + [bits.bit_length() for bits in domains[1:]]
            if verify(coloring):
                raise RuntimeError("internal candidate verification failed")
            return coloring
        x = min(free, key=lambda i: (domains[i].bit_count(), -len(watchers[i]), i))
        for bit in (1 << j for j in range(5) if domains[x] & (1 << j)):
            nxt = domains.copy()
            nxt[x] = bit
            result = solve(nxt, deque([x]))
            if result is not None:
                return result
        return None

    started = time.perf_counter()
    try:
        candidate = solve([31] * (n + 1), deque())
        status = "SAT" if candidate is not None else "UNSAT"
    except Limit:
        candidate = None
        status = "UNKNOWN_NODE_LIMIT"
    return {
        "n": n,
        "fixed_prefix": 0,
        "node_cap": node_cap,
        "nodes": nodes,
        "most_fixed_after_propagation": max_fixed,
        "status": status,
        "elapsed_seconds": round(time.perf_counter() - started, 6),
        **({"candidate": candidate[1:]} if candidate is not None else {}),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--nodes", type=int, default=200000)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.nodes < 1:
        parser.error("--nodes must be positive")
    result = {
        "schema": "mathcase-ws5-neutral-csp-search-v1",
        "method": "all positions free; ascending color order; no published-seed preference",
        "result": search(208, args.nodes),
        "external_spend_usd": 0,
        "network": "none",
        "lean_invoked": False,
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
