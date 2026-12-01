# Why twelve four-cycles are enough

Let \(G\) be a finite simple triangle-free cubic graph on \(n\) vertices. Write \(q\) for the number of unoriented four-cycles and \(A_j\) for the number of four-vertex subsets inducing \(j\) edges. If \(q\geq12\), then \(A_3^2<A_2A_4\), with all three counts positive. Twelve is the smallest universal cutoff, even for connected graphs.

## Count chosen edges

Set \(B_i=\sum_j\binom jiA_j\). This counts a four-set with \(i\) chosen edges, so it allows additional unchosen edges.

- \(B_2=3n(n-4)+\binom{3n/2}{2}\). There are \(3n\) pairs of adjacent edges. Each pair has \(n-3\) choices for the extra vertex. Each disjoint pair of edges already uses four vertices.
- \(B_3=7n\). Three edges on four vertices must form either a claw or a path. There are \(n\) claws. A directed path has \(n\cdot3\cdot2\cdot2\) choices. Triangle-freeness makes the four vertices distinct. Dividing by two gives \(6n\) undirected paths.
- \(A_4=q\). A triangle-free graph on four vertices with four edges is a four-cycle and no larger induced edge count is possible.

Consequently
\[
A_3=7n-4q,\qquad A_2=\frac{33}{8}n^2-\frac{135}{4}n+6q.
\]
Every vertex is the center of an induced claw, so \(A_3\geq n\) and \(q\leq3n/2\). The margin is
\[
A_2A_4-A_3^2=\left(\frac{33q}{8}-49\right)n^2+q\left(\frac{89n}{4}-10q\right).
\]
The first coefficient is positive for integer \(q\geq12\), and the second parenthesis is at least \(29n/4\).

## Eleven four-cycles can pass

Start with the 24-vertex prism \(C_{12}\square K_2\). It has twelve squares, and each rim edge belongs to one square. Join three disjoint copies of the 14-vertex Heawood graph to it by successive degree-preserving edge switches. A switch between two disjoint connected graphs removes one edge in each, then joins the four endpoints by two cross edges. Use one prism rim edge in the first switch. Use edges outside a spanning cycle in each Heawood copy, so the copies stay connected after the removals.

A cycle that uses the two cross edges would need a path between each pair of old endpoints. Those endpoints are nonadjacent after the deletions, so no triangle or four-cycle is added. The first switch removes one square. The other deleted edges belong to no squares. The final connected cubic graph has 66 vertices and eleven four-cycles.

Exact enumeration gives \((A_0,A_1,A_2,A_3,A_4)=(537812,166672,15807,418,11)\). The three margins \(A_{j-1}A_{j+1}-A_j^2\) for \(j=1,2,3\) are all negative. At \(j=3\), the margin is \(-847\).

Run the [independent checker](check_four_cycle_cutoff.py) with `python -I -B check_four_cycle_cutoff.py` from this directory. It enumerates the four-sets and separately counts four-cycles using common-neighbor pairs. [Saved output](four-cycle-cutoff-check.json)

## Relation to the 1981 paper

Kirkpatrick and Corneil’s abstract describes a recurrence for partial forest embeddings in regular graphs of sufficient girth. That is the kind of count used for \(B_2\) and \(B_3\). Their abstract also gives a \((g-1)\)-subgraph regularity result, which at girth four concerns patterns with at most three vertices. The argument above obtains the needed four-vertex partial counts explicitly at girth four. The precise range of the paper’s recurrence and whether this log-concavity consequence is stated in print remain source questions. [Kirkpatrick and Corneil, *Forest embeddings in regular graphs of large girth* (1981)](https://doi.org/10.1016/0095-8956(81)90090-3)
