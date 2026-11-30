# Physical transfer check of the seven-row crossover

For the labeled half-filled triangular torus with right, down, and
down-right bonds, the attached transfer counts cuts 32, 34, and 36
at every even circumference from 16 to 62. The producer uses the
edge incidences directly. The separate verifier compares those
counts with the published count formulas and checks the margins.

| Columns | Cut 32 | Cut 34 | Cut 36 | Outer product minus middle squared |
| ---: | ---: | ---: | ---: | ---: |
| 60 | 25,200 | 225,120 | 2,007,180 | −98,078,400 |
| 62 | 26,040 | 232,624 | 2,086,238 | +211,712,144 |

All 23 earlier widths in the checked range have negative margins,
and every counted bin is positive. This is a finite check of these
three bins over the stated range. General proof and priority review
remain open.

The transfer tracks the first and last column, number of marked
vertices, and running cut. Because edge contributions are nonnegative,
prefixes above cut 36 are safely discarded. The cheapest path back to
the first mask supplies an additional lower bound on the remaining
cut. Rotating the rows and complementing all marks are bijections
that preserve the cut and half filling. One first mask is counted per
orbit and the count is multiplied by the number of distinct first
masks in its orbit. Every counter addition is checked for overflow.

Build with a C++17 compiler and run from this directory.

```text
g++ -std=c++17 -O2 -Wall -Wextra -Werror physical_h7_16_62.cpp -o physical_h7
./physical_h7
python -I -B check_h7_physical.py physical-rows.jsonl
python -I -B -O check_h7_physical.py physical-rows.jsonl
python -I -B check_h7_physical.py damaged-rows.jsonl
```

The C++ command prints 24 JSON lines matching `physical-rows.jsonl`
after line-ending normalization. Both authentic Python commands exit
zero and produce the same receipt. The damaged control increments
the cut-34 count at width 60 and exits with code 1. See
[`physical-receipt.json`](physical-receipt.json) and
[`verification.json`](verification.json).
