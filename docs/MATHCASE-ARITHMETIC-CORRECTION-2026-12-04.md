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

## 2026-12-10: where an expression has a value, and equal square roots

Two wrong verdicts were found in the structured checkers, and both are
corrected by engine revision `2026-12-10-domain-surd`.

**An expression is defined where it was typed, not where it simplifies.** The
parser cancelled `0/x` to the constant `0` before the checks ran, so the
tangent line of `0/x` at `x = 0` was certified true (receipt `f52f43148957`)
although `0/x` has no value at 0. The same happened for `0*ln(x)` and
`0*sqrt(x)` outside their domains, for integrals across a point where the typed
expression is undefined, and for limits where it has no real values at all.
The checkers now record every divisor and every `ln` and `sqrt` argument as
typed, and decline with `CALCULUS_DOMAIN_UNDEFINED` and a plain sentence such as
"f(x) = 0/x has no value at x = 0, so it has no tangent line there". A limit
at a point where the expression is defined on both sides of it, such as
`x/x` at 0, is still answered. The derivative of `x/x` is still `0`, now stated
as true wherever it is defined (x ≠ 0), and an identity such as `x/x = 1` or
`(x^2-1)/(x-1) = x+1` is stated as true wherever both sides are defined, naming
the excluded values, instead of "for all rational variables".

**Equal square roots are equal in every spelling.** The root checker compared
the spelling of an answer, so the square root of 1/2 was judged different from
`1/2*sqrt(2)` (receipt `3521dffd015a`), and `2*sqrt(8)` was judged different
from the square root of 32. One shared reader now compares the number a
spelling stands for: `sqrt(1/2)`, `1/2*sqrt(2)`, `sqrt(2)/2`, `1/sqrt(2)` and
`sqrt(8)/4` are the same answer in the root, distance, hypotenuse and
trigonometry checkers, and an unequal value is false, not refused. A spelling
the reader does not accept is declined by every checker. Sentences show one
rationalized spelling, such as `sqrt(2)/2`.

**Old receipts.** A receipt whose verdict is still right keeps its bytes and
still verifies. A receipt that is internally consistent but whose verdict the
current engine no longer gives, or whose input it now declines, is not verified:
replay returns `RECEIPT_SUPERSEDED` with the issued verdict, the current result
and the engine revision (shown on the health page). A receipt whose bytes were
changed is still refused as a mismatch, never reported as superseded. The two
receipts named above, and any other receipt for an undefined point, are
superseded.

The controls are in `tests/test_calculus_structured.py`,
`tests/test_exponents_roots.py`, `tests/test_geometry_units.py`,
`tests/test_trigonometry.py` and `tests/test_structured_math.py`; the last also
replays every stored receipt of these five checkers in the repository.
