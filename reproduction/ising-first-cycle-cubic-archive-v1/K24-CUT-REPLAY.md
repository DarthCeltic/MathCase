# Exact 24-subset replay on the 64-vertex witness

The 64-vertex q=11 witness also has a compact exact check at marked-set size k=24. This is a single finite row, not an all-slices claim.

The 24-vertex prism half is written in the path order obtained by deleting its outer edge, and the 40-vertex G(20,3) half is written in the analogous path order. A transfer over each two-row half retains selected cardinality, internal cut, the first and last outer bits, and the short inner-cycle memory. The two spliced edges then contribute the two endpoint-bit disagreements. Combining the halves at total cardinality 24 gives the exact low-cut counts:

| crossing cut | number of 24-subsets |
|---:|---:|
| 2 | 1 |
| 4 | 2 |
| 6 | 130 |
| 8 | 1595 |

The transfer also checks a direct enumeration on a smaller m=4+4 control (12,870 half-filled subsets), and the normal and optimized interpreters produce the same JSON receipt. A tampered expected cut-6 count exits nonzero.

Replay from this directory:

```text
python -I -B k24_cut_replay.py
python -I -B -O k24_cut_replay.py
python -I -B k24_cut_replay.py --tamper   # expected failure
```

The saved receipt is `k24-cut-replay-receipt.json`. The earlier 64-vertex four-vertex witness and its direct receipt remain unchanged. This replay is only a compact independent check of the k=24 row; it does not alter the four-vertex cutoff or assert a universal statement for other marked sizes.

