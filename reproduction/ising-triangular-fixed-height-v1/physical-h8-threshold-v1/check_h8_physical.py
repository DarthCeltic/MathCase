"""Verify the bounded physical transfer at the h=8 threshold."""

import argparse
import hashlib
import json
from pathlib import Path


WIDTHS = (18, 242, 244)
A, D, E, QUADRATIC = 640, 8416, 80160, 128


def verify(input_path: Path, source_path: Path):
    raw = input_path.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    if len(rows) != len(WIDTHS):
        raise ValueError(f"expected {len(WIDTHS)} rows, got {len(rows)}")
    audited = []
    for width, row in zip(WIDTHS, rows):
        keys = {"h", "C", "B36", "B38", "B40"}
        if not isinstance(row, dict) or set(row) != keys:
            raise ValueError(f"unexpected fields at width {width}")
        if any(type(value) is not int for value in row.values()):
            raise ValueError(f"non-integer fields at width {width}")
        if (row["h"], row["C"]) != (8, width):
            raise ValueError(f"unexpected board at width {width}")
        counts = (row["B36"], row["B38"], row["B40"])
        expected = (A * width, D * width,
                    E * width + QUADRATIC * width * (width - 4))
        if counts != expected:
            raise ValueError(f"count mismatch at width {width}")
        low, middle, high = counts
        margin = low * high - middle ** 2
        if (margin > 0) != (width == 244):
            raise ValueError(f"incorrect margin sign at width {width}")
        audited.append({**row, "outer_product_minus_middle_squared": margin})
    return {
        "first_positive_margin_in_checked_widths": 244,
        "rows": audited,
        "rows_sha256": hashlib.sha256(raw).hexdigest(),
        "scope": "half-filled eight-row triangular torus; C=18,242,244; cuts 36,38,40",
        "source_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
        "status": "PASS_PHYSICAL_TRANSFER_EIGHT_ROW_HOLDOUT",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--source", type=Path, default=Path("physical_h8_18_242_244.cpp"))
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    try:
        receipt = verify(args.input, args.source)
        if args.verify and json.loads(args.verify.read_bytes()) != receipt:
            raise ValueError("saved receipt differs from exact recomputation")
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        parser.exit(1, f"FAIL: {exc}\n")
    print(json.dumps(receipt, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
