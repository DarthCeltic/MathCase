# Bounded local Pantograph search

MathCase has two separate local Pantograph paths. `PantographTacticSolver` replays the fixed R0b plan as a calibration fixture. `PantographSearchSolver` takes a problem's Lean proposition, selected Lake project, and imports as runtime inputs, then searches within a bounded, goal-aware tactic set.

## Search contract

- The bounded tactic vocabulary is defined in `scripts/pantograph_search.py`. Candidate order depends on the current goal and local context: it prioritizes matching hypotheses, equality and connective targets, safe `cases` candidates from decomposable local hypotheses, and shape-matched `ring`, `norm_num`, `omega`, or `linarith` attempts for algebraic and arithmetic goals. It does not use theorem names, expected answers, or tactic code from a problem record or provider.
- Search follows successful single-goal and branching states, up to 16 open goals per state, four context-decomposition candidates per goal, 128 expanded states, and depth 6. It records `branch_limit` when a tactic exceeds the open-goal cap. The selected Lake project and module imports come from local runtime configuration.
- Search and the independent Lean verifier use the same selected Lake project and import list. The project must provide a `lean-toolchain`, Lake configuration, and `lake-manifest.json`; the verifier checks the dependency pins and binds its receipt to the project snapshot.
- The selected project's requested modules must already be available in its Lake environment. The route does not implicitly build arbitrary targets; prepare that project explicitly before running the problem.
- Runtime defaults are 64 expanded states and depth 4. The actual search window is 25 seconds and starts only after the first goal has been elaborated; Pantograph caps each tactic operation at 4 seconds, nested within that 25-second search window. A tactic result that arrives after the absolute search deadline is discarded even if it closes the goal. Before search, the Python bridge separately allows 5 seconds for the pinned Lean version probe, 25 seconds for the Lake environment, 10 seconds for runtime identity capture, 480 seconds for Pantograph startup, and 25 seconds for initial-goal elaboration. The startup limit covers process launch, ready response, and the `automaticMode=false` acknowledgement as one deadline. Runtime identity capture runs in an owned worker process that is terminated and reaped at its deadline. Python shutdown has a 4-second grace. The startup allowance is a slow-start ceiling, not additional tactic-search time.
- The Docker route has a bounded 120-second container setup watchdog and a 695-second host-process envelope containing setup, the declared bridge phases, and a 1-second launch margin; a separate 10-second forced-container cleanup grace makes the total default request ceiling 705 seconds (11 minutes 45 seconds). The host-Python route has a 575-second total ceiling (9 minutes 35 seconds) because it has no Docker setup or container-cleanup phases. These are outer ceilings for a bounded request; actual tactic search remains capped at 25 seconds. Go traces carry the typed budget profile and the exact host-process deadline; Python stderr carries request-hash-bound phase events.
- `solve-local --search-timeout` and `falsify-local --search-timeout` mean the total local Pantograph request budget, including setup and cleanup. Zero selects the route-specific bounded profile. An explicit total budget shorter than that profile, or a caller deadline shorter than the requested total, is refused before dispatch. Caller cancellation remains active during execution.
- The independent Lean check runs in an isolated container once per step: a version check, two builds of the trusted audit modules, the candidate compile, a kernel recheck, and the audit run. Each container step has its own limit of 2 minutes, and the whole verification request has a ceiling of 6 minutes. `--verification-timeout` sets that request ceiling (default 6 minutes); the 2-minute step limit is not raised by it. A step that reaches either limit is refused with an error that names the step, `DEADLINE_EXCEEDED`, and whether the per-step limit or the request ceiling ended it, and its container is removed. Measured on the pinned Mathlib snapshot image with the hero proof (measured 17 December 2026): a cold start after a long idle took 127 seconds in all (82 s for the first trusted build, 29 s for the checker build, 5 to 6 s for each of the other steps before the audit run); warm starts took 37 to 56 seconds, with every step 4 to 29 seconds. Before this change all steps shared one 2-minute budget, which a cold start could not fit.
- A candidate returns only after Pantograph reports a closed goal. MathCase then independently compiles it with the selected project's Lean CLI and audits `#print axioms`; only that receipt can make the cascade attempt pass.
- Both solved and exhausted searches retain engine, node count, tactic-call count, depth, stop reason, and a versioned `local_process_trace` in the solver attempt. The trace captures the exact bridge stdin, bounded stdout/stderr prefixes, full-stream and captured-byte hashes, executable and bridge file hashes measured before/after, argv, working directory, process ID, timestamps, exit code, and timeout/cancellation/output-limit disposition. Parse and process failures keep the trace on the failed attempt.
- Successful Pantograph and Z3 bridge responses also carry a typed runtime identity: Python implementation/version and executable hash; the installed distribution inventory and digest, including VCS revisions and direct-URL metadata digests; relevant module-tree hashes; and bridge-specific artifacts. Pantograph additionally binds the `pantograph-repl`, Lake/Lean executables, toolchain and Lake project pins, and a digest of the resolved `LEAN_PATH`. Z3 binds the pinned requirements file and the installed Z3 module tree. These runtime identities are captured into the solver receipt and validated by the Go reader.
- Without a configured Pantograph image, search uses the default host trace `HOST_PROCESS_UNISOLATED` / `CAPTURED_IO_ONLY`. Supplying the immutable image ID in `MATHCASE_PANTOGRAPH_SANDBOX_IMAGE` (or `--pantograph-sandbox-image`) routes both search and fixed-plan replay through Docker with `--network=none`, read-only source mounts, a non-root UID, dropped capabilities, no-new-privileges, bounded CPU/memory/processes, and disposable writable scratch. The typed trace records the image ID and requested profile as `DOCKER_NO_NETWORK_CONFIGURED`. This is launcher-configuration evidence, not a signed Docker-engine attestation.
- Runtime identities and traces are descriptive execution provenance; they do not independently establish proof validity. The full child-process tree and environment are not captured, and a proposer result still requires the independent Lean kernel and axiom audit. Output-limit overflow cancels the bridge process and preserves the bounded trace; container timeout/output-limit paths also attempt to remove the named container and preserve that disposition.
- The container route does not establish a signed Docker-engine or OS-level attestation. The production known-result smoke on 2026-10-24 used the explicit no-network Pantograph image and passed through the independent Lean kernel and axiom verifier; it is one simple reflexive equality, not broad solver or discovery evidence. Z3 remains a host process and is still marked `HOST_PROCESS_UNISOLATED`. The host Python environment is reduced to operating-system and path variables; the container receives only its explicit runtime variables.

