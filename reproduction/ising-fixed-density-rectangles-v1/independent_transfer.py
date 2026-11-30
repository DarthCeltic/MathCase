"""Independent dictionary-based row transfer for one half-filled torus.

This deliberately does not import the public C++ control or its verifier.  It
recomputes the low same-spin-edge histogram from row masks and closes the
periodic seam explicitly.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path


def popcount(value: int) -> int:
    return value.bit_count()


def row_same(mask: int, cols: int) -> int:
    rotated = ((mask << 1) | (mask >> (cols - 1))) & ((1 << cols) - 1)
    return cols - popcount(mask ^ rotated)


def between_same(left: int, right: int, cols: int) -> int:
    return cols - popcount(left ^ right)


def histogram(rows: int, cols: int, max_same: int = 12) -> dict[str, int]:
    if rows < 3 or cols < 3 or rows * cols % 2:
        raise ValueError("need an even torus with both sides at least three")
    masks = range(1 << cols)
    all_ones = {mask: popcount(mask) for mask in masks}
    horizontal = {mask: row_same(mask, cols) for mask in masks}
    vertical = {
        (left, right): between_same(left, right, cols)
        for left in masks
        for right in masks
    }
    target = rows * cols // 2
    result = defaultdict(int)

    for first in masks:
        first_ones = all_ones[first]
        first_same = horizontal[first]
        if first_ones > target or first_same > max_same:
            continue
        # Key is (last row mask, marked-site count, same-edge count).
        states = {(first, first_ones, first_same): 1}
        for row in range(1, rows):
            remaining = rows - row - 1
            next_states = defaultdict(int)
            for (last, marked, same), count in states.items():
                for new in masks:
                    marked_new = marked + all_ones[new]
                    if marked_new > target or marked_new + remaining * cols < target:
                        continue
                    same_new = same + horizontal[new] + vertical[(last, new)]
                    if same_new <= max_same:
                        next_states[(new, marked_new, same_new)] += count
            states = next_states

        for (last, marked, same), count in states.items():
            if marked != target:
                continue
            closed = same + vertical[(last, first)]
            if closed <= max_same:
                result[str(closed)] += count
    return dict(sorted(result.items(), key=lambda item: int(item[0])))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("rows", type=int)
    parser.add_argument("cols", type=int)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    counts = histogram(args.rows, args.cols)
    result = {
        "schema": "mathcase-ising-rect-independent-python-v1",
        "rows": args.rows,
        "cols": args.cols,
        "N": args.rows * args.cols,
        "target_ones": args.rows * args.cols // 2,
        "same_edge_counts": counts,
        "status": "PASS_INDEPENDENT_DICTIONARY_TRANSFER",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
