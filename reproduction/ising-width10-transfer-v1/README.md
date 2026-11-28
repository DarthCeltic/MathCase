# Periodic 10×3 Ising transfer check

This package computes the exact energy-and-up-spin histogram for the
zero-field Ising model on a periodic 10×3 square lattice. It uses a closed
walk over the eight possible three-spin columns, so it counts all
`2^30 = 1,073,741,824` assignments implicitly rather than enumerating them
one by one.

The run on 2026-11-28 produced:

- histogram total `1,073,741,824`;
- an independent second implementation produced the identical histogram;
- omitting vertical bonds was rejected by the histogram comparison;
- fixed-up-spin log-concavity failed for up-spin counts 4 through 26;
- runtime 0.087606 seconds for the primary transfer implementation.

The profile statement is finite and exact for this 10×3 periodic grid. It is
not a thermodynamic-limit result, a phase-transition claim, or a novelty
claim. The positive failure rows are counterexamples to a blanket
log-concavity conjecture for these fixed-up-spin profiles.

## Reproduce

```powershell
python -B check_width10x3.py --output PATH_TO_OUTPUT\receipt.json
```

The output records the histogram digest, all fixed-up-spin profiles, the
damaged-control result, tool version, and source hash. A separate independent
implementation used the same eight-state transfer recurrence with a distinct
state-table layout and matched the histogram exactly; its compact histogram
digest was `a0f39ed0c81a3dd20734b20416854be698451d4a37821bd592eb828236898cd`.
