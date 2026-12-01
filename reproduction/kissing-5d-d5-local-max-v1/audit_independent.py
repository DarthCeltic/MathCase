#!/usr/bin/env python3
"""Independent reconstruction of the D5 roots and pair census."""

from __future__ import annotations

import json
import sys
from itertools import combinations, product
from pathlib import Path


HERE = Path(__file__).resolve().parent


def fail(message):
    raise SystemExit("AUDIT_FAILED: " + message)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def generated_set():
    out = set()
    for i in range(5):
        for j in range(i + 1, 5):
            for si in (-1, 1):
                for sj in (-1, 1):
                    v = [0, 0, 0, 0, 0]
                    v[i], v[j] = si, sj
                    out.add(tuple(v))
    return out


def main():
    arg = Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else HERE / "result.json"
    try:
        result = json.loads(arg.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"load: {exc}")
    expected = generated_set()
    supplied = {tuple(v) for v in result.get("integer_numerators", [])}
    if supplied != expected:
        fail("supplied roots differ from independently generated D5 set")
    vals = sorted(dot(a, b) for a, b in combinations(sorted(expected), 2))
    if len(vals) != 780 or max(vals) != 1 or any(dot(v, v) != 2 for v in expected):
        fail("independent norm/pair census")
    if result.get("unordered_pair_checks") != 780 or result.get("max_integer_dot") != max(vals):
        fail("receipt pair summary")
    print("AUDIT_PASS_D5_RECONSTRUCTION", len(expected), len(vals), max(vals))


if __name__ == "__main__":
    main()
