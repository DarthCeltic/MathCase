# Finite Collatz actual-state bridge at J = 26

This package checks one finite horizon beyond the J=25 bridge. For every
integer `n < 2^26`, it computes 26 accelerated shortcut steps and compares
the result with ordinary iteration after the same number of odd steps. It
also checks the exact binomial parity-word histogram, the parity-word
bijection, and the scaled upper inequality.

The producer checked all **67,108,864** states. The row contains the same
number of bridge checks, scaled-upper checks, and distinct parity words. Its
histogram exactly matches `C(26,h)` for `0 <= h <= 26`. The producer status is
`PASS_FINITE_ACTUAL_STATE_BRIDGE`, and its damaged-histogram control was
rejected.

The independent verifier recomputes the row from the receipt inputs. Normal
Python and `python -B -O` both return
`PASS_INDEPENDENT_ACTUAL_STATE_RECOMPUTATION`; both include a damaged-
histogram rejection control, and the two verification outputs are
byte-identical.

Run from the repository root with Python 3.10 or newer:

```text
python -B reproduction/collatz-parity-bridge-j26-v1/check_bridge_j26.py --max-steps 26 --output <new-output>/receipt.json
python -B reproduction/collatz-parity-bridge-j26-v1/verify_bridge_j26.py <new-output>/receipt.json --output <new-output>/verification.json
python -B -O reproduction/collatz-parity-bridge-j26-v1/verify_bridge_j26.py <new-output>/receipt.json --output <new-output>/verification-o.json
```

The output directory must be new because the scripts use exclusive creation.
The checked-in `receipt-damaged-control.json` is a deliberately changed
receipt retained for inspection. This is finite arithmetic/state evidence
only: it is not a Lean attempt, a proof of eventual Collatz convergence, a
new bound, or a novelty claim.

## Portable MathCase package replay

From the package directory, run:

```text
python -I -B mathcase-package-check.py
```

The package checker validates the saved receipt, both saved verifier records,
and the source sums, then reruns `verify_bridge_j26.py` in normal and optimized
Python in a temporary directory. It requires the regenerated verification
bytes to match the saved record and keeps all generated files outside this
package. The result is still a finite J=26 state computation: no Lean run,
global Collatz convergence, new bound, novelty, or priority claim is made.
