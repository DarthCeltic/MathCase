# MathCase plain-question scoreboard v1

This is the first release-safe baseline for the plain-language front door. It
is a deterministic local run, not a model benchmark. A checked row carries a
native receipt and the scoreboard replays that receipt through the catalog.
Rows without an unambiguous translator are counted as useful declines rather
than guessed answers. The run makes no provider calls and spends no paid
credits.

Run it from a clean checkout:

```sh
python -B scripts/plain_question_scoreboard.py \
  --json /tmp/mathcase-scoreboard.json \
  --markdown /tmp/mathcase-scoreboard.md
```

The 30 frozen prompts are defined in
[`scripts/plain_question_scoreboard.py`](../scripts/plain_question_scoreboard.py).
The command writes one row per prompt, the exact case/receipt when checked,
the reason and next question when declined, elapsed time, and changed-input
control status.

The current local baseline is:

| Outcome | Rows |
|---|---:|
| Checked and right | 20 |
| Checked and wrong | 0 |
| Declined with a useful reason | 10 |
| Declined with no route | 0 |
| Changed-input controls passed | 20 / 20 checked rows |
| Provider calls / paid credits | 0 / 0 |

The 20 checked rows cover exact primality, combinations, fair-coin
probability, rational and finite-decimal arithmetic (including the false
`7 times 8 = 54` claim), percentages, exact miles-to-kilometres conversion,
gcd, factorial, powers, one quadratic and one linear rational equation,
factorization, an exact arithmetic mean, and a circle-area result represented
exactly as a coefficient of pi. Derivatives, universal
conjectures, geometry without typed coordinates, kit-yield questions missing
the loss assumption, square-root-of-two evidence, and recurring notation are
still declined with a clarification path. Every checked row has a changed
input control; an out-of-scope changed equation is counted as a safe decline.
This reaches the first 20/30 front-door target; the remaining ten are retained
as deliberate declines until their assumptions and checkers are ready.

## Stable release artifact

The checked-in [JSON report](scoreboard-20261204.json) and
[Markdown report](scoreboard-20261204.md) omit machine-dependent wall time.
They are generated with:

```sh
python -I -B scripts/plain_question_scoreboard.py --stable \
  --json docs/scoreboard-20261204.json \
  --markdown docs/scoreboard-20261204.md
```

The public-tests workflow rebuilds both files and compares their bytes on
every push, pull request, scheduled run, and manual dispatch. This is a
release baseline, not a claim that the front door understands arbitrary
English or that the ten declined questions have been solved.
