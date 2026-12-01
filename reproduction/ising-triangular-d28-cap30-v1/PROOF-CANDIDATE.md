# D28 transition: CAP=30 proof candidate for the 4 x C torus

Status: public proof candidate.  The arithmetic and the two implementations
below are checked; outside proof review, literature priority, and any broader
theorem claim remain open.

## Question and convention

Use the labeled undirected triangular torus with vertices
`(r,c) in Z/4 x Z/C`, and edges to `(r,c+1)`, `(r+1,c)`, and
`(r+1,c+1)`, with indices reduced modulo the indicated dimensions.  Mark
exactly `2C` vertices.  Let `B_d(C)` be the number of labeled boards with
`d` crossing edges and define

```
D28(C) = B26(C) * B30(C) - B28(C)^2.
```

The positive sign is the adjacent-bin log-concavity failure (a dip at cut
28).  The direct physical transfer has the exact C=66 row
`(B26,B28,B30,B32) = (734976,3692304,18471552,127468704)` and
`D28(66) = -56961425664`.

## CAP=30 closure argument

Encode a column by a 4-bit mask, with `0` and `15` the empty and full masks.
For consecutive masks `a,b`, the three edge families contribute

```
w(a,b) = H(a,S(a)) + H(a,b) + H(a,S(b)),
```

where `S` is the cyclic row shift.  A mixed mask has vertical cost at least
2, and every outgoing transition from a mixed mask has weight at least 4.

1. If every column is mixed, the cut is at least `4C`, so no all-mixed board
   reaches cut 30 once `C >= 8`.
2. Suppose one uniform type is absent.  If the other uniform type is also
   absent we are in case 1.  Otherwise there is at least one empty-to-mixed
   transition, contributing at least 2 in addition to the `4m` from `m`
   mixed outgoing transitions.  Half filling and the missing full mask give
   `m >= ceil(2C/3)`.  Thus the cut is at least

   ```
   4*ceil(2C/3) + 2.
   ```

   This is strictly above 30 for `C >= 12`.  At `C=10` equality is the only
   remaining possibility; the exact labeled transfer in the receipt finds no
   one-uniform or all-mixed board at cuts 26, 28, or 30.  At `C=8` there are
   256 boards with only an empty column and 256 with only a full column at
   cut 30; this is the explicit endpoint exception and is why the claimed
   formula starts at `C >= 10`.  In particular the full C=8 count is
   `B30(8)=124992+256+256=125504`, rather than the cubic's `124992`.
3. With both uniform types present, collapse uniform runs to one anchor each.
   Opposite-type gaps cost at least `8+2p` for `p` mixed columns, and a
   nonempty equal-type gap costs at least `2+4p`, hence at least 6.  Four
   opposite gaps already cost at least 32.  Two opposite gaps plus three
   equal gaps cost at least `16+18=34`.  Therefore a cut-30 template has at
   most four anchors.  Its opposite gaps have `p <= 11`; the independent
   profile enumerator uses a 14-column frontier and checks that no frontier
   state can close beyond it.

The compressed enumeration has 56 aggregate templates at CAP=30, with 6,
16, and 23 keys at cuts 26, 28, and 30.  No cut-30 key has five anchors.
For every such template, the empty/full run composition is valid from the
following even widths onward: 8 (cut 26), 8 (cut 28), and 10 (cut 30).
The factor `C/z` counts the choice of the labeled start of the empty runs;
the two binomial factors distribute the remaining empty and full columns.
This gives a polynomial in `C` for each template.  Since every cut-30 term
has at most four anchors, its degree is at most three.  Exact expansion and
the four-point polynomial identity give, for every even `C >= 10`,

```
B26(C) = 160 C^2 + 576 C,
B28(C) = 4 C^3 + 576 C^2 + 504 C,
B30(C) = 32 C^3 + 2188 C^2 - 3928 C.
```

The CAP=30 receipt expands all three formulas for even `C=10..100`; the
proof of equality beyond the checked range is the finite template/polynomial
argument above, not a numerical fit.

## Sign certificate

Substitution gives

```
D28(C) = -16 C^2 Q(C)
Q(C) = C^4 - 32 C^3 - 2044 C^2 - 3200 C + 157284.
```

The exact derivative checks used in the sign certificate are
`Q'(10)=-49680`, `Q'(28)=-105120`, `Q'(64)=390528`,
`Q''(28)=-56`, and `Q''(29)=436`.  Hence `Q` decreases to its unique
minimum before increasing on the relevant tail; `Q(10)=-101116` and
`Q(64)=-31132`.  With `C=66+x`,

```
Q(66+x) = 817284 + 458800 x + 17756 x^2 + 232 x^3 + x^4 > 0
```

for every `x >= 0`.  Therefore the candidate formulas predict
`D28(C)>0` for even `10 <= C <= 64` and `D28(C)<0` for every even `C >= 66`.
The sign statement is conditional on the all-width CAP=30 template argument;
the exact transfer confirms the boundary row at C=66 and the finite public
sweep confirms C=46..64.

## Reproduction

From this directory, with Python 3.10+ and no network:

```text
python -I -B audit_cap30_complete.py
python -I -B -O audit_cap30_complete.py
python -I -B verify_cap30.py --verify receipt.json
python -I -B -O verify_cap30.py --verify receipt.json
python -I -B verify_cap30.py --verify damaged-receipt.json   # must exit 1
python -I -B -O verify_cap30.py --verify damaged-receipt.json # must exit 1
```

The normal and optimized JSON outputs are byte-identical.  The source and
receipt hashes in this package are:

* `audit_cap30_complete.py`: `FC4B48782C2E24F1920B0711FAD3B540F07BCD83793F9EA96B6844D6CF0BAAE0`;
* `verify_cap30.py`: `73CC4B5EA960ECF893CA0D6980CA12FFE6BD22BD0E0609B2E37A793010C60F87`;
* committed authentic receipt (Git LF bytes): `0AB0882A53C2BAC8FBD32BB39BAC8F4A5A341A129C2AB6E6DE0B00F4109DC2C8`;
* committed damaged receipt (Git LF bytes): `FBBD0F85A107E671DD69BE375C0273D803B29DA075F553C663E9E6FDB2F32D3C`.

## Review checklist

An outside specialist should challenge: (i) the lower bounds on opposite and
equal gaps, (ii) the `C/z` labeling bijection when several uniform runs are
present, (iii) the proof that the 14-column profile frontier is complete,
and (iv) the one-uniform equality exclusion at C=10.  The C=8 exception,
the C=10 transfer, the compressed templates, the damaged receipt, and the
C=66 physical boundary are retained as separate evidence rather than folded
into a stronger claim.
