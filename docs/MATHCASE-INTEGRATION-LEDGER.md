# MathCase integration ledger

This is the consolidation view for the five-step MathCase loop. It is an
integration status document, not a claim that every area of mathematics has a
generic solver.

Baseline: `de78adeac5ea52ad9b307b2b3ff27fdb7ae9a190`.

## Registry checkpoint

The generated [case registry](../reproduction/CASE_REGISTRY.json) covers all
79 tracked `reproduction/` package directories.

| Inventory fact | Count | Meaning |
| --- | ---: | --- |
| Top-level runnable packages | 25 | The public runner names a package path. |
| Documented/package-local packages | 54 | A retained README/index or replay exists, but it is not a top-level route. |
| True zero-reference orphans | 0 | The four former zero-reference packages now have explicit catalog dispositions. |
| Packages without a literal root README | 1 | `m20-public-source-replay-v1`; it has `ORIGINAL_REPLAY.md`. |
| Exact duplicate hash groups | 73 | 725 tracked files participate; 652 are extras beyond one representative. |

The four former orphans—`collatz-coefficient-cutoff-v1`,
`collatz-m20-23-14-cross-analysis-v1`, `ising-d28-transition-v1`, and
`visitor-board-lean-check-v1`—are now explicitly documented in the retained
package disposition table in [the case catalog](../reproduction/CASE_CATALOG.md).
They remain package-local replays, not live catalog checkers. The duplicate
count includes preserved receipts, logs, toolchains and historical copies;
deduplication must be reviewed package by package.

## Five-step status

| Step | Current state | Remaining integration work |
| --- | --- | --- |
| 1. Pin the statement | Working for saved cases and bounded plain-text intake; original wording is retained. | Registry-backed assumptions/domain editor and a clarification queue for non-arithmetic questions. |
| 2. Propose | Working for arithmetic and selected case families; MCP exposes the same bounded catalog. | Route more retained packages through the registry without pretending that category labels are formalization. |
| 3. Check | Strong Lean, exact finite, Z3, graph, Ising, Collatz, Dahan and Ramsey evidence exists. | One versioned adapter/replay contract for the retained package classes; preserve native receipts and legacy bytes. |
| 4. Record | Receipts, manifests, source pins, failures, board packets and portable checkpoints are established. | Add a hosted durable cross-device store; exported checkpoint files already resume in a fresh process. |
| 5. Explain/reuse | Saved reader, activities, board, MCP evidence, teaching copy and the claim-tree reuse path are live for flagship cases. | Give each retained package a short explanation card, changed-input action and exact replay link. |

## Coverage boundary

| Area | What a person can do now | Honest limit |
| --- | --- | --- |
| Arithmetic / rational decisions | Run exact fraction, rational, kit-order and small matrix checks; preserve receipts. | No arbitrary-language theorem formalizer. |
| Number theory | Follow prime, Egyptian-fraction, Collatz and source-replay cases. | Coverage is selected and bounded, not all number theory. |
| Geometry | Run midpoint/right-triangle cases and saved Lean records. | No general geometry engine. |
| Discrete mathematics | Run Ramsey, graph, Ising and finite combinatorial packages. | Each package has its own scope until adapted. |
| Probability | Run an exact fair-Bernoulli binomial case through the generic catalog, receipt replay, and MCP/CLI/board route. | This is a finite probability model, not an empirical-frequency or arbitrary-distribution engine. |
| Calculus | Run an exact derivative of a finite integer-coefficient polynomial at a rational point through the generic route. | This is a bounded rational calculation, not a symbolic/general calculus engine or proof of a new theorem. |
| Physical/orbital models | Run an exact two-body escape-speed-squared relation with SI units and explicit assumptions. | The result is an exact model calculation, not a prediction of a measured trajectory or a physical-world certification. |
| Open research | Preserve partial progress, counterexamples, timeouts and `UNKNOWN`. | A miss is never promoted to impossibility or a theorem. |

## Acceptance path

The consolidation target is one repeatable path:

1. Preserve the question and proposed interpretation.
2. State assumptions, units/domain and the exact target.
3. Select a registry entry and run its native checker.
4. Store a versioned receipt without rewriting historical bytes.
5. Show the result, one changed input, the claim boundary and a replay link.
6. Reopen the case on another device and reuse a checked step with its source.

Current implementation work wires the registry into catalog discovery, the
overview/read models, and the Go backend. A fresh checkout can validate the
same inventory without executing package code:

`go run ./cmd/mathcase registry-validate --registry reproduction/CASE_REGISTRY.json`

The catalog discovery response also projects every registry entry with its
status, capability, replay command and `live_checker: false`. Package-local,
documented and orphaned entries are therefore discoverable and explainable,
but `mathcase_check_case` refuses them with `PACKAGE_NOT_LIVE`; no archive is
presented as a live checker.

The shared replay bridge now allowlists thirteen
existing flagship packages. Inspect them with
`python -B scripts/replay_registered_case.py list`, run one with
`python -B scripts/replay_registered_case.py create matrix-exponent-2x2-v1`,
and replay the resulting envelope with `verify`. The bridge records process
status and output hashes; the package's own checker remains authoritative and
the envelope never upgrades a finite result into a theorem. The publication
freeze remains in force until the full normal/optimized release checks and a
real mobile/second-device walkthrough are recorded.

The two added width-five/width-ten Ising adapters declare their native
runtime-only JSON fields explicitly (timings and output paths) and hash a
canonical projection; counts, formulas, controls, and source pins remain
bound. Historical native receipt bytes are not rewritten.

The plain-text pipeline can now be carried between processes without relying
on its in-memory session ID. Save a start or continuation envelope, then pass
that file to a fresh process:

```sh
python -B -m mathcase.connect.pipeline_cli start "What is 2+3?" --output case.json
python -B -m mathcase.connect.pipeline_cli continue accept_formalization --checkpoint-file case.json --output next.json
python -B -m mathcase.connect.pipeline_cli status --checkpoint-file next.json
```

The checkpoint is independently hashed and replayed; a changed claim or title
is refused. This is a portable file handoff, not yet a hosted account-backed
case store.

The generic catalog has the same terminal entry point as the MCP tools:
`python -B scripts/mathcase_case_cli.py find`,
`python -B scripts/mathcase_case_cli.py evidence <case-id>`,
`python -B scripts/mathcase_case_cli.py check <case-id> --inputs '<json>'`,
and `python -B scripts/mathcase_case_cli.py replay receipt.json`. It emits
the same `mathcase-connect-v1` envelope, makes no provider calls, and returns
nonzero with a structured refusal for invalid JSON or a changed receipt.

The transport contract is [mathcase-registered-replay-v1](../schemas/mathcase-registered-replay-v1.schema.json).
It is deliberately an envelope, not a replacement for package-native receipts:
old receipt bytes remain unchanged, the adapter version is explicit, and a
changed result must fail the replay comparison. The Go validator and Python
bridge therefore share the inventory/contract boundary while keeping their
runtime-specific checkers and historical compatibility paths intact.

The first coverage-extension cases are connector-only catalog entries rather
than retroactively invented reproduction packages:
`finite-binomial-probability`, `polynomial-derivative`, and
`orbital-escape-speed-squared`. Their native receipts are versioned, exact,
and fail closed on changed inputs. The registry remains the source of truth
for the 79 retained reproduction directories; these three entries are
explicitly connector-only until a standalone package, source pin, and
package-level replay are warranted.
