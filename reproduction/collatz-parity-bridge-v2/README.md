# Collatz actual-state bridge through J = 21

This version extends the finite actual-state bridge by one horizon. For every
`1 <= J <= 21`, it checks every residue `n < 2^J` by comparing the accelerated
shortcut implementation with ordinary iteration after the same number of odd
steps. It also checks the binomial parity-word histogram and the scaled upper
inequality.

## Recorded result

- producer: `PASS_FINITE_ACTUAL_STATE_BRIDGE`
- independent verifier: `PASS_INDEPENDENT_ACTUAL_STATE_RECOMPUTATION`
- rows: `21`
- total states: `4,194,302`
- damaged histogram controls: rejected
- normal and `python -B -O` independent verifier outputs are byte-identical

Run from the repository root with Python 3.10 or newer:

```text
python -B reproduction/collatz-parity-bridge-v2/check_bridge.py --max-steps 21 --output <new-output>/receipt.json
python -B reproduction/collatz-parity-bridge-v2/verify_bridge.py <new-output>/receipt.json --output <new-output>/verification.json
python -B -O reproduction/collatz-parity-bridge-v2/verify_bridge.py <new-output>/receipt.json --output <new-output>/verification-o.json
```

The output directory must be new because the verifier uses exclusive creation
for its receipt. The package is finite actual-state evidence only. It is not a
Lean attempt, a proof of eventual Collatz convergence, or a new Collatz bound.
