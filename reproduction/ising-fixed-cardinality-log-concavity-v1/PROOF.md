# Fixed-cardinality edge histograms on wrapped rectangles

Research direction and stewardship by Ryan (DarthCeltic), MathCase. AI-assisted derivation, drafting, and replay. Working research note, 29 November 2026.

## Abstract

Fix a simple periodic rectangular grid `G = C_r square C_c`. For a positive integer `k`, let `A_j(G,k)` be the number of `k`-vertex subsets whose induced subgraph has exactly `j` edges. On a four-regular grid, the corresponding number of disagreeing spin edges is `4k-2j`, so the even bins of the fixed-magnetization Ising histogram, with only zero end bins removed, are the same sequence in reverse order. This draft studies ordinary log-concavity of that finite sequence.

The draft also proposes a shortest-cycle mechanism: in a bounded-degree graph family with linearly many shortest cycles, fixed-cardinality induced-edge histograms eventually violate the adjacent-bin log-concavity inequality. The main finite candidate result is the complete five-up classification for periods at least three. Up to rotation, exactly 35 shapes pass: 11 shapes with a side at most five and 24 shapes with both sides at least six. In the wide regime the passing areas are exactly `36 <= rc <= 47` or `107 <= rc <= 136`; in the narrow regime the passing shapes are `3x5`, `4x4`, `4x5`, `4x6`, `5x5`, `5x6`, `5x7`, `5x8`, `5x25`, `5x26`, and `5x27`.

The evidence is a finite exact computation and an algebraic sign certificate. Two independent counters agree on 27 narrow boards, the wide-board formulas are checked by direct enumeration on nine shapes and a five-row wrap control, and an intentionally damaged coefficient packet is rejected. The fixed-spin coefficient method overlaps published work by Meissner et al. (2023) and Sykes, Essam, and Gaunt (1965); those sources do not, in the passages checked here, state the finite wrap-sensitive classification. The priority and independent proof-review questions remain open.

## 1. Observable and conventions

Let `G = C_r square C_c` be the simple graph obtained by joining opposite sides of an `r x c` rectangular grid. We require `r,c >= 3`; a rectangle and its transpose count once. Let `V(G)` be its `N=rc` vertices and let `S subseteq V(G)` have size `k`.

Define

```text
A_j(G,k) = #{ S : |S|=k and the induced graph G[S] has j edges }.
```

For the spin interpretation, mark the vertices in `S` as up and all others as down. Every vertex has degree four. Each induced up-up edge removes two disagreeing incidences, so the number of unlike edges is

```text
H = 4k - 2j.
```

Thus the fixed-`k` disagreement histogram is the `A_j` sequence read in reverse order. We remove only leading and trailing zero bins; an interior zero, if present, remains part of the sequence and participates in the adjacent-bin test. Reversal preserves ordinary log-concavity. In this draft, “passes” means

```text
A_j^2 >= A_(j-1) A_(j+1)
```

for every interior bin after that end trimming. A failure is strict reversal of this inequality at at least one interior bin. This convention matters when a computed histogram has an interior gap.

The statement is deliberately finite. It concerns exact counts on simple periodic rectangles with exactly five marked sites; it is not a claim about the infinite-volume Ising model, arbitrary graphs, or every magnetization.

## 2. A shortest-cycle mechanism

The following proposition is the proposed general explanation for eventual failure. The proof is written out so that a specialist can challenge each constant and multiplicity step.

### Proposition (candidate shortest-cycle inequality)

Let `(G_N)` be a family of simple graphs with `N` vertices, maximum degree at most a fixed `D`, and common girth `g >= 3`. Suppose that each `G_N` contains at least `beta N` cycles of length `g`, for a fixed `beta > 0`. Fix `k >= g`. For each `j`, let `A_j(N)` count `k`-vertex subsets inducing exactly `j` edges. Then, for sufficiently large `N` in the family,

```text
A_(g-1)(N)^2 < A_(g-2)(N) A_g(N).
```

The threshold supplied by the current bookkeeping is intentionally conservative and depends only on `D,g,beta,k`.

### Proof draft

**Upper bound for the middle bin.** A `k`-vertex graph with `g-1` edges cannot contain a cycle, because every cycle has length at least `g`. It is therefore a forest with

```text
q = k - (g-1) = k-g+1
```

components. Choose an ordered composition of `k` into `q` positive component sizes. For each component choose a root vertex and a depth-first walk traversing every tree edge twice. The total walk length is `2(g-1)`, so the number of choices for the walk directions is bounded by `D^(2(g-1))`. The root tuple contributes at most `N^q`; the ordered compositions contribute at most `2^(k-1)`. Every induced forest is represented by at least one such code, so

