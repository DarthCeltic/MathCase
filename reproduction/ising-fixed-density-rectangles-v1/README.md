# Rectangular half-filled Ising-torus control

This is a separate compiled check of the proposed half-filling boundary
statement on rectangular even tori. It counts configurations with exactly half
the sites marked and records the number `d` of same-spin edges. Here `B8`,
`B10`, and `B12` mean the *counts of configurations* in the histogram bins
`d=8`, `d=10`, and `d=12`; they are not edge lengths. The square proof
candidate predicts, for any even side lengths at least six,

```
B8  = N^2/2 - 2N
B10 = 32N
B12 >= 2N(2N-32)
```

and therefore `B10^2 < B8*B12` whenever `N >= 36`.

The independent rectangular transfer gives:

```
6x8: B8=1056, B10=1536, B12=20504
6x10: B8=1680, B10=1920, B12=32850
8x6: B8=1056, B10=1536, B12=20504
8x10: B8=3040, B10=2560, B12=59680
10x8: B8=3040, B10=2560, B12=59680
```

All five satisfy the predicted formulas and strict inequality. The transpose
pairs `6x8`/`8x6` and `8x10`/`10x8` also agree exactly. This is finite arithmetic evidence for
the rectangular extension, not a formal proof, asymptotic result, or priority
claim.

This is a separate compiled control for the finite half-filling statement in
the companion [fixed-density package](../ising-fixed-density-log-concavity-v1/README.md).
The coefficient identities have related antecedents in fixed-magnetization
Ising expansions, including [Meissner et al., *Ising Model with a Magnetic
Field*](https://link.springer.com/article/10.1007/s10955-023-03161-z), Eqs. (5),
(13), (16)--(17) and Appendices M1--M4. Those equations supply related
fixed-spin coefficient identities; they are not being cited as a proof of the
finite rectangular classification here. The exact rectangular classification
and its priority remain open to independent mathematical review.

## Replay

```text
g++ -O0 -std=c++17 low_boundary_transfer_rect.cpp -o low-boundary-rect-o0.exe
./low-boundary-rect-o0.exe 6 8 rect6x8.json
./low-boundary-rect-o0.exe 6 10 rect6x10.json
./low-boundary-rect-o0.exe 8 6 rect8x6.json
./low-boundary-rect-o0.exe 8 10 rect8x10.json
./low-boundary-rect-o0.exe 10 8 rect10x8.json
python -B verify_rect_transfer.py --output verify-normal.json rect6x8.json rect6x10.json rect8x6.json rect8x10.json rect10x8.json
python -B -O verify_rect_transfer.py --output verify-optimized.json rect6x8.json rect6x10.json rect8x6.json rect8x10.json rect10x8.json
```

The verifier checks the exact rows, half filling, the three formulas, the
strict inequality, and the transpose pair. `rect6x8-damaged.json` is a
negative control and must be rejected.

The saved `verify-normal.json` and `verify-optimized.json` are replay receipts;
`verify-damaged.json` records the expected rejection. The receipt files do not
turn this finite control into a proof of the general statement.
