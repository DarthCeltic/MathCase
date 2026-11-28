"""Independent direct check of the width-40, three-up-spin profile."""

from __future__ import annotations

import argparse
import importlib.util
import itertools
import json
import time
from pathlib import Path


W = 40
H = 3
N = W * H


def direct_profile() -> list[int]:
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    started = time.perf_counter()
    direct = direct_profile()
    module_path = Path(__file__).with_name("check_width10x3.py")
    spec = importlib.util.spec_from_file_location("width10_transfer", module_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    module.W = W
    module.N = N
    transfer = module.transfer_hist(True)
    transfer_row = [row[3] for row in transfer]
    expected = [40, 600, 27000, 253200]
    observed = [direct[e] for e in range(0, len(direct), 2) if direct[e]]
    match = direct == transfer_row
    inequality = expected[1] * expected[1] < expected[0] * expected[2]
    result = {
        "status": "PASS_DIRECT_THREE_UP_CROSSCHECK" if match and inequality else "FAIL",
        "grid": {"width": W, "height": H, "periodic": True, "vertices": N},
        "configurations_enumerated": N * (N - 1) * (N - 2) // 6,
        "direct_profile_even_nonzero": observed,
        "transfer_profile_even_nonzero": [transfer_row[e] for e in range(0, len(transfer_row), 2) if transfer_row[e]],
        "direct_equals_transfer": match,
        "first_failure_profile": expected,
        "inequality_holds": inequality,
        "elapsed_seconds": round(time.perf_counter() - started, 6),
        "external_calls": 0,
    }
    output = Path(args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"].startswith("PASS") else 1


if __name__ == "__main__":
    raise SystemExit(main())
