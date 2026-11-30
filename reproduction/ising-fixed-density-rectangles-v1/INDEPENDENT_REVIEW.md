# Focused independent review

This page is a review aid, not an approval, signature, M0 decision, or claim
that the rectangular statement has been independently proved. It separates the
finite software evidence from the mathematical argument that motivated it.

## Exact claim represented by the package

For a wrapped `r x c` square grid with `r,c` even and at least six, let `N=r*c`
and consider assignments with exactly `N/2` marked sites. Let `d` be the number
of same-spin edges and let `B_d` be the number of such assignments in bin `d`.
The package's compiled controls test the formulas

```text
B8  = N^2/2 - 2N
B10 = 32N
B12 >= 2N(2N-32)
```

and the resulting finite inequality `B10^2 < B8*B12`. The package does not
itself prove these formulas for every rectangle.

## Software review

1. From a clean clone, verify every entry in `SHA256SUMS` against the checked-in
   bytes.
2. Compile `low_boundary_transfer_rect.cpp` with C++17 and regenerate the five
   rows listed in the README. Run both verifier modes and confirm 56/56 checks.
3. Mutate the 6x8 `d=8` count and confirm `verify_rect_transfer.py` exits 1.
4. Run `independent_transfer.py` for 6x8, 6x10, and 8x6. Confirm the rows
   match the compiled outputs; run the 8x6 command under `python -B -O` and
   compare its bytes with the normal output.
5. Record commit, OS, compiler/Python versions, commands, elapsed time, exit
   codes, and any first diagnostic. Preserve failures rather than replacing a
   receipt.

## Mathematical questions

- Does the definition of `d` match the proposed boundary statistic, including
  the distinction between a bin index and a count of configurations?
- Under exactly which hypotheses does the `B8` formula hold? Are evenness and
  the lower bound on both side lengths used in every step?
- Does the `B10` count of `32N` account for all configurations and avoid
  double-counting under torus translations and color complementation?
- Does the `B12` construction give a valid lower bound for every even rectangle
  in scope, and does it imply the strict inequality for every `N >= 36`?
- Do the transpose pairs agree for a reason supplied by the proof, rather than
  only because the two finite programs happened to return the same rows?
- Which parts overlap prior fixed-magnetization or low-temperature expansion
  work, especially Meissner et al. (2023), Eqs. (5), (13), (16)--(17) and
  Appendices M1--M4? The README intentionally leaves priority open.

A useful report quotes the exact hypothesis or proof step checked, gives a
counterexample or missing case when applicable, and links the replay output.
No report should turn the finite rows into an asymptotic theorem, a general
log-concavity theorem, a novelty claim, or a priority claim.
