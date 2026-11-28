# Periodic 10×3 Ising transfer check

This package computes the exact energy-and-up-spin histogram for the
zero-field Ising model on a periodic 10×3 square lattice. It uses a closed
walk over the eight possible three-spin columns, so it counts all
`2^30 = 1,073,741,824` assignments implicitly rather than enumerating them
one by one.

The run on 2026-11-28 produced:

- histogram total `1,073,741,824`;
- an independent second implementation produced the identical histogram;
- omitting vertical bonds was rejected by the histogram comparison;
- fixed-up-spin log-concavity failed for up-spin counts 4 through 26;
- runtime 0.087606 seconds for the primary transfer implementation.

The profile statement is finite and exact for this 10×3 periodic grid. It is
not a thermodynamic-limit result, a phase-transition claim, or a novelty
claim. The positive failure rows are counterexamples to a blanket
log-concavity conjecture for these fixed-up-spin profiles.

The companion `sweep_widths.py` run applies the same transfer recurrence to
every periodic 3-row width from 3 through 40. Every histogram total matched
the corresponding `2^(3W)` assignment count. The number of failing profiles
grew from 2 at width 3 to 55 at width 20 and 115 at width 40. The first
failing up-spin count was 4 for widths 3 and 7–15, and 3 for widths 16–40.
The 21–30 and 31–40 receipts are included separately. This is a finite
pattern screen, not a proof of monotonicity or an asymptotic statement.
For a concrete large-width witness, the width-40 profile at 3 up spins has
successive even-bond counts `40, 600, 27,000, 253,200`; the first interior
test fails because `600² = 360,000 < 1,080,000 = 40×27,000`.

`check_width40_three_up.py` independently enumerates all
`C(120,3) = 280,840` three-up-spin configurations on the width-40 torus.
Its direct profile exactly matches the transfer row and reproduces the same
inequality in 13.54 seconds.

The observed first four coefficients also match the exact formulas
`W`, `15W`, `W(18W−45)`, and `W(9W²−45W+60)/2` at every width from 7 through
40. There is an elementary counting derivation for widths `W >= 4`: if `e(U)`
is the number of edges inside a three-up set `U`, its broken-edge count is
`12−2e(U)`. The periodic 3×W graph has `3W` vertices, `6W` edges, degree 4,
and exactly `W` triangles (the vertical columns). Thus `N3=W`; counting
two-edge paths gives `N2=3W*binom(4,2)−3W=15W`; counting edge incidences
over all triples gives `N1+2N2+3N3=6W(3W−2)`, hence
`N1=W(18W−45)`; subtracting from `binom(3W,3)` gives `N0`.
The first interior inequality is therefore equivalent to `225 < 18W−45`,
so it changes sign exactly at `W=16`. The public checker verifies these
formulas through width 40; the counting derivation itself is not yet
Lean-formalized.

## Reproduce

```powershell
python -B check_width10x3.py --output PATH_TO_OUTPUT\receipt.json
python -B sweep_widths.py --output PATH_TO_OUTPUT\width-sweep-receipt.json
python -B check_width40_three_up.py --output PATH_TO_OUTPUT\width40-three-up-receipt.json
python -B check_three_up_formula.py --output PATH_TO_OUTPUT\three-up-formula-receipt.json
```

The output records the histogram digest, all fixed-up-spin profiles, the
damaged-control result, tool version, and source hash. A separate independent
implementation used the same eight-state transfer recurrence with a distinct
state-table layout and matched the histogram exactly; its compact histogram
digest was `a0f39ed0c81a3dd20734b20416854be698451d4a37821bd592eb828236898cd`.
