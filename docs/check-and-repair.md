# Check a claim, change it, and find the limit

Start with the first pair in a connected MCP client. The Python commands below use a source checkout. Run them from the repository root with Python 3.11 or later. The last exercise also needs Lean.

## When does a modular test settle an integer equation?

Ask the client to call `mathcase_check_case` with this input.

```json
{"case_id":"diagonal-quadratic-modular-descent","inputs":{"coefficients":[-4,5,-2],"prime":5}}
```

The equation is −4x² + 5y² − 2z² = 0. The checker examines 25³ = 15,625 triples of residues modulo 25. Every solution has all three coordinates divisible by 5. If a nonzero integer solution existed, dividing each coordinate by 5 would give a smaller one. Repeating that descent is impossible. The result is `ONLY_ZERO_INTEGER_SOLUTION`.

Change the coefficients and keep the prime fixed.

```json
{"case_id":"diagonal-quadratic-modular-descent","inputs":{"coefficients":[1,1,-1],"prime":5}}
```

The triple (0, 1, 1) survives. The test returns `INCONCLUSIVE_MODULUS`. In this example substitution also gives an integer solution. In general a surviving residue need not lift to one. Inspect the [checker](../mathcase/connect/modular_descent.py) and compare the two receipts.

## Can a finite graph give a rigorous lower bound?

```sh
python -IB scripts/run_public_case.py ramsey66
```

On the graph of quadratic residues modulo 101, the search finds 2,525 edges, no six-clique and no independent set of six. Coloring edges of the complete graph by membership in that graph proves the known bound R(6,6) ≥ 102. The search does not give the exact Ramsey number. See the [certificate and independent checker](../reproduction/ramsey-r66-paley101-v1/README.md).

## Can you detect an altered count?

```sh
python -IB scripts/check_ising_8x8.py
python -IB scripts/run_public_case.py ising-fixed-density-python
```

On an 8 × 8 torus with 32 marked cells, the first command independently counts 37,504, 2,048 and 1,920 arrangements at boundary lengths 116, 118 and 120. It then checks that substituting 2,049 for 2,048 fails. The second command replays the broader [finite Python checks](../reproduction/ising-fixed-density-log-concavity-v1/README.md). These results concern the specified finite cases. See the [transfer calculation](ising-8x8-replay.md) and [outside replay](https://github.com/DarthCeltic/MathCase/issues/68#issuecomment-7276805216).

## What if a premise disappears?

The proof of irrationality of √2 uses a lemma about prime divisors of squares. Suppose you replace “p is prime” with “p is positive.” Before reading on, find a positive p and n for which p divides n² but p does not divide n. Which statement would the descent actually need?

<details>
<summary>Reveal the correction</summary>

Choose p = 4 and n = 2. The weakened statement fails. The descent only needs the case p = 2, which follows by considering the parity of n. Try another counterexample with p greater than 4.

The example below reads the archived [source evidence](../proofs/first-rung/evidence/prime-sqrt2-model-reuse-r2/) and models the edit in an isolated temporary index. It suspends five uses and leaves the independent cancellation lemma intact. Restoring the original wording alone cannot restore proof credit.

</details>

Install Lean 4.35.0 for this optional exercise. Replace LEAN with its executable path and SCRATCH with an existing temporary directory.

```sh
python -IB examples/proof-navigation-repair/replay.py . LEAN SCRATCH
```

Read [the narrower proof](../examples/proof-navigation-repair/Repair.lean). It checks the counterexample, the parity lemma, two downstream natural-number results and independent cancellation using Std. The [full rational and real proof](../reproduction/prime-sqrt2-source-replay-v1/README.md) has a separate replay with Mathlib 4.33.1. The short exercise does not recompile that proof.

For a second exercise, use the [offline navigation example](../scripts/proof_navigation/README.md) to trace a source revision. The [supplemental citation notes](../reproduction/CITATION_SOURCE_NOTES.json) record exact locations and scope for seven cases. Run `python -IB scripts/check_citation_sources.py` with the project dependencies installed to check the source pins. This automated audit leaves the human review ledger unchanged.

To test the direction of a proof step, [generate four-step chains and counterexamples](../scripts/proof_navigation/README.md#try-a-longer-chain). The generator must decline each reversed premise. Lean then checks a witness showing why the reversed claim fails.
