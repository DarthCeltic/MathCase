# Six-up periodic-rectangle width scan

Date: 2026-11-29 (EST). Finite reproducibility evidence; not a theorem,
priority claim, or publication.

## Question

For exactly six marked/up sites on a periodic rectangular grid, how does the
induced-edge histogram behave under the same ordinary log-concavity test used
in the five-up work?

## Exact result

The transfer scan covers every `r x c` board with `3 <= r <= 5` and
`r <= c <= 128` (375 rows). An independent verifier reimplemented the
transfer recurrence, checked every total against `C(r*c, 6)`, recomputed every
log-concavity margin, and directly enumerated nine small controls.

Passing widths in this finite range:

* `r=3`: only `c=3`;
* `r=4`: `c=5..9`; and
* `r=5`: `c=5..16`.

The next width `5x17` fails at induced-edge bin 6 with margin `-14,450`.
Other readable failures include `3x4` at bin 3 with margin `-144`, `4x4` at
bin 1 with margin `-38,912`, and `4x10` at bin 6 with margin `-70,400`.
These are finite observations only; no claim is made for other side lengths
or for all six-up rectangles.

## Reproduction

The producer is `scan_six_up_widths.py`; the independent readback is
`verify_six_up_widths.py`.

```text
python -B scan_six_up_widths.py --output normal.json
python -B -O scan_six_up_widths.py --output optimized.json
python -B verify_six_up_widths.py --input normal.json
python -B -O verify_six_up_widths.py --input normal.json
```

Both producer receipts are byte-identical. Both independent verifier runs
returned `PASS_INDEPENDENT_SIX_UP_WIDTH_READBACK`. The first attempted package
included a deliberately too-expensive `5x12` direct enumeration and was
stopped before output; `INITIAL-FAILURE.md` preserves that setup/timeout and
the corrected package uses feasible direct controls instead.

The observable has published fixed-cardinality Ising/joint-DOS antecedents,
but this six-up width scan has not been compared against a source claiming the
same finite boundary. It is a MathCase-authored, finite evidence packet under
the repository's Apache-2.0 terms; priority and specialist review remain open.
