# Replay a Lean check downloaded from the MathCase board

These packets came from the visitor board in Chrome and were replayed with Lean 4.33.1. The first preserves the statement `(2 + 2 : Nat) = 4`. The second preserves the proposition Lean actually accepted, `¬ ((2 + 3 : Nat) = 6)`, along with the original claim and the board's interpretation. The changed-target control keeps the source and substitutes `(2 + 2 : Nat) = 5`.

The board's helper used Mathlib revision [0df444a](https://github.com/leanprover-community/mathlib4/commit/0df444a360eaa60ab8c11dca51a86af692955474) and the `Mathlib.Tactic.NormNum` import. Each packet carries the original source fingerprint, Lean version, and Lake manifest fingerprint. The receipt produced by replay binds the exported packet, accepted source, exact proposition, generated target check, and axiom report. Review the interpretation as well as the proof, especially for word problems.

From the MathCase repository root, use a prepared Lean 4.33.1 Mathlib project in place of `PATH_TO_MATHLIB_PROJECT`. Start with [the board's quickstart](https://darthceltic.github.io/mathcase/visitor/#local-check) if you need to prepare that project.

```text
python scripts/check_visitor_case.py --case-packet reproduction/visitor-board-lean-check-v1/proved.mathcase.json --lake-project PATH_TO_MATHLIB_PROJECT --receipt proved-fresh.json
python scripts/check_visitor_case.py --case-packet reproduction/visitor-board-lean-check-v1/disproved.mathcase.json --lake-project PATH_TO_MATHLIB_PROJECT --receipt disproved-fresh.json
python scripts/check_visitor_case.py --case-packet reproduction/visitor-board-lean-check-v1/changed-target.mathcase.json --lake-project PATH_TO_MATHLIB_PROJECT --receipt changed-target-fresh.json
```

| Packet | Expected status | Exit code |
| --- | --- | ---: |
| [Proved](proved.mathcase.json) | `target_accepted`, with `propext` reported | 0 |
| [Disproved](disproved.mathcase.json) | `target_accepted` for the negated proposition, with `propext` reported | 0 |
| [Changed target](changed-target.mathcase.json) | `target_rejected` | 1 |

Use a fresh receipt for your run. Compare its source SHA-256, target SHA-256, generated input SHA-256, status and axioms against the matching saved receipt. Timestamps and platform identifiers describe the individual run. The board code used for this demonstration is pinned at [Pages commit e6f200b](https://github.com/DarthCeltic/DarthCeltic.github.io/commit/e6f200b47417f4ba895b3eb4faf0b2d1d30270d7).

## MathCase package replay

The three exported packets and their saved Lean receipts are also a portable
`mathcase-package-v1` record. From this directory, the standard-library check

```text
python -I -B mathcase-package-check.py
```

returns `PASS_SAVED_VISITOR_LEAN_RECORD`. It checks the packet and receipt
digests, the original wording and source binding, the accepted proof and
negated-proposition records, and the changed-target `target_rejected` control.
This package replay reads saved bytes only: it does not invoke Lean, download
Mathlib, or claim that the English wording has been formally interpreted.
