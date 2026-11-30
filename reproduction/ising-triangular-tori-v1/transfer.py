"""Count low cuts on labeled, half-filled periodic triangular strips."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
REPLAY_WIDTHS = {3: (6, 8, 10, 14), 4: (6, 8, 10, 12, 42, 44, 66)}
CUT_CAP = {3: 20, 4: 32}


def transition_cost(rows: int, left: int, right: int) -> int:
    """Count vertical, horizontal, and down-right cut edges by incidence."""
    count = 0
    for r in range(rows):
        below = (r + 1) % rows
        bit = left >> r & 1
        count += bit != (left >> below & 1)
        count += bit != (right >> r & 1)
        count += bit != (right >> below & 1)
    return count


def histogram(rows: int, columns: int) -> dict[str, int]:
    cap = CUT_CAP[rows]
    half = rows * columns // 2
    masks = range(1 << rows)
    costs = tuple(tuple(transition_cost(rows, a, b) for b in masks) for a in masks)
    transitions = tuple(
        tuple((b, b.bit_count(), cost) for b, cost in enumerate(row)) for row in costs
    )
    counts = [0] * (cap + 1)

    # Complementation pairs first masks and preserves both balance and cut.
    # Fixing the first column counts labeled boards without a rotation factor.
    for first in range(1 << (rows - 1)):
        states = {(first, first.bit_count(), 0): 1}
        for remaining in range(columns - 2, -1, -1):
            minimum_marks = half - rows * remaining
            updated: dict[tuple[int, int, int], int] = {}
            for (last, marks, cut), multiplicity in states.items():
                for right, add_marks, add_cut in transitions[last]:
                    new_marks, new_cut = marks + add_marks, cut + add_cut
                    if minimum_marks <= new_marks <= half and new_cut <= cap:
                        key = (right, new_marks, new_cut)
                        updated[key] = updated.get(key, 0) + multiplicity
            states = updated
        for (last, marks, cut), multiplicity in states.items():
            closing_cut = cut + costs[last][first]
            if closing_cut <= cap:
                counts[closing_cut] += 2 * multiplicity

    if any(counts[1::2]):
        raise ValueError("unexpected odd cut in an even-degree graph")
    return {str(cut): counts[cut] for cut in range(0, cap + 1, 2)}


def replay() -> dict:
    return {
        "schema": "mathcase.triangular-tori.finite-transfer.v1",
        "status": "PASS_FINITE_TRANSFER",
        "cases": [
            {
                "rows": rows, "columns": columns, "cut_cap": CUT_CAP[rows],
                "bins": histogram(rows, columns),
            }
            for rows, widths in REPLAY_WIDTHS.items()
            for columns in widths
        ],
    }


def verify(path: Path) -> dict:
    supplied = json.loads(path.read_bytes())
    if not isinstance(supplied, dict) or supplied.get("schema") != "mathcase.triangular-tori.finite-transfer.v1":
        raise ValueError("unexpected receipt format")
    cases = supplied.get("cases")
    if not isinstance(cases, list):
        raise ValueError("missing transfer cases")
    expected_sizes = [(rows, columns) for rows, widths in REPLAY_WIDTHS.items() for columns in widths]
    if [(case["rows"], case["columns"]) for case in cases] != expected_sizes:
        raise ValueError("receipt covers the wrong board sizes")
    for case in cases:
        rows, columns = case["rows"], case["columns"]
        bins = case.get("bins")
        if not isinstance(bins, dict) or any(type(value) is not int for value in bins.values()):
            raise ValueError(f"invalid bin count at {rows}x{columns}")
        if case.get("cut_cap") != CUT_CAP[rows] or bins != histogram(rows, columns):
            raise ValueError(f"transfer count mismatch at {rows}x{columns}")
    if supplied.get("status") != "PASS_FINITE_TRANSFER":
        raise ValueError("receipt does not record a successful transfer")
    return supplied


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path, metavar="RECEIPT")
    args = parser.parse_args()
    try:
        result = verify(args.verify) if args.verify else replay()
    except (KeyError, OSError, TypeError, ValueError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
