# Triangular 4×66 boundary counterexample

This is a small, dependency-free MathCase replay for one exact finite question.
On the periodic 4×66 triangular torus, mark exactly half of the 264 sites. Let
`B_d` be the number of labelled boards with `d` disagreeing physical edges.

The direct transfer gives:

```text
B26 =     734,976
B28 =   3,692,304
B30 =  18,471,552
B32 = 127,468,704

B26*B30 - B28^2 =       -56,961,425,664
B28*B32 - B30^2 =       129,454,972,365,312
```

So the first adjacent-bin inequality in this profile fails at the finite width
`C=66`. This is an exact finite counterexample to a claim that the tested
adjacent-bin log-concavity persists at every even width. It is not a theorem
about other widths, lattices, compositions, or thermodynamic limits, and it is
not a priority claim.

## Replay

Run from this directory with Python 3.11 or later; no packages or network are
needed:

```text
python -I -B audit_nextbins_c66_boundary.py --output c66-boundary-new.json
python -I -B verify_nextbins_c66_boundary.py c66-boundary-receipt.json
python -I -B -O verify_nextbins_c66_boundary.py c66-boundary-receipt.json
python -I -B verify_nextbins_c66_boundary.py c66-boundary-damaged.json  # expected to fail
```

The producer is a physical-edge transfer over the 16 column masks. The verifier
rebuilds the transfer independently, checks all four saved bins and both exact
margins, and rejects a receipt whose `B30` is changed by one. The sealed receipt
records normal/optimized byte identity and the source hashes. The repository
license and attribution are the root `LICENSE`, `NOTICE`, and `CITATION.cff`.
Related exact-transfer sources and bounded priority wording are in
[`LITERATURE.md`](LITERATURE.md).

The result is a bounded reproducibility case, not a proof of a general
log-concavity classification. Independent human reproduction and specialist
priority review remain open.
