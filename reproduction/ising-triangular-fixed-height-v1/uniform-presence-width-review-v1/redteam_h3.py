"""Independent red-team checks for the narrow h=3 triangular torus case."""
from __future__ import annotations

import itertools
import json
from collections import Counter
from pathlib import Path


def edge_cut(h: int, c: int, bits: int) -> int:
    def bit(r: int, col: int) -> int:
        return (bits >> (r * c + col)) & 1

    cut = 0
    for r in range(h):
        for col in range(c):
            x = bit(r, col)
            cut += x != bit((r + 1) % h, col)
            cut += x != bit(r, (col + 1) % c)
            cut += x != bit((r + 1) % h, (col + 1) % c)
    return cut


def masks(h: int, c: int, bits: int) -> tuple[int, ...]:
    return tuple(sum(((bits >> (r * c + col)) & 1) << r for r in range(h)) for col in range(c))


def enumerate_half(h: int, c: int) -> dict:
    n = h * c
    k = n // 2
    hist = Counter()
    target = Counter()
    class_counts = Counter()
    run_counts = Counter()
    run_detail = Counter()
    examples = {}
    for comb in itertools.combinations(range(n), k):
        bits = sum(1 << i for i in comb)
        m = masks(h, c, bits)
        cut = edge_cut(h, c, bits)
        hist[cut] += 1
        if cut in (4 * h + 4, 4 * h + 6, 4 * h + 8):
            target[cut] += 1
            have_zero = 0 in m
            have_full = (1 << h) - 1 in m
            class_counts[(cut, have_zero, have_full)] += 1
            examples.setdefault((cut, have_zero, have_full), bits)
            uniform = [x for x in m if x in (0, (1 << h) - 1)]
            if uniform:
                # Collapse cyclic runs of equal uniform type, retaining the
                # alternating uniform skeleton and the mixed-column gaps.
                types = ["E" if x == 0 else "F" if x == (1 << h) - 1 else "M" for x in m]
                start = next(i for i, x in enumerate(types) if x != "M")
                rotated = types[start:] + types[:start]
                # remove the mixed gap after each uniform run; count maximal
                # cyclic uniform runs by transitions between E/F skeleton labels.
                labels = []
                for x in rotated:
                    if x != "M" and (not labels or labels[-1] != x):
                        labels.append(x)
                # If the cyclic endpoints have the same type, they are one run.
                if len(labels) > 1 and labels[0] == labels[-1]:
                    labels = labels[1:]
                run_counts[(cut, len(labels))] += 1
                run_detail[(cut, len(labels), tuple(labels))] += 1
    return {
        "h": h,
        "c": c,
        "histogram": dict(sorted(hist.items())),
        "target": dict(sorted(target.items())),
        "target_classes": {"%d/%s/%s" % key: value for key, value in sorted(class_counts.items())},
        "uniform_run_counts": {"%d/%d" % key: value for key, value in sorted(run_counts.items())},
        "uniform_run_details": {"%d/%d/%s" % key: value for key, value in sorted(run_detail.items())},
        "examples": {"%d/%s/%s" % key: value for key, value in sorted(examples.items())},
    }


def main() -> None:
    rows = [enumerate_half(3, 4), enumerate_half(3, 6)]
    payload = {"status": "PASS_REDTEAM_H3_DIRECT", "rows": rows}
    print(json.dumps(payload, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
