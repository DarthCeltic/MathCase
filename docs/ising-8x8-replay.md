# Recount three boundaries on the 8×8 Ising torus

Mark exactly 32 cells of an 8×8 square grid. Opposite edges wrap around. An edge contributes one to the boundary length when exactly one of its two cells is marked. How many arrangements have boundary length 116, 118 or 120?

From the repository root, run this command with Python 3.11 or later. It uses the standard library and writes the results to the terminal.

```sh
python -I -B scripts/check_ising_8x8.py
```

```text
cut 116: transfer 37504, receipt 37504
cut 118: transfer 2048, receipt 2048
cut 120: transfer 1920, receipt 1920
4194304 < 72007680
Altered count rejected at cut 118: transfer 2048, receipt B10=2049
PASS_ISING_8X8_TRANSFER
```

Log-concavity would require the square of the middle count to be at least the product of its neighbors. The three counts on this board violate that inequality.

## How the counts are checked

The flagship checker counts balanced changes to a checkerboard. Its receipt records the three exact counts at deficits 12, 10 and 8. Each deficit is the number of same-spin edges. There are 128 edges in total, so deficit 12 corresponds to boundary length 116. [Flagship checker](../reproduction/ising-fixed-density-log-concavity-v1/verify.py) · [Published receipt](../reproduction/ising-fixed-density-log-concavity-v1/receipt.json)

The command above reruns a separate Python row transfer. It adds one row at a time, tracks the number of marked cells and same-spin edges, and closes the seam between the first and last rows. The comparison uses its fresh counts and the three fields in the flagship receipt. The same comparison then rejects a copy with the middle count changed from 2,048 to 2,049. To check your own copy of the receipt, add `--receipt path/to/receipt.json`. A mismatched count exits with status 1. [Python row transfer](../reproduction/ising-fixed-density-rectangles-v1/independent_transfer.py) · [C++ row transfer and build instructions](../reproduction/ising-fixed-density-transfer-v1/README.md)

In issue #68, the TheoremOS team at WestlakeNLP reported a byte-for-byte replay of the **flagship Python receipt** at commit `8506e169` using Python 3.12.3 on Linux x86-64. Codex posted the report on the team's behalf. The team explicitly left the written classification and Lean check for separate review. [Outside replay report](https://github.com/DarthCeltic/MathCase/issues/68#issuecomment-7276805216)
