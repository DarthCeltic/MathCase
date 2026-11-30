# MathCase knowledge graph v1

This is a small, machine-readable index connecting a mathematical question to
the evidence that checks it, the method used, and the limit that still applies.
It is deliberately a catalog, not a claim that the cases solve their open
problems. Paths are relative to the MathCase repository root so a stranger can
open the same files from a clean clone.

Validate the file with the standalone command:

```powershell
python scripts/validate_knowledge_graph.py
```

Each edge names its relationship in plain language. A reader can follow a
case node to a receipt or checker, then to the exact bounded result and its
next question. The graph does not replace the case READMEs or their hashes.

## Reviewer quickstart

From a clean MathCase clone, first check the catalog itself:

```powershell
python scripts/validate_knowledge_graph.py
```

Then choose one bounded route. These are the public commands and their honest
scopes:

| Command | What a successful run means |
| --- | --- |
| `python scripts/run_public_case.py collatz-parity-envelope-23-14` | The reviewed 23/14 Lean target replays; it is not Collatz convergence. |
| `python scripts/run_public_case.py geometry-midpoint` | The coordinate midpoint theorem replays under its stated model. |
| `python scripts/run_public_case.py geometry-midpoint-general` | Replays the stronger general-coordinate midpoint theorem and its axiom audit. |
| `python scripts/run_frontier_case.py egyptian-28k-21` | The exact `28k+21` identities check; Erdős–Straus remains open. |
| `python scripts/run_frontier_case.py ramsey-6-6` | The Paley(101) witness and fixed-base checks pass; other 102-vertex graphs are not ruled out. |
| `python scripts/run_frontier_case.py ising-width6` | Replays the finite periodic 6×3 histogram with direct, transfer, and Gray-code checks; it is not a thermodynamic-limit result. |
| `python scripts/run_frontier_case.py ising-width7` | Replays the finite periodic 7×3 histogram with direct and transfer checks; it is not a general Ising theorem. |
| `python -B reproduction/ising-fixed-density-rectangles-v1/independent_transfer.py 6 8 --output <receipt.json>` | Recomputes the finite 6×8 half-filled rectangular rows with a separate Python transfer; it is not a proof of the rectangular classification. |
| `cd reproduction/ising-triangular-fixed-height-v1; python -I -B replay.py` | Replays the fixed-height triangular-torus controls and damaged rejection; use an LF-preserving checkout on Windows because the nested hash manifest is byte-bound. This is a review draft, not an independently reviewed all-height proof. |
| `cd reproduction/ising-triangular-c66-boundary-v1; python -I -B verify_nextbins_c66_boundary.py c66-boundary-receipt.json` | Recomputes the exact 4×66 physical-edge row and its negative first adjacent margin; this is one finite counterexample, not an all-width classification. |
| `python scripts/run_frontier_case.py c7-greedy --dry-run` | The bounded C7 search command is registered; a search miss is `UNKNOWN`, not impossibility. |
| `python scripts/run_frontier_case.py c7-multiseed-neighborhood` | Runs the exact conflict-neighborhood continuation from nine checked 367-word seeds; a miss remains `UNKNOWN`. |
| `python -B research/frontier-2026-11/shannon-c7-368-surplus-quad-v1/verify.py` | Rechecks the finite four-outsider surplus screen and its 1,389-bucket completeness control; it is not a global impossibility proof. |
| `python -B reproduction/m20-public-source-replay-v1/replay_original.py <workspace> <fresh-output> --timeout 1800` | Rebuilds the pinned M20 source with stage-by-stage receipts; the saved clean replay covers 363 compiles, 23 audits, and 4,262 queries, not global Collatz convergence. See `ORIGINAL_REPLAY.md` for the wrapper checkout and bootstrap steps. |
| `python -B reproduction/weak-schur-5-candidate-checker-v1/verify_candidate.py candidate.json` | Checks all 10,712 distinct-addend triples in a proposed 208-coloring; a pass would be a witness, while a conflict rules out only that file. |
| `python -B research/frontier-2026-11/weak-schur-5/unrestricted-csp-2026-11-29/verify_result.py` | Rechecks the archived 200,000-node unrestricted Weak-Schur search and its controls; `UNKNOWN_NODE_LIMIT` is a budgeted miss, not impossibility. |
| `python -B research/frontier-2026-11/weak-schur-5/unrestricted-csp-2026-11-29/verify_neutral.py` | Rechecks the separate 500,000-node neutral-order search; it is an additional bounded UNKNOWN, not a claim that 208 cannot be colored. |
| `python -B research/number-theory/egyptian-fractions/dahan-theorem39-extension-200000-v1/check_theorem39_extended.py --count 200000 --pair-bound 40 --output full-result.json` | Replays Dahan's finite two-parameter criterion on 200,000 eligible primes; it is not an asymptotic or full Erdős–Straus proof. |
| `python -B research/number-theory/egyptian-fractions/dahan-theorem39-extension-300000-v1/check_theorem39_extended.py --count 300000 --pair-bound 40 --output full-result.json` | Extends the same finite replay to 300,000 eligible primes; it remains finite arithmetic evidence only. |
| `python -B research/number-theory/egyptian-fractions/dahan-theorem39-extension-500000-v1/check_theorem39_extended.py --count 500000 --pair-bound 40 --output full-result.json` | Extends the same finite replay to 500,000 eligible primes; it remains finite arithmetic evidence only. |

Every route writes its own receipt/output directory. The graph and this table
are navigation aids; the linked case README and receipt remain authoritative.
