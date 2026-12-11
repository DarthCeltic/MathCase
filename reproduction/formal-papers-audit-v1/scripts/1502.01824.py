"""Rank 24 check: arXiv:1502.01824v2 (Kok, Susanth C, Kalayathankal),
"Competition Graphs of Jaco Graphs and the Introduction of the Grog Number".

Flagged statement (paper Theorem 2.6, main.tex:267-282):
  For every simple connected graph G on n >= 3 vertices there exist two
  distinct (indexing, orientation) pairs (o_i, o_j) with g(G->oi) != g(G->oj).

The paper describes the Grog algorithm only informally (its own footnote and
Open problem 3 say so). This script uses the reading below, chosen to match the
paper's cycle-free worked values for P3 as far as they can be reproduced, and
states the reading in the printed output. Reading:
  - vertex v_i (label i, 1-based) starts with population rho(v_i) = i.
  - a move picks a vertex v, a nonempty set L of its current out-arcs with
    l = |L| <= rho(v) (predator population), and for every arc (v,w) in L
    requires rho(w) >= 1 (prey population); effect: rho(v) -= l, rho(w) -= 1
    for each prey w, and the arcs in L are removed.
  - the algorithm exits when no move is legal; residual r = sum of rho.
  - g(G->) = min residual over all maximal move sequences (all strategies).
  - Theorem 2.6 needs two (labelling, orientation) pairs with different g(G->);
    every (labelling, orientation) pair is listed separately and no minimum over
    orientations is taken.

Exact integer arithmetic; exhaustive search over moves (finite graphs only).

Controls:
  - P3 (paper section 2, worked examples (10)-(12) and the statement g(P3)=2):
    the script prints the g values over orientations/labellings of P3; the paper
    reports values 2 and 4 occurring, so the control is that both appear.
  - C_n sanity: C3 has residual 2 for the cyclic orientation (hand computation).

Not checked: the paper's proof; the claim for n >= 4; any reading other than the
one stated above.

WEAKEST STEP: the Grog algorithm is described only informally in the paper, so the
reading above is this script's own; only the case n = 3 (K3) is computed.
"""
from itertools import permutations, product, combinations
from functools import lru_cache


def graph_edges_path3():
    return [(0, 1), (1, 2)]


def graph_edges_cycle(n):
    return [(i, (i + 1) % n) for i in range(n)]


def graph_edges_complete3():
    return [(0, 1), (1, 2), (0, 2)]


def orientations(edges):
    for bits in product((0, 1), repeat=len(edges)):
        arcs = []
        for (a, b), bit in zip(edges, bits):
            arcs.append((a, b) if bit == 0 else (b, a))
        yield tuple(sorted(arcs))


def legal_moves(arcs, rho):
    """Yield (new_arcs, new_rho, description) for each legal move."""
    n = len(rho)
    for v in range(n):
        out = [a for a in arcs if a[0] == v]
        for l in range(1, len(out) + 1):
            if l > rho[v]:
                break
            for L in combinations(out, l):
                if any(rho[w] < 1 for (_, w) in L):
                    continue
                nr = list(rho)
                nr[v] -= l
                for (_, w) in L:
                    nr[w] -= 1
                na = tuple(a for a in arcs if a not in L)
                yield na, tuple(nr), (v, [w for (_, w) in L])


def min_residual(arcs, rho):
    @lru_cache(maxsize=None)
    def best(a, r):
        moves = list(legal_moves(a, r))
        if not moves:
            return sum(r)
        return min(best(na, nr) for na, nr, _ in moves)
    return best(tuple(arcs), tuple(rho))


def grog_values(n, edges):
    """Return dict: g-value -> list of (labelling, orientation) pairs, over all
    labellings (vertex i gets population i+1) and orientations."""
    out = {}
    for perm in permutations(range(n)):
        # perm[k] = the graph vertex carrying label k+1
        label = {perm[k]: k + 1 for k in range(n)}
        rho = [label[v] for v in range(n)]
        for ori in orientations(edges):
            g = min_residual(ori, rho)
            out.setdefault(g, []).append((tuple(label[v] for v in range(n)), ori))
    return out


def show(name, n, edges):
    vals = grog_values(n, edges)
    print(f"COMPUTED: {name}: edges={edges}")
    for g in sorted(vals):
        print(f"COMPUTED:   g-value {g}: occurs for {len(vals[g])} (labelling, orientation) pairs")
    return vals


def main():
    print("READING: populations rho(v_i)=i; move = predator v with l<=rho(v) out-arcs,")
    print("READING: each prey needs rho>=1 and loses 1; residual = sum rho at exit;")
    print("READING: g = min residual over all strategies; every (labelling, orientation) pair is listed separately, with no minimum over orientations.")
    print()
    # Control A: P3 - paper says values 2 and 4 both occur, and g(P3)=2.
    vp3 = show("CONTROL P3", 3, graph_edges_path3())
    assert 2 in vp3 and 4 in vp3, "control A failed: P3 does not show the paper's two values"
    # check the paper's stated P3 orientation o1 = {(v1,v2),(v2,v3)} with identity labelling
    rho = [1, 2, 3]
    g_o1 = min_residual(((0, 1), (1, 2)), rho)
    print("COMPUTED: CONTROL A detail: orientation {(v1,v2),(v2,v3)} identity labelling: g =", g_o1,
          "(paper: min{2,2} = 2)")
    assert g_o1 == 2
    print()
    # Control B: cyclic orientation of C3 with identity labelling by hand: residual 2
    g_cyc = min_residual(((0, 1), (1, 2), (2, 0)), [1, 2, 3])
    print("COMPUTED: CONTROL B cyclic C3 orientation, identity labelling: g =", g_cyc, "(hand: 2)")
    assert g_cyc == 2
    print()
    # Test: K3 = C3. Theorem 2.6 needs two pairs with different g.
    vk3 = show("TEST K3 (= C3)", 3, graph_edges_complete3())
    refuted_k3 = len(vk3) == 1
    print()
    print("COMPUTED: K3 g-values set:", sorted(vk3), " -> constant across all labellings and orientations:", refuted_k3)
    if refuted_k3:
        print("ARGUED: the Grog algorithm is described only informally in the paper, so the value g = 2 for every (labelling, orientation) pair of K3 holds under the reading printed above, which is this script's own; it is not decided by this run")
        print("VERDICT: COUNTEREXAMPLE HOLDS GIVEN THE ARGUED STEPS ABOVE")
    else:
        print("VERDICT: DOES NOT HOLD")


if __name__ == "__main__":
    main()
