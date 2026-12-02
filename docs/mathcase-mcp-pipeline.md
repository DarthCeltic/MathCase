# MathCase plain-text pipeline for any MCP client

The pipeline is a small, model-neutral front door for a mathematical idea.
It is designed for the Erdős-style workflow: write the problem first, learn
what the system understood, run the safest exact step, then keep going with
your own results and debugging notes.

## What it does

`mathcase_start_pipeline(claim, title?)` accepts one sentence (up to 4,000
characters). It uses no provider key, makes no network call, and spends no
paid credits. Today the automatic formalizer is intentionally narrow: numerals,
`+`, `*`, `^`, and equality over `Nat`. For example, `What is 2 + 2?` produces
the target `(2 + 2 : Nat) = 4` and this candidate:

```lean
import Mathlib

theorem mathcase_pipeline_claim : (2 + 2 : Nat) = 4 := by
  norm_num
```

The result also explains that the integer pre-check is not a Lean receipt. It
classifies the question as arithmetic, number theory, geometry, probability,
calculus, discrete mathematics, or open formalization, then gives a six-step
breakdown and bounded guidance for any AI helping with the next step. A human
can compare the target with the question before accepting it. A false equality
receives a candidate expected to fail; it is not reported as a proof. A broad sentence such as “Every prime divides a square” returns
`NEEDS_FORMALIZATION_REVIEW` and asks for domains, assumptions, and an exact
conclusion. That is a safety feature, not a failed guess.

`mathcase_continue_pipeline` accepts one bounded event:

- `accept_formalization` or `run_check` records the next local step;
- `add_result` records a user result;
- `report_issue` records a debugging issue;
- `request_explanation` asks for the teaching boundary again;
- `revise_claim` starts the next iteration from new wording.

`mathcase_pipeline_status` reads the current in-memory event log. The session
store is deliberately bounded and is not a database. Export the JSON envelope,
receipt, and events if another person or machine needs to continue the work.

## Connect over stdio

From a clean MathCase checkout with Python 3.11+ and `uv`:

```sh
uv run --no-project --with-requirements requirements-mcp.txt \
  python -B -m mathcase.connect.mcp_server
```

The three pipeline tools are available alongside the evidence and exact-check
tools. A compatible AI may propose a revision or explain a result, but the
connector itself does not call that AI and cannot spend the user's paid credits.

## Offline replay

```sh
python -B -m mathcase.connect.pipeline_cli start "What is 2 + 2?"
python -B -m mathcase.connect.pipeline_cli start "Every prime divides a square"
```

The first command returns a candidate target and a `DETERMINISTIC_CHECKED_TRUE`
pre-check. The second returns a review queue. Run the generated Lean source in
the pinned Lean project when you want a kernel receipt; the pipeline does not
pretend that `norm_num` text is a receipt.

## Limits and contribution path

No arbitrary code, paths, provider routes, or filesystem writes are accepted
through these tools. Inputs and notes are size-limited, event text is hashed,
and malformed session IDs fail closed. To help, run the same command, attach a
changed-claim or debugging note, and report the platform, exact output, and
receipt digest on [issue #68](https://github.com/DarthCeltic/MathCase/issues/68).
The next engineering step is a reviewed formalizer adapter behind an explicit
owner/provider boundary; it must preserve this event and receipt model rather
than silently translating arbitrary English.

