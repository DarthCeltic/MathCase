"""Exact k=4/k=5 cut screen for every pinned n=24,26,28 cubic row.

This is a private extension of the first-row Markstrom screen.  It uses only
the three small graph6 files copied beside this script and emits deterministic
JSON; no archive network access is attempted.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
from pathlib import Path


EXPECTED = {
    24: (4, "595432990810aba675f52554d9757ee75696be4718f547e7d9cfb33855136866"),
    26: (23, "fe396d5daa5a092e3932c7ebe7bae3bf4c1e31d8580ed5283b0c94ed30516807"),
    28: (251, "b161afb05e68fa083ed2e5c3b66b562f019a7bf56a03dfec79b9259971983e13"),
}


def decode_graph6(row: bytes, order: int) -> list[int]:
    row = row.rstrip(b"\r\n")
    if len(row) == 0 or row[0] != order + 63:
        raise ValueError(f"graph6 order header mismatch for n={order}")
    pairs = [(i, j) for j in range(order) for i in range(j)]
    values = [byte - 63 for byte in row[1:]]
    if len(values) != (len(pairs) + 5) // 6 or any(not 0 <= value < 64 for value in values):
        raise ValueError("invalid graph6 payload")
    padding = (-len(pairs)) % 6
    if padding and values[-1] & ((1 << padding) - 1):
        raise ValueError("nonzero graph6 padding")
    rows = [0] * order
    for bit, (left, right) in enumerate(pairs):
        if values[bit // 6] & (1 << (5 - bit % 6)):
            rows[left] |= 1 << right
            rows[right] |= 1 << left
    return rows


def combinations_with_masks(order: int, marked: int) -> list[tuple[int, tuple[int, ...]]]:
    return [
        (sum(1 << vertex for vertex in subset), subset)
        for subset in itertools.combinations(range(order), marked)
    ]


def cut_histogram(rows: list[int], marked: int, combos: list[tuple[int, tuple[int, ...]]]) -> dict[str, int]:
    histogram: dict[int, int] = {}
    if marked == 4:
        for selected, (a, b, c, d) in combos:
            induced = (
                (rows[a] & selected).bit_count()
                + (rows[b] & selected).bit_count()
                + (rows[c] & selected).bit_count()
                + (rows[d] & selected).bit_count()
            ) // 2
            cut = 3 * marked - 2 * induced
            histogram[cut] = histogram.get(cut, 0) + 1
    else:
        for selected, (a, b, c, d, e) in combos:
            induced = (
                (rows[a] & selected).bit_count()
                + (rows[b] & selected).bit_count()
                + (rows[c] & selected).bit_count()
                + (rows[d] & selected).bit_count()
                + (rows[e] & selected).bit_count()
            ) // 2
            cut = 3 * marked - 2 * induced
            histogram[cut] = histogram.get(cut, 0) + 1
    return {str(cut): histogram[cut] for cut in sorted(histogram)}


def positive_margins(histogram: dict[str, int]) -> list[dict[str, int]]:
    cuts = sorted(int(cut) for cut in histogram)
    out = []
    for cut in cuts[1:-1]:
        if cut - 2 not in [*cuts] or cut + 2 not in [*cuts]:
            continue
        margin = histogram[str(cut - 2)] * histogram[str(cut + 2)] - histogram[str(cut)] ** 2
        if margin > 0:
            out.append({"cut": cut, "margin": margin})
    return out


def check_archive(folder: Path) -> dict:
    records = []
    aggregate_positive = {"4": 0, "5": 0}
    for order, (expected_rows, expected_hash) in EXPECTED.items():
        name = f"cubic_no4_8_n{order}.g6"
        payload = (folder / name).read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        if digest != expected_hash:
            raise ValueError(f"{name}: hash mismatch")
        rows = [row for row in payload.splitlines() if row]
        if len(rows) != expected_rows or len(set(rows)) != expected_rows:
            raise ValueError(f"{name}: row count or uniqueness mismatch")
        combos4 = combinations_with_masks(order, 4)
        combos5 = combinations_with_masks(order, 5)
        for line, encoded in enumerate(rows, start=1):
            graph = decode_graph6(encoded, order)
            if any(value.bit_count() != 3 for value in graph):
                raise ValueError(f"{name}: row {line} is not cubic")
            hist4 = cut_histogram(graph, 4, combos4)
            hist5 = cut_histogram(graph, 5, combos5)
            margins4 = positive_margins(hist4)
            margins5 = positive_margins(hist5)
            aggregate_positive["4"] += len(margins4)
            aggregate_positive["5"] += len(margins5)
            records.append(
                {
                    "order": order,
                    "line": line,
                    "k4": {"histogram": hist4, "subsets": len(combos4), "positive_margins": margins4},
                    "k5": {"histogram": hist5, "subsets": len(combos5), "positive_margins": margins5},
                }
            )
    return {
        "status": "PASS_ALL_PINNED_CUBIC_ROWS_K4_K5",
        "scope": "All 278 rows in the pinned no-4/no-8 cubic archives at orders 24, 26, and 28; exact k=4 and k=5 cut histograms",
        "input_sha256": {str(order): EXPECTED[order][1] for order in EXPECTED},
        "row_counts": {str(order): EXPECTED[order][0] for order in EXPECTED},
        "methods": ["graph6 decode", "cubic induced-edge identity", "exact subset enumeration"],
        "positive_margin_count": aggregate_positive,
        "records": records,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path, nargs="?", default=Path(__file__).resolve().parent / "graphs")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = (json.dumps(check_archive(args.folder), indent=2, sort_keys=True) + "\n").encode("utf-8")
    if args.output is None:
        import sys
        sys.stdout.buffer.write(result)
    else:
        with args.output.open("xb") as handle:
            handle.write(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
