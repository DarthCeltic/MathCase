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

## Agreement

Every commit in a pull request from outside the project carries a
`Signed-off-by: Your Name <you@example.org>` line, added with `git commit -s`.
The line certifies the [Developer Certificate of Origin](DCO), version 1.1: you
wrote the change or have the right to submit it under the license of the files
it touches. The name and address must be the ones the commit is authored with.
A check on every pull request fails with the exact fix when a line is missing:
`git commit -s --amend` for the last commit, or `git rebase --signoff <base>` for
several, then `git push --force-with-lease`.

Contributions of code and documentation come in under Apache-2.0, as
[NOTICE](NOTICE) states. Text you submit through the two issue forms (a
mathematical review, or a problem of your own) is offered under CC BY 4.0 so
that it can be published with attribution to you; the required checkbox on
those forms records that.

Write each commit subject as one short imperative sentence that says what changed, for
example "Find Ramsey records without losing or substituting parameters"; the body
says why.

Merge commits need a sign-off too, because a merge can carry any tree. Use
`git merge --signoff`, or rebase instead of merging. GitHub's "Update branch"
button makes a merge commit without a sign-off, so it fails the check; update
the branch from the command line instead.

The check reads at most 250 commits. A pull request with more than that fails
with a request to split it.

## Open review requests

- [Issue #1](https://github.com/DarthCeltic/MathCase/issues/1) asks for a check of a bounded Collatz residual sample.
- [Issue #68](https://github.com/DarthCeltic/MathCase/issues/68) collects fixed-density Ising replays. [LikC1606 reported a matching Linux replay](https://github.com/DarthCeltic/MathCase/issues/68#issuecomment-7276805216). Specialist review of the written result remains open.
- [Issue #69](https://github.com/DarthCeltic/MathCase/issues/69) asks reviewers to verify the scope of the D5 configuration, antipodal linear-programming and Hadamard arithmetic checks. The global kissing-number and Hadamard existence questions remain open in those packets.

## Five-minute independent finite replay

For a quick, provider-free review, use the fixed-density Ising package. Pin the
source before running it; the current tested public pin is
`52f07c44dba2312b5573a7e95c70853e4800adcd`.

```powershell
git -c core.autocrlf=false clone https://github.com/DarthCeltic/MathCase.git
cd MathCase
git checkout 52f07c44dba2312b5573a7e95c70853e4800adcd
cd reproduction/ising-fixed-density-log-concavity-v1
python -I -B verify.py --verify receipt.json
python -I -B -O verify.py --verify receipt.json
```

Both runs should exit 0 with `PASS_EXACT_FINITE_CHECKS`. To test the
fail-closed path, copy `receipt.json`, change the recorded 8×8 `B10` value
from `2048` to `2049`, and verify the copy; it should exit nonzero with an
exact recomputation mismatch. Please report your platform, Python version,
commands, exit codes, elapsed time, receipt hash, and any mismatch in an issue.
This is an author-provided finite computation, not a proof of a general Ising
theorem; a second run inside MathCase does not count as outside reproduction.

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

The [citation record](CITATION.cff) credits Ryan J. Gurganious. The
[license](LICENSE) and [notice](NOTICE) cover reuse of the repository materials.

## Run the complete release gate

From a clean checkout, run `uv run --no-project --with-requirements requirements-mcp.txt python -I -B scripts/check_all.py`. It runs both
Python modes, Go tests and vet, the generated registry and package checks, the
two-engine connector walk, and the UTF-8, mojibake, line-ending and shallow
clone guards. Add `--site-root PATH` to include the companion Pages checkout.