```text
A_(g-1)(N) <= U N^(k-g+1)
```

with `U = 2^(k-1) D^(2(g-1))`. Overcounting is harmless for an upper bound.

**Lower bound for the `g`-edge bin.** Every shortest cycle is induced: a chord would create a shorter cycle. Start from one of the at least `beta N` shortest cycles. Add the remaining `k-g` vertices one at a time, avoiding the closed neighborhoods of the already chosen vertices. At any step at most `(D+1)(k-1)` vertices are forbidden. Once `N >= 2(D+1)(k-1)`, at least `N/2` choices remain. Divide by `(k-g)!` for the order of the added isolated vertices. The cycle remains the unique nontrivial component, so distinct starting cycles give distinct final sets. Hence

```text
A_g(N) >= L_c N^(k-g+1),
L_c = beta / (2^(k-g) (k-g)!).
```

**Lower bound for the `g-2`-edge bin.** Delete one vertex from each shortest cycle. This leaves an induced path with `g-1` vertices and `g-2` edges. A fixed path can lie in at most `D` shortest cycles: its two endpoints must be joined through a common completing vertex, and there are at most `D` choices. Therefore there are at least `beta N/D` distinct paths. Add `k-g+1` isolated vertices with the same avoidance argument and divide by `(k-g+1)!`. The path is again the unique nontrivial component, so the resulting sets are distinct. Thus

```text
A_(g-2)(N) >= L_p N^(k-g+2),
L_p = beta / (D 2^(k-g+1) (k-g+1)!).
```

The product of the two lower bounds has exponent `2k-2g+3`, whereas the square of the middle upper bound has exponent `2k-2g+2`. Consequently the product eventually dominates. The exact rational audit in `sources/verify_shortest_cycles.py` checks these exponents and the displayed constants for `(D,g,beta,k)=(4,3,1/3,3)`, `(4,3,1/3,5)`, `(4,4,1,4)`, and `(4,4,1,5)`. A second arithmetic audit makes the threshold explicit: `75,497,473` for `(4,3,1/3,3)` and `274,877,906,945` for `(4,4,1,5)`. These numbers audit the bookkeeping only; they do not resolve the proof obligations below.

The two points requiring human proof review are the bounded multiplicity of the deleted-cycle paths and the assertion that the added vertices leave one identifiable nontrivial component. The replay verifies the arithmetic of the proposed bounds; it does not substitute for that review.

### Torus corollary

For a wrapped rectangle, every vertex has degree four. If `r=3`, each column contains a triangle, giving at least `N/3` shortest cycles with `g=3`. If `r,c >= 4`, there are no triangles and the `N` wrapped `2x2` cells give at least `N` four-cycles, so `g=4`. Therefore the proposition predicts eventual failure for every fixed `k >= 4`, uniformly over sufficiently large wrapped rectangles; the three-row family already has the mechanism for `k=3`. This is an asymptotic explanation, not the finite threshold claimed below.

## 3. The exact five-up classification

Set `k=5`. Write `B_j=A_j/N`. In the wide regime, where both periods exceed five, the exact polynomial packet is

```text
B_0 = (N^4 - 50N^3 + 995N^2 - 9370N + 35424)/120
B_1 = (N^3 - 39N^2 + 536N - 2616)/3
B_2 = 5N^2 - 132N + 926
B_3 = 30N - 400
B_4 = N + 43
B_5 = 8.
```

The disagreement sequence is obtained by reversing the induced-edge bins and replacing `j` by `20-2j`. The relevant margins are `D_j=B_j^2-B_(j-1)B_(j+1)`.

The two decisive identities are

```text
D_3 = -5N^3 + 817N^2 - 19250N + 120182,
D_4 = (N-47)(N-107) + 20.
```

Exact evaluation gives `D_3>0` for every integer area `36 <= N <= 136`. For `N=137+t`,

```text
D_3 = -39560 - 76927t - 1238t^2 - 5t^3,
```

so every larger area fails. The second identity is positive for `N <= 47` and `N >= 107`; it is negative throughout `48 <= N <= 106`. Factoring the two positive area intervals into sides at least six gives the 24 wide shapes:

```text
6x6, 6x7,
6x18, 6x19, 6x20, 6x21, 6x22,
7x16, 7x17, 7x18, 7x19,
8x14, 8x15, 8x16, 8x17,
9x12, 9x13, 9x14, 9x15,
10x11, 10x12, 10x13,
11x11, 11x12.
```

