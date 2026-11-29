# Collatz actual-state parity bridge (finite control)

This package connects the abstract parity-envelope arithmetic to the actual
accelerated Collatz state machine on a finite, fully enumerated domain.

For every residue `0 <= n < 2^J` and every `1 <= J <= 20`, it checks:

1. the accelerated map (`n/2` for even inputs and `(3n+1)/2` for odd inputs);
2. the ordinary/accelerated bridge
   `ordinaryIter n (J + odd_count) = acceleratedIter n J`;
3. the exact scaled upper inequality
   `2^J (accelerated_value + 1) <= 3^h (n + 2^(J-h))`;
4. the complete binomial histogram of odd counts and the fact that every
   `2^J` parity word occurs.

## Recorded result

The sealed `receipt.json` checks all **2,097,150** residues across `J <= 20`.
The independent `verification.json` recomputes the state machine and all
histograms without importing the producer.  A deliberately changed histogram
is rejected.

## Reproduce

From the repository root, choose output paths that do not already exist:

```powershell
python -B reproduction/collatz-parity-bridge-v1/check_bridge.py `
  --max-steps 20 `
  --output $env:TEMP\collatz-parity-bridge.json
python -B reproduction/collatz-parity-bridge-v1/verify_bridge.py `
  $env:TEMP\collatz-parity-bridge.json `
  --output $env:TEMP\collatz-parity-bridge-verification.json
```

The scripts use only the Python standard library.  The committed receipt is a
reference run; the verifier binds its SHA-256 and checks the arithmetic again.

## Limits

This is a finite computation over residues, including `n=0` for the bridge
control.  It is not a Lean attempt, an M0 review, a proof of global Collatz
convergence, or a novelty claim.  The public 23/14, 24/15, 31/19, and 32/20
status labels remain unchanged.
