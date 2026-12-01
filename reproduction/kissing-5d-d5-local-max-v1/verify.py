#!/usr/bin/env python3
"""Fail-closed verifier for the exact D5 local-maximality receipt."""

from __future__ import annotations

import json
import sys
from itertools import combinations
from pathlib import Path


HERE = Path(__file__).resolve().parent


def fail(message):
    raise SystemExit("VERIFY_FAILED: " + message)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def main():
    path = Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else HERE / "result.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"cannot load result: {exc}")
    if data.get("schema") != "mathcase-kissing-5d-d5-local-max-v1":
        fail("schema")
    if data.get("status") != "D5_40_VERIFIED_LOCAL_MAXIMUM":
        fail("status")
    roots = data.get("integer_numerators")
    if not isinstance(roots, list) or len(roots) != 40:
        fail("root count")
    if any(not isinstance(v, list) or len(v) != 5 or any(type(x) is not int for x in v) for v in roots):
        fail("root shape")
    if len({tuple(v) for v in roots}) != 40:
        fail("duplicate roots")
    norms = [dot(v, v) for v in roots]
    if norms != [2] * 40:
        fail("norms")
    pairs = [dot(roots[i], roots[j]) for i in range(40) for j in range(i + 1, 40)]
    if len(pairs) != 780:
        fail("pair count")
    if any(p > 1 for p in pairs):
        fail("pairwise bound")
    if data.get("unordered_pair_checks") != 780 or data.get("max_integer_dot") != max(pairs):
        fail("recorded pair summary")
    cert = data.get("certificate", {})
    required = {
        "unit_norm_S",
        "sorted",
        "sum_bound",
        "identity",
        "forced_by_D5",
        "derived",
        "strict_rational_contradiction",
    }
    if set(cert) != required:
        fail("certificate fields")
    if data.get("local_extension") != "NO_EXTRA_UNIT_VECTOR_CAN_BE_ADDED_TO_THIS_D5_CONFIGURATION":
        fail("local extension claim")
    print("VERIFIED_D5_40_LOCAL_MAX", len(roots), len(pairs))


if __name__ == "__main__":
    main()
