# Nine-row triangular-torus replay

This subpackage is a reproducible finite check for the fixed-height triangular
torus at height `h=9`, half filling, and cuts 40, 42, and 44.  The compressed
physical-edge counter in `verify_counts.py` independently enumerates every
even circumference `C=20,22,...,550`.  It reports a negative margin at all
265 widths through `C=548` and a positive margin at `C=550`:

| C | B40 | B42 | B44 | B40·B44 − B42² |
|---:|---:|---:|---:|---:|
| 20 | 18,720 | 331,920 | 4,168,440 | −32,137,689,600 |
| 548 | 512,928 | 9,094,608 | 161,088,984 | −84,844,288,512 |
| 550 | 514,800 | 9,127,800 | 161,855,100 | +6,272,640,000 |

This is a compressed exact count, not a claim that a full column-by-column
transfer completed at the large widths.  A separate physical transfer source
(`physical_h9_20_548_550.cpp`) completed the `C=20` row and stopped before
`C=548` and `C=550` at explicit 120-second per-width wall budgets.  Its
`timeout-record.json` is retained; the timeout is an implementation limit, not
mathematical evidence against the formula or inequality.  The compressed
counter uses arbitrary-precision Python integers and does not read the formula
receipt as input.

## Replay

With standard-library Python 3.10+:

```console
python -I -B verify_counts.py --height-nine-sweep --verify height-nine-sweep.json
python -I -O -B verify_counts.py --height-nine-sweep --verify height-nine-sweep.json
python -I -B verify_counts.py --verify counts.json
python -I -B check_h9_control.py physical-rows-lf.jsonl
python -I -B -O check_h9_control.py physical-rows-lf.jsonl
python -I -B check_h9_control.py damaged-rows.jsonl
python -I -B -O check_h9_control.py damaged-rows.jsonl
python -I -B exhaustive_3x8.py
```

The sweep and its optimized replay must agree byte-for-byte; the damaged
physical row must exit nonzero.  The 3×8 exhaustive control checks all
2,704,156 half-filled boards and agrees with the compressed count at cuts
16, 18, and 20.  `verification.json` records the captured physical `C=20`
control, its damaged rejection, and the 120-second wall-budget scope.

This package supports the stated finite calculation only.  It does not by
itself establish the all-height proof, mathematical priority, or independent
human review.
