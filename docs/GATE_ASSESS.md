# Local V3-V7 gate assessment

`mathcase gate-assess` computes and persists a V3 statement-fidelity, V4 falsification, V5 lemma-essentiality, V6 rights/leakage, or V7 literature/priority result into a new dossier revision. It does not accept a caller-supplied gate status or overwrite files.

## Command

```powershell
go run ./cmd/mathcase gate-assess `
  --dossier data/local/staging/case/dossier.json `
  --assessment data/local/staging/case/v4-assessment.json `
  --evidence-root data/local/staging/case/evidence `
  --output data/local/staging/case/dossier-revision-v2.json
```

The `--output` file must not already exist. It must use the canonical next-revision name `dossier-revision-v<predecessor-version+1>.json` in the same bundle directory as the input. The predecessor must still match the exact bytes loaded by the command and be the current bundle tip; stale, branched, alternate-name, and cross-directory writes are refused before output creation. A successful assessment increments `case.version` and sets `case.updated_at` to the assessment's `recorded_at`. The command checks the input dossier and assessment as strict JSON, rejects symlinks and non-regular files, binds the assessment to the dossier's exact problem ID and `ProblemStatementDigest`, and replaces only a clean pending V3-V7 record or reassesses a BLOCKED/FAILED record. Reassessment requires at least one new evidence ID and records the exact predecessor dossier digest plus its prior status, summary, and evidence IDs; the predecessor file is preserved. A PASSED gate and an evidence-bearing PENDING row cannot be replaced. For each evidence ID used by the computed gate record, `--evidence-root` must contain a regular file named `<evidence_id>.artifact`. The command hashes the exact bytes and stores one `evidence_artifacts` reference per ID in the dossier.

Successful recording returns exit code 0 whether the computed gate result is `PASSED`, `FAILED`, or `BLOCKED`. The JSON result on stdout reports `gate_status`, evidence IDs, and the new dossier's SHA-256. A command or input error returns exit code 2 and writes no output dossier. A recorded negative or incomplete gate is still evidence and must not be re-labeled as a pass.

## V3 input

Use `gate: "V3"` and provide `statement_fidelity` as a complete `domain.V3StatementFidelity` record. The review's source statement must exactly match `problem.statement`; its normalized Lean statement must exactly match `problem.lean_statement`; its catalog-snapshot digest must match the dossier; and its back-translation author must be independent of the Lean statement author. The schema requires the back-translation role `COMPARISON_WITNESS_NOT_GROUND_TRUTH`, a human semantic comparison and unresolved-assumption list, an explicit natural-parameter inventory, and boundary probes for `n=0`, `n=1`, plus an empty-object probe or an explicit `NOT_APPLICABLE` result.

For V3, also pass `--catalog-snapshot FILE` and `--lean-source-root DIR`. The command reopens the M0 snapshot and source-item artifact, then reopens the Lean declaration from a clean, tracked Git checkout at the exact pinned revision. The back-translation artifact must equal the typed witness bytes; the semantic-diff and boundary-probe artifacts must strictly decode and match their typed records. These checks establish byte and pin consistency only.

`gate-assess` currently fails closed on every would-be V3 pass. The typed reviewer ID and human-review booleans do not authenticate an independent reviewer, and the current evidence schema has no authenticated semantic-review receipt. A `CONSISTENT` boundary probe is also blocked until an execution-bound Lean receipt producer/validator can prove it ran the exact source and Lean instances recorded in that probe. `NOT_APPLICABLE` remains a disposition for the empty-object probe and does not need a Lean execution receipt; it does not waive reviewer authentication. A material semantic difference or inconsistent probe produces `FAILED`; missing or unauthenticated review evidence produces `BLOCKED`. Finite probes never prove general equivalence. The candidate-only NL-to-Lean frontend validates the exact M0 target and item clearance before dispatch. The integrated `mathcase formalizer-run` command now composes the Nebius adapter, clearance preflight, cost journal, durable candidate artifact, and pinned Lean statement checker. Its local source-snapshot qualification does not establish a live provider call: no current item-specific clearance authorizes formalization, and no provider response or new Lean candidate exists. `case-init` still creates only a local M0-to-DRAFT dossier; tracked candidate source and case-specific independent V3 evidence remain prerequisites before a formalizer-lane campaign.

## V6 input

Use `gate: "V6"` and provide `provenance` with the exact `artifact_sha256` already recorded in `dossier.provenance_artifact_sha256`, the dataset-split digest and evidence ID, leakage-audit evidence ID and result, audited `source_ids`, one pinned catalog `SourceVersion` plus `required_uses` for each source, a reviewer ID, and the evidence IDs linking all of those records to the dossier. The assessor computes `PASSED` only when every used source is cleared for the required uses, each source has item-level rights evidence, the split and leakage records are linked, and leakage was not detected. Restricted rights or detected leakage produce `FAILED`; missing or incomplete records produce `BLOCKED`.

## V7 input

Use `gate: "V7"` and provide `literature.searches` (each with database, query, search time, and linked evidence ID), a nonempty `findings` list, the reviewer ID, evidence IDs, and a `novelty` disposition. `OPEN` and `KNOWN_SOLUTION` both pass the literature-review process; `KNOWN_SOLUTION` records explicitly that the result is not a new discovery. `UNCERTAIN`, missing searches, or incomplete evidence produce `BLOCKED`.

