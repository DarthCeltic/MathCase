#!/usr/bin/env python3
"""Bounded screen of a two-scale block/Beatty coloring family for W(2,7)."""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

N = 3704
PERIODS = (3, 5, 7, 11, 13, 17, 19, 23)
TIME_LIMIT = 90.0


def colors(p: int, q: int, s: int, t: int) -> tuple[int, ...]:
    return tuple((((x + s) // p + (x + t) // q) & 1) for x in range(N))


def first_conflict(c: tuple[int, ...]) -> tuple[int, int, int] | None:
    for d in range(1, (N - 1) // 6 + 1):
        for a in range(N - 6 * d):
            value = c[a]
            if all(c[a + j * d] == value for j in range(1, 7)):
                return a, d, value
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("result.json"))
    parser.add_argument("--seconds", type=float, default=TIME_LIMIT)
    args = parser.parse_args()
    source = Path(__file__).read_bytes()
    source_sha = hashlib.sha256(source).hexdigest()
    started = time.monotonic()
    candidates = 0
    distinct = set()
    first_conflicts: list[dict[str, int]] = []
    survivor: dict[str, int] | None = None
    status = "PASS_EXHAUSTED_NO_WITNESS"
    timed_out = False

    for p in PERIODS:
        for q in PERIODS:
            for s in range(p):
                for t in range(q):
                    if time.monotonic() - started >= args.seconds:
                        status = "TIMEOUT_BOUNDED_UNKNOWN"
                        timed_out = True
                        break
                    candidates += 1
                    c = colors(p, q, s, t)
                    fingerprint = bytes(c)
                    distinct.add(fingerprint)
                    conflict = first_conflict(c)
                    if conflict is None:
                        survivor = {"p": p, "q": q, "s": s, "t": t}
                        status = "FOUND_WITNESS"
                        break
                    if len(first_conflicts) < 12:
                        a, d, value = conflict
                        first_conflicts.append({"a": a, "d": d, "color": value, "p": p, "q": q, "s": s, "t": t})
                if survivor or timed_out:
                    break
            if survivor or timed_out:
                break
        if survivor or timed_out:
            break

    result = {
        "status": status,
        "N": N,
        "periods": list(PERIODS),
        "parameter_scope": "all ordered (p,q) in the listed periods and all phases 0<=s<p, 0<=t<q",
        "candidate_tuples_checked": candidates,
        "distinct_colorings_checked": len(distinct),
        "first_conflicts": first_conflicts,
        "witness": survivor,
        "elapsed_seconds": round(time.monotonic() - started, 6),
        "source_sha256": source_sha,
        "scope": "Finite construction-family screen only; no W(2,7) upper bound or impossibility claim.",
    }
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result, sort_keys=True))
    return 0 if status != "FOUND_WITNESS" else 2


if __name__ == "__main__":
    raise SystemExit(main())

