
from collections import Counter
from itertools import combinations, product
from math import comb
import json
import argparse

WIDTH = 21
N = 64
CUTS = 97
BITS = 64
MASK = (1 << BITS) - 1

def local_options(expanded, flip):
    if expanded:
        edges = ((0, 1), (1, 2), (2, 3), (3, 0))
        ports = (0, 1, 3, 2) if flip else (0, 1, 2, 3)
        sites = 4
    else:
        edges = ((0, 1),)
        ports = (0, 0, 1, 1)
        sites = 2
    options = []
    for row in product((0, 1), repeat=sites):
        internal = sum(row[u] ^ row[v] for u, v in edges)
        options.append((sum(row), internal, *(row[p] for p in ports)))
    states = []
    for state in range(8):
        transitions = Counter()
        for count, internal, tin, tout, bin_, bout in options:
            cut = internal + (tin ^ (state & 1)) + (bin_ ^ ((state >> 1) & 1))
            next_state = tout | (((state >> 2) & 1) << 1) | (bout << 2)
            transitions[(next_state, BITS*(count*CUTS + cut))] += 1
        states.append(tuple(transitions.items()))
    return states

def exact_histograms(expanded_cols, flipped_cols):
    tables = {
        (False, False): local_options(False, False),
        (True, False): local_options(True, False),
        (True, True): local_options(True, True),
    }
    total = 0
    for start in range(8):
        partial = [0] * 8
        partial[start] = 1
        for i in range(WIDTH):
            next_partial = [0] * 8
            for state, row in enumerate(tables[(i in expanded_cols, i in flipped_cols)]):
                if partial[state]:
                    for (next_state, shift), multiplicity in row:
                        next_partial[next_state] += (partial[state] * multiplicity) << shift
            partial = next_partial
        total += partial[start]
    rows = []
    for k in range(N + 1):
        row = [(total >> (BITS*(k*CUTS + c))) & MASK for c in range(CUTS)]
        if sum(row) != comb(N, k) or any(row[c] for c in range(1-k%2, CUTS, 2)):
            raise ValueError(f"Row cardinality or parity at k={k}")
        rows.append(row)
    if any(rows[k] != rows[N-k] for k in range(N//2 + 1)):
        raise ValueError("Complement check")
    if [rows[4][12-2*j] for j in range(5)] != [469483,150676,14802,404,11]:
        raise ValueError("Four-vertex control")
    return rows

from hashlib import sha256
from pathlib import Path
from struct import unpack

expanded = {0, 2, 3, 6, 7, 8, 12, 14, 16, 18, 20}
rows = exact_histograms(expanded, set())
raw = json.dumps(rows, separators=(",", ":")).encode("ascii")
sha = sha256(raw).hexdigest()
if sha != "3ffc489ad5e047ee8e982de6f235c4de61f96b4be5af658b154e8de4e49144b0":
    raise ValueError("Packed-run histogram changed")

# Build the explicit graph. The independent transfer below uses only its edge list.
edges = set()
def add_edge(u, v):
    edge = (min(u, v), max(u, v))
    if u == v or edge in edges:
        raise ValueError("Non-simple edge")
    edges.add(edge)

ports = []
offset = 0
for i in range(WIDTH):
    if i in expanded:
        ports.append((offset, offset+1, offset+2, offset+3))
        for u, v in ((0,1), (1,2), (2,3), (3,0)):
            add_edge(offset+u, offset+v)
        offset += 4
    else:
        ports.append((offset, offset, offset+1, offset+1))
        add_edge(offset, offset+1)
        offset += 2
for i, (_, u, _, v) in enumerate(ports):
    add_edge(u, ports[(i+1)%WIDTH][0])
    add_edge(v, ports[(i+2)%WIDTH][2])
if offset != N or len(edges) != 96:
    raise ValueError("Wrong graph size")

neighbors = [set() for _ in range(N)]
for u, v in edges:
    neighbors[u].add(v)
    neighbors[v].add(u)
if any(len(row) != 3 for row in neighbors):
    raise ValueError("Not cubic")
if any(neighbors[u] & neighbors[v] for u, v in edges):
    raise ValueError("Triangle")
common = Counter(uv for row in neighbors for uv in combinations(sorted(row), 2))
if sum(comb(in_common, 2) for in_common in common.values()) != 22:
    raise ValueError("Wrong four-cycle count")

# Enumerate deletion of all two-edge sets, then check connectivity in the literal graph.
incidence = [[] for _ in range(N)]
ordered = sorted(edges)
for eid, (u, v) in enumerate(ordered):
    incidence[u].append((v,eid))
    incidence[v].append((u,eid))
for a, b in combinations(range(len(edges)), 2):
    seen = {0}
    pending = [0]
    while pending:
        u = pending.pop()
        for v, eid in incidence[u]:
            if v not in seen and eid != a and eid != b:
                seen.add(v)
                pending.append(v)
    if len(seen) != N:
        raise ValueError("Two-edge cut")

# Direct frontier enumeration, with no column transfer or integer packing.
# For a fixed selected size k at any stage the total is at most choose(64,32).
def frontier_rows(neighbors):
    import numpy as np

    if comb(N, N // 2) >= 2**64:
        raise ValueError("uint64 would be too narrow")
    last = [max(row) for row in neighbors]
    frontier = []
    dp = np.zeros((1, N+1, CUTS), dtype=np.uint64)
    dp[0,0,0] = 1
    maximum_width = 0
    for v, row in enumerate(neighbors):
        next_frontier = [u for u in [*frontier,v] if last[u] > v]
        maximum_width = max(maximum_width, len(next_frontier))
        old_positions = {u: i for i, u in enumerate(frontier)}
        previous_edges = {u for u in row if u < v}
        if not previous_edges.issubset(old_positions):
            raise ValueError("Missing previous edge")
        prior_mask = sum(1 << old_positions[u] for u in previous_edges)
        degree_back = len(previous_edges)
        next_dp = np.zeros((1<<len(next_frontier), N+1, CUTS), dtype=np.uint64)
        for old in range(len(dp)):
            carry = sum(((old>>old_positions[u])&1)<<j for j,u in enumerate(next_frontier) if u != v)
            out_zero = (old & prior_mask).bit_count()
            out_one = degree_back - out_zero
            vertex_bit = 1 << next_frontier.index(v) if v in next_frontier else 0
            next_dp[carry, :v+1, out_zero:] += dp[old, :v+1, :CUTS-out_zero]
            next_dp[carry|vertex_bit, 1:v+2, out_one:] += dp[old, :v+1, :CUTS-out_one]
        frontier, dp = next_frontier, next_dp
    if frontier:
        raise ValueError("Frontier did not close")
    return dp[0].tolist(), maximum_width

parser = argparse.ArgumentParser(description="Replay the exact fixed-size cut counts of the 64-vertex cubic witness.")
parser.add_argument("--independent", action="store_true", help="Also recompute via the explicit edge-list frontier using NumPy.")
parser.add_argument("--output", type=Path, help="Write a new canonical JSON receipt.")
parser.add_argument("--expect", type=Path, help="Require an exact match to an existing receipt.")
args = parser.parse_args()
if args.independent:
    direct, width = frontier_rows(neighbors)
    if rows != direct:
        raise ValueError("Independent frontier disagrees")
else:
    direct, width = rows, None
positive = 0
for k, row in enumerate(direct[:33]):
    support = [c for c,value in enumerate(row) if value]
    if any(not row[c] for c in range(support[0],support[-1]+1,2)):
        raise ValueError(f"Internal zero at k={k}")
    for c in range(2+k%2,95,2):
        if row[c]**2 < row[c-2]*row[c+2]:
            raise ValueError(f"Log-concavity failure at k={k}, cut={c}")
        positive += bool(row[c-2] and row[c] and row[c+2])

receipt = {
    "schema": "mathcase-cubic-eleven-squares-all-slices-v1",
    "vertices": N,
    "degree": 3,
    "edge_count": len(edges),
    "triangle_count": 0,
    "four_cycle_count": 11,
    "connected_after_every_two_edge_deletion": True,
    "two_edge_deletions_checked": comb(len(edges), 2),
    "expanded_columns": sorted(expanded),
    "edges": ordered,
    "histograms_by_marked_vertices_and_cut_size": rows,
    "histogram_sha256": sha,
    "positive_triples_one_of_each_complement_pair": positive,
    "counts_sum": sum(sum(row) for row in rows),
}
serialized = json.dumps(receipt, separators=(",", ":"), ensure_ascii=True).encode("ascii") + b"\n"
if args.expect and args.expect.read_bytes() != serialized:
    raise SystemExit("RECEIPT_REJECTED: recomputed receipt differs")
if args.output:
    with args.output.open("xb") as handle:
        handle.write(serialized)
print(json.dumps({
    "status": "PASS_INDEPENDENT_ALL_SLICES" if args.independent else "PASS_ALL_SLICES",
    "histogram_sha256": sha,
    "positive_triples_one_of_each_complement_pair": positive,
    "frontier_max_width": width,
}))


