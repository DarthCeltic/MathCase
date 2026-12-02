# A finite all-slices check at the minimum four-cycle order

The package contains a second 64-vertex cubic witness with eleven four-cycles. It is distinct from the earlier two-edge splice. Its 21-column construction expands eleven columns to four-cycles and leaves the other columns as rungs; the two layers become 32-cycles joined by a perfect matching. The resulting graph is simple, cubic, triangle-free, connected after every two-edge deletion, and has exactly eleven four-cycles.

`check_all_slices.py` computes the complete histogram of crossing cuts for every marked-set size k=0,...,64 using an exact packed transfer. Each row sums to binom(64,k), and the sum of all rows is 2^64. With `--independent`, a literal edge-frontier dynamic program recomputes every entry without the column transfer. Both paths agree on histogram SHA `3ffc489ad5e047ee8e982de6f235c4de61f96b4be5af658b154e8de4e49144b0`; the rows have complement symmetry and no internal zeros. Among k<=32 there are 654 all-positive parity-adjusted triples in one representative of each complement pair, and every such triple is log-concave; the checker also tests triples containing zeros. With exactly eleven four-cycles, the k=4 bound rules out every order below 64. This witness reaches 64 and passes every fixed-size row checked by the replay.

Replay:

```text
python -I -B check_all_slices.py
python -I -B -O check_all_slices.py
python -I -B check_all_slices.py --independent
```

The saved full receipt is `all-slices-receipt.json`. A changed receipt passed with `--expect` is rejected before acceptance; the all-slices result is a finite reproduction, not a classification of all cubic graphs.

To bind the saved receipt exactly, run `python -I -B check_all_slices.py --expect all-slices-receipt.json`.

