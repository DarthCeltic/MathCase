"""Finite periodic 3x41 Ising cross-check.

The full histogram uses the reviewed eight-state transfer implementation from
the width-10 package. The three-up-spin row is independently enumerated by
combinations. This is finite evidence, not a thermodynamic-limit result.
"""

from __future__ import annotations

import hashlib
import importlib.util
import itertools
import json
import time
import types
import argparse
from pathlib import Path


W = 41
H = 3
N = W * H
ROOT = Path(__file__).resolve().parents[2]
PUBLIC_SOURCE = ROOT / "reproduction" / "ising-width10-transfer-v1" / "check_width10x3.py"
EXPECTED_SOURCE_SHA = "1c42c23e0c4b1a614fa710e39be8c2438f02d10a17620804b23acae2c6a81f5c"


def direct_three_up() -> list[int]:
    edges = []
    for y in range(H):
        for x in range(W):
            i = y * W + x
            edges.append((i, y * W + (x + 1) % W))
            edges.append((i, ((y + 1) % H) * W + x))
    profile = [0] * (2 * N + 1)
    for chosen in itertools.combinations(range(N), 3):
        up = set(chosen)
        broken = sum((a in up) != (b in up) for a, b in edges)
        profile[broken] += 1
    return profile


def transfer_histogram() -> tuple[list[list[int]], str]:
    source_bytes = PUBLIC_SOURCE.read_bytes()
    source_sha = hashlib.sha256(source_bytes).hexdigest()
    if source_sha != EXPECTED_SOURCE_SHA:
        raise RuntimeError(f"unexpected transfer source SHA before execution: {source_sha}")
    module = types.ModuleType("public_ising_transfer")
    exec(compile(source_bytes, str(PUBLIC_SOURCE), "exec"), module.__dict__)
    module.W = W
    module.N = N
    return module.transfer_hist(True), source_sha


def validate_transfer(transfer: list[list[int]], direct: list[int]) -> None:
    if len(transfer) != 2 * N + 1 or any(len(row) != N + 1 for row in transfer):
        raise ValueError("transfer shape is invalid")
    if sum(sum(row) for row in transfer) != (1 << N):
        raise ValueError("transfer total does not equal 2^(3W)")
    if [row[3] for row in transfer] != direct:
        raise ValueError("direct three-up profile differs from transfer row")


def main() -> int:
    parser = argparse.ArgumentParser(description="Check the finite width-41 Ising package")
    parser.add_argument(
        "--output",
        type=Path,
        help="write a fresh receipt to this path; the committed receipt is never overwritten",
    )
    args = parser.parse_args()
    started = time.perf_counter()
    direct = direct_three_up()
    transfer, source_sha = transfer_histogram()
    if source_sha != EXPECTED_SOURCE_SHA:
        raise ValueError(f"unexpected transfer source SHA: {source_sha}")
    transfer_three_up = [row[3] for row in transfer]
    expected = [W, 15 * W, W * (18 * W - 45), W * (9 * W * W - 45 * W + 60) // 2]
    observed = [direct[e] for e in range(len(direct)) if direct[e]]
    direct_transfer_match = direct == transfer_three_up
    total_transfer = sum(sum(row) for row in transfer)
    validate_transfer(transfer, direct)
    damaged = [row[:] for row in transfer]
    damaged[6][3] -= 1
    damaged[12][3] += 1
    try:
        validate_transfer(damaged, direct)
    except ValueError:
        damaged_rejected = True
    else:
        damaged_rejected = False
    if observed[:4] != expected:
        raise ValueError(f"unexpected first four coefficients: {observed[:4]}")
    if not damaged_rejected:
        raise ValueError("damaged histogram was accepted")
    receipt = {
        "schema": "mathcase-ising-width41-verification-v1",
        "status": "PASS",
        "grid": {"width": W, "height": H, "periodic": True, "vertices": N},
        "direct_configurations": N * (N - 1) * (N - 2) // 6,
        "transfer_total": total_transfer,
        "direct_three_up_equals_transfer": direct_transfer_match,
        "three_up_nonzero_bins": [
            {"broken_edges": e, "count": direct[e]}
            for e in range(len(direct)) if direct[e]
        ],
        "three_up_nonzero_profile": observed,
        "first_four_formula_values": expected,
        "first_profile_log_concavity_fails": expected[1] * expected[1] < expected[0] * expected[2],
        "damaged_histogram_control": "REJECTED_BY_SHARED_VALIDATOR",
        "public_transfer_source_sha256": source_sha,
        "elapsed_seconds": round(time.perf_counter() - started, 6),
        "external_calls": 0,
    }
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        # Never replace an existing file accidentally.  In particular, the
        # canonical tracked receipt is evidence, not a replay scratch file.
        with args.output.open("x", encoding="utf-8", newline="") as handle:
            handle.write(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
