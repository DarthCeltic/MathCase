# Six-mark census on 251 order-28 cubic graphs

This packet publishes a derived table, not the upstream graph archive. It
counts the edges crossing from every six-vertex subset to its complement in
each of the **251** order-28 cubic graph6 rows at
[Klas Markström's archive](http://abel.math.umu.se/~klasm/Data/cubicavoidcycle/cubic_no4_8_n28.g6).
The pinned input has SHA-256
`b161afb05e68fa083ed2e5c3b66b562f019a7bf56a03dfec79b9259971983e13`.
Please retrieve it from the original host under its stated terms; it is not
redistributed here.

The derived table covers all `251 * binom(28,6) = 94,561,740` graph/subset
pairs. Exactly **32** rows have a positive adjacent-bin margin, all at cut
size 6; each has one positive triple. The largest is one-based row 41 with
margin 14,684. This is a finite census for the named archive, not a theorem
about all cubic graphs, all order-28 graphs, or a priority claim.

## Replay

The checker uses NumPy for the independent vectorized pair enumeration. From
the repository root, with Python 3.10+ and NumPy available:

```text
python -I -B reproduction/ising-cubic-k6-n28-census-v1/verify.py --expect reproduction/ising-cubic-k6-n28-census-v1/result.json
```

That command fetches the pinned graph6 input, checks its hash and cubic rows,
recomputes every six-subset histogram and margin, and compares the result to
the committed summary. To use an already downloaded input without changing the
claim, pass `--graph PATH`; the same hash is required:

```text
python -I -B reproduction/ising-cubic-k6-n28-census-v1/verify.py --graph PATH_TO_cubic_no4_8_n28.g6 --expect reproduction/ising-cubic-k6-n28-census-v1/result.json
```

The derived table is pinned at
`5a8cadee6111758a784297a748d2fce526123713453f4d1d022a2e9363d6b56f`. A
deliberately changed table row must fail before enumeration with a table-hash
error. The independent audit implementation and original producer remain
preserved in the owner-local evidence record; this public checker is the
portable replay.

Credit: the graph input and its archive belong to Klas Markström and the
archive authors. MathCase publishes only the derived six-mark counts and the
replay code. The earlier four-/five-mark archive study and its attribution are
in the parent package.