## Run a local problem

From the MathCase repository root, first prepare the selected Lake project and the modules it imports. Put the problem in one JSON file:

```json
{
  "id": "sample-problem",
  "title": "A sample proposition",
  "statement": "The proposition follows from its Lean definition.",
  "lean_statement": "Selected.proposition"
}
```

Then run the local route:

```powershell
go run ./cmd/mathcase solve-local --problem .\problem.json --lean-project C:\path\to\lake-project --imports Selected
```

The command prints the proof attempt and its solver receipts as JSON. Verification receipts are written under `data/local/verification/receipts/`. Each run opens a locked local solver session and durable cost journal at `data/local/verification/costs/solver-costs.jsonl` before search, then closes the session before returning. The ledger and receipts stay under Git-ignored `data/local/`. This route makes no provider call and does not create a source-cleared case or pass V3-V7; those remain separate dossier gates.

Relative workspace, receipt, and cost-journal paths are resolved from the configured MathCase repository root, not from the selected Lean project's working directory. Local storage paths reject UNC paths. This keeps the CLI contract stable when Lean runs inside a separate project.


## Verified scope and limits

The tactic vocabulary is bounded. A selected theorem project supplies its own imports and matching project configuration. This route does not establish broad tactic coverage, Mathlib-scale throughput, open-problem solving or theorem discovery.

The Lean kernel verifier, proposition checker, and randomized evaluator run in the pinned Docker sandbox described in [`sandbox/lean/README.md`](../sandbox/lean/README.md). The fixed R0b Pantograph replay also has an optional pinned-container route; its live test proves the proposal path can run with Docker networking disabled, but does not replace a kernel/axiom receipt. Pantograph search and Z3 still run as host processes; their OS isolation is incomplete, so keep provider-generated executable input out of those routes. Agent-surface inference remains separate and does not execute code locally.
