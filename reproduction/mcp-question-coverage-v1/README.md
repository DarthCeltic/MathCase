# 90-question hosted breadth audit (1.9.0)

This packet is a saved, provider-free breadth audit of MathCase's hosted MCP
surface. It is deliberately separate from the deterministic local 30-question
front-door scoreboard. The frozen fixture covers 90 prompts sampled across all
63 top-level MSC2020 areas; the saved capture records the endpoint's discovery,
pipeline, typed-control and replay responses.

## Verify the saved audit

Run the dependency-free checker from this directory:

```text
python -I -B check_breadth_audit.py
```

It checks the fixture hash, all 90 row IDs and order, the pinned endpoint
version, transport status, and the saved replay results. It performs no network
or provider call. The saved 1.9.0 capture records:

- 90 frozen questions and 275 successful MCP requests;
- 20 plain-language rows with a saved receipt replayed as `RECEIPT_VERIFIED`;
- 1 deterministic pre-check that was not a Lean receipt;
- 69 rows retained for review/decline rather than guessed;
- 32 typed controls replayed and 3 typed refusals;
- 0 transport errors, 0 model/provider calls, and 0 paid credits.

This is a development set, not a held-out benchmark: 13 of the 20 answered
plain rows use routes that were written after the questions were assembled.
Rewordings of those questions currently decline rather than silently reuse the
route. Some saved responses retain an outer `NEEDS_FORMALIZATION_REVIEW`
status while their separate `typed_checks` field contains an exact bounded
answer; that answer is a typed pre-check, not a formal proof or a replacement
for the original pipeline status.

The capture records version 1.9.0. The checker validates the saved record and
recomputes the table from it. Independent mathematical review and a fresh
run against the hosted endpoint are separate checks.

`questions-msc2020.json` is the frozen input. `hosted-capture-1.9.0.json` is
the exact saved response capture. The checker emits a deterministic summary
and can be used in CI as an artifact-integrity gate; a fresh network replay is
an explicit, separate operation against a chosen endpoint and version.

If you verify this packet, please share the revision, Python version and
output. Include the question ID and expected result for any discrepancy.
[MathCase issue tracker](https://github.com/DarthCeltic/MathCase/issues)
