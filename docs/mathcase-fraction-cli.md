# Check a unit-fraction identity offline

Run these commands from a [MathCase checkout](https://github.com/DarthCeltic/MathCase) with Python 3.11 or later. The CLI and Python API use the standard library.

```sh
python -B -m mathcase.connect.fraction_cli check 157 40 2094 6575160 --receipt fraction-157.receipt.json
python -B -m mathcase.connect.fraction_cli verify fraction-157.receipt.json
```

Both commands print one JSON line with the same result fields as [the MCP checker](mathcase-mcp-fractions.md). The worked example returns `IDENTITY_VERIFIED` and compares `2202941606400` with `2202941606400`. Open `data.board_url` or import the saved JSON using **Open a fraction receipt** on [Your board](https://darthceltic.github.io/mathcase/visitor/). The `--receipt` flag saves the same receipt shape that the board downloads and requires a new filename. You can also replay the [bundled example receipt](../examples/fraction-identity/fraction-157.receipt.json).

Use a target denominator `n >= 2` and three distinct positive denominators. Pass each as a decimal string of 1 to 80 digits without a leading zero. The checker orders the denominators and compares `4*x*y*z` with `n*(x*y + x*z + y*z)` using integers. Each receipt records the result for one supplied equality. When you replay it, the verifier recomputes the verdict and its SHA-256 fingerprint.

| Exit | `check` | `verify` |
| --- | --- | --- |
| 0 | The supplied identity is true. | The saved receipt matches the fresh result, which may be true or false. |
| 1 | The supplied identity is false. | |
| 2 | Invalid input or a receipt write failed. | Invalid, unreadable, or mismatched receipt. |

Change the last denominator to `6575161` to get a fresh `IDENTITY_FALSE` result. Change the verdict in a copy of a saved receipt and `verify` exits 2 with `FRACTION_RECEIPT_MISMATCH`. Use `--help` for the command syntax.

## Python and Jupyter

```python
from mathcase.connect.fractions import check_fraction
from mathcase.connect.fraction_receipt import verify_fraction_receipt

result = check_fraction("157", ["40", "2094", "6575160"])
replayed = verify_fraction_receipt(result["data"]["receipt"])
print(replayed["data"]["verdict"])
```

Open [the example notebook](../examples/fraction-identity/check_fraction.ipynb) in a Python 3.11+ Jupyter kernel from within the checkout. Run all cells to check the editable example, open its board link, replay the bundled receipt, and see the false-identity and damaged-receipt controls.
