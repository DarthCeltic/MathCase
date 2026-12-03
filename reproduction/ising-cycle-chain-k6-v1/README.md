# Six-mark cycle-chain operator certificates

This packet records an exact, bounded result for one explicit family of
connected graphs: a path of `m` disjoint cycles of length `g`, with one bridge
between the distinguished root of each adjacent pair.  Exactly six vertices
are marked and `A_j` counts marked sets inducing `j` cycle/bridge edges.

For the triangle chain (`g=3`), the adjacent-bin margin
`A_1 A_3 - A_2^2` is first positive at `m=29`.  For the square chain
(`g=4`), the margin `A_2 A_4 - A_3^2` is first positive at `m=34`.
The packet contains the finite transfer operators, exact rational polynomial
certificates for the tails, direct-count controls, and normal/optimized
byte-identical receipts.  This is a result for these two graph families only;
it is not a theorem for arbitrary graphs, a classification of all cactus
graphs, or a priority claim.

## Replay

From the repository root, no network or third-party package is needed:

```text
python -I -B reproduction/ising-cycle-chain-k6-v1/verify_cycle_chain_k6_replay.py
```

The verifier checks the saved normal and optimized receipts, all operator
metadata and coefficients, direct six-mark counts for `m=2,...,6`, the first
positive thresholds, and the deliberate coefficient-damage rejection.  A
changed receipt is rejected with the same command by supplying alternate paths,
for example:

```text
python -I -B reproduction/ising-cycle-chain-k6-v1/verify_cycle_chain_k6_replay.py --receipt PATH_TO_CHANGED_RECEIPT
```

To regenerate the producer receipts and compare normal with optimized Python:

```text
python -I -B reproduction/ising-cycle-chain-k6-v1/run_cycle_chain_k6_replay.py
```

The producer is standard-library Python and emits the exact rational operator
certificate.  `receipt.json` and `receipt-optimized.json` are retained as the
original replay bytes; `replay-summary.json` binds their hashes and the
producer hash.

## Exact scope and credit

The operator dimension is 56 for triangles and 70 for squares.  The producer
checks five direct transfer points per family and 96 polynomial identities;
the independent verifier repeats direct counts and rejects a changed formula.
The graph convention, marked-set convention, and coefficients are all encoded
in the checked files.  The finite-difference/operator argument is a proof
candidate for these named families, not an external priority or novelty claim.

The construction and computation are MathCase work.  The broader Ising and
short-cycle context is credited in the parent fixed-cardinality and cubic
archive packages; readers should review those sources before making a
literature or priority claim.
