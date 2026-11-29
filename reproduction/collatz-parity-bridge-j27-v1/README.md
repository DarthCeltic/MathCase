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

## Byte provenance

The producer and verifier were first archived before the final newline was
added to each JSON file. The original raw receipt SHA-256 is
`289a188872bc0fa9a742da17a2cc10617dc282473cb15524948fe5c6fbd60e62`, and the
original raw verification SHA-256 is
`4aee2fae43c96d68b29e0e016aec2b25a321ee49793cd311d31818fa42f8c86b`.
The committed, newline-terminated Git blobs are respectively
`e44b3c500defb47d2b64efa1fa032d93c1792c5533a0450e1086a8a5264ce6d9` and
`fca7a38251da71fd9e79beb427d8431e28bf9123482d8cb1e8198e4de7e917e8`, as
listed in `SHA256SUMS`. JSON parsing gives the same data; the two forms are
not interchangeable as byte-level hashes.
