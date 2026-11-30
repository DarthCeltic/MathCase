# First and preceding even widths

The pinned physical-transfer receipt records the following exact rows.
The first width for each height agrees with the three run formulas; the
preceding width has the expected all-mixed or other missing-uniform
contribution.

| Board | Cuts | Physical counts | Formula substitution |
|---|---|---|---|
| 3 by 4 | 16,18,20 | 108,264,264 | 96,48,348 |
| 3 by 6 | 16,18,20 | 144,72,738 | 144,72,738 |
| 4 by 6 | 20,22,24 | 384,672,3064 | 384,672,2904 |
| 4 by 8 | 20,22,24 | 512,896,4384 | 512,896,4384 |
| 5 by 6 | 24,26,28 | 870,3300,21180 | 840,2640,13680 |
| 5 by 8 | 24,26,28 | 1120,3520,19040 | 1120,3520,19040 |

The 3 by 4 row is also directly enumerated by `redteam_h3.py` over all
924 half-filled subsets.  `redteam_transfer.py` independently reproduces
all six rows.  These are finite controls, not an all-height transfer
run.
