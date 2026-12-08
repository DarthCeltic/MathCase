# MCP question coverage

Discovery routes questions to bounded checkers. A match is a candidate route, not a proof that the whole question is solved.

| Question shape | Route | Boundary |
| --- | --- | --- |
| Closed equality of rational arithmetic, including finite decimal literals | `rational-arithmetic` | Discovery only suggests the typed case. The pipeline response may separately include `bounded_check` with the exact receipt/verdict; it does not update pipeline parse, checkpoint, or Lean status. Receipts replay the original question. |
| `What is 2 + 2?` in the supported integer grammar | `plain-text-pipeline` via `mathcase_start_pipeline` | Returns an exact deterministic pre-check and candidate Lean source; it is not a Lean receipt. |
| Prime or factor question with one concrete integer | `integer-primality-factorization` | Exact trial division and factorization for 2 through 10^12. Larger or symbolic inputs do not match this route; `Is 2^127 - 1 prime?` (up to 1000 digits) is answered by `mathcase_plain_question` with Miller's test and a replayable certificate instead. |
| Solve or factor one single-variable quadratic | `quadratic-rational-roots` | Integer coefficients, degree at most two, and rational roots only. Irrational, complex, higher-degree, other-variable, and non-polynomial prompts are not routed. |
| Square-root-of-two rationality question | `prime-sqrt2-source-replay-v1` | Discovery pins the saved source replay as package replay; it does not expose a live checker or claim a fresh Lean run. |
| Integer linear implication or inequality | `linear-integer-implication` | Candidate only. Supply finite lower and upper bounds for every variable in the typed input; discovery does not infer them. |
| Exact rectangular complex arithmetic | `mathcase_check_math` with `complex_add`, `complex_subtract`, `complex_multiply`, `complex_divide`, `complex_conjugate` or `complex_modulus_squared` | Supply rational real and imaginary components as JSON strings. Division requires a nonzero divisor; polar, transcendental, floating-point and oversized inputs decline. Every result has a `mathcase-complex-arithmetic-v1` receipt that `mathcase_replay` recomputes. |
| Broad theorem or ambiguous mathematical question | No automatic checker claim | Use a bounded supported case when one matches, or keep the question open for review. |

Legacy rational equality receipts use Python `Fraction` values and the pinned restricted parser in [`receipt_tools.py`](../mathcase/connect/receipt_tools.py). Decimal literals and normalized question wrappers use the separate [`decimal_arithmetic.py`](../mathcase/connect/decimal_arithmetic.py) module and schema; neither path converts through binary floating point. The number-theory and polynomial routes are implemented in [`integer_factors.py`](../mathcase/connect/integer_factors.py) and [`quadratic_roots.py`](../mathcase/connect/quadratic_roots.py). The integer implication route uses the existing typed input and bounded Z3 checker in [`linear_smt.py`](../mathcase/connect/linear_smt.py); it does not run Lean. Hosted verifier receipts describe a tested endpoint/version profile and are not independent proof of the listed mathematical claims.

Pipeline `question_guidance` and `bounded_check` are response projections only. They are excluded from checkpoint and pipeline receipt fingerprints. Clarification suppresses a prior bounded result, and pipeline checkpoint v1 replays its historical catalog suggestions unchanged.

Generated registry evidence classes are keyword-based discovery tags. They are not checker verdicts or receipts; use the package status and replay evidence to determine what was actually checked.
