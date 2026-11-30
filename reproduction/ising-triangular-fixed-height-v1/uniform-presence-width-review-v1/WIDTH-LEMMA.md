# Uniform-column width lemma (review candidate)

Fix `h >= 3` and even `C`.  Columns are h-bit masks; `0` and `F` denote
the all-unmarked and all-marked masks, and `S` is the cyclic row shift.
The edge cost of a transition is

```
w(a,b) = H(a,S(a)) + H(a,b) + H(a,S(b)).
```

The following argument is the proposed extension of the baseline range.
It is written for review, not asserted as independently accepted
mathematics.

## Uniform presence

Assume there is no full column; complementation handles the case with no
empty column.  If every column is mixed, the vertical contribution is at
least `2C`.  For consecutive masks, horizontal plus diagonal cost is at
least `H(b,S(b))`; summing gives total cut at least `4C`, which exceeds
`4h+8` once `C >= h+3`.

Otherwise anchor an empty column at column zero and let `m` be the number
of nonempty columns.  For `C >= h+5`, occupancy variation gives vertical
cut at least `2m` and horizontal-plus-diagonal cut at least `4K`, where
`K` is the largest occupancy.  Hence a cut at most `4h+8` implies
`m+2K <= 2h+4`, while half filling gives `hC <= (h+2)^2`, a
contradiction for `h >= 5` in this range.

At the two boundary widths, let `a` be the number of occupied horizontal
row cycles and `b` the number of occupied diagonal cycles after cutting
at the empty column.  Every occupied path has two boundary crossings, so
`m+a+b <= A = 2h+4`.  Put `k=min(a,b)` and `d=C-1-h`, which is 2 or 3
at the first even width.  The first occurrence of each column residue
contributes at most `ab` marks; the remaining `d` columns contribute at
most `dk`.  Therefore, with `x=(a+b)/2`,

```
M <= min(m*k, ab+d*k)
  <= min(x*(A-2*x), x*x+d*x)
  <= (A-d)*(A+2*d)/9.
```

For even `h` at `C=h+4`, the half-fill exceeds this bound when
`h^2-8h-20 > 0`; for odd `h` at `C=h+3`, it does so when
`h^2-13h-32 > 0`.  The remaining odd heights 13 and 15 are bounded by
the two elementary `k` inequalities in the accompanying arithmetic
receipt.  Heights 3 and 5 use exact minimum-cut DP; h=4,6..11 use the
projection bound.  The checked rows and commands are in `check_boundary.py`
and `small_boundary.py`.

The independent finite controls support the boundary statement for
h=3..11.  The symbolic part is the written argument above and remains
open to human proof review.

## Sharpness

At the preceding even width, the premise really can fail:

* for even `h`, `C=h+2`, use one contiguous half of the rows in every
  column.  The cut is `4C=4h+8`, and every column is mixed;
* for odd `h`, `C=h+1`, use `(h-1)/2` consecutive marked rows in the
  first `C/2` columns and append one adjacent row in the remaining
  columns.  The cut is `4C+2=4h+6`, again with no uniform column.

The finite h=3,4,5 rows in `FIRST-AND-PRECEDING.md` independently expose
the same boundary behavior.
