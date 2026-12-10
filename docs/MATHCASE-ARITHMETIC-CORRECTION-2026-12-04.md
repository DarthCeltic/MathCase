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

Two wrong verdicts were found in the structured checkers, and a second review
found that the first correction still gave a wrong verdict for other
expressions of the same kind. Both are corrected by engine revision
`2026-12-10-domain-surd-r3`. The two wrong verdicts were found in version
1.21.0, source `265f836`.

**An expression is defined where it was typed, not where it simplifies.** The
parser cancelled `0/x` to the constant `0` before the checks ran, so the
tangent line of `0/x` at `x = 0` was certified true (receipt `f52f43148957`)
although `0/x` has no value at 0. The same happened for `0*ln(x)` and
`0*sqrt(x)` outside their domains, for integrals across a point where the typed
expression is undefined, and for limits where it has no real values at all.
The checkers now record every divisor, every `ln` and `sqrt` argument and every
`tan` argument as typed, and decide each condition by exact arithmetic or by
bounds that cannot be wrong. A condition that is false gives
`CALCULUS_DOMAIN_UNDEFINED`, with a plain sentence such as "f(x) = 0/x has no
value at x = 0, so it has no tangent line there". A condition the checker
cannot settle gives `CALCULUS_DOMAIN_UNDECIDED`, naming the condition; it never
gives a verdict, because an undecided condition is not a proved one. Square
roots are compared exactly at a point (`sqrt(2) - sqrt(2)` is 0 and
`sqrt(3) - sqrt(2)` is not), and where such a value is 0 the sign of the
derivative near the point decides each side. A limit at
a point where the expression is defined on a side of it, such as `x/x` at 0,
is still answered; a point that is the only point of the domain has no limit
and no tangent line.

**An endpoint of the domain.** The tangent line of `0*sqrt(x)` at 0 was
certified true, using the function on one side only. A tangent line needs the
function defined on both sides, so it is now declined with "x = 0 is an
endpoint of the domain; a tangent line needs the function defined on both
sides"; this is a corrected verdict, and the old receipt is superseded. A
limit at an endpoint is still answered, but only as a named one-sided limit:
for `0*ln(sqrt(x)-sqrt(2))` at 2 the sentence says "limit from the right only"
and that the function is undefined just below 2, and the receipt carries
`side`. Both facts are proved (the function is defined on a whole interval on
that side and undefined on a whole interval on the other); if either is not
proved, or the point is the only point of the domain, there is no verdict.

**What the answer is defined on counts too.** A derivative, an antiderivative,
an identity or a simplification says two functions agree. When the answer is
defined wherever the problem is, the verdict is true, and it names where
("wherever it is defined (x ≠ 0)"). When the answer is defined on less, for
example `ln(x)` for the integral of `1/x`, `x+0/x` for the integral of `1`,
`2*x+0/x` for the derivative of `x^2`, or `x/x = 1`, the verdict is
`CALCULUS_TRUE_ON_SMALLER_DOMAIN` (`STRUCTURED_TRUE_ON_SMALLER_DOMAIN` for an
identity), but only when the checker proves a point of the problem's domain
where the answer has no value. A restricted verdict is neither a plain true nor
a false: the functions agree wherever both are defined. The sentence names that
point, the receipt carries it as `witness` and the values left out as
`restriction` (in the simplest exact form, `x ≠ 0` rather than `x^2 > 0`), and
replay checks both. When the checker proves the answer is defined everywhere
the problem is, for example `ln(x^2)/2` for the integral of `1/x`, or
`2*x+0*sqrt(x^2)` for the derivative of `x^2`, the verdict is plain true. If
neither is proved, or the
left-out values cannot be stated exactly, the checker declines with
`CALCULUS_DOMAIN_UNDECIDED`. A wrong
answer is still false. A tangent-line answer must be a line, with no hole.

**Equal square roots are equal in every spelling.** The root checker compared
the spelling of an answer, so the square root of 1/2 was judged different from
`1/2*sqrt(2)` (receipt `3521dffd015a`), and `2*sqrt(8)` was judged different
from the square root of 32. One shared reader now compares the number a
spelling stands for: `sqrt(1/2)`, `1/2*sqrt(2)`, `sqrt(2)/2`, `1/sqrt(2)`,
`0.5*sqrt(2)`, `sqrt(8)/4` and the radical sign forms `√2/2` and
`√(2)/2` are the same answer in the root, distance, hypotenuse, sine,
cosine and tangent checkers, and an unequal value is false, not refused. A
terminating decimal is read as the exact fraction it spells (`0.5` is `1/2`).
A spelling the reader does not accept, such as two numbers split by a space,
is declined by every checker with the same sentence. Sentences show one
rationalized spelling, such as `sqrt(2)/2`.

**Old receipts.** A receipt whose verdict is still right keeps its bytes and
still verifies. A receipt that is internally consistent but whose verdict the
current engine no longer gives, or whose input it now declines, is not verified:
replay returns `RECEIPT_SUPERSEDED`, the verdict it was submitted with, the
current result and the engine revision (shown on the health page). The refusal
says only that the engine does not give that verdict today; it says nothing
about who issued the packet or when, because a digest only shows that the
fields agree with each other. A receipt whose bytes were changed is still
refused as a mismatch, never reported as superseded. The two receipts named above, and any other receipt for an undefined
point or for a tangent line at an endpoint of the domain, are superseded.

**Large numbers in new receipts.** A limit of 10^30 printed as `1e+30` after a
round trip through JavaScript, which broke the digest. New receipts carry every
number that can pass 2^53 - 1 as a string, and replay compares the canonical
form of both sides, so a receipt saved after a real Node round trip still
verifies. Receipts issued before this revision still verify.

The controls are in `tests/test_calculus_structured.py`,
`tests/test_exponents_roots.py`, `tests/test_geometry_units.py`,
`tests/test_trigonometry.py` and `tests/test_structured_math.py`; the first and
last also hold a generated test class that issues many typed expressions and
checks every outcome, and `tests/test_exponents_roots.py` holds the Node round
trip fixtures and the cross-door test that sends every spelling through every
door. They also replay every stored receipt of these checkers in the repository.

**Some correct earlier verdicts are now declined.** An earlier version answered
inputs whose domain it never checked, and some of those answers happened to be
right. Where the conditions cannot be settled exactly the checker now declines.
For example, the limit of `0*ln(sin(x^2))` at 0 was answered 0, which is
correct; it is now declined as undecided because the checker cannot prove that
`sin(x^2)` is positive next to 0. The same happens for a sign condition on an
argument it cannot bound, for a sum of unlike roots inside a divisor, and for
an answer whose extra condition is not a polynomial (`ln(x-1)` or `cos(x)` as a
divisor in the answer), which it reports as undecided rather than as a
restriction. A sentence that names an exact result, or a domain, is checked
against the receipt and against an independent oracle in the tests.

**Not covered.** `abs` is read only inside `ln` (`ln(abs(x))` is true for the
antiderivative of `1/x`); elsewhere it is declined as notation, except where a
factor 0 removes it before the check (`0*abs(x)`). Tangent lines
and integrals of non-polynomial expressions are still limited to what the
polynomial engine can compute.
