# Periodic 9×3 Ising joint histogram

This is an exact finite check for one periodic 9×3 square-lattice torus. It enumerates all `2^27 = 134,217,728` labeled spin assignments in Gray-code order and independently computes the same joint histogram with a closed walk through the eight possible three-spin column states. A transfer calculation with all vertical bonds removed is a deliberate damaged control and must disagree.

The run also reports fixed-up-spin log-concavity failures using the same convention as the neighboring finite packages: leading/trailing zero bins are trimmed, interior zero bins remain, and naturally spaced even broken-bond bins are tested.

## Reproduce

From a MathCase checkout:

```powershell
python -B reproduction/ising-width9-joint-density-v1/check_width9x3.py --max-seconds 180 --output <fresh-output>\receipt.json
```

The wrapper reuses the reviewed direct and transfer implementations with the width changed to nine; the receipt records both source hashes. No Lean proof, thermodynamic-limit claim, or novelty claim is made.
