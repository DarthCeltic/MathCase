# Periodic 8×3 Ising joint histogram

This is an exact finite check for one periodic 8×3 square-lattice torus. It enumerates all `2^24 = 16,777,216` labeled spin assignments in Gray-code order and independently computes the same joint histogram with a closed walk through the eight possible three-spin column states. A transfer calculation with all vertical bonds removed is a deliberate damaged control and must disagree.

The run also reports fixed-up-spin log-concavity failures using the same convention as the width-five through width-seven packages: leading/trailing zero bins are trimmed, interior zero bins remain, and only the naturally spaced even broken-bond bins are tested.

## Reproduce

From a MathCase checkout:

```powershell
python -B reproduction/ising-width8-joint-density-v1/check_width8x3.py --max-seconds 180 --output <fresh-output>\receipt.json
```

The wrapper reuses the reviewed width-seven checker’s direct and transfer implementations with the width changed to eight; the receipt records both source hashes. No Lean proof, thermodynamic-limit claim, or novelty claim is made.
