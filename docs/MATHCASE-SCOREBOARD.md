# MathCase plain-question scoreboard v1

This is the first release-safe baseline for the plain-language front door. It
is an exact local run, not a model benchmark. A checked row carries a
receipt and the scoreboard replays that receipt through the catalog.
Rows without an unambiguous translator are counted as useful declines rather
than guessed answers. The run makes no provider calls and spends no paid
credits.

Run it from a clean checkout:

```sh
python -B scripts/plain_question_scoreboard.py \
  --json scoreboard.json \
  --markdown scoreboard.md
```

The 30 frozen prompts are defined in
[`scripts/plain_question_scoreboard.py`](../scripts/plain_question_scoreboard.py).
The command writes one row per prompt, the exact case/receipt when checked,
the reason and next question when declined, elapsed time, and changed-input
control status.

The current local baseline is:

| Outcome | Rows |
|---|---:|
| Checked and right | 23 |
| Checked and wrong | 0 (over the 30 frozen prompts in this release) |
| Declined with a useful reason | 7 |
| Declined with no route | 0 |
| Changed-input controls passed | 23 / 23 checked rows |
| Provider calls / paid credits | 0 / 0 |

## Outside question set 01

The separately supplied outside set is reported beside this release table:
**set 01, 2026-12-05 — 50 right, 0 wrong, 25 declined**, scored before the
fixes that followed on commit `6683f2f8`. Its questions are not part of the
checked-in 30-prompt report, so this figure cannot be re-run from this repository,
and the set was later used diagnostically.

The next separately supplied outside set is also reported without changing the
frozen prompts: **set 02, 2026-12-05 — 64 right, 0 wrong, 33 declined** across
97 questions, scored before the fixes that followed on commit `0d861879`.
Set 02's questions are not in this repository either. Both sets were later used to guide fixes, so they are no longer unseen.

The 23 checked rows cover exact primality, combinations, fair-coin
probability, rational and finite-decimal arithmetic (including the false
`7 times 8 = 54` claim), percentages, exact miles-to-kilometres conversion,
gcd, factorial, powers, one quadratic and one linear rational equation,
factorization, an exact arithmetic mean, a circle-area result represented
exactly as a coefficient of pi, and bounded symbolic derivatives of finite
integer-coefficient polynomials. Universal
conjectures, geometry without typed coordinates, kit-yield questions missing
the loss assumption, square-root-of-two evidence, and recurring notation are
still declined with a clarification path. Every checked row has a changed
input control; an out-of-scope changed equation is counted as a safe decline.
This reaches 23/30 on the exact front door; the remaining seven are
retained as deliberate declines until their assumptions and checkers are ready.

## Why the seven declines are useful

These rows are deliberately not guessed. Each one names the missing piece that
would make a future route honest:

| Prompt shape | Why MathCase declines now | What would let MathCase check it |
| --- | --- | --- |
| Sum of two odd numbers | This is a universal symbolic theorem, not a finite numeric calculation. | A theorem-capable parity checker or a pinned Lean target with the odd-integer assumptions visible. |
| `x < 5`, `y < 3` implies `x + y < 8` | The current affine-integer checker requires typed finite bounds; the sentence asks about all integers. | Explicit bounds, or a separate all-integers proof route. |
| Goldbach | This is an open universal conjecture, not a finite proposition supplied with a bound. | A finite bound stated by the user, or a cited proof record; never a guessed global verdict. |
| “37 kits, packs of 6” | Loss, usable yield and whether partial packs count are unspecified. | The missing inventory and loss assumptions, then the existing kit-order checker. |
| Is `√2` rational? | The available record is a saved source replay, not a fresh hosted proof. | A recorded proof file or a compatible local Lean/Mathlib replay. |
| Triangle angles sum to 180° | The geometry domain and triangle assumptions are not stated. | Euclidean geometry, a triangle object and the exact theorem target. |
| `0.999... = 1` | The notation and base/limit interpretation are not declared. | An explicit recurring-decimal definition and exact target. |
| Largest prime number | The statement is an unbounded theorem question. | A finite reformulation or a cited theorem record; no finite checker can certify the global claim. |

The scoreboard therefore measures safe routing, not how often MathCase can be
persuaded to answer. A decline with a concrete next requirement is preferable
to a false receipt.

## Stable release report

The checked-in [JSON report](scoreboard-20261206.json) and
[Markdown report](scoreboard-20261206.md) omit machine-dependent wall time.
The 2026-12-04 report is kept unchanged as an earlier record; only decline wording differs.
They are generated with:

```sh
python -I -B scripts/plain_question_scoreboard.py --stable \
  --json docs/scoreboard-20261206.json \
  --markdown docs/scoreboard-20261206.md
```

The public-tests workflow rebuilds both files and compares their bytes on
every push, pull request, scheduled run, and manual dispatch. This is a
release baseline, not a claim that the front door understands arbitrary
English or that the seven declined questions have been solved.

## Frozen 90-question hosted breadth audit

The separate [MSC2020 breadth packet](../reproduction/mcp-question-coverage-v1/)
records a no-AI hosted audit of 90 frozen prompts across all 63
top-level MSC2020 areas. It is a historical 1.9.0 endpoint capture, not a
current-server or model benchmark. Its saved response is checked without a
network call by:

```sh
python -I -B reproduction/mcp-question-coverage-v1/check_breadth_audit.py
```

| Saved-audit outcome | Rows |
| --- | ---: |
| Plain-language receipts replayed | 20 |
| Deterministic pre-check only | 1 |
| Review/decline rather than guessed | 69 |
| Plain receipt replay failures | 0 |
| Typed receipts replayed | 32 |
| Typed refusals | 3 |
| Transport errors / provider calls / paid credits | 0 / 0 / 0 |

The packet also preserves the example and exact 1.9.0 capture, with hashes and
the endpoint version. The current hosted preview is tracked separately in the
integration ledger; this distinction prevents a saved response from being
reported as a fresh deployment or a proof of arbitrary English mathematics.
The [packet README](../reproduction/mcp-question-coverage-v1/README.md) gives
the offline verification command and explains how to report a discrepancy.
