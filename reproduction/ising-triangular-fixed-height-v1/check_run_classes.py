"""Check the number of uniform runs directly at three named board sizes."""

from collections import Counter
import json
from pathlib import Path
import runpy


HERE = Path(__file__).resolve().parent
CASES = ((3, 8), (4, 10), (5, 12))
edge_cost = runpy.run_path(str(HERE / "check_fixed_height.py"))["edge_cost"]


def count_run_classes(height, circumference):
    full = (1 << height) - 1
    masks = range(full + 1)
    uniform = {0: 1, full: 2}
    cap = 4 * height + 8
    target = height * circumference // 2
    transitions = tuple(
        tuple(
            (b, b.bit_count(), edge_cost(height, a, b), uniform.get(b, 0), int(b in uniform and b != a))
            for b in masks
        )
        for a in masks
    )
    classes = Counter()
    for first in range(1 << (height - 1)):
        states = {(first, first.bit_count(), 0, uniform.get(first, 0), 0): 1}
        for remaining in range(circumference - 2, -1, -1):
            minimum_marks = target - height * remaining
            updated = Counter()
            for (last, marks, cut, seen, runs), copies in states.items():
                for b, added_marks, cost, flag, enters_run in transitions[last]:
                    new_marks, new_cut = marks + added_marks, cut + cost
                    if minimum_marks <= new_marks <= target and new_cut <= cap:
                        updated[b, new_marks, new_cut, seen | flag, runs + enters_run] += copies
            states = updated
        for (last, marks, cut, seen, runs), copies in states.items():
            _, _, closing, _, enters_run = transitions[last][first]
            closed = cut + closing
            if marks == target and closed in (cap - 4, cap - 2, cap):
                if seen != 3:
                    raise ValueError("a target board is missing a uniform type")
                classes[closed, runs + enters_run] += 2 * copies
    return classes


def main():
    rows = []
    for h, c in CASES:
        counts = count_run_classes(h, c)
        maximum = 4 * h + 8
        for cut, runs in counts:
            allowed = {2, 3} if cut == maximum else {2}
            if runs not in allowed:
                raise ValueError(f"unexpected uniform-run class at {h}x{c}, cut {cut}")
        triple = counts[maximum, 3]
        if triple != 2 * h**2 * c * (c - 4):
            raise ValueError(f"wrong three-run count at {h}x{c}")
        rows.append(
            {"height": h, "circumference": c, "upper_cut": maximum,
             "two_runs_at_upper_cut": counts[maximum, 2], "three_runs_at_upper_cut": triple}
        )
    print(json.dumps({"status": "PASS_DIRECT_UNIFORM_RUN_CENSUS", "rows": rows}, indent=2))


if __name__ == "__main__":
    main()
