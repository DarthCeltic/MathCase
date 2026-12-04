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
| Checked and right | 13 |
| Checked and wrong | 0 |
| Declined with a useful reason | 17 |
| Declined with no route | 0 |
| Changed-input controls passed | 13 / 13 checked rows |
| Provider calls / paid credits | 0 / 0 |

The 13 checked rows cover exact primality, combinations, fair-coin
probability, rational arithmetic (including the false `7 times 8 = 54`
claim), percentages, exact miles-to-kilometres conversion, gcd, factorial,
and powers. Derivatives, symbolic equations, universal conjectures, geometry
without typed coordinates, and decimal/recurring notation are intentionally
declined with a clarification path. The target is to expand this list only
when a typed checker and changed-input rejection are ready; this baseline does
not claim the 20/30 roadmap target yet.
