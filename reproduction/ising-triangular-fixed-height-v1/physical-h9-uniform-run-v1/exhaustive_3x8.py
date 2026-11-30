"""Visit every half-filled 3 by 8 board and count all three boundary types."""

import json
from math import comb
from pathlib import Path
from runpy import run_path


def enumerate_boards():
    height, width = 3, 8
    sites = height * width
    limit = 1 << sites
    board_mask = limit - 1
    last_row = sum(1 << (column * height + height - 1) for column in range(width))
    other_rows = board_mask ^ last_row
    histogram = [0] * (3 * sites + 1)
    board = (1 << (sites // 2)) - 1
    while board < limit:
        down = ((board & other_rows) << 1) | ((board & last_row) >> (height - 1))
        right = ((board << height) & board_mask) | (board >> (sites - height))
        diagonal = ((down << height) & board_mask) | (down >> (sites - height))
        cut = (board ^ down).bit_count() + (board ^ right).bit_count() + (board ^ diagonal).bit_count()
        histogram[cut] += 1
        # Next integer with the same number of set bits.
        low_bit = board & -board
        carry = board + low_bit
        board = carry | (((carry ^ board) >> 2) // low_bit)
    boards = sum(histogram)
    if boards != comb(sites, sites // 2):
        raise ArithmeticError("Enumeration missed a half-filled board")
    bins = [16, 18, 20]
    return {"height": height, "width": width, "all_half_filled_boards": boards,
            "bins": bins, "counts": [histogram[cut] for cut in bins]}


if __name__ == "__main__":
    direct = enumerate_boards()
    reduced = run_path(str(Path(__file__).with_name("verify_counts.py")))
    bins, walks = reduced["count_reduced_cycles"](3)
    counts = reduced["restore_column_lengths"](3, 8, bins, walks)
    if list(bins) != direct["bins"] or counts != direct["counts"]:
        raise ArithmeticError("Compressed walk counts differ from the all-board census")
    print(json.dumps(direct, indent=2))
