"""Recompute the archived cubic counts and test the first-girth identity on exact controls."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from math import comb
from pathlib import Path

ARCHIVE_ROOT = "http://abel.math.umu.se/~klasm/Data/cubicavoidcycle/"
ARCHIVES = {
    24: (4, "595432990810aba675f52554d9757ee75696be4718f547e7d9cfb33855136866"),
    26: (23, "fe396d5daa5a092e3932c7ebe7bae3bf4c1e31d8580ed5283b0c94ed30516807"),
    28: (251, "b161afb05e68fa083ed2e5c3b66b562f019a7bf56a03dfec79b9259971983e13"),
    30: (2839, "dd1ebeb1f323d59d3f364b8066f62457a606978fb3c7c2a68b334e63c00d7ea2"),
}


def choose(n, k):
    return comb(n, k) if 0 <= k <= n else 0


def edge(u, v):
    return min(u, v), max(u, v)


def adjacency(n, edges):
    neighbor = [set() for _ in range(n)]
    for u, v in edges:
        if not 0 <= u < v < n:
            raise ValueError("Invalid simple graph edge")
        neighbor[u].add(v)
        neighbor[v].add(u)
    if any(len(row) != 3 for row in neighbor):
        raise ValueError("Expected a cubic graph")
    return neighbor


def cycle_count(neighbor, length):
    def paths(start, last, seen, remaining):
        if remaining == 0:
            return int(start in neighbor[last])
        return sum(
            paths(start, v, seen | {v}, remaining - 1)
            for v in neighbor[last]
            if v > start and v not in seen
        )

    count = sum(paths(v, v, {v}, length - 1) for v in range(len(neighbor)))
    if count % 2:
        raise ValueError("Odd two-orientation cycle count")
    return count // 2


def direct_histogram(n, edges, k):
    counts = Counter(
        sum(pair in edges for pair in combinations(marked, 2))
        for marked in combinations(range(n), k)
    )
    if sum(counts.values()) != comb(n, k):
        raise ValueError("Invalid marked-subset total")
    return [counts[e] for e in range(max(k, max(counts)) + 1)]


def cubic_formula(n, k, cycles):
    """Compute the exact row for cubic girth at least k, for k=3,4,5."""
    m, wedges = 3 * n // 2, 3 * n
    moments = [
        comb(n, k),
        m * choose(n - 2, k - 2),
        wedges * choose(n - 3, k - 3)
        + (comb(m, 2) - wedges) * choose(n - 4, k - 4),
    ]
    if k == 4:
        moments.append(7 * n)
    if k == 5:
        moments.extend([7 * n * (n - 4) + 3 * n * (m - 7), 18 * n])
    if len(moments) != k:
        raise ValueError("Cubic formulas cover k=3,4,5")
    moments.append(cycles)
    return [
        sum((-1) ** (j - e) * comb(j, e) * moments[j] for j in range(e, k + 1))
        for e in range(k + 1)
    ]


def margin(row):
    a, b, c = row[-3:]
    return a * c - b * b


def archived_edges(row, n):
    if not row or row[0] != n + 63 or any(not 63 <= x <= 126 for x in row):
        raise ValueError("Invalid graph6 row")
    bits = [((x - 63) >> shift) & 1 for x in row[1:] for shift in range(5, -1, -1)]
    pairs = [(u, v) for v in range(n) for u in range(v)]
    if not 0 <= len(bits) - len(pairs) < 6 or any(bits[len(pairs):]):
        raise ValueError("Invalid graph6 padding")
    return {e for e, present in zip(pairs, bits) if present}


def archive_check(folder, n, amount, digest):
    name = f"cubic_no4_8_n{n}.g6"
    raw = (folder / name).read_bytes()
    encoded = raw.splitlines()
    if sha256(raw).hexdigest() != digest or len(encoded) != amount or len(set(encoded)) != amount:
        raise ValueError(f"Published archive fails input checks: {name}")
    rows = []
    for number, entry in enumerate(encoded, 1):
        edges = archived_edges(entry, n)
        near = adjacency(n, edges)
        count, remainder = divmod(sum(len(near[u] & near[v]) for u, v in edges), 3)
        if remainder or cycle_count(near, 4) or cycle_count(near, 8):
            raise ValueError(f"Unexpected cycle census in {name}, row {number}")
        direct = direct_histogram(n, edges, 3)
        if direct != cubic_formula(n, 3, count):
            raise ValueError(f"Direct enumeration differs in {name}, row {number}")
        value = margin(direct)
        rows.append({
            "archive_row": number,
            "triangles": count,
            "induced_edge_histogram": direct,
            "top_triple_margin": value,
            "strict_failure_with_three_positive_bins": value > 0 and all(direct[1:]),
        })
    return {
        "source": ARCHIVE_ROOT + name,
        "sha256": digest,
        "vertices": n,
        "rows_checked": amount,
        "triple_subsets_checked": amount * comb(n, 3),
        "rows_with_triangles": sum(row["triangles"] > 0 for row in rows),
        "positive_bin_failures": sum(row["strict_failure_with_three_positive_bins"] for row in rows),
        "rows": rows,
    }


def prism(length):
    return (
        {edge(p + i, p + (i + 1) % length) for p in (0, length) for i in range(length)}
        | {(i, length + i) for i in range(length)}
    )


def petersen(outer, step):
    return (
        {edge(i, (i + 1) % outer) for i in range(outer)}
        | {edge(outer + i, outer + (i + step) % outer) for i in range(outer)}
        | {(i, outer + i) for i in range(outer)}
    )


def doubled(n, edges):
    return edges | {(u + n, v + n) for u, v in edges}


def switched(n, edges, u, v):
    graph = doubled(n, edges)
    graph.remove(edge(u, v))
    graph.remove(edge(u + n, v + n))
    return graph | {edge(u, v + n), edge(v, u + n)}


def check_pair(n, k, left, right):
    near = [adjacency(n, graph) for graph in (left, right)]
    if any(cycle_count(adj, j) for adj in near for j in range(3, k)):
        raise ValueError("Synthetic control violates the girth hypothesis")
    cycles = [cycle_count(adj, k) for adj in near]
    if not all(cycles) or cycles[0] == cycles[1]:
        raise ValueError("Control needs two distinct positive cycle counts")
    rows = [direct_histogram(n, graph, k) for graph in (left, right)]
    delta = [a - b for a, b in zip(*rows)]
    rhs = [(cycles[0] - cycles[1]) * (-1) ** (k - e) * comb(k, e) for e in range(k + 1)]
    if any(len(row) != k + 1 for row in rows) or delta != rhs:
        raise ValueError("First-girth identity failed on the control")
    if k <= 5 and rows != [cubic_formula(n, k, c) for c in cycles]:
        raise ValueError("Cubic exact formulas failed on the control")
    if any(direct_histogram(n, left, j) != direct_histogram(n, right, j) for j in range(1, k)):
        raise ValueError("Earlier rows differ")
    return {
        "vertices": n,
        "marked_vertices": k,
        "cycle_counts": cycles,
        "induced_edge_histograms": rows,
        "top_triple_margins": [margin(row) for row in rows],
        "row_difference": delta,
    }


def synthetic_checks():
    bipartite = {(u, v) for u in range(3) for v in range(3, 6)}
    heawood = {((line + diff) % 7, line + 7) for line in range(7) for diff in (0, 1, 3)}
    good = prism(4)
    bad = doubled(4, set(combinations(range(4), 2)))
    third_moments = [
        sum(choose(i, 3) * count for i, count in enumerate(direct_histogram(8, graph, 4)))
        for graph in (good, bad)
    ]
    if not cycle_count(adjacency(8, bad), 3) or third_moments[0] == third_moments[1]:
        raise ValueError("Dropping girth should fail the third-moment identity")
    return {
        "girth4_connected_bipartite_cubic_pair": check_pair(12, 4, prism(6), switched(6, bipartite, 0, 3)),
        "girth5_cubic_pair": check_pair(20, 5, petersen(10, 2), doubled(10, petersen(5, 2))),
        "girth6_cubic_pair": check_pair(28, 6, doubled(14, heawood), switched(14, heawood, 0, 7)),
        "dropped_girth_control": {"status": "INVALID_EXTENSION_REJECTED", "third_moments": third_moments},
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--archive-dir", type=Path, help="Folder containing the source graph6 files")
    parser.add_argument("--expect", type=Path, help="Verify recomputed output against a saved receipt")
    args = parser.parse_args()
    try:
        out = {"schema": "mathcase-first-girth-cut-counts-v1", "synthetic": synthetic_checks()}
        if args.archive_dir:
            out["archives"] = [archive_check(args.archive_dir, n, *ARCHIVES[n]) for n in ARCHIVES]
        if args.expect:
            expected = json.loads(args.expect.read_bytes())
            if not isinstance(expected, dict):
                raise ValueError("Expected a JSON object receipt")
            if not args.archive_dir:
                expected.pop("archives", None)
            if out != expected:
                raise ValueError("Recomputed counts disagree with the receipt")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"FAIL: {exc}\n")
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
