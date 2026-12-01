# Finite D28 sign transition on 4-by-C triangular tori

This package records an exact, finite transfer audit for the half-filled
periodic triangular torus with four rows and even circumference `C`. Let
`B_d(C)` count labeled half-filled boards with `d` crossing edges and define

```text
D28(C) = B26(C) * B30(C) - B28(C)^2.
```

Positive `D28` means the cut-28 bin lies below the geometric mean of its
adjacent bins. Direct physical-edge transfer gives positive values at every
new width C=46,48,...,64, with

```text
C=64: B26=692224, B28=3440128, B30=17099264,
      B32=116568096, D28=2040266752.
```

The same independent C++ transfer gives the exact C=66 row:

```text
C=66: B26=734976, B28=3692304, B30=18471552,
      B32=127468704, D28=-56961425664.
```

Together with the previously released exact rows through C=44 in
[`ising-triangular-fixed-height-v1`](../ising-triangular-fixed-height-v1/),
this locates the observed finite sign change between C=64 and C=66.

This is not an all-width theorem, a proof of the fitted B30 formula, a
classification of other profiles, or a priority claim. Human proof and
independent specialist review remain open.

## Replay

The independent C++17 transfer recomputes all 11 rows without importing the
Python producer:

```text
g++ -O2 -std=c++17 check_transition.cpp -o check_transition.exe
check_transition.exe
```

Expected final line:
`PASS_D28_INDEPENDENT_CPP_SWEEP 11 rows C=46..66`.

Validate the captured receipt and the deliberate damage control:

```text
python -B verify_receipt.py receipt.json
python -B -O verify_receipt.py receipt.json
python -B verify_receipt.py damaged-receipt.json       # must exit 1
python -B -O verify_receipt.py damaged-receipt.json    # must exit 1
```

`cpp-transition.out` is the saved independent output. `SHA256SUMS` covers all
source, receipt, and output files in this package.
