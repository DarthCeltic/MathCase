# Arithmetic interpretation correction

This record documents the scoped correction staged on the local arithmetic
branch. It does not broaden MathCase's claims beyond closed, exact arithmetic.

## Incident

The old decimal interpretation stripped a leading dot and punctuation before
parsing. Consequently `.5 * 2 = 10` could be certified true while `.5 * 2 =
1` was certified false, and `!` or `...` could be treated as if they were not
part of the expression. The old receipt bytes remain preserved; they are not
silently upgraded.

## New boundary

The `mathcase-decimal-rational-equality-v2` receipt records
`interpretation_version: decimal-rational-equality-v2` and exact reduced
rationals. It accepts finite decimals, including `.5`, signs, parentheses,
the four arithmetic operations and integer powers. Factorial and recurring
decimal notation are declined with `ARITHMETIC_UNSUPPORTED_NOTATION`.

Legacy v1 receipts are replayed byte-for-byte first. An affected packet is
returned as `LEGACY_RECEIPT_SUPERSEDED` with a corrected v2 check; unsupported
notation is `LEGACY_RECEIPT_REVIEW_REQUIRED`; an unaffected packet remains
`RECEIPT_VERIFIED` with `LEGACY_UNCHANGED`. Only `RECEIPT_VERIFIED` receipts
can be reused as current pipeline evidence.

## Independent controls

The pinned GSM8K calculator audit (4,282 original annotations and 4,282
plus-one controls) was run against implementation commit `2aa6fb8e`. Every
original annotation agreed with the independent rational oracle and replayed
(4,282/4,282); every plus-one control was false and replayed (4,282/4,282).
The 147 leading-zero equivalence controls and their 147 changed controls also
all agreed and replayed. There were no refusals or mismatches in this finite
dataset.

The upstream bytes are pinned to [the GSM8K test split](https://raw.githubusercontent.com/openai/grade-school-math/3101c7d5072418e28b9008a6636bde82a006892c/grade_school_math/data/test.jsonl),
SHA-256 `3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14`.
The independent standard-library runner is committed at
[`scripts/replay_gsm8k_arithmetic.py`](../scripts/replay_gsm8k_arithmetic.py).
From the repository root, reproduce the counts with:

```text
python -I -B scripts/replay_gsm8k_arithmetic.py --revision 2aa6fb8e --output audit.json
```

It fetches only the pinned upstream test bytes, archives the requested MathCase
revision, checks the annotations with an independent exact-fraction parser,
and replays each returned receipt. It does not solve the word problems or make
provider calls.

The two captured hosted packets classify as follows under the corrected
reader: the two leading-dot affected rows are superseded with corrected
results; the two ordinary decimal rows are unchanged and verified; the four
factorial/recurring rows require review because their notation is unsupported.

## Reproduction

From a clean checkout, install the pinned test requirements and run:

```text
python -I -B -m unittest discover -s tests -t .
python -I -B -O -m unittest discover -s tests -t .
node --test tests/test-arithmetic-pipeline.cjs
python -I -B scripts/replay_gsm8k_arithmetic.py --revision 2aa6fb8e --output audit.json
```

The focused gates include the v2 checker, MCP HTTP, catalog replay, pipeline
reuse, changed receipts, browser parsing and the citation/explanation audits.
The checker performs no provider calls and spends no paid credits.

This record is a local release candidate. Hosted deployment and public
publication remain separate approval steps; no claim here means that Render
has already been redeployed.
