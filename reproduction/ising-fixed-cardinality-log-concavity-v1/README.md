# Fixed-cardinality boundary counts on wrapped rectangles

**Ryan (DarthCeltic) · MathCase · version 1 · 29 November 2026**

Wrap a rectangular grid at both pairs of edges. Mark five squares. For each possible
boundary length, count the ways to place the marks with that much boundary.
A 4×6 board passes the adjacent-count inequality. A 4×7 board fails.
The proof draft gives exactly 35 passing board shapes, with transposes identified.

The broader proposition explains how many shortest cycles force a failure for
a fixed marked count in a family of bounded-degree graphs. The precise hypotheses,
the complete five-mark list, and the counting proofs are in [the research note](PROOF.md).
Independent specialist proof and priority review are open.

## Reproduce

From this folder, run the following with Python 3.11 or later. Choose a new
output directory for each run.

    python -I -B replay.py --output replay-output

The offline replay regenerates the formulas, checks both finite counting
methods, compares two historical expansions, and rejects a changed formula.
The exact arithmetic check of the shortest-cycle constants accompanies the written proof.

[Citation](CITATION.cff) · [Prior work and wider context](LITERATURE.md) · [Collaborate](../../CONTRIBUTING.md)
