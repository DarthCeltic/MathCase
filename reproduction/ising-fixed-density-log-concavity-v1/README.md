# Failure of boundary-count log-concavity at fixed density on discrete tori

**Ryan (DarthCeltic) · MathCase replay package v1 · 29 November 2026**

Mark half the squares on an even wrapped rectangle. Count how many arrangements
have each possible boundary length. On every such rectangle with both sides
at least six, three neighboring even boundary lengths have positive counts
and fail the log-concavity inequality. On an 8×8 board, the counts are
**37,504**, **2,048**, and **1,920** at boundary lengths 116, 118, and 120.
The square of the middle count is smaller than the product of its neighbors.

The paper derives all three counts when both sides are at least eight.
A stripe argument gives a boundary gap at any fixed rational marked fraction
along a suitable family of growing rectangles.

[aiXiv record 2611.03408](https://aixiv.online/abs/2611.03408) · [Current v2 PDF](https://aixiv.online/pdf/2611.03408v2) · [Archived v1 PDF](https://aixiv.online/pdf/2611.03408v1) · [Local v1 PDF](paper.pdf) · [LaTeX source](paper.tex) · [Version citation](CITATION.cff)

This repository directory preserves the v1 proof/replay bytes. The aiXiv
article has since been revised to v2; the revision adds source comparison and
the linked finite triangular example without changing the square-lattice
theorem stated above. Use `metadata.json` for both immutable source hashes.

## Reproduce

From the repository root, choose the check you want to run.

    python scripts/run_public_case.py ising-fixed-density-python
    python scripts/run_public_case.py ising-fixed-density-lean

Each prints a fresh output directory. The first saves
`python-receipt.json`. The second uses Elan and Lean 4.33.1 and saves
`lean-receipt.json`. Both commands compare their result with the
corresponding published receipt.

### Finite Python replay

Run directly in this folder with Python 3.11 or later.

    python -I -B verify.py --verify receipt.json

This checks five half-filled rectangles, six named stripe cases, and
changed-hypothesis controls. It also cross-checks the counting methods
against the full 4×4 transfer histogram near its highest boundary.

### Lean replay

With Elan and the Lean 4.33.1 toolchain installed, run

    python -I -B replay_lean.py --verify lean-receipt.json

The [separate Lean receipt](lean-receipt.json) records the pinned source
digest, compiler version, commands, exit codes, and `#print axioms` output for
`MathCase.Ising.checkerboard_deficit` and
`MathCase.Ising.positive_bin_violation`. Both declarations list
`propext` and `Quot.sound`. Lean checks the checkerboard cut identity on an
edge list and the strict inequality given the count hypotheses. The written
proof derives those counts.

TheoremOS reported a successful independent Python replay and suggested
this separate Lean record in [issue #68](https://github.com/DarthCeltic/MathCase/issues/68#issuecomment-7276805216).

A [separate C++ row-transfer replay](../ising-fixed-density-transfer-v1/README.md) reproduces all three positive bins on 6×6, 8×8, and 10×10 square tori from source.

## Credit and review

Independent human proof and priority review are open. See the
[collaboration guide](../../CONTRIBUTING.md) and the companion
[35-shape classification](../ising-fixed-cardinality-log-concavity-v1/README.md).
The [machine-readable metadata](metadata.json) gives the exact claim and
verification scope.

The article and its LaTeX source are offered under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The code and
replay artifacts use the repository's [Apache-2.0 license](../../LICENSE).
