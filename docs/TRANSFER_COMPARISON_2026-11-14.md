# MathCase library transfer comparison: 2026-11-14

## Result

The preregistered two-arm diagnostic did not establish a library transfer benefit. It used two MathCase-authored statements with exact M0 reviews, equal one-candidate budgets, and the same pinned Lean 4.33.1 / Mathlib snapshot. One target has no preserved library response; the only complete pair failed in both arms.

| Target | Statement digest | Baseline | Library | Paired result |
|---|---|---|---|---|
| Prime divides a fourth power | `80422f512874bfc43ff6904e5838f5d1f5141ff9e1df36190e57edf702e6f1fb` | Passed one Lean check. Receipt `79788d42e443239a0a08a7450a5ee007c2e472183b91ece586d00879c76ee1b8`. | Raw response missing; a context reconstruction was kept as reconstruction and never sent to Lean. | Incomplete; no paired score. |
| Nine-edge natural-number order chain | `92ced7e6ae1fa34c9dc84b33cebd16e3de72d0698c78744e0be0827d56f566b4` | Rejected by Lean. Receipt `76d5db35ec2f42f34cc732dfa54fb695997136edd8df3f301fa6d55395545384`. | Rejected by Lean. Receipt `8898b79de0bb4f216eb9cd652855e71f95348fb98917cd69960fea3aedfc4d5e`. | 0/1 passes in each arm; no difference on this one diagnostic target. |

The reviewed packet SHA-256 values were `c753fd42d7ddd0ed45ca07dd61d613098f73d252c708fb3438f21b4d6b28769c` and `f722c9ba3ae867f0471ba794b745143a8942de16345c8ffc1ee6fb3981d703fa`. Their M0 question SHA-256 values were `ba45d6fb6d5d30d5e170c0f26273a9a67975acfcf299df933db636189e4e6635` and `21232a1035b7b57f878a9f1d186e12dd699b2a5716217917e0dbad47a0da6c3e`.

For the second target, both arms used the same response SHA-256 `502d0f462b2ffdf6d5a045e3cbaed1197e24c6e38db2e34273051bd0296ac269` and proof-block SHA-256 `53190858955610f4b42722628d053914599d6e6dab2aad28a93a909a59a255e3`. Lean reported `unexpected token '#print'; expected ')', ',' or ':'` at generated source line 9, column 160. This is a malformed candidate, not a mathematical counterexample.

## Preserved failure and code correction

The first target's baseline response was preserved with response SHA-256 `9a7dd632d4f981286c88edf52b5893d219ca19d08e325793c741175fb166ce63` and proof-block SHA-256 `de10156b03e35f8ad4c6e62726f0d76d7868093d17b3eaceb1e45a9623619d9d`. Its initial import packet failed preflight because the exact reviewed Lean theorem header spans multiple lines. That preflight ran no Docker or Lean process and has no Lean receipt. The parser fix now accepts one bounded multiline theorem header while retaining the original binder structure; the single authorized Lean check then passed. The fix is in commit `c25a20b2ce08184cf001e1254cda8c2032e16c68`.

Proof-worker responses now have a versioned JSON envelope that binds the candidate ID, problem ID, informal-plus-formal statement digest, exact Lean target digest, and validated M0 catalog digest. Unknown or duplicate fields, extra JSON, mismatched hashes, and non-`by` payloads are rejected before Lean, with a hash-bound rejection packet. The envelope change is in commit `20c71a2ee3503373a9fdaa62318b7d096c14cbe4`; see [the response format](PROOF_RESPONSE_FORMAT.md).

## Limits

- The preregistered protocol is `0774460d8d8107f3f6bcddf702b05228a5187cbc0d87e6dfbcb55f4aab8f085e`; the execution amendment preserving the preflight failure and single post-fix check is `10d47fe44b5060022e0137fbcf6c9940367101f0c4456a06fb78fbc797a8db90`.
- The two-arm sample is too small to estimate a general effect. The incomplete first pair cannot be scored as either a library failure or a pass.
- No attempt was repeated after a Lean compilation failure. Both target-two failures and the target-one preflight failure remain preserved in the owner-local evidence archive; this report does not replace those bytes.
- These are known-result checks, not new theorems or novelty claims. No MathCase gate or M4 status changed.
- Direct provider API and search calls were zero. The $5 experiment authorization was a ceiling; the local evidence does not report account-level token billing, so actual in-house model cost is unknown.

## Follow-up audit: malformed term and envelope-path deviation

The preserved target-two raw responses used a `PROOF_BEGIN` / `PROOF_END` wrapper. The comparison harness extracted each payload and sent it through the operator `--proof-term` input, so this run did not exercise the documented worker JSON envelope. The extracted payloads did begin with a Lean `by` block, but the exact proof has seven opening parentheses and six closing parentheses on its nested `Nat.le_trans` line. The Lean error at the generated `#print axioms` command is the parser's later symptom of that unclosed application; the candidate itself contains no `#print` text. The two arm payloads are byte-identical, so the same malformed term failed both checks.

This was a proof syntax defect and an input-path deviation, not a mismatch in the human-reviewed theorem statement and not evidence that the library failed to transfer a known lemma. The one-attempt budget is spent; the original raw responses, proof blocks, and Lean receipts remain unchanged, and no retry was made. MathCase's shared proof preflight now checks balanced `()`, `[]`, and `{}` while ignoring comments, strings, and character literals, accepts LF/CRLF with canonical LF source generation, and rejects lone carriage returns. Future worker output must use the bound `--proof-response` JSON path. Raw `--proof-term` now requires an explicit operator-authorship acknowledgement, so the prior harness behavior is rejected before any Lean run. Lean remains the final syntax and proof authority.
