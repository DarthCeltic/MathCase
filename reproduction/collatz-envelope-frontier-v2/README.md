# Collatz envelope frontier through 128 steps

This extends the public `J <= 64` arithmetic control without changing its
claim. For each `1 <= J <= 128`, it recomputes the exact strict endpoint
threshold for the largest envelope-compatible odd count and the cumulative
binomial residue count.

## Result

- rows checked: `128`
- direct boundary checks: `26,344`
- monotonicity checks: `15,432`
- status: `PASS_EXACT_FINITE_FRONTIER`
- damaged count and damaged boundary controls: rejected

The public density milestones are unchanged: 90% first occurs at `J=21`, 95%
at `J=35`, and 98% at `J=59`.  The newly added rows extend the exact arithmetic
audit through `J=128`; they do not assert a low-start residue theorem beyond
what is checked in each row.

```text
python -B check_frontier.py --max-steps 128 --output receipt.json
python -B verify_frontier.py receipt.json --output verification.json
python -B -O verify_frontier.py receipt.json --output verification-o.json
```

This is finite integer arithmetic only.  It is not a Lean run, a convergence
proof, an M0-reviewed theorem, or a novelty claim.
