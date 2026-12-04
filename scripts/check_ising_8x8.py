"""Recount three boundary lengths on the half-filled 8×8 torus by row transfer."""

import argparse
import json
from pathlib import Path
from runpy import run_path


REPRODUCTION = Path(__file__).resolve().parents[1] / "reproduction"
TRANSFER = REPRODUCTION / "ising-fixed-density-rectangles-v1" / "independent_transfer.py"
RECEIPT = REPRODUCTION / "ising-fixed-density-log-concavity-v1" / "receipt.json"
CUT_FIELDS = {116: "B12_exact", 118: "B10", 120: "B8"}


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate receipt field")
    return fields


def read_row(path):
    packet = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    if packet["schema"] != "mathcase-ising-fixed-density-replay-v1":
        raise ValueError("unexpected receipt schema")
    if packet["status"] != "PASS_EXACT_FINITE_CHECKS":
        raise ValueError("unexpected finite checker status")
    row = packet["half_filling_upper_end"]["8x8"]
    if not isinstance(row, dict):
        raise ValueError("expected an 8x8 count record")
    return row


def count_difference(row, counts):
    for cut, field in CUT_FIELDS.items():
        claimed = row.get(field)
        if type(claimed) is not int or claimed != counts[cut]:
            return f"cut {cut}: transfer {counts[cut]}, receipt {field}={claimed!r}"
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, default=RECEIPT, help="flagship receipt to compare")
    args = parser.parse_args()
    try:
        row = read_row(args.receipt)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(1, f"FAIL: {error}\n")

    histogram = run_path(str(TRANSFER))["histogram"]
    same_edges = histogram(8, 8)
    # The torus has 64 horizontal and 64 vertical edges. A cut counts disagreeing edges.
    counts = {cut: same_edges[str(128 - cut)] for cut in CUT_FIELDS}
    difference = count_difference(row, counts)
    if difference:
        parser.exit(1, f"FAIL: {difference}\n")

    middle_squared = counts[118] ** 2
    neighbor_product = counts[116] * counts[120]
    if not 0 < middle_squared < neighbor_product:
        parser.exit(1, "FAIL: the three counts do not give the strict inequality\n")
    for cut, field in CUT_FIELDS.items():
        print(f"cut {cut}: transfer {counts[cut]}, receipt {row[field]}")
    print(f"{middle_squared} < {neighbor_product}")

    damaged = dict(row, B10=row["B10"] + 1)
    difference = count_difference(damaged, counts)
    if difference is None:
        parser.exit(1, "FAIL: the altered count was accepted\n")
    print(f"Altered count rejected at {difference}")
    print("PASS_ISING_8X8_TRANSFER")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
