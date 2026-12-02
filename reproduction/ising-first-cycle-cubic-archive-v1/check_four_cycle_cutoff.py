"""Verify the cubic four-cycle cutoff and the four forest counts from the 1981 paper."""

from collections import Counter
from fractions import Fraction
from itertools import combinations, product
import json
from math import comb, perm, prod


def cycle_edges(size, start, step=1):
    return {
        tuple(sorted((start + vertex, start + (vertex + step) % size)))
        for vertex in range(size)
    }


def petersen_graph(size, step, start=0):
    outer = cycle_edges(size, start)
    inner = cycle_edges(size, start + size, step)
    spokes = {(start + vertex, start + size + vertex) for vertex in range(size)}
    return outer | inner | spokes


def heawood(start):
    return {
        (start + i, start + 7 + (i + offset) % 7)
        for i, offset in product(range(7), (0, 1, 3))
    }


def connect(left, right, left_edge, right_edge):
    if left_edge not in left or right_edge not in right:
        raise ValueError("Edge switch requires two present edges")
    a, b = left_edge
    c, d = right_edge
    return (left - {left_edge}) | (right - {right_edge}) | {
        tuple(sorted((a, c))), tuple(sorted((b, d)))
    }


def inspect_graph(n, edges):
    adjacency = [0] * n
    for a, b in edges:
        if not 0 <= a < b < n:
            raise ValueError("Invalid simple graph edge")
        adjacency[a] |= 1 << b
        adjacency[b] |= 1 << a
    if any(row.bit_count() != 3 for row in adjacency):
        raise ValueError("Graph is not cubic")
    if any(adjacency[a] & adjacency[b] for a, b in edges):
        raise ValueError("Graph contains a triangle")
    seen = {0}
    pending = [0]
    for a in pending:
        for b in range(n):
            if adjacency[a] & (1 << b) and b not in seen:
                seen.add(b)
                pending.append(b)
    if len(seen) != n:
        raise ValueError("Graph is disconnected")

    bins = Counter()
    forests = dict.fromkeys(("wedge_and_isolate", "two_disjoint_edges", "four_vertex_path", "claw"), 0)
    for vertices in combinations(range(n), 4):
        mask = sum(1 << vertex for vertex in vertices)
        degrees = [(adjacency[vertex] & mask).bit_count() for vertex in vertices]
        edges_in_set = sum(degrees) // 2
        bins[edges_in_set] += 1
        wedges = sum(comb(degree, 2) for degree in degrees)
        claws = degrees.count(3)
        forests["wedge_and_isolate"] += wedges
        forests["two_disjoint_edges"] += comb(edges_in_set, 2) - wedges
        forests["claw"] += claws
        forests["four_vertex_path"] += comb(edges_in_set, 3) - claws

    common_pairs = sum(
        comb((adjacency[a] & adjacency[b]).bit_count(), 2)
        for a, b in combinations(range(n), 2)
    )
    if common_pairs != 2 * bins[4]:
        raise ValueError("Independent common-neighbor four-cycle check disagrees")
    return [bins[j] for j in range(5)], forests


def kirkpatrick_corneil_counts(n):
    """Evaluate Theorem 6.3 with the degree factor from page 49.

    For two components use the closed embedding factor on page 59.
    The four patterns have total diameter at most three.
    """
    host_degree = 3
    order_times_degree = n * host_degree
    patterns = [
        ("wedge_and_isolate", (3, 1), (1, 2, 1, 0), 2),
        ("two_disjoint_edges", (2, 2), (1, 1, 1, 1), 8),
        ("four_vertex_path", (4,), (1, 2, 2, 1), 2),
        ("claw", (4,), (3, 1, 1, 1), 6),
    ]
    counts = {}
    for name, sizes, degrees, automorphisms in patterns:
        embedding_factor = order_times_degree
        if len(sizes) == 2:
            b1, b2 = sizes
            embedding_factor *= order_times_degree - 2 * (b1 + b2 - 1) - b1 * b2 * (host_degree - 2)
        degree_factor = Fraction(
            prod(perm(host_degree, degree) for degree in degrees),
            host_degree ** len(degrees),
        )
        count = embedding_factor * degree_factor / automorphisms
        if count.denominator != 1:
            raise ValueError(f"Noninteger forest count: {name}")
        counts[name] = count.numerator
    return counts


def check_case(name, n, edges, expected_q):
    counts, forests = inspect_graph(n, edges)
    if forests != kirkpatrick_corneil_counts(n):
        raise ValueError(f"The 1981 forest counts disagree with enumeration: {name}")
    q = counts[4]
    b2 = 3 * n * (n - 4) + comb(3 * n // 2, 2)
    if (q != expected_q or counts[3] != 7 * n - 4 * q
            or counts[2] != b2 - 3 * (7 * n - 4 * q) - 6 * q
            or counts[2] * 8 != 33 * n * n - 270 * n + 48 * q):
        raise ValueError(f"Count formula mismatch: {name}")
    margins = [
        counts[j - 1] * counts[j + 1] - counts[j] ** 2
        for j in range(1, 4)
    ]
    if 8 * margins[-1] != (33 * q - 392) * n * n + 178 * q * n - 80 * q * q:
        raise ValueError("Margin formula mismatch")
    return {
        "graph": name,
        "vertices": n,
        "four_cycles": q,
        "induced_edges_0_through_4": counts,
        "margins_j_1_through_3": margins,
        "partial_forest_subgraphs": forests,
    }


def main():
    prism = petersen_graph(12, 1)
    first = connect(prism, heawood(24), (0, 1), (24, 34))
    second = connect(first, heawood(38), (25, 35), (38, 48))
    sharp66 = connect(second, heawood(52), (39, 49), (52, 62))
    sharp64 = connect(prism, petersen_graph(20, 3, start=24), (0, 1), (24, 25))
    cases = [
        check_case("hexagonal prism", 12, petersen_graph(6, 1), 6),
        check_case("twelve-sided prism", 24, prism, 12),
        check_case("prism joined to three Heawood graphs", 66, sharp66, 11),
        check_case("prism joined to the generalized Petersen graph G(20,3)", 64, sharp64, 11),
    ]
    if cases[1]["margins_j_1_through_3"][-1] <= 0 or any(
            value > 0 for row in cases[2:] for value in row["margins_j_1_through_3"]):
        raise ValueError("Threshold demonstration disagrees")
    print(json.dumps({"status": "PASS_EXACT_FOUR_CYCLE_COUNT_CHECK", "rows": cases}, indent=2))


if __name__ == "__main__":
    main()
