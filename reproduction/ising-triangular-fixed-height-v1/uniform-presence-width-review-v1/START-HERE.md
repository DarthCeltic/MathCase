# Start here: narrower-width review packet

This packet is a reproducible review of a proposed extension for the
half-filled triangular torus.  It is deliberately labeled a proof
candidate: the exact arithmetic and finite controls are checked, while
outside proof review and historical priority remain open.

## Question

On the labeled torus with vertices `(r,c)` in `Z/h x Z/C`, use the
right, down, and down-right edges.  Mark exactly `h*C/2` vertices and
let `B_d(C)` count boards with `d` crossing edges.  The baseline proof in
`BASELINE-PROOF.md` gives the three low-cut formulas for even `C >= 2h+2`.
This packet tests the proposed sharper premise and its sharpness:

* for every fixed `h >= 3`, does the same uniform-column/run argument
  start at every even `C >= h+3`?
* does the immediately preceding even width contain an all-mixed stripe,
  so that the premise cannot simply be lowered?

The answer supported here is “yes, as a scoped proof candidate,” not a
published theorem or a priority claim.

## Run it

From this directory, with Python 3.10+ and no network or credentials:

```
python -I -B redteam_h3.py
python -I -B -O redteam_h3.py
python -I -B redteam_transfer.py
python -I -B -O redteam_transfer.py
python -I -B check_boundary.py --verify boundary-receipt.json
python -I -B -O check_boundary.py --verify boundary-receipt.json
python -I -B small_boundary.py --verify small-boundary-receipt.json
python -I -B -O small_boundary.py --verify small-boundary-receipt.json
python -I -B small_boundary.py --verify small-boundary-damaged.json
```

The first eight authentic commands exit 0.  The final damaged receipt
must exit 1.  The two red-team output captures are included so a reviewer
can compare exact bytes; elapsed time is not part of the mathematical
result.

## What is checked

* `redteam_h3.py` directly enumerates all h=3,C=4 and h=3,C=6
  half-filled labeled boards with explicit three-direction edge counts.
* `redteam_transfer.py` independently replays the six first/preceding
  rows by a column dynamic program, including a check that all target-bin
  boards at (3,6), (4,8), and (5,8) contain both uniform column types.
* `check_boundary.py` checks the h=12..80 integer projection bounds and
  explicit preceding-width stripes used by the written argument.
* `small_boundary.py` checks the exact h=3 and h=5 boundary dynamic
  programs and the projection bounds for h=4,6..11.
* `first-and-preceding-physical.json` records the separately pinned
  physical-transfer rows.  Its producer source hash is stated in that
  receipt; the independent red-team rows are not derived from it.

## Read next

1. `WIDTH-LEMMA.md` — the narrower-width proof candidate and its exact
   assumptions.
2. `COROLLARY.md` — how the run templates transfer the premise to the
   three bins, including the h=3,C=6 edge case.
3. `FIRST-AND-PRECEDING.md` — finite sharpness rows and their scope.
4. `REVIEW.md` — independent checks, falsification checklist, hashes,
   and unresolved human-review questions.
5. `BASELINE-PROOF.md` — the earlier fixed-height proof and coefficient
   formulas.

The repository root supplies the Apache-2.0 license and `CITATION.cff`.
