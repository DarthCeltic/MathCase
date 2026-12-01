"""Exact CAP=30 closure audit for the h=4 half-filled triangular torus.

This is a proof candidate.  It combines an exact small-width physical
transfer (for the C=8,10 boundary cases) with an independent compressed-gap
enumeration for every two-uniform template at cuts 26, 28 and 30.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
import argparse
import json
from pathlib import Path


H = 4
EMPTY = 0
FULL = (1 << H) - 1
MIXED = tuple(range(1, FULL))
CAP = 30
MAX_GAP_MIXED = 14  # the cut bounds imply p <= 11 for an opposite gap


def weight(left: int, right: int) -> int:
    total = 0
    for row in range(H):
        nxt = (row + 1) % H
        total += ((left >> row) & 1) != ((left >> nxt) & 1)
        total += ((left >> row) & 1) != ((right >> row) & 1)
        total += ((left >> row) & 1) != ((right >> nxt) & 1)
    return total


W = tuple(tuple(weight(a, b) for b in range(1 << H)) for a in range(1 << H))


def gap_profile(start: int, stop: int) -> Counter[tuple[int, int, int]]:
    """Cost/length/mark profile for a uniform-to-uniform gap."""
    rows: Counter[tuple[int, int, int]] = Counter()
    layer = {(start, 0, 0): 1}
    for length in range(MAX_GAP_MIXED + 1):
        for (last, cost, marks), copies in layer.items():
            if length or start != stop:
                final = cost + W[last][stop]
                if final <= CAP:
                    rows[final, length, marks] += copies
        nxt: Counter[tuple[int, int, int]] = Counter()
        for (last, cost, marks), copies in layer.items():
            for mid in MIXED:
                new_cost = cost + W[last][mid]
                if new_cost <= CAP:
                    nxt[mid, new_cost, marks + mid.bit_count()] += copies
        layer = nxt
    # At this cap no length beyond MAX_GAP_MIXED can close: an opposite gap
    # costs at least 8+2p and an equal gap at least 2+4p.
    if any(layer.values()):
        raise AssertionError("gap frontier unexpectedly survives beyond the proven length bound")
    return rows


def rooted_templates() -> Counter[tuple[int, int, int, int, int]]:
    profiles = {(a, b): gap_profile(a, b) for a in (EMPTY, FULL) for b in (EMPTY, FULL)}
    rooted: Counter[tuple[int, int, int, int, int]] = Counter()
    # Four anchors are enough at CAP=30: two opposite gaps cost >=16 and a
    # third equal gap would add >=6, while five anchors would force three equal
    # gaps and cost >=34.  Enumerate one extra skeleton length as a guard.
    for k in range(2, 6):
        for tail in product((EMPTY, FULL), repeat=k - 1):
            skeleton = (EMPTY,) + tail
            if FULL not in skeleton:
                continue
            combined = Counter({(0, 0, 0): 1})
            for a, b in zip(skeleton, skeleton[1:] + skeleton[:1]):
                nxt: Counter[tuple[int, int, int]] = Counter()
                for (cost, mixed, marks), copies in combined.items():
                    for (add_cost, add_length, add_marks), multiplicity in profiles[a, b].items():
                        new_cost = cost + add_cost
                        if new_cost <= CAP:
                            nxt[new_cost, mixed + add_length, marks + add_marks] += copies * multiplicity
                combined = nxt
            for (cost, mixed, marks), copies in combined.items():
                if marks % H == 0:
                    rooted[cost, skeleton.count(EMPTY), skeleton.count(FULL), mixed, marks] += copies
    return rooted


def compositions(total: int, parts: int) -> int:
    if parts < 1 or total < parts:
        return 0
    result = 1
    for i in range(1, parts):
        result = result * (total - i) // i
    return result


def expanded(templates, circumference: int, target: int) -> int:
    result = Fraction(0)
    for (cost, zeros, fulls, mixed, marks), copies in templates.items():
        if cost != target:
            continue
        if marks % H:
            raise AssertionError("unbalanced template survived the filter")
        zero_total = Fraction(circumference, 2) - mixed + Fraction(marks, H)
        full_total = Fraction(circumference, 2) - Fraction(marks, H)
        if zero_total.denominator != 1 or full_total.denominator != 1:
            raise AssertionError("nonintegral run composition")
        if zero_total < zeros or full_total < fulls:
            raise AssertionError("composition validity failed in the claimed range")
        result += Fraction(circumference * copies, zeros) * compositions(int(zero_total), zeros) * compositions(int(full_total), fulls)
    if result.denominator != 1:
        raise AssertionError(result)
    return int(result)


def classify(width: int) -> dict[str, int]:
    """Exact labeled transfer, retaining whether 0/F columns occur."""
    result: dict[str, int] = defaultdict(int)
    target_marks = H * width // 2
    for first in range(1 << H):
        states = {(first, first.bit_count(), 0, first == EMPTY, first == FULL): 1}
        for _ in range(width - 1):
            nxt_states: dict[tuple[int, int, int, bool, bool], int] = defaultdict(int)
            for (last, marks, cut, has_empty, has_full), copies in states.items():
                for nxt in range(1 << H):
                    new_cut = cut + W[last][nxt]
                    if new_cut > CAP:
                        continue
                    new_marks = marks + nxt.bit_count()
                    if new_marks > target_marks:
                        continue
                    nxt_states[(nxt, new_marks, new_cut, has_empty or nxt == EMPTY, has_full or nxt == FULL)] += copies
            states = nxt_states
        for (last, marks, cut, has_empty, has_full), copies in states.items():
            final_cut = cut + W[last][first]
            if final_cut > CAP or marks != target_marks:
                continue
            if has_empty and has_full:
                cls = "both_uniform"
            elif has_empty:
                cls = "only_empty"
            elif has_full:
                cls = "only_full"
            else:
                cls = "all_mixed"
            result[f"{cls}:{final_cut}"] += copies
    return dict(sorted(result.items()))


def formulas(circumference: int) -> dict[str, int]:
    return {
        "b26": 160 * circumference**2 + 576 * circumference,
        "b28": 4 * circumference**3 + 576 * circumference**2 + 504 * circumference,
        "b30": 32 * circumference**3 + 2188 * circumference**2 - 3928 * circumference,
    }


def build_result() -> dict:
    templates = rooted_templates()
    target_keys = {target: [key for key in templates if key[0] == target] for target in (26, 28, 30)}
    if any(key[1] + key[2] >= 5 for key in target_keys[30]):
        raise AssertionError("a five-anchor cut-30 template was found")
    composition_first = {}
    for target, keys in target_keys.items():
        first = None
        for circumference in range(8, 202, 2):
            ok = all(
                circumference // 2 - key[3] + key[4] // H >= key[1]
                and circumference // 2 - key[4] // H >= key[2]
                for key in keys
            )
            if ok:
                first = circumference
                break
        composition_first[target] = first
        if target in (26, 28, 30) and first > 10:
            raise AssertionError(f"composition validity starts too late for B{target}: C={first}")

    rows = []
    for circumference in range(10, 102, 2):
        row = {"circumference": circumference}
        for target, name in ((26, "b26"), (28, "b28"), (30, "b30")):
            row[f"expanded_{name}"] = expanded(templates, circumference, target)
            row[f"formula_{name}"] = formulas(circumference)[name]
            if row[f"expanded_{name}"] != row[f"formula_{name}"]:
                raise AssertionError(f"formula mismatch C={circumference}, {name}")
        rows.append(row)

    boundary = {str(width): classify(width) for width in (8, 10)}
    expected_c8 = {"both_uniform:30": 124992, "only_empty:30": 256, "only_full:30": 256}
    if boundary["8"] != {
        "both_uniform:16": 8,
        "both_uniform:20": 512,
        "both_uniform:22": 896,
        "both_uniform:24": 4384,
        "both_uniform:26": 14848,
        "both_uniform:28": 42944,
        "both_uniform:30": 124992,
        "only_empty:30": 256,
        "only_full:30": 256,
    }:
        raise AssertionError("C=8 boundary classification changed")
    if boundary["10"].get("only_empty:30", 0) or boundary["10"].get("only_full:30", 0) or boundary["10"].get("all_mixed:30", 0):
        raise AssertionError("C=10 has an unclosed non-two-uniform cut-30 class")
    if classify(10).get("both_uniform:30") != formulas(10)["b30"]:
        raise AssertionError("C=10 B30 does not match the cubic")

    result = {
        "status": "PASS_CAP30_TWO_UNIFORM_CLOSURE_AND_B30",
        "scope": "h=4, balanced labeled triangular torus; exact transfer at C=8,10; compressed templates and composition expansion for even C>=10",
        "cap": CAP,
        "template_count": len(templates),
        "template_weight": sum(templates.values()),
        "target_template_counts": {str(t): len(target_keys[t]) for t in target_keys},
        "composition_first_even_width": composition_first,
        "boundary": boundary,
        "rows": rows,
        "uniform_presence_bound": "all-mixed >=4C, exactly-one-uniform >=4*ceil(2C/3)+2; C>=12 is strict and C=10 is checked by exact transfer",
        "c8_exception": expected_c8,
        "damaged_control": "change one B30 formula coefficient or one C=10 boundary count and rerun; verifier must fail",
    }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="new output path; the canonical receipt is never overwritten")
    args = parser.parse_args()
    output = json.dumps(build_result(), indent=2, sort_keys=True) + "\n"
    if args.output:
        try:
            with args.output.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(output)
        except FileExistsError as error:
            raise SystemExit(f"FAIL_OUTPUT_EXISTS: {args.output}") from error
    print(output, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
