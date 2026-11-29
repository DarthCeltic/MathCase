"""Exact fixed-cardinality edge histograms on wrap-free rectangular tori."""
import argparse
import functools
import itertools
import json
import math
from fractions import Fraction
from pathlib import Path

STEPS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def partitions(n):
    blocks = []

    def visit(v):
        if v == n:
            yield tuple(tuple(block) for block in blocks)
            return
        for block in tuple(blocks):
            block.append(v)
            yield from visit(v + 1)
            block.pop()
        blocks.append([v])
        yield from visit(v + 1)
        blocks.pop()

    yield from visit(0)


@functools.lru_cache(maxsize=None)
def rooted_count(parent_steps, earlier_neighbors):
    """Count all lattice homomorphisms of one component with root fixed."""
    position = [(0, 0)]

    def place(i):
        if i == len(earlier_neighbors):
            return 1
        x, y = position[parent_steps[i]]
        total = 0
        for dx, dy in STEPS:
            candidate = (x + dx, y + dy)
            if all(
                abs(position[j][0] - candidate[0]) + abs(position[j][1] - candidate[1]) == 1
                for j in earlier_neighbors[i]
            ):
                position.append(candidate)
                total += place(i + 1)
                position.pop()
        return total

    return place(1)


@functools.lru_cache(maxsize=None)
def hom_term(n, edges):
    """Return the coefficient and degree of hom(H, G) in N = |V(G)|."""
    neighbors = [set() for _ in range(n)]
    for a, b in edges:
        neighbors[a].add(b)
        neighbors[b].add(a)
    seen = set()
    coefficient = 1
    components = 0
    for root in range(n):
        if root in seen:
            continue
        components += 1
        order = [root]
        indices = {root: 0}
        parents = [-1]
        for node in order:
            for nxt in sorted(neighbors[node]):
                if nxt not in indices:
                    indices[nxt] = len(order)
                    parents.append(indices[node])
                    order.append(nxt)
        earlier = tuple(
            tuple(sorted(indices[v] for v in neighbors[u] if indices[v] < i))
            for i, u in enumerate(order)
        )
        coefficient *= rooted_count(tuple(parents), earlier)
        seen.update(order)
    return coefficient, components


def histogram(k):
    pairs = list(itertools.combinations(range(k), 2))
    quotient_data = []
    for partition in partitions(k):
        block_of = [0] * k
        multiplier = 1
        for i, block in enumerate(partition):
            multiplier *= (-1) ** (len(block) - 1) * math.factorial(len(block) - 1)
            for v in block:
                block_of[v] = i
        quotient_data.append((len(partition), tuple(block_of), multiplier))

    counts = [[0] * (k + 1) for _ in range(len(pairs) + 1)]
    for size in range(len(pairs) + 1):
        for required in itertools.combinations(pairs, size):
            for n, block_of, multiplier in quotient_data:
                if any(block_of[a] == block_of[b] for a, b in required):
                    continue
                quot = tuple(sorted({
                    tuple(sorted((block_of[a], block_of[b]))) for a, b in required
                }))
                coefficient, degree = hom_term(n, quot)
                for j in range(size + 1):
                    counts[j][degree] += (
                        math.comb(size, j) * (-1) ** (size - j) * multiplier * coefficient
                    )
    while counts and not any(counts[-1]):
        counts.pop()
    scale = math.factorial(k)
    return [[Fraction(c, scale) for c in polynomial] for polynomial in counts]


def evaluate(poly, n):
    return sum(c * n ** i for i, c in enumerate(poly))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    formulas = {k: histogram(k) for k in (4, 5)}
    specimens = {}
    for n in (36, 42, 48, 49, 54, 56, 60, 64, 66, 70, 72, 84, 100, 144):
        counts = [evaluate(poly, n) for poly in formulas[5]]
        if sum(counts) != math.comb(n, 5):
            raise ValueError(f"invalid total at N={n}")
        margins = [
            counts[j] ** 2 - counts[j - 1] * counts[j + 1]
            for j in range(1, len(counts) - 1)
        ]
        specimens[n] = {"counts": [str(c) for c in counts],
                        "margins": [str(m) for m in margins]}
    packet = {
        "status": "EXACT_POLYNOMIALS",
        "scope": "C_r square C_c with r,c >= 3 and r,c > k, for k=4 or 5",
        "ordering": "coefficients ascending in area N, rows ascending in induced edges",
        "formula": {k: [[str(c) for c in p] for p in polynomials]
                    for k, polynomials in formulas.items()},
        "five_up_area_evaluations": specimens,
    }
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(packet, indent=2) + "\n")
    print(json.dumps(packet["formula"], separators=(",", ":")))
    print("Margins at feasible sample areas:")
    for area, sample in specimens.items():
        if area >= 36:
            print(area, ",".join(sample["margins"]))


if __name__ == "__main__":
    main()
