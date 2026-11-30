"""Check the width coverage, counts, and margins of the physical transfer."""
import argparse
import hashlib
import json
from pathlib import Path


def verify(input_path, source_path):
    raw = input_path.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    widths = list(range(16, 63, 2))
    if len(rows) != len(widths):
        raise ValueError(f"expected {len(widths)} rows, got {len(rows)}")
    audited = []
    for width, row in zip(widths, rows):
        keys = {"h", "C", "B32", "B34", "B36"}
        if not isinstance(row, dict) or row.keys() != keys:
            raise ValueError(f"unexpected fields at width {width}")
        if any(type(value) is not int for value in row.values()):
            raise ValueError(f"non-integer fields at width {width}")
        if (row["h"], row["C"]) != (7, width):
            raise ValueError(f"unexpected board at width {width}")
        counts = (row["B32"], row["B34"], row["B36"])
        formula_counts = (
            420 * width,
            3752 * width,
            98 * width * (width - 4) + 27965 * width,
        )
        if counts != formula_counts:
            raise ValueError(f"count mismatch at width {width}")
        low, middle, high = counts
        margin = low * high - middle ** 2
        if (margin > 0) != (width == 62):
            raise ValueError(f"incorrect margin sign at width {width}")
        audited.append({**row, "outer_product_minus_middle_squared": margin})
    return {
        "status": "PASS_PHYSICAL_TRANSFER_SEVEN_ROWS",
        "scope": "half-filled seven-row triangular torus; every even C from 16 to 62; cuts 32, 34, 36",
        "rows": audited,
        "first_positive_margin_in_checked_range": 62,
        "rows_sha256": hashlib.sha256(raw).hexdigest(),
        "source_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--source", type=Path, default=Path("physical_h7_16_62.cpp"))
    args = parser.parse_args()
    try:
        receipt = verify(args.input, args.source)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"FAIL: {exc}\n")
    print(json.dumps(receipt, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
