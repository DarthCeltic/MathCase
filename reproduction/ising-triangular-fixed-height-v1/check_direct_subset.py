"""Enumerate the 3x6 half-filled triangular torus from its physical edges."""

import itertools
import json
from pathlib import Path


HEIGHT, CIRCUMFERENCE = 3, 6
CUTS = (16, 18, 20)


def index(row, column):
    return (column % CIRCUMFERENCE) * HEIGHT + row % HEIGHT


def main():
    vertices = HEIGHT * CIRCUMFERENCE
    edges = [
        (index(row, column), index(row + down, column + right))
        for column in range(CIRCUMFERENCE)
        for row in range(HEIGHT)
        for down, right in ((1, 0), (0, 1), (1, 1))
    ]
    if len({frozenset(edge) for edge in edges}) != 3 * vertices:
        raise SystemExit("Physical edge list contains a duplicate")
    counts = {str(cut): 0 for cut in CUTS}
    for selection in itertools.combinations(range(vertices), vertices // 2):
        marks = sum(1 << vertex for vertex in selection)
        cut = str(sum(((marks >> a) ^ (marks >> b)) & 1 for a, b in edges))
        if cut in counts:
            counts[cut] += 1
    expected = json.loads(Path(__file__).with_name("direct-subset-control.json").read_bytes())
    result = {
        "status": "PASS_DIRECT_SUBSET_CONTROL",
        "height": HEIGHT,
        "circumference": CIRCUMFERENCE,
        "counts": counts,
        "scope": "exact finite physical edge-list control below the general proof's sufficient range",
    }
    if result != expected:
        raise SystemExit("Direct-subset receipt differs from the recomputed control")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
