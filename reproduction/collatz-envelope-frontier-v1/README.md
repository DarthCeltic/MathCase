# Collatz envelope frontier (finite arithmetic control)

This package audits the elementary parity-envelope calculation behind several
MathCase Collatz cases.  It is a reusable arithmetic control, not a new Lean
theorem.

For a `J`-step accelerated parity word with `h` odd inputs, the checked
envelope is

```text
F(J,h,n) = 3^h (n + 2^(J-h)).
```

The package enumerates every `1 <= J <= 64`, chooses the largest `h` with
positive endpoint slope `2^J - 3^h`, computes the exact strict threshold for
`F(J,h,n) < 2^J(n+1)`, and counts the qualifying parity words with the
binomial sum `sum(C(J,k), k <= h)`.  It also checks the exact increment

```text
F(J,h+1,n) - F(J,h,n) = 3^h (2n + 2^(J-h-1)),
```

so the selected endpoint is the largest one for this envelope calculation.

## Recorded result

The sealed `receipt.json` was produced on Windows with Python 3.14.7 and
contains 64 checked rows, 6,704 direct boundary checks, and 3,840 increment
checks.  The independent `verification.json` recomputes every row without
importing the producer.

| first `J` reaching | frontier `h` | qualifying fraction | strict threshold |
|---:|---:|---:|---:|
| 90% | 21/13 | 1,898,712 / 2,097,152 = 90.5376% | 808 |
| 95% | 35/22 | 32,821,606,144 / 34,359,738,368 = 95.5234% | 86,294 |
| 98% | 59/37 | 565,985,543,873,852,496 / 576,460,752,303,423,488 = 98.1828% | 14,968,095 |

The named rows reproduce the existing arithmetic values: 23/14 has threshold
677, 24/15 has 3,019, 31/19 has 4,830, and 32/20 has 17,667.

## Reproduce

From the repository root, choose output paths that do not already exist:

```powershell
python -B reproduction/collatz-envelope-frontier-v1/check_frontier.py `
  --max-steps 64 `
  --output $env:TEMP\collatz-envelope-frontier.json
python -B reproduction/collatz-envelope-frontier-v1/verify_frontier.py `
  $env:TEMP\collatz-envelope-frontier.json `
  --output $env:TEMP\collatz-envelope-frontier-verification.json
```

The producer and verifier use only the Python standard library.  A changed
residue count and a changed boundary flag are deliberately rejected.  The
committed `receipt.json` is the preserved reference run; reruns may differ in
the recorded Python-version field while the arithmetic rows must match.

## Limits

This is exact finite integer arithmetic.  The threshold is for the simple
envelope inequality, not automatically an all-start Collatz theorem.  The
existing 23/14 Lean theorem reaches `n >= 3` using its own finite small-start
check and scaled bound.  This package does not replace that proof, run Lean,
change any M0 status, prove global convergence, or make a novelty claim.

## MathCase package replay

This directory is also a `mathcase-package-v1` package. From this folder, run:

```powershell
python -I -B mathcase-package-check.py
```

The package checker verifies the five pinned files in `SHA256SUMS`, reruns the
independent 64-row verifier in normal and optimized Python in a temporary
directory, and compares both generated records with the saved verification.
The producer and Lean checks are not run by this package contract.
