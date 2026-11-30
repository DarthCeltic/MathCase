# Boundary counts on half-filled triangular tori

**Ryan (DarthCeltic) · MathCase · version 1**

Mark exactly half the vertices on a wrapped triangular strip. Count the
boards with each boundary length. At some lengths the middle count is
smaller than the geometric mean of the two neighboring counts. The
[proof draft](PROOF.md) derives low-boundary formulas for three and four rows
by counting short sequences between uniform columns. The exact transfer
receipt gives separate checks on named boards. The proof draft is open to
specialist review, including its completeness argument and the question of
priority.

Let $B_d$ count the labeled boards with $d$ edges between marked and
unmarked vertices. The following counts come from the transfer replay.

| Board | $B_{26}$ | $B_{28}$ | $B_{30}$ | $B_{32}$ |
| --- | ---: | ---: | ---: | ---: |
| 4×42 | 306,432 | 1,333,584 | 6,065,472 | 34,566,000 |
| 4×44 | 335,104 | 1,478,048 | 6,789,024 | 39,501,286 |
| 4×66 | 734,976 | 3,692,304 | 18,471,552 | 127,468,704 |

## Run the checks

Run both commands from this directory with Python 3.11 or later.

```sh
python -I -B compression.py --verify compressed-template-receipt.json
python -I -B transfer.py --verify finite-transfer-receipt.json
```

The first command rebuilds the compressed classes by two finite
enumerations and sums their polynomial contributions exactly. The second
counts by a cyclic column transfer with physical edge incidences. It
recomputes all even bins through cut 20 on 3×6, 3×8, 3×10 and 3×14, and
through cut 32 on 4×6, 4×8, 4×10, 4×12, 4×42, 4×44 and 4×66. Both
commands also work under `python -I -B -O`. The receipts bind the computation
to the graph, half filling, cut caps, and supported sizes.

## Fixed-height extension

The [general fixed-height draft](../ising-triangular-fixed-height-v1/README.md) gives a sufficient circumference for an all-positive dip at every fixed height of at least three rows. Its written proof and finite replays are open for independent review.

## Related work and review

Hwang and coauthors used exact microcanonical transfer to count the joint
density of states by magnetization and energy on small periodic square and
triangular lattices. That is prior work on both the statistic and the
transfer method. Meissner and coauthors give related coefficient expansions
for the square lattice. This note studies explicit low-cut formulas for
the stated rectangular triangular strips and the three-bin inequalities
those formulas imply. Priority remains open.
[Hwang et al., 2007](https://doi.org/10.1088/1742-5468/2007/05/L05001) ·
[Hwang et al., 2008](https://clabs.gist.ac.kr/~chwang/Papers/JKPS_CHwang2008.pdf) ·
[Meissner et al., 2023](https://link.springer.com/article/10.1007/s10955-023-03161-z)

The most useful checks for a reviewer are the bond convention, the
uniform-column bound, and the factor $C/z$ in the labeled-board count.
See the [citation record](CITATION.cff) and the separate
[square-lattice preprint and scoped Lean replay](../ising-fixed-density-log-concavity-v1/README.md).
