# CAP=30 D28 transition proof candidate

This package records a checked proof candidate for the half-filled labeled
4-by-even-`C` triangular torus.  It is not an accepted theorem or a priority
claim: outside proof review and literature review remain open.

The candidate count formulas are

```text
B26(C) = 160 C^2 + 576 C
B28(C) = 4 C^3 + 576 C^2 + 504 C
B30(C) = 32 C^3 + 2188 C^2 - 3928 C
```

for even `C >= 10`.  The exact transfer at `C=10` closes the only equality
case left by the one-uniform lower bound.  At `C=8`, the cubic misses an
explicit 512 one-uniform boards at cut 30, so that endpoint is deliberately
excluded.  The compressed proof candidate gives the conditional sign
transition `D28(C)=B26(C)B30(C)-B28(C)^2`: positive through `C=64` and
negative from `C=66`.  The separately published physical transfer package
checks the finite rows `C=46..66`, including the exact negative `C=66` row:

[`ising-d28-transition-v1`](../ising-d28-transition-v1/README.md)

The [independent algebra-only sign audit](../ising-d28-sign-audit-v1/README.md)
expands these three released formulas without importing the CAP30 producer. It
checks every even `C=10..64` directly and proves the polynomial tail from
`C=66`; it does not re-enumerate boards or establish the formulas.

## Reproduce

Run from this directory with Python 3.10+ and no network or credentials:

```text
python -I -B audit_cap30_complete.py
python -I -B -O audit_cap30_complete.py
python -I -B verify_cap30.py --verify receipt.json
python -I -B -O verify_cap30.py --verify receipt.json
python -I -B verify_cap30.py --verify damaged-receipt.json
python -I -B -O verify_cap30.py --verify damaged-receipt.json
```

The first four commands must exit 0.  The final two are deliberate negative
controls and must exit 1.  The checker uses exact integer arithmetic and
explicit failure checks; it does not run Lean or call a provider.
The audit command is read-only by default; `--output NEW.json` uses exclusive
creation and refuses to overwrite the canonical receipt.

## What is actually checked

The receipt contains an exact physical transfer for the `C=8` and `C=10`
boundary classes, an independent compressed-gap enumeration at cuts 26, 28,
and 30, composition validity from the stated widths, and expansion through
even `C=100`.  The proof text identifies the remaining challenges: opposite
and equal gap bounds, the labeled `C/z` run count, the finite gap frontier,
and the `C=10` equality exclusion.

The result is evidence for this graph, filling, and cut range only.  It is not
a statement about other lattices, arbitrary heights, thermodynamic limits, or
global log-concavity.
