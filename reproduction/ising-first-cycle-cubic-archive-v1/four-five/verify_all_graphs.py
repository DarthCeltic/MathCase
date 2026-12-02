"""Fail-closed verifier for the all-row k=4/k=5 private screen."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


EXPECTED_RECEIPT_SHA256 = "574d89f09cd7243afad6c08498d00703b264a591557c57b79d875324d83fdfa4"


def fail(message: str) -> None:
    raise SystemExit(f"VERIFY_FAILED: {message}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--graph-dir", type=Path, default=Path(__file__).resolve().parent / "graphs")
    args = parser.parse_args()
    if hashlib.sha256(args.receipt.read_bytes()).hexdigest() != EXPECTED_RECEIPT_SHA256:
        fail("receipt digest")
    try:
        result = json.loads(args.receipt.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"invalid JSON: {exc}")
    if result.get("status") != "PASS_ALL_PINNED_CUBIC_ROWS_K4_K5":
        fail("status")
    if result.get("row_counts") != {"24": 4, "26": 23, "28": 251}:
        fail("row counts")
    if result.get("positive_margin_count") != {"4": 0, "5": 0}:
        fail("positive margin count")
    records = result.get("records")
    if not isinstance(records, list) or len(records) != 278:
        fail("record count")
    expected_order_counts = {24: 4, 26: 23, 28: 251}
    counts = {24: 0, 26: 0, 28: 0}
    for record in records:
        order = record.get("order")
        if order not in counts:
            fail("unexpected order")
        counts[order] += 1
        for key, expected in (("k4", 4), ("k5", 5)):
            block = record.get(key)
            if not isinstance(block, dict) or block.get("subsets") != __import__("math").comb(order, expected):
                fail(f"subset count order={order} k={expected}")
            if block.get("positive_margins") != []:
                fail(f"positive margin order={order} k={expected}")
            histogram = block.get("histogram")
            if not isinstance(histogram, dict) or sum(histogram.values()) != block["subsets"]:
                fail(f"histogram total order={order} k={expected}")
    if counts != expected_order_counts:
        fail("per-order record counts")
    for order, (count, digest) in {24: (4, "595432990810aba675f52554d9757ee75696be4718f547e7d9cfb33855136866"), 26: (23, "fe396d5daa5a092e3932c7ebe7bae3bf4c1e31d8580ed5283b0c94ed30516807"), 28: (251, "b161afb05e68fa083ed2e5c3b66b562f019a7bf56a03dfec79b9259971983e13")}.items():
        path = args.graph_dir / f"cubic_no4_8_n{order}.g6"
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            fail(f"input hash n={order}")
    print("VERIFIED_ALL_PINNED_CUBIC_ROWS_K4_K5")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
