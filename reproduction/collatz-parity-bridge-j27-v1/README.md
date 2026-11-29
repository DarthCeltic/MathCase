# Finite Collatz actual-state bridge at J = 27

This package checks one finite horizon beyond J=26. For every integer
`n < 2^27`, it computes 27 accelerated shortcut steps and compares the
result with ordinary iteration after the same number of odd steps. It also
checks the exact binomial parity-word histogram, the parity-word bijection,
and the scaled upper inequality.

The producer checked all **134,217,728** states. The histogram exactly matches
`C(27,h)` for `0 <= h <= 27`; the bridge and scaled-upper check counts are
also 134,217,728. The producer status is
`PASS_FINITE_ACTUAL_STATE_BRIDGE`, and its damaged-histogram control was
rejected.

The independent verifier recomputes every state from the receipt and returns
`PASS_INDEPENDENT_ACTUAL_STATE_RECOMPUTATION`. Its damaged-histogram control
is also rejected. This package records the normal independent pass; no claim
about global convergence follows.

Run from the repository root with Python 3.10 or newer:

```text
python -B reproduction/collatz-parity-bridge-j27-v1/check_bridge_j27.py --max-steps 27 --output <new-output>/receipt.json
python -B reproduction/collatz-parity-bridge-j27-v1/verify_bridge_j27.py <new-output>/receipt.json --output <new-output>/verification.json
```

The output directory must be new because the scripts use exclusive creation.
The checked-in `receipt-damaged-control.json` is a deliberately changed
receipt retained for inspection. This is finite arithmetic/state evidence
only: it is not a Lean attempt, a proof of eventual Collatz convergence, a
new bound, an asymptotic theorem, or a novelty claim.