### Why the polynomial method is valid

Take a connected pattern on at most five labels. Fix the image of one root and lift the long coordinate of a spanning-tree embedding from the torus `C_r square C_c` to the cylinder `C_r square Z`. A non-tree edge closes a walk of length at most five. If `c>5`, its lifted long displacement is a multiple of `c` whose absolute value is less than `c`, hence zero. The same rooted embeddings therefore work for every such `c`. Coinciding labels are handled by inclusion-exclusion over set partitions; a contracted loop contributes zero because the grid is simple. Expanding

```text
product_(a<b) (1 + (z-1) X_ab)
```

and extracting powers of `z` gives each induced-edge bin. The distinct-image count is a polynomial in the area with zero constant term; after division by `N`, each fixed-short-side bin has degree at most four in `c`. Five exact widths determine it, and the additional widths 11 and 12 are independent checks.

### The narrow periods

For `r=3,4,5`, the transfer counter tracks the first and last column masks, the number of marked sites, and the internal-edge count, then closes the periodic seam. A second counter constructs the full edge list and enumerates every five-set containing one fixed site; translation symmetry multiplies the rooted count by `N/5`. The two counters agree on 27 boards, including the corner cases and every width 6 through 12 in the interpolation range. Removing the seam deliberately keeps the total number of five-sets but changes the histogram, so the damage control is meaningful.

The normalized negative tails are:

```text
r=3, c=6+t, induced-edge bin 5: -27 - 22t
r=4, c=28+t, induced-edge bin 3:
    -107282 - 254576t - 20014t^2 - 400t^3
r=5, c=28+t, induced-edge bin 3:
    -185604 - 415500t - 31950t^2 - 625t^3.
```

Each is strictly negative for every `t >= 0`. The finite pre-tail values plus these tails exhaust the narrow ranges. The 11 passing narrow shapes are

```text
3x5;
4x4, 4x5, 4x6;
5x5, 5x6, 5x7, 5x8, 5x25, 5x26, 5x27.
```

Combining the two regimes gives the candidate list of exactly 35 shapes up to rotation.

## 4. Prior-art reconciliation

The observable is standard and the no-wrap coefficient formulas have clear antecedents.

* Meissner, Ircha, Olszewski, Ruta, and Slapek, *Ising model with a magnetic field*, J. Stat. Phys. 190 (2023), DOI [10.1007/s10955-023-03161-z](https://doi.org/10.1007/s10955-023-03161-z), [arXiv:2303.12453](https://arxiv.org/abs/2303.12453), defines the periodic circumference and fixed number of ones in Eq. (13), and gives the low-temperature coefficient machinery in Eqs. (16)--(17) and Appendix M1--M4. The bundled symbolic comparison reproduces 11 rows exactly. The checked passages do not state the finite rectangle classification or the short-period wrap corrections.
* Sykes, Essam, and Gaunt, *The statistics of two-dimensional lattice percolation*, J. Math. Phys. 6 (1965), DOI [10.1063/1.1704279](https://doi.org/10.1063/1.1704279), Appendix III p. 295, is an earlier coefficient source. The private comparison reconstructs the OCR-ambiguous terminal fractions algebraically and matches the same 11 rows. This is a reconstruction, not a claim of direct transcription.
* Ren, Eubank, and Nath, [arXiv:1610.05821](https://arxiv.org/abs/1610.05821), Eq. (5), calls the joint count `g(k,v)` and fixes the number of up vertices. It confirms the standard fixed-magnetization/joint-density-of-states language, but the checked work is an estimation method, not this exact finite classification.
* Andrén--Markström, Kotek, and related bivariate Ising-polynomial papers provide the graph-polynomial setting. Jerrum--Sinclair's log-concavity remark concerns a different auxiliary coefficient indexed by odd-degree vertex pairs. Carlson--Davies--Kolla--Perkins concerns fixed-magnetization approximate counting and sampling. Neither checked source gives the adjacent-bin torus classification in this draft.

The precise novelty question is therefore: **Does a prior source already state, in equivalent notation, the exact 35-shape fixed-five classification or the shortest-cycle inequality for these fixed-cardinality histograms?** The bounded search in `LITERATURE.md` located no such statement, but “no match located in these sources” is not a priority result. Independent specialist review remains required.


## Reproduction

Run the command in [the package guide](README.md). The replay checks the counting formulas, finite classification, exact source comparisons and explicit constants. Independent human review of the proof and priority is open.
