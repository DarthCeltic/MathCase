# The sharp four-cycle cutoff (four-vertex slice)

Let \(G\) be a finite simple triangle-free cubic graph on \(n\) vertices. Write \(q\) for the number of unoriented four-cycles and \(A_j\) for the number of **four-vertex** subsets inducing \(j\) edges. This note concerns only the four-vertex marked-set slice. If \(q\geq12\), then \(A_3^2<A_2A_4\), with all three counts positive. Twelve is the smallest universal cutoff, even for connected graphs. With exactly eleven four-cycles, 64 is the smallest number of vertices for which the middle of these three bins is log-concave (A₃² ≥ A₂A₄). Throughout this note the margin is D = A₂A₄ − A₃². A positive margin means a dip at A₃. A zero or negative margin means log-concavity holds there.

## How the published forest counts give the result

Set \(B_i=\sum_j\binom ji A_j\). This counts a four-set and \(i\) chosen edges. Edges of the host graph outside the chosen set of edges are allowed. This is exactly the partial-embedding convention on pp. 47–48 of Kirkpatrick and Corneil. Theorem 6.3 on p. 57 applies when the host girth exceeds the sum of the diameters of the forest components. The largest sum in the table below is three, so girth four suffices. Sachs had already proved the count invariance under the same girth condition in Satz 2, p. 77. [Sachs (1964)](https://publi.math.unideb.hu/paper/2923) · [Kirkpatrick and Corneil (1981)](https://doi.org/10.1016/0095-8956(81)90090-3)

| Chosen forest | Sum of diameters | Degree factor at degree 3 | Automorphism order | Copies |
| --- | ---: | ---: | ---: | ---: |
| \(P_3\sqcup K_1\) | 2 | \(2/3\) | 2 | \(3n(n-3)\) |
| \(K_2\sqcup K_2\) | 2 | \(1\) | 8 | \((9n^2-30n)/8\) |
| \(P_4\) | 3 | \(4\) | 2 | \(6n\) |
| \(K_{1,3}\) | 2 | \(2\) | 6 | \(n\) |

For one tree the partial embedding factor is \(3n\). For two trees of orders \(b_1,b_2\), the closed embedding factor on p. 59 specializes to \(3n[3n-2(b_1+b_2-1)-b_1b_2]\). To count copies, multiply this factor by the degree factor in Theorem 6.3 and divide by the automorphism order. The partial two-tree display on p. 60 appears to omit the degree factor. For \(P_3\sqcup K_1\) on a 12-vertex cubic graph, using that display alone and dividing by the automorphism order gives 486. Theorem 6.3 and direct enumeration both give 324 after multiplying by \(2/3\). The degree factor is defined on p. 49. [Full 1981 article](https://doi.org/10.1016/0095-8956(81)90090-3)

Sachs’s 1965 table on p. 22 already gives the counts of a wedge, two disjoint edges, a four-vertex path, and a claw. Its variables include the host edge count \(\ell=3n/2\). Multiply the wedge count \(2\ell\) by \(n-3\) to include the isolated vertex. The three other entries are \(\ell(\ell-5)/2\), \(4\ell\), and \(2\ell/3\), respectively. The table describes cubic graphs of sufficiently large girth on p. 24. Theorem 6.3 supplies the exact range used here. [Sachs (1965), pp. 22–24](https://publi.math.unideb.hu/paper/2949)

Summing the first two rows gives \(B_2=3n(n-4)+\binom{3n/2}{2}\). Summing the last two gives \(B_3=7n\). A triangle-free four-set has at most four edges, and a four-edge set is a four-cycle, so \(A_4=q\). Thus
\[
A_3=7n-4q,\qquad A_2=\frac{33}{8}n^2-\frac{135}{4}n+6q.
\]
Every vertex is the center of a distinct induced claw, so \(A_3\geq n\) and \(q\leq3n/2\). The margin is
\[
D(n,q)=A_2A_4-A_3^2
=\left(\frac{33q}{8}-49\right)n^2+q\left(\frac{89n}{4}-10q\right).
\]
The first coefficient is positive for integer \(q\geq12\), and the second parenthesis is at least \(29n/4\). This yields the log-concavity failure.

## Eleven four-cycles and the minimum order

For \(q=11\), \(8D(n,11)=-29n^2+1958n-9680\). The order of a cubic graph is even and \(11\leq3n/2\) requires \(n\geq8\). The quadratic is concave and \(D(8,11)=516\), \(D(62,11)=30\). Every order from 8 through 62 therefore fails at \(A_3\). At order 64 the margin is \(-394\).

A connected example at order 64 is obtained by joining the 24-vertex prism \(C_{12}\square K_2\) to the 40-vertex generalized Petersen graph \(G(20,3)\) with an edge switch. The prism has twelve squares. In \(G(20,3)\), the outer and inner vertices form cycles with index steps 1 and 3 modulo 20, and their corresponding vertices are joined by a matching. A cycle of length at most four using that matching would have to use two matching edges and one edge in each layer. That would require the two index differences to agree up to sign modulo 20. Thus \(G(20,3)\) has neither a triangle nor a square.

Delete one rim edge in each graph and join the two pairs of endpoints across the components. The remaining subgraphs are connected through their other cycles and matching edges. The switch removes one square from the prism. A new cycle must use both cross edges and a path of length at least two in each component, so every new cycle has length at least six.

Exact enumeration gives \((A_0,A_1,A_2,A_3,A_4)=(469483,150676,14802,404,11)\). All three log-concavity margins are negative. The original 66-vertex prism–Heawood example remains in the saved output and also passes all three bins. [Recorded counts](four-cycle-cutoff-check.json)

## Replay and scope

Run the [checker](check_four_cycle_cutoff.py) with `python -I -B check_four_cycle_cutoff.py` from this directory. It enumerates the four-sets, compares each of the four forest counts with the published formula, and separately counts four-cycles by common-neighbor pairs. The saved output records both sharpness examples. The new one attains the first possible order for passing at eleven cycles.

The forest counts are classical. The sharp log-concavity cutoff follows by the calculation above, and its sharpness uses a concrete graph. The 1981 article gives the forest enumeration and does not state the log-concavity threshold or either sharpness example. The earlier publication history of that consequence remains open. [Source notes](SOURCES.md)

The general triangle-free d-regular four-vertex formulas, including the
d=4, q=60 boundary witness, are in
[GENERAL-DEGREE-FOUR-CYCLE.md](GENERAL-DEGREE-FOUR-CYCLE.md).  A separate
finite construction passes every marked-set slice and is checked in
[ALL-SLICES-REPLAY.md](ALL-SLICES-REPLAY.md); that does not extend the theorem
to other graphs.  The original witness's k=24 low-cut row is reproduced in
[K24-CUT-REPLAY.md](K24-CUT-REPLAY.md).
