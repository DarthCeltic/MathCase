# Failure of boundary-count log-concavity at fixed density on discrete tori

**Ryan (DarthCeltic) · MathCase · version 1 · 29 November 2026**

Mark half the squares on an even wrapped rectangle. Count how many arrangements
have each possible boundary length. On every such rectangle with both sides
at least six, three neighboring even boundary lengths have positive counts
and fail the log-concavity inequality. On an 8×8 board, the counts are
**37,504**, **2,048**, and **1,920** at boundary lengths 116, 118, and 120.
The square of the middle count is smaller than the product of its neighbors.

The paper derives all three counts when both sides are at least eight.
A stripe argument gives a boundary gap at any fixed rational marked fraction
along a suitable family of growing rectangles.

[aiXiv preprint 2611.03408](https://aixiv.online/abs/2611.03408) · [Version 1 PDF](https://aixiv.online/pdf/2611.03408v1) · [Local PDF](paper.pdf) · [LaTeX source](paper.tex) · [Version citation](CITATION.cff)

## Reproduce

Run in this folder with Python 3.11 or later.

    python -I -B verify.py --verify receipt.json

This checks five half-filled rectangles, six named stripe cases, and
changed-hypothesis controls. It also cross-checks the counting methods
against the full 4×4 transfer histogram near its highest boundary.

For the Lean 4.33.1 kernel check with Elan, run

    lean +leanprover/lean4:v4.33.1 CheckerboardCut.lean

Lean checks the checkerboard cut identity and the strict inequality given
the count hypotheses. The written proof derives those counts. The axiom
report lists propositional extensionality and quotient soundness for both
checked statements.

A [separate C++ row-transfer replay](../ising-fixed-density-transfer-v1/README.md) reproduces all three positive bins on 6×6, 8×8, and 10×10 square tori from source.

## Prior-art addendum

Hwang, Kim, Kang, and Kim, “Ising antiferromagnets in a nonzero uniform
magnetic field,” *Journal of Statistical Mechanics* (2007) L05001,
[doi:10.1088/1742-5468/2007/05/L05001](https://doi.org/10.1088/1742-5468/2007/05/L05001),
is a direct antecedent for fixed-magnetization energy counting. Its §2 and
Fig. 1 discuss the joint density of states (g(M,E)) on square and triangular
lattices, using exact enumeration for small systems and Wang–Landau estimates
for larger ones. MathCase independently computes the boundary bins in this
package from its own source and transfer checks. We did **not** retrieve the
paper's raw triples, so this package makes no byte-for-byte comparison claim;
the exact overlap and the additional wrap-sensitive classification remain
separate review questions. See the [dated source reconciliation](PRIOR-ART-ADDENDUM.md).

## Credit and review

Independent human proof and priority review are open. See the
[collaboration guide](../../CONTRIBUTING.md) and the companion
[35-shape classification](../ising-fixed-cardinality-log-concavity-v1/README.md).
The [machine-readable metadata](metadata.json) gives the exact claim and
verification scope.

The article and its LaTeX source are offered under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The code and
replay artifacts use the repository's [Apache-2.0 license](../../LICENSE).
