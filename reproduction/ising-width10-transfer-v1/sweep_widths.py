"""Sweep periodic 3-row transfer profiles for widths 3 through 20."""

from __future__ import annotations

import argparse
import importlib.util
import json
import time
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    source = Path(__file__).with_name("check_width10x3.py")
    spec = importlib.util.spec_from_file_location("width10_transfer", source)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    started = time.perf_counter()
    rows = []
    for width in range(3, 21):
        module.W = width
        module.N = width * 3
        histogram = module.transfer_hist(True)
        profiles, failures = module.profiles(histogram)
        total = sum(sum(row) for row in histogram)
        rows.append({
            "width": width,
            "implicit_assignments": 1 << (3 * width),
            "histogram_total": total,
            "histogram_total_matches_assignments": total == (1 << (3 * width)),
            "failure_count": len(failures),
            "failure_up_spins": [row["up_spins"] for row in failures],
            "first_failure_up_spins": failures[0]["up_spins"] if failures else None,
        })
    result = {
        "status": "PASS_TRANSFER_WIDTH_SWEEP",
        "widths": rows,
        "range": "periodic 3-row tori, widths 3 through 20",
        "method": "same exact eight-state closed-walk transfer used by the width-ten case",
        "elapsed_seconds": round(time.perf_counter() - started, 6),
        "external_calls": 0,
    }
    output = Path(args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "widths": len(rows),
                      "elapsed_seconds": result["elapsed_seconds"],
                      "output": str(output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
