"""Exact closed-walk transfer calculation for a periodic 10x3 Ising torus.

This computes the full energy/up-spin histogram without enumerating 2^30
assignments individually.  A deliberately damaged transfer omits vertical
bonds and must disagree with the exact result.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

W, H = 10, 3
N = W * H
STATES = range(1 << H)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def transfer_hist(include_vertical: bool = True) -> list[list[int]]:
    vert = [
        sum(((s >> y) & 1) != ((s >> ((y + 1) % H)) & 1) for y in range(H))
        if include_vertical else 0
        for s in STATES
    ]
    ups = [s.bit_count() for s in STATES]
    horiz = [[sum(((a >> y) & 1) != ((b >> y) & 1) for y in range(H))
              for b in STATES] for a in STATES]
    out = [[0] * (N + 1) for _ in range(2 * N + 1)]
    for first in STATES:
        dp = {(vert[first], ups[first], first): 1}
        for _ in range(1, W):
            nxt = {}
            for (energy, up, last), count in dp.items():
                for state in STATES:
                    key = (energy + vert[state] + horiz[last][state],
                           up + ups[state], state)
                    nxt[key] = nxt.get(key, 0) + count
            dp = nxt
        for (energy, up, last), count in dp.items():
            out[energy + horiz[last][first]][up] += count
    return out


def profiles(hist: list[list[int]]) -> list[dict]:
    rows, failures = [], []
    for up in range(N + 1):
        raw = [hist[e][up] for e in range(2 * N + 1)]
        nonzero = [i for i, value in enumerate(raw) if value]
        lo, hi = (nonzero[0], nonzero[-1]) if nonzero else (0, -1)
        even = [raw[i] for i in range(lo, hi + 1) if i % 2 == 0]
        violations = []
        for i in range(1, len(even) - 1):
            if even[i] * even[i] < even[i - 1] * even[i + 1]:
                violations.append({"index": i, "lhs": even[i] * even[i],
                                   "rhs": even[i - 1] * even[i + 1]})
        row = {"up_spins": up, "trimmed_even_bond_profile": even,
               "log_concave": not violations, "violations": violations}
        rows.append(row)
        if violations:
            failures.append(row)
    return rows, failures


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    started = time.perf_counter()
    source = Path(__file__).resolve()
    exact = transfer_hist(True)
    damaged = transfer_hist(False)
    rows, failures = profiles(exact)
    exact_sum = sum(sum(row) for row in exact)
    damaged_rejected = damaged != exact
    receipt = {
        "status": "PASS_EXACT_TRANSFER_CHECK" if exact_sum == (1 << N) and damaged_rejected else "FAIL",
        "grid": {"width": W, "height": H, "periodic": True, "vertices": N,
                 "implicit_assignments": 1 << N, "edges": 2 * N},
        "method": "closed-walk transfer over 8 three-spin column states",
        "histogram_total": exact_sum,
        "histogram_sha256_compact_json": hashlib.sha256(
            json.dumps(exact, separators=(",", ":")).encode()).hexdigest(),
        "fixed_up_spin_profiles": rows,
        "log_concavity_failures": failures,
        "zero_bin_convention": "Leading/trailing zero bins trimmed; interior zeros retained; odd bond bins omitted because torus bond counts are even.",
        "damaged_control": {"control": "vertical bonds omitted", "rejected": damaged_rejected},
        "timing_seconds": round(time.perf_counter() - started, 6),
        "python": sys.version,
        "platform": platform.platform(),
        "external_calls": 0,
        "source_sha256": sha(source),
    }
    out = Path(args.output).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    receipt["receipt_sha256_self_excluded"] = sha(out)
    out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": receipt["status"], "histogram_total": exact_sum,
                      "log_concavity_failures": [r["up_spins"] for r in failures],
                      "timing_seconds": receipt["timing_seconds"], "output": str(out)}))
    return 0 if receipt["status"] == "PASS_EXACT_TRANSFER_CHECK" else 1


if __name__ == "__main__":
    raise SystemExit(main())
