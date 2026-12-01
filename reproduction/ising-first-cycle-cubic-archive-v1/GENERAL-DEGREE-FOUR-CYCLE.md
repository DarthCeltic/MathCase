# Four-vertex formulas beyond cubic graphs

This is a **four-vertex slice** result. Let G be a finite simple triangle-free d-regular graph on n vertices, let q be its number of unoriented four-cycles, and let A_j count four-vertex subsets inducing exactly j edges. No claim about the other marked-set sizes is made here.

Put

    s = d(d-1)(4d-5)/6
    alpha = d(5d-4)/8
    beta = 2d(d-1) + d/4 + 3s

Counting nonbacktracking oriented length-three walks and claws gives

    A3 = s n - 4q.

Indeed, in a simple triangle-free graph a nonbacktracking length-three walk cannot close or revisit an earlier vertex: a closure would be a triangle, and an earlier revisit would be an immediate backtrack or a triangle. Thus every such walk is a four-vertex path. Each square contains four chosen three-edge paths, hence eight orientations. The claw count is n*binom(d,3), and division of the oriented paths by two gives the displayed s*n total before the four-cycle correction.

For two chosen edges, adjacent pairs contribute

    n*binom(d,2)*(n-3),

and disjoint pairs contribute

    binom(nd/2,2) - n*binom(d,2).

Thus B2 = sum_j binom(j,2) A_j = alpha*n^2 - (2d(d-1)+d/4)n. Subtracting 3A3+6A4, with A4=q, gives

    A2 = alpha*n^2 - beta*n + 6q.

Consequently the four-vertex adjacent-bin margin is

    D = A2*A4 - A3^2
      = (alpha*q - s^2)n^2 + q*((8s-beta)n - 10q).

Every four-cycle uses eight directed nonbacktracking length-three walks, so

    q <= n*d*(d-1)^2/8.

For d >= 3,

    (8s-beta) - (5/4)d(d-1)^2
      = d*(25d^2 - 84d + 56)/12 > 0.

Therefore q >= ceil(s^2/alpha) forces D > 0: the first coefficient is nonnegative and the second bracket is strictly positive. The first thresholds are:

| d | s | alpha | beta | sufficient q |
|---:|---:|---:|---:|---:|
| 3 | 7 | 33/8 | 135/4 | 12 |
| 4 | 22 | 8 | 91 | 61 |
| 5 | 50 | 105/8 | 765/4 | 191 |
| 6 | 95 | 39/2 | 693/2 | 463 |
| 7 | 161 | 217/8 | 2275/4 | 956 |
| 8 | 252 | 36 | 870 | 1764 |

The d=2 line is exceptional. A connected 2-regular graph is a single cycle: the 4-cycle itself has n=4, q=1, A2=A3=0, while longer cycles have q=0. If disconnected 2-regular graphs are allowed, the same formula gives D=(n+5)(n-4)/2 > 0 for q=1 and n>4, and q>=2 is already positive under n>=4q. This is not a connected degree-two sharpness claim.

## A degree-four boundary witness

The deterministic checker also builds a 1268-vertex simple connected triangle-free 4-regular graph with q=60. Its four-vertex row is

    (A0,A1,A2,A3,A4) =
    (105185587421, 2005110984, 12747564, 27656, 60),

and A2*A4-A3^2 = -496. Here q=60 is immediately below the general d=4 threshold 61. The graph consists of an 8-by-8 square torus and a 602-by-602 cyclic bipartite 4-regular side, joined by four added edges in two degree-preserving two-edge switches. The checker verifies degrees, connectedness, triangle-freeness, and the exact four-cycle count by common-neighbor pairs; it does not enumerate all four-subsets of the 1268-vertex graph. The concave boundary polynomial has D(14,60)=34616 and D(1267,60)=4544, but D(1268,60)=-496, so this is an explicit boundary witness rather than a claim that 1268 is a smallest order.

## Sharpness context

Kirkpatrick-Corneil's forest-embedding recurrence and Sachs's earlier forest counts are the classical inputs for these identities; neither source states this log-concavity threshold. For d>=3, Wormald's joint short-cycle limit law gives asymptotically independent Poisson counts for fixed triangle and four-cycle lengths, while his connectivity theorem says a fixed-degree random regular graph is connected with probability tending to one. Choosing q=ceil(s^2/alpha)-1 makes the leading coefficient alpha*q-s^2 negative, so the four-vertex margin is eventually negative; the same algebra gives positive leading coefficients d(7d+4)/192 for A1^2-A0*A2 and d^2(43d^2-48d+8)/192 for A2^2-A1*A3. Thus the cited random-regular results supply an asymptotic sharpness argument for the four-vertex threshold, not a smallest-order construction or an all-slices theorem.

[Short-cycle law](https://doi.org/10.1016/S0095-8956(81)80022-6) · [Connectivity theorem](https://doi.org/10.1016/S0095-8956(81)80021-4) · [Forest embeddings](https://doi.org/10.1016/0095-8956(81)90090-3)

Run `python -I -B general_degree_audit.py` for the exact small-graph checks, the threshold table, and the 1268-vertex witness. The saved receipt is `general-degree-receipt.json`; `python -I -B general_degree_audit.py --tamper` is a deliberate fail-closed control.