## V4 input

Use schema `mathcase-gate-assessment-v1`, set `gate` to `V4`, and include the dossier's exact problem ID, statement digest, and a nonzero `recorded_at` timestamp. `falsification` contains a `domain.V4FalsificationAudit` value, for example:

```json
{
  "schema_version": "mathcase-gate-assessment-v1",
  "gate": "V4",
  "problem_id": "problem-id-from-dossier",
  "problem_statement_sha256": "<ProblemStatementDigest from the dossier>",
  "recorded_at": "2026-10-20T19:00:00Z",
  "falsification": {
    "hypotheses_present": false,
    "hypotheses_satisfiable": true,
    "hypothesis_evidence_id": "randomized-receipt-id",
    "randomized_check_status": "SAMPLES_PASS",
    "randomized_tests_run": 64,
    "randomized_counterexample_observed": false,
    "randomized_counterexample_verified": false,
    "randomized_evidence_id": "randomized-receipt-id",
    "smt_search_status": "UNSAT",
    "smt_witness_kernel_passed": false,
    "smt_witness_axioms_passed": false,
    "smt_evidence_id": "smt-receipt-id",
    "negation_search_status": "NO_COUNTEREXAMPLE_FOUND",
    "negation_search_evidence_ids": ["negation-receipt-id"]
  }
}
```

The evidence IDs must already exist in the dossier's evidence collection. V4 is `PASSED` only when every required bounded check completes without a verified counterexample; observed but unverified counterexamples and incomplete checks produce `BLOCKED`; verified counterexamples produce `FAILED`. A pass does not establish truth.

## V5 input

Use `gate: "V5"`, include `proof_sha256`, and provide the typed `essentiality` record:

```json
{
  "schema_version": "mathcase-gate-assessment-v1",
  "gate": "V5",
  "problem_id": "problem-id-from-dossier",
  "problem_statement_sha256": "<ProblemStatementDigest from the dossier>",
  "proof_sha256": "<proof digest shared by the passed V1 and V2 records>",
  "recorded_at": "2026-10-20T19:00:00Z",
  "essentiality": {
    "ablations": [
      {
        "lemma_id": "lemma-identity",
        "attempted": true,
        "search_completed": true,
        "ablated_proof_closed": false,
        "ablated_source_sha256": "<SHA-256 of the ablated proof source>",
        "evidence_id": "ablation-receipt-id"
      }
    ]
  }
}
```

The proof digest must match passed V1 and V2 records and a passing kernel-verification attempt in the same dossier. Each ablation evidence ID must exist in the dossier. V5 passes only when every distinct lemma ablation was attempted, its bounded search completed, and the ablated proof did not close. An incomplete search is `BLOCKED`; if an ablated proof closes, V5 is `FAILED`.

## Evidence boundary

The assessment hashes and records the exact evidence files present at assessment time. `dossier-audit --evidence-root DIR` reopens those files and refuses readiness if any bytes differ. `dossier-verify` applies the same readback check to signed dossiers. The hash proves byte identity only: it does not authenticate a reviewer, prove the file's claims, or establish that the typed assessment fields were honestly derived from the file. Independently inspect the source-backed catalog, Lean statements, rights records, split and leakage audits, literature searches, reviewer and boundary-probe records, randomized, SMT, negation-search, and ablation artifacts. V1 still has no `gate-assess` route; it remains attached to the real kernel build boundary.

## Immutable M4 dossier revision

`mathcase dossier-revise-m4` links a newly validated execution-bound Lean receipt to an existing dossier by writing a new revision beside its predecessor in the same bundle:

```powershell
go run ./cmd/mathcase dossier-revise-m4 `
  --dossier data/local/staging/bootstrap-dossier-0000/dossier.json `
  --lean-receipt data/local/staging/bootstrap-dossier-0000/receipts/lean-<id>.json `
  --output data/local/staging/bootstrap-dossier-0000/dossier-revision-v2.json
```

The command requires the receipt to be in that bundle's `receipts/` directory, match the exact dossier statement, proof, and toolchain, and pass the shared execution-bound receipt validator. It keeps the predecessor file and historical receipt, appends the fresh receipt and attempt, updates the shared V1/V2 pointer, and increments the case version. To prevent branches, the input must be the current bundle tip and the output must use the single canonical next-version name `dossier-revision-v<predecessor-version+1>.json`; exclusive creation rejects a concurrent duplicate. Exposition proof references and evaluation proof bindings are left unchanged. The command does not alter V3–V7, change `statement_audit`, sign, or pass delivery readiness.

Capture the revision command's raw stdout, stderr, exit code, exact argv, Go version, source SHA, predecessor SHA, receipt SHA, and output SHA in a new diagnostics directory. The existing Bootstrap revision-v2 wrapper transcript was not retained; its output has been independently reopened by `dossier-audit`, but that audit is not a substitute for the missing builder receipt. Reopen each revision with `dossier-audit --lean-receipt-root ...` and preserve the audit outputs separately.

Direct persistence and signed-parent APIs require a `VerifiedDossierEvidence` value returned by `persistence.VerifyDossierEvidence`. That proof is bound to canonical dossier bytes and stores paths privately; signing, signed verification, and signed storage reopen M4/M7 and all pinned gate artifacts at their use boundary. This establishes local file consistency, not independent issuer authenticity. Do not load/generate a key or sign without the owner's explicit hold being lifted.
