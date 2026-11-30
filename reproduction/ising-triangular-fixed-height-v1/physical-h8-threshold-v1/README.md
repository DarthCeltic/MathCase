# Physical transfer holdout at the eight-row threshold

This is a bounded physical-transfer check for the fixed-height triangular
torus at `h=8`. It checks target cuts `36, 38, 40` at the small control
width `C=18` and at the predicted crossing widths `C=242,244`.

The source uses checked `uint64_t` additions, an explicit 100-second wall
budget per requested width, and no floating-point arithmetic. The checker
compares every row with the fixed-height count formulas and checks the margin
sign. This is finite evidence only: it does not prove the h=8 formula, settle
smaller widths, or establish a general theorem or priority claim.

Build and run from this directory:

```text
g++ -std=c++17 -O2 -Wall -Wextra -Werror physical_h8_18_242_244.cpp -o physical_h8
./physical_h8 > physical-rows.jsonl
python -I -B check_h8_physical.py physical-rows.jsonl --verify physical-receipt.json
python -I -B -O check_h8_physical.py physical-rows.jsonl --verify physical-receipt.json
python -I -B -O check_h8_physical.py damaged-rows.jsonl
```

The damaged input increments `B38` at `C=244` and must exit 1. The
source, rows, receipt, and verification record are all covered by
`SHA256SUMS`.
