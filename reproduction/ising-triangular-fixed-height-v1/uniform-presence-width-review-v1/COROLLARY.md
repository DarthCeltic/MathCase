# Run-template corollary (review candidate)

`BASELINE-PROOF.md` classifies the two-run and three-run templates once
both uniform column types are present.  The proposed narrower premise
therefore transfers its three formulas to every even `C >= h+3`, subject
to review of this short width bookkeeping.

For a two-run template with `p <= 4` mixed columns and `u` mixed marks,
balance makes `u/h` an integer.  If `p>0`, then
`1 <= u/h <= p-1`, and the uniform run lengths are

```
O = C/2 - u/h,       Z = C/2 - p + u/h.
```

For h>=4 and C>=h+3 these are positive.  The only exceptional case is
h=3,C=6: when p=4, balance forces u=6 and both uniform runs have length
one; p<=3 has the same conclusion directly.  Thus every valid template
has a unique empty-run start and contributes exactly C labeled boards.

At the upper target bin, the only three-run option is one cost-6 equal
gap paired with one excess-2 opposite gap.  The doubled uniform type has
`C/2-1` columns split into two positive runs, giving `C/2-2` ordered
splits.  The unique run start prevents a second labeling factor.  The
two complement cases supply the quadratic term `2h^2 C(C-4)`.

The finite h=3,C=6 direct enumeration is included because the older
generic lower bound `C/2-3 >= h-2` belongs only to the baseline range and
must not be silently reused at this narrower width.
