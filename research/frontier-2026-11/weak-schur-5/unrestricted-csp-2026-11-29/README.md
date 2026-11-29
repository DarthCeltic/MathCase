# Weak Schur(5): unrestricted 208-coloring CSP search

This is a separate bounded search from the two published 207 colorings.  It
does **not** fix any old prefix: every position from 1 through 208 was free,
and the existing verifier's propagation/search was allowed to choose all five
colors.  The search was run once for each pinned seed as an ordering hint and
not as a restriction on the admissible colorings.

Both runs reached the exact 200,000-node cap without finding a coloring:

| seed | status | nodes | most fixed after propagation |
| --- | --- | ---: | ---: |
| Rowley | `UNKNOWN_NODE_LIMIT` | 200,000 | 113 |
| Vicenzi | `UNKNOWN_NODE_LIMIT` | 200,000 | 110 |

`UNKNOWN_NODE_LIMIT` means that this bounded search did not finish.  It is not
a proof that a 208-coloring does not exist, and it does not change the known
207 lower bound.  The two positive controls still found valid 207 completions
from a 96-number prefix (60 and 30 nodes respectively).  The deliberate
1,2,3 corruption was detected with eight conflicts, while the repeated-addend
case 1+1=2 remains allowed.

## Replay

From the repository root, use the existing standard-library search and write
the output to a new file (so the archived result is not overwritten):

```text
python -B research/frontier-2026-11/weak-schur-5/verify_weak_schur.py \
  --input-cache /path/to/ws-inputs \
  --output /tmp/ws5-unrestricted.json --prefixes 0 --nodes 200000
```

The two input URLs and their SHA-256 pins are in `verify_weak_schur.py`.
`verify_result.py` independently checks the archived receipt's schema, both
source pins, the no-prefix status and node cap, the positive controls, and the
negative controls.  That checker validates the recorded evidence; it does not
turn a bounded `UNKNOWN` into an impossibility proof.

Run record: the captured Windows output bytes have SHA-256
`66eb05cfccb4440002b02f0bf227d9a0b830f30c01c715a1e9261bfe4e2b2798`
(CRLF). The committed Git file is LF-normalized and has SHA-256
`9792269ef34afe91358e8bb4746a79ea2887b7ad1456459c05cfce3b00bf3bfc`.
Search source: `../verify_weak_schur.py` (SHA-256
`8a5383ac1985c95796328009585e7ecc2f474943fe327368ffe094f0a107c538`).

## Neutral-order follow-up

To test search-order sensitivity, `neutral_search.py` repeats the no-prefix
problem with ascending color choices and no published-seed preference. A
500,000-node run also ended `UNKNOWN_NODE_LIMIT` after 12.661470 seconds; its
largest propagated fixed set had 141 positions. This is another bounded
UNKNOWN, not a global negative result. `verify_neutral.py` checks the archived
record. The neutral run and source are included so the branch-order change is
replayable rather than inferred from the first search.
