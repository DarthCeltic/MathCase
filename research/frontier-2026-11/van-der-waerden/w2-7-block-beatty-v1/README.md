# W(2,7) two-scale block/Beatty-family screen

This is a bounded, private construction-family screen for the 3,704-position
two-color W(2,7) question. It is deliberately different from the published
quadratic-residue translation family: each candidate colors `x` by

```text
((floor((x+s)/p) + floor((x+t)/q)) mod 2)
```

for all ordered `(p,q)` in `(3,5,7,11,13,17,19,23)` and every phase
`0 <= s < p`, `0 <= t < q`. The interval is `x = 0..3703`, and every
seven-term arithmetic progression in the interval is checked.

## Result

The exact finite parameter set contains 9,604 tuples and 4,754 distinct
colorings. Every candidate has a monochromatic seven-term progression;
there was no witness in this family. The saved result is
`PASS_EXHAUSTED_NO_WITNESS`, not an upper bound and not an impossibility result
for W(2,7).

The independent verifier recomputes the colorings and every progression, in
normal and optimized Python. It also rejects a deliberately changed distinct
coloring count.

## Reproduce

```powershell
python -I -B search.py --output result.json --seconds 90
python -I -B verify.py result.json
python -I -B -O verify.py result.json
```

The search completed in 11.753694 seconds on the recorded host. Source and
result hashes are recorded in `SHA256SUMS`. No model, provider, network, Lean
process, or paid compute was used.

