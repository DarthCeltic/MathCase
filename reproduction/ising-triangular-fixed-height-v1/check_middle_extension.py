"""Cross-check the fixed-height middle coefficient at heights 9 through 12."""

from __future__ import annotations

import argparse
import hashlib
import json
import runpy
from pathlib import Path


ROOT = Path(__file__).resolve().parent
FIXED = ROOT / "check_fixed_height.py"
FORMULA = ROOT / "check_middle_coefficient.py"
HEIGHTS = tuple(range(9, 13))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compute() -> dict[str, object]:
    fixed = runpy.run_path(str(FIXED))
    formula_ns = runpy.run_path(str(FORMULA))
    count_two_runs = fixed["count_two_runs"]
    interval_count = formula_ns["interval_count"]
    rows = []
    for height in HEIGHTS:
        formula = interval_count(height)
        gap_census = count_two_runs(height)[1]
        if formula != gap_census:
            raise ValueError(
                f"middle coefficient mismatch at h={height}: "
                f"formula={formula}, census={gap_census}"
            )
        rows.append(
            {
                "height": height,
                "interval_formula": formula,
                "gap_census": gap_census,
                "match": True,
            }
        )
    return {
        "heights": list(HEIGHTS),
        "rows": rows,
        "schema": "mathcase-ising-fixed-height-middle-extension-v1",
        "scope": "independent interval formula versus compressed two-run census",
        "source_sha256": {
            "check_fixed_height.py": sha256(FIXED),
            "check_middle_coefficient.py": sha256(FORMULA),
        },
        "status": "PASS_MIDDLE_COEFFICIENT_EXTENSION",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path,
                        help="Verify a saved receipt against fresh arithmetic")
    parser.add_argument("--output", type=Path,
                        help="Write a new receipt; refuse an existing path")
    args = parser.parse_args()
    try:
        result = compute()
        if args.verify and json.loads(args.verify.read_bytes()) != result:
            raise ValueError("saved extension receipt differs from exact recomputation")
        payload = json.dumps(result, indent=2, sort_keys=True) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(payload)
        else:
            print(payload, end="")
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
