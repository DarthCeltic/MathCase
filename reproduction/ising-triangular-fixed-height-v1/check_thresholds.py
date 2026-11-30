"""Check the first failing even circumference within the proof range."""

import argparse
import hashlib
import json
from pathlib import Path
import runpy
import sys


PINNED_SHA256 = "e57733f39356ba6e65dabd44afce8812b0ca012877a8d8cafd74ce0b2b182d67"


def exact_margin(h, c, a, d, e):
    outer = e * c + 2 * h**2 * c * (c - 4)
    return a * c * outer - (d * c) ** 2


def threshold_row(h, a, d, e):
    scale = 2 * h**2 * a
    offset = a * e - 4 * scale - d**2
    proof_from = 2 * h + 2
    first = max(proof_from, 2 * ((-offset) // (2 * scale) + 1))
    positive = exact_margin(h, first, a, d, e)
    previous = exact_margin(h, first - 2, a, d, e) if first > proof_from else None
    if positive <= 0 or previous is not None and previous > 0:
        raise ValueError(f"incorrect even threshold at height {h}")
    return {
        "height": h,
        "proof_range_starts_at": proof_from,
        "first_failing_circumference_in_range": first,
        "counts_coefficients": {"A": a, "D": d, "E": e},
        "margin_at_first": positive,
        "margin_at_previous_in_range": previous,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count-source", type=Path,
                        default=Path(__file__).with_name("check_fixed_height.py"))
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    try:
        source = args.count_source.resolve()
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        if digest != PINNED_SHA256:
            raise ValueError("count source hash mismatch")
        census = runpy.run_path(str(source))["count_two_runs"]
        result = {
            "schema": "mathcase.fixed-height-ising.thresholds.v1",
            "status": "PASS_FORMULA_IMPLIED_THRESHOLDS",
            "scope": "first even circumference with a positive target-bin margin on C >= 2*h+2, assuming the count formulas",
            "count_source_sha256": digest,
            "rows": [threshold_row(h, *census(h)) for h in range(3, 13)],
        }
        if args.verify and json.loads(args.verify.read_bytes()) != result:
            raise ValueError("saved threshold receipt differs from the recomputation")
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
