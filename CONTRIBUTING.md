# Collaborate on MathCase

MathCase welcomes people who want to check a mathematical claim, reproduce a
calculation, formalize a proof in Lean, or improve how those results are taught.

For a first contribution, try the [fixed-density Ising checks](reproduction/ising-fixed-density-log-concavity-v1/README.md).
For a mathematical review, pick an exact statement or proof step and try to
break it. Equivalent results under different names are particularly welcome.
The [case catalog](reproduction/CASE_CATALOG.md) has starting points in Collatz,
Egyptian fractions, geometry, and graph coloring.

[Open a GitHub issue](https://github.com/DarthCeltic/MathCase/issues/new)
with the case, the commit you used, the command or proof step, and what you
observed. A public receipt or a small counterexample is welcome. If you want to
collaborate on a proof or a reproducibility report, describe the part you would
like to own in the issue. Proposed publication credit follows the contribution.

## Evidence for a Lean-backed release

Give each new public Lean-backed result its own replay command and Lean
receipt. Use the [Ising Lean receipt](reproduction/ising-fixed-density-log-concavity-v1/lean-receipt.json)
as a worked example. A public Lean receipt includes these details.

- The source revision and hashes, and the pinned compiler and dependency
  versions used for the run.
- The exact fully qualified Lean declarations and their raw `#print axioms`
  output.
- The replay commands, exit codes, and log hashes.
- The scope checked by Lean, including any assumptions. Link the finite
  calculations and written proof as their own evidence.

This follows [TheoremOS’s outside replay and feedback](https://github.com/DarthCeltic/MathCase/issues/68#issuecomment-7276805216).
A reviewer can report a software replay, check the written mathematics, or
investigate prior work. Record which of those they did.

The [citation record](CITATION.cff) credits Ryan (DarthCeltic). The
[license](LICENSE) and [notice](NOTICE) cover reuse of the repository materials.
