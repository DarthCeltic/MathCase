# Local research controller

MathCase's local research controller records a bounded, read-only view of what the system can do for one research case. It is an evidence and experiment-planning layer, not an autonomous proof searcher.

## What runs locally

`research-case plan` reads and validates the immutable case history, derives its current status, and prints a graph-bound role plan. It starts no role workers.

`research-case run-local-roles` runs only the deterministic local experiment designer and evidence auditor when their inputs allow it. The proposer and adversarial checker remain blocked while model access is disabled. The formalization worker remains blocked because this command never starts Lean. A drafted transfer protocol is not an executed comparison.

Every local role run writes one immutable, hash-bound receipt under the explicitly supplied receipt root. It does not append to the case event history, spend a proof attempt, call a provider or network service, launch Docker or Lean, or change M0, M4, or any other dossier gate. Duplicate receipt paths are refused. A paused case must be explicitly resumed before a local role run.

## Inspect a case

The commands below use an existing case ID returned by `research-case create`, its owner-local evidence directory, and a separate owner-local receipt directory. Replace the quoted case-ID placeholder with the actual ID.

```powershell
go run ./cmd/mathcase research-case status `
  --evidence-root <evidence-root> `
  --case-id 'mc-<64-hex-digits>'

go run ./cmd/mathcase research-case plan `
  --evidence-root <evidence-root> `
  --case-id 'mc-<64-hex-digits>'

go run ./cmd/mathcase research-case run-local-roles `
  --evidence-root <evidence-root> `
  --case-id 'mc-<64-hex-digits>' `
  --receipt-root <receipt-root>
```

## Bind a related-result search

After an M0-reviewed case has an owner-local graph search and a saved
`research-case suggest-related` output, pass that output to `plan` with
`--related-suggestions`. The CLI accepts only a bounded regular file whose
case ID, statement/catalog binding, current status, and embedded receipt match
the case and pinned graph. It emits controller-plan v3 with the receipt hash
and candidate IDs bound into the plan.

These are lexical references for review. The output contains no theorem text
and does not grant proof-use rights. The plan remains read-only: a known exact
graph match is not a held-out transfer target, and related suggestions do not
authorize a proof attempt or change M0/M4.

```powershell
go run ./cmd/mathcase research-case plan `
  --evidence-root <evidence-root> `
  --case-id 'mc-<64-hex-digits>' `
  --related-suggestions <related-suggestions.json>
```

The run command prints the receipt's case ID, run ID, relative path, and hashes. Open that returned receipt path to inspect each role state, blocker, output binding, and the explicit zero counts for model, provider, network, Lean, proof-attempt, evidence-append, and M4 effects.

## Pause and resume

Pause and resume append reasoned events to the immutable case history. They do not run proof work. A paused case cannot run local controller roles until an owner resumes it.

```powershell
go run ./cmd/mathcase research-case pause `
  --evidence-root <evidence-root> `
  --case-id 'mc-<64-hex-digits>' `
  --reason "Paused at a safe boundary"

go run ./cmd/mathcase research-case resume `
  --evidence-root <evidence-root> `
  --case-id 'mc-<64-hex-digits>' `
  --reason "Owner resumed after reviewing the saved state"
```

## Read the limits correctly

- M0 review and an exact knowledge-graph search are inputs to statement-dependent planning; the plan does not supply either one.
- A role marked `COMPLETED` means its deterministic local task completed. It does not mean the theorem was proved, a learner comparison ran, or a dossier gate passed.
- `BLOCKED` records unavailable capabilities or unmet evidence prerequisites. It is not a proof failure.
- A controller receipt records the state at one case-history head. Later case events do not rewrite that receipt.
- A proof attempt requires a separate exact-target authorization and proof-worker action; this controller command cannot authorize or begin one.

Focused checks:

```powershell
go test ./internal/researchctl
go test ./cmd/mathcase -run '^TestResearchCaseCLIRecordsReviewAndExactGraphSearch$' -count=1
```
