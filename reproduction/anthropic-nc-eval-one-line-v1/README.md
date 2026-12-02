# Replaying Anthropic’s polynomial evaluation lemma

Choose a point **u** and draw the line from the origin to **u**. At parameter **1** you arrive at **u**, so evaluating a polynomial along that line gives the same value as evaluating it at **u**. At parameter **0**, you are at the origin. For the polynomial *p(x) = x* and point *u = 1*, the two values are 0 and 1.

**Lean accepted the original statement and rejected the same proof after changing 1 to 0.** The unchanged upstream module, the separately written target and the changed target had exit codes **0 / 0 / 1**. The MathCase visitor checker independently invoked Lean on both board packets and returned **target_accepted / target_rejected**. A new browser can open either packet from **Open a saved claim** on the [MathCase board](https://darthceltic.github.io/mathcase/visitor/).

| Evaluation point | Board packet | MathCase receipt |
|---|---|---|
| 1 | [Accepted example](cases/eval-1.mathcase.json) | [Read the accepted receipt](evidence/eval-1.receipt.json) |
| 0 | [Changed example](cases/eval-0.mathcase.json) | [Read the rejection](evidence/eval-0.receipt.json) |

Anthropic supplied the theorem and proof, `Nc.eval_one_line`, from its `vp-vnp` project. MathCase supplied the exact-target comparison, the changed-target control, the board packaging and the replay. The scope is this one lemma. The source in both JSON packets is byte-identical to the pinned upstream Lean file. The upstream license and notice accompany it. [Original declaration](https://github.com/anthropics/formal-math/blob/11b6c7e3c927df2658f513b6b68ea7f8929c62c5/vp-vnp/Nc/LowDegree.lean#L43) · [Upstream license](UPSTREAM-LICENSE) · [Upstream notice](UPSTREAM-NOTICE)

## Check the recorded evidence

From this package directory in a MathCase checkout, use Python 3. The command verifies file hashes, binds the MathCase receipts to the two case packets, checks both verdicts and the axiom list, and checks the one-number difference. A successful run prints `PASS_SAVED_EXTERNAL_LEAN_REPLAY_RECORD`.

```sh
python -I -B verify_record.py
```

Lean 4.33.1 reported `propext`, `Classical.choice` and `Quot.sound` for both the published declaration and the independently typed positive wrapper. The negative visitor run also printed `sorryAx` while recovering from the type error. Its process exited 1 and its receipt says `target_rejected`. [Axiom report](evidence/axioms.txt) · [Changed-target diagnostic](evidence/changed-target.txt) · [Lean run and dependency revisions](evidence/lean-run.json)

## Run Lean yourself

You need Python 3, Git, elan and space for the pinned Mathlib cache. From this package directory, the following POSIX shell commands clone the upstream project into a temporary directory and prepare its dependencies.

```sh
PACKAGE="$(pwd)"
cd "$(mktemp -d)"
git clone https://github.com/anthropics/formal-math.git
cd formal-math
git checkout --detach 11b6c7e3c927df2658f513b6b68ea7f8929c62c5
cd vp-vnp
lake exe cache get
python3 "$PACKAGE/replay.py" --repo .. --packages .lake/packages \
  --lean "$(elan which lean)" --out ../replay-output
```

The runner reads the original Git blob, checks its SHA-256 and all nine package revisions, compiles the unchanged module and runs [Exact.lean](Exact.lean) and [Changed.lean](Changed.lean) in separate Lean processes. The field and the variable type range over independent universes. The only proof term in either target check is the upstream declaration itself. The runner prints `PASS_UPSTREAM_MODULE_EXACT_TARGET_AND_CHANGED_TARGET_REJECTION` when all checks succeed. Give each run a new output directory. In PowerShell use `python` and `--lean (elan which lean)`.

To produce new **MathCase visitor receipts**, stay in the prepared `vp-vnp` directory and run the public checker once for each packet. The commands use the checker from the same MathCase checkout as this package. The expected process exits are 0 and 1.

```sh
python3 "$PACKAGE/../../scripts/check_visitor_case.py" --lake-project . \
  --case-packet "$PACKAGE/cases/eval-1.mathcase.json" --receipt ../visitor-1.json
python3 "$PACKAGE/../../scripts/check_visitor_case.py" --lake-project . \
  --case-packet "$PACKAGE/cases/eval-0.mathcase.json" --receipt ../visitor-0.json
```

The recorded Windows run used the prebuilt dependencies at Mathlib commit `0df444a360eaa60ab8c11dca51a86af692955474` and the other eight upstream lockfile revisions. Earlier attempts timed out at 360 and 600 seconds before the upstream module finished. With more time the module compiled in 908.367 seconds. The positive and negative wrappers took 19.910 and 20.643 seconds. The visitor checker ran with the matching package directories in `LEAN_PATH`, on a warm cache, and took about 20 seconds per case. Its [pinned implementation](https://github.com/DarthCeltic/MathCase/blob/c0100eeb9baaf6f90b6da9509bb84e1e7597b160/scripts/check_visitor_case.py) has a 120-second compiler timeout. The measurements describe this author-run machine. A third-party replay and human review of the English statement are welcome.
