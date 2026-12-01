# How the first cycles change a fixed-magnetization row

MathCase proof draft for specialist review · 1 December 2026

## Statement

Let \(G,H\) be finite simple \(d\)-regular graphs on \(n\) vertices. Fix \(3\leq k\leq n\) and suppose neither graph has a cycle shorter than \(k\). Write \(e_G(S)\) for the number of edges with both ends in \(S\), \(c_k(G)\) for the number of unoriented simple \(k\)-cycles, and
\[
P_{G,s}(z)=\sum_{\substack{S\subseteq V(G)\\ |S|=s}} z^{e_G(S)}.
\]
The rows \(P_{G,s}\) and \(P_{H,s}\) agree for \(s<k\), and
\[
P_{G,k}(z)-P_{H,k}(z)=(c_k(G)-c_k(H))(z-1)^k. \tag{1}
\]
Thus at the first possible cycle length the cycle count determines the whole difference, including the signs and factors of every coefficient. In Definitions 2.1–2.3 of Andrén–Markström, \(x\) marks the edge energy \(E=\sum_{uv\in E(G)}\sigma_u\sigma_v\), and \(y\) marks the magnetization \(M=\sum_v\sigma_v\). Put spin \(+1\) on \(S\) and \(-1\) on its complement. Then \(M=2|S|-n\), \(E=nd/2-2|\partial S|\), and regularity gives \(|\partial S|=d|S|-2e_G(S)\). Equation (1) is therefore equivalent to
\[
[y^{2k-n}](Z_G(x,y)-Z_H(x,y))
=x^{nd/2-2dk}(c_k(G)-c_k(H))(x^4-1)^k .
\]
The energy factor is a Laurent monomial. [Andrén and Markström (2009)](https://doi.org/10.1016/j.dam.2009.02.021)

## Proof by counting chosen edges

Sachs’s Satz 2 (1964, p. 77) gives the partial forest count invariance when the host girth exceeds the sum of the tree-component diameters. Kirkpatrick and Corneil’s Theorem 6.3 (1981, p. 57) gives the explicit recurrence for the same range. That sum is at most \(|E(F)|\le k-1\) for a forest \(F\) on at most \(k\) vertices. Hence the classical theorem applies at girth \(k\), and the chosen-edge expansion below gives (1) directly. The next two paragraphs also give a self-contained proof of the forest-count invariance. [Sachs (1964)](https://publi.math.unideb.hu/paper/2923) · [Kirkpatrick and Corneil (1981)](https://doi.org/10.1016/0095-8956(81)90090-3)

For a forest \(F\) on at most \(k\) vertices, the number of injective homomorphisms \(F\to G\) depends only on \(F,n,d\). To see this, root every component and count all homomorphisms in root-to-leaf order. There are \(n\) choices per root and \(d\) choices for each child, giving \(n^{\#\text{components}(F)}d^{|E(F)|}\).

Partition those maps by which source vertices have equal images. A partition identifying adjacent vertices contributes zero because the target has no loops. For every other partition the count is the injective homomorphism count from its quotient graph, with parallel edges replaced by a single edge. The discrete partition gives the count we want. Every other partition gives a simple quotient with fewer than \(k\) vertices. If that quotient contains a cycle, it has no injective image in \(G\). If it is a forest, its injective count depends only on \(n,d\) by induction on the source order. Subtract the counts for nondiscrete partitions from the ordinary homomorphism count. The induction starts with the single vertex, and the same argument applies to \(H\).

Now expand at \(z=1\). The coefficient of \(u^j\) in \(P_{G,s}(1+u)\) counts an \(s\)-set \(S\) together with a choice of \(j\) edges induced by \(S\). For \(j<k\) those chosen edges form a forest, with vertices of \(S\) that are incident to none of the chosen edges retained as isolated vertices. For each isomorphism type \(F\) of such a forest with \(s\) vertices and \(j\) edges, the count is the injective homomorphism count divided by \(|\operatorname{Aut}(F)|\). Extra target edges are allowed because only the chosen edges belong to \(F\). Thus every coefficient with \(j<k\) is the same for \(G\) and \(H\).

If \(s<k\), every induced graph on \(S\) is a forest, so these are all the coefficients. If \(s=k\), any induced graph with at least \(k\) edges contains a cycle. Its length is exactly \(k\) and it uses every vertex of \(S\). A chord would create a shorter cycle. The induced graph is therefore exactly that cycle and has \(k\) edges. The coefficient of \(u^k\) is \(c_k(G)\), and there are no larger powers. This proves (1).

## When the highest three bins fail log-concavity

Let \(b_j=[u^j]P_{G,k}(1+u)\) and \(A_j=[z^j]P_{G,k}(z)\). Only \(b_k=c\), the number of \(k\)-cycles, depends on the graph at fixed \(n,d,k\). Binomial inversion gives
\[
A_k=c,\qquad A_{k-1}=b_{k-1}-kc,\qquad
A_{k-2}=b_{k-2}-(k-1)b_{k-1}+\binom{k}{2}c.
\tag{2}
\]
The three positions in the cut histogram are consecutive on its parity lattice, in reverse order. If all three counts are positive, the inequality \(A_{k-2}A_k-A_{k-1}^2>0\) gives a log-concavity failure. For admissible graphs of fixed \(n,d,k\), \(A_{k-2}A_k\) is nondecreasing in \(c\), and \(A_{k-1}^2\) is nonincreasing. This follows from (2) and nonnegativity of the counts.

An asymptotic threshold follows for fixed \(d\geq 3\) and \(k\geq 4\). For \(1\leq s\leq k\) let the number of tree edge subgraphs on \(s\) vertices be \(n a_s\), where
\[
a_1=1,\qquad a_s=\frac{d}{s(s-1)}\binom{(d-1)s}{s-2}\quad(s\geq2).
\]
To count, root a tree and embed using distinct neighbors at each step, excluding the parent. Such a locally injective map on a tree with at most \(k\) vertices cannot identify two vertices. Take a closest pair of distinct tree vertices with the same image. The image of their path has no other repeated vertices. The path has length at least three, since a loop would violate adjacency and a path of length two with identified ends would violate local injectivity. Its image is therefore a simple cycle of length at most \(k-1\). Rooted choices therefore have the same generating function as in the \(d\)-regular tree. Writing \(T=x(1+T)^{d-1}\) for one branch, the rooted generating function is \(x(1+T)^d\). Lagrange inversion for \(s\ge2\), followed by division by \(s\), gives the displayed formula. Tree edge subgraphs are counted even when the selected vertices have extra edges in the target.

Consequently \(b_{k-1}=n a_k\). For \(b_{k-2}\), take two disjoint tree edge subgraphs of sizes \(s\) and \(k-s\), and divide the sum over ordered pairs by two. Write \(D=\frac12\sum_{s=1}^{k-1}a_s a_{k-s}>0\). Before the disjointness check the count is \(Dn^2\). Given the first tree of size \(s\), at most \(s(k-s)a_{k-s}\) choices for the second meet it, by counting possible intersection vertices. Thus
\[
0\le Dn^2-b_{k-2}\le \tfrac12 n \sum_{s=1}^{k-1}s(k-s)a_s a_{k-s}.
\]
Equations (2) imply \(A_{k-2}=Dn^2+O(n)\), uniformly, since \(c\le na_k/k\) by \(A_{k-1}\ge0\). Also \(A_{k-1}>0\). Embed a nonpath tree on \(k\) vertices with maximum degree three. Its diameter is at most \(k-2\), so any extra edge would create a cycle of length at most \(k-1\).

It follows that any sequence of such graphs with order tending to infinity and \(c\ge c_0>a_k^2/D\) eventually satisfies the strict three-positive-bin failure. Use \(A_{k-1}\le n a_k\) and the uniform lower bound for \(A_{k-2}\). If \(0<c\le c_1<a_k^2/D\), then the margin is strictly negative for all sufficiently large orders because \(c\) is bounded and \(A_{k-1}=n a_k-O(1)\). At the equality threshold, lower-order terms matter. This result concerns marking exactly \(k\) vertices in the stated regular graphs.

## Exact cubic cases

Here \(c\) counts \(k\)-cycles, and each row assumes girth at least \(k\).

| Marked vertices \(k\) | \(A_{k-2}\) | \(A_{k-1}\) | \(A_k\) |
| ---: | ---: | ---: | ---: |
| 3 | \(3n(n-6)/2+3c\) | \(3n-3c\) | \(c\) |
| 4 | \(33n^2/8-135n/4+6c\) | \(7n-4c\) | \(c\) |
| 5 | \(23n^2/2-121n+10c\) | \(18n-5c\) | \(c\) |

For \(k=3\) use the edge and wedge counts. At \(k=4\) the two-edge moment is \(3n(n-4)+\binom{3n/2}{2}\). At \(k=5\) a three-edge forest of order five is a singleton plus a four-vertex tree, or an edge plus a three-vertex path. A fixed three-vertex path meets seven edges of a cubic triangle-free graph, so the count is \(7n(n-4)+3n(3n/2-7)\). The connected tree moments in order four and five are \(7n\) and \(18n\). Substitute in (2). Sachs’s cubic forest table gives the underlying wedge, matching, path, claw, and five-vertex tree counts in terms of the host edge count \(\ell=3n/2\). The \(k=4\) and \(k=5\) bin formulas follow from those counts, the isolated vertices needed to complete a marked set, and the cycle correction. [Sachs (1965), p. 22](https://publi.math.unideb.hu/paper/2949) · [Four-cycle derivation and sharpness](FOUR-CYCLE-CUTOFF.md)

For example, rows 3 and 18 in the same [26-vertex archive](http://abel.math.umu.se/~klasm/Data/cubicavoidcycle/cubic_no4_8_n26.g6) have equal order, degree, and girth three. The former has five triangles and three positive bins \((795,63,5)\), giving margin \(+6\). The latter has four triangles and bins \((792,66,4)\), giving margin \(-1,188\). The adjacent triple therefore behaves differently with girth held fixed. The exact replay also gives a connected bipartite pair of order twelve at girth four with margins \(-2,250\) and \(+554\).


These cubic formulas also give finite sufficient conditions. Write \(A_{k-1}=an-kc\) and \(A_{k-2}=Dn^2-Ln+\binom{k}{2}c\), using the entries above. The margin then equals
\[
(Dc-a^2)n^2+cn\left(2ka-L-\frac{k(k+1)}2\frac{c}{n}\right).
\]
Since \(0\le c/n\le a/k\), the parenthesis is at least \((3k-1)a/2-L\), equal to \(3,19/4,5\) for \(k=3,4,5\), respectively. Thus \(c\ge6,12,29\) in the respective cases is sufficient at every admissible order with \(A_{k-1}>0\). The nonpath-tree argument supplies \(A_{k-1}>0\) for \(k=4,5\). When \(k=3\), keep that condition explicitly.

The cubic three-mark margin at \(c=5\) is \(-3n^2/2+45n-150\). It is \(+6\) at \(n=26\), \(-66\) at \(n=28\), and \(-150\) at \(n=30\). The archive witness at \(n=26\) is a finite-order effect below the limiting cutoff \(c=6\).

## Scope of review

The proof is a written derivation. [The checker](verify.py) verifies finite examples and the archived inputs, with independent direct enumeration. The reference question concerns the resulting top-bin threshold. The first-cycle identity follows from the classical partial forest count. The bibliography question concerns the explicit sharp log-concavity consequence and minimum-order passing example. Priority and outside specialist review remain open. See [source context](SOURCES.md).
