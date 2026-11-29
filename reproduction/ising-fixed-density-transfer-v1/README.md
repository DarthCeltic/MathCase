# C++ transfer check for the half-filled Ising counts

This companion counts three half-filled square tori by cyclic row transfer.
It reproduces the three positive bins used in the fixed-density paper.
The written proof handles the general family. This computation covers the
three square cases below. [Paper and citation](../ising-fixed-density-log-concavity-v1/README.md)

| Square torus | Count at deficit 8 | Count at deficit 10 | Count at deficit 12 |
| --- | ---: | ---: | ---: |
| 6×6 | 576 | 1,152 | 11,076 |
| 8×8 | 1,920 | 2,048 | 37,504 |
| 10×10 | 4,800 | 3,200 | 94,600 |

For an L×L torus with N = L², the deficit is d = 2N − b, where b is the
number of disagreeing edges. It equals the number of same-spin edges.
In all three rows, the middle count squared is strictly less than the
product of its neighbors.

## How the transfer counts

For each first row, keep the last row, the number of marked sites, and
the accumulated same-spin edge count. Adding a row accounts for all
horizontal edges within the new row and the vertical edges from the previous
row. Close the torus with the seam from the last row to the first. Every
edge contributes zero or one, so a partial deficit above 12 can be dropped.
The fixtures give every bin from 0 through 12 for L²/2 marks. The program
accepts the three audited size and occupancy pairs.

## Reproduce from source

From this package directory, use GCC with C++17 support and Python 3.11
or later. Run in a fresh directory so every output goes to a new file.

    mkdir replay
    cd replay
    g++ -std=c++17 -O0 -Wall -Wextra -Wpedantic ../low_boundary_transfer.cpp -o transfer.exe
    ./transfer.exe 6 3 low6.json
    ./transfer.exe 8 4 low8.json
    ./transfer.exe 10 5 low10.json
    python -I -B ../verify_low_boundary_transfer.py --output verification.json low6.json low8.json low10.json
    python -I -B -O ../verify_low_boundary_transfer.py --output verification-opt.json low6.json low8.json low10.json

Both verifier runs give 40/40 checks and identical reports. The verifier
checks complete integer-valued bins, occupancy, expected counts, the two
count formulas, the lower bound at deficit 12, and the strict inequality.
The [recorded report](verification.json) gives each regenerated file's
SHA-256 digest. All three outputs match the [recorded fixtures](fixtures/)
byte-for-byte.

## Windows compiler note

The unoptimized command above was tested with MinGW-w64 GCC 16.2.0.
Earlier dynamically linked optimized builds on that host exited during
C++ runtime initialization before the transfer ran. A fresh build with
-O2 -static in place of -O0 also reproduced all three files byte-for-byte
on the same host. The package contains source and receipts.
