"""Validate exact transfer receipts for the three supported half-filled tori."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

CAP = 12
BINS = {str(value) for value in range(CAP + 1)}
EXPECTED = {
    6: {"0": 2, "6": 144, "8": 576, "10": 1152, "12": 11076},
    8: {"0": 2, "6": 256, "8": 1920, "10": 2048, "12": 37504},
    10: {"0": 2, "6": 400, "8": 4800, "10": 3200, "12": 94600},
}


def unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("duplicate JSON field")
        fields[key] = value
    return fields


def check_receipt(path):
    data = path.read_bytes()
    receipt = json.loads(data.decode("utf-8"), object_pairs_hook=unique_fields)
    if not isinstance(receipt, dict):
        raise ValueError("expected a JSON object")
    side = receipt.get("L")
    supported = type(side) is int and side in EXPECTED
    sites = side * side if supported else 0
    counts = receipt.get("boundary_counts")
    complete = isinstance(counts, dict) and counts.keys() == BINS
    integer_counts = complete and all(type(value) is int and value >= 0 for value in counts.values())
    expected = {key: EXPECTED[side].get(key, 0) for key in BINS} if supported else {}
    usable = supported and integer_counts
    checks = {
        "schema": receipt.get("schema") == "mathcase-ising-low-boundary-transfer-v1",
        "producer_status": receipt.get("status") == "PASS_EXACT_LOW_BOUNDARY_TRANSFER",
        "supported_side": supported,
        "site_count": type(receipt.get("N")) is int and receipt["N"] == sites,
        "half_filling": supported and type(receipt.get("m")) is int and receipt["m"] == side // 2,
        "deficit_cap": type(receipt.get("max_boundary")) is int and receipt["max_boundary"] == CAP,
        "complete_bins": complete,
        "integer_counts": integer_counts,
        "exact_histogram": usable and counts == expected,
        "B8_formula": usable and counts["8"] == sites * sites // 2 - 2 * sites,
        "B10_formula": usable and counts["10"] == 32 * sites,
        "B12_lower_bound": usable and counts["12"] >= 2 * sites * (2 * sites - 32),
        "strict_violation": usable and 0 < counts["10"]**2 < counts["8"] * counts["12"],
    }
    return {"file": path.name, "sha256": sha256(data).hexdigest(), "L": side if supported else None, "checks": checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("receipts", nargs=3, type=Path)
    args = parser.parse_args()
    try:
        rows = [check_receipt(path) for path in args.receipts]
        coverage = {row["L"] for row in rows} == set(EXPECTED)
        checks = [coverage, *(value for row in rows for value in row["checks"].values())]
        report = {
            "schema": "mathcase-ising-low-boundary-transfer-verification-v1",
            "scope": "exact finite, half-filled 6x6, 8x8 and 10x10 square tori",
            "status": "PASS_LOW_BOUNDARY_TRANSFER_VERIFICATION" if all(checks) else "FAIL",
            "cases_match": coverage,
            "checks": {"count": len(checks), "passed": sum(checks)},
            "rows": rows,
        }
        with args.output.open("x", encoding="utf-8", newline="\n") as output:
            json.dump(report, output, indent=2)
            output.write("\n")
    except (OSError, ValueError) as error:
        parser.exit(1, f"FAIL: {error}\n")
    print(f"{report['status']}: {sum(checks)}/{len(checks)} checks")
    return 0 if all(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
