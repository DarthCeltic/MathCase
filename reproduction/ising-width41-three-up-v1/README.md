# Periodic 3×41 Ising finite cross-check

This package extends the existing periodic three-row transfer screen to width
41. The exact transfer accounts for all
`2^123 = 10,633,823,966,279,326,983,230,456,482,242,756,608` labeled spin
assignments implicitly. A separate direct enumeration checks every
`C(123,3) = 302,621` assignment with exactly three up spins.

## Result

The direct three-up-spin row matches the transfer row exactly. Its nonzero
broken-edge bins are `6 → 41`, `8 → 615`, `10 → 28,413`, and
`12 → 273,552`.

These match the finite formulas `W`, `15W`, `W(18W−45)`, and
`W(9W²−45W+60)/2` at `W=41`. The first log-concavity inequality fails because
`615² < 41×28413`. A deliberately changed histogram is rejected.

This is one exact finite lattice calculation. It is not a thermodynamic-limit
result, a phase-transition claim, a general theorem, or a novelty claim.

## Reproduce

From a clean MathCase checkout:

```powershell
python -B reproduction/ising-width41-three-up-v1/verify_width41.py
python -B -O reproduction/ising-width41-three-up-v1/verify_width41.py
# Optional: write a new receipt without touching the committed receipt.
python -B reproduction/ising-width41-three-up-v1/verify_width41.py --output T:\\width41-new-receipt.json
```

The script imports the pinned transfer source from
`reproduction/ising-width10-transfer-v1/check_width10x3.py`, then independently
enumerates the three-up-spin sector. By default it prints a fresh result and
leaves the committed `receipt.json` untouched, so a clean checkout stays
clean after replay. Use `--output` to save a separate receipt.

## Scope

The result extends the finite width screen by one width and cross-checks one
spin-count slice directly. It does not establish behavior for arbitrary
widths or temperatures. Existing finite-lattice transfer-matrix literature
remains the relevant prior art.
