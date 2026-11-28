"""Check the observed first four three-up-spin coefficients symbolically."""

from __future__ import annotations

import argparse
import importlib.util
import json
import time
from pathlib import Path


def expected(width: int) -> list[int]:
    return [
        width,
        15 * width,
        width * (18 * width - 45),
        width * (9 * width * width - 45 * width + 60) // 2,
    ]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    ap.add_argument("--min-width", type=int, default=7)
    ap.add_argument("--max-width", type=int, default=40)
    args = ap.parse_args()
    if args.min_width < 7 or args.max_width < args.min_width:
        ap.error("require 7 <= min-width <= max-width")
    source = Path(__file__).with_name("check_width10x3.py")
    spec = importlib.util.spec_from_file_location("width10_transfer", source)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    started = time.perf_counter()
    rows = []
    for width in range(args.min_width, args.max_width + 1):
        module.W = width
        module.N = width * 3
        histogram = module.transfer_hist(True)
        observed = [histogram[e][3] for e in range(len(histogram)) if histogram[e][3]][:4]
        formula = expected(width)
        rows.append({
            "width": width,
            "observed": observed,
            "formula": formula,
            "matches": observed == formula,
            "first_inequality_fails": formula[1] * formula[1] < formula[0] * formula[2],
            "predicted_failure": width >= 16,
        })
    passed = all(row["matches"] and row["first_inequality_fails"] == row["predicted_failure"] for row in rows)
    result = {
        "status": "PASS_THREE_UP_FORMULA_SCREEN" if passed else "FAIL",
        "scope": f"periodic 3-row transfer widths {args.min_width} through {args.max_width}",
        "formula": ["W", "15W", "W(18W-45)", "W(9W^2-45W+60)/2"],
        "threshold_check": "(15W)^2 < W*W*(18W-45) exactly when W >= 16",
        "rows": rows,
        "elapsed_seconds": round(time.perf_counter() - started, 6),
        "external_calls": 0,
    }
    output = Path(args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "rows": len(rows),
                      "elapsed_seconds": result["elapsed_seconds"],
                      "output": str(output)}))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
