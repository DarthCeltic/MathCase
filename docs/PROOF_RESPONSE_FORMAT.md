# Structured proof responses

MathCase accepts proof-worker output through a versioned JSON envelope. The envelope binds one candidate proof to one exact MathCase problem and one validated M0 catalog snapshot before Lean is started.

MathCase has two proof-worker entry points with different wire formats. The provider-backed cascade solver accepts only a bare Lean `by` block in the completion text; it does not unwrap Markdown fences or response labels, and it rejects malformed grouping before proposing a candidate. The `verify-imported-proof --proof-response` entry point below instead requires the versioned JSON envelope and its exact problem/catalog digests. Keep the formats distinct: both preserve the raw response, and neither format check replaces Lean's exact-target verification.

## Required response

Save exactly one JSON object in UTF-8. Do not include Markdown fences, commentary, a theorem declaration, imports, or additional fields.

```json
{
  "schema_version": "mathcase-lean-proof-response-v1",
  "candidate_id": "candidate-example-r1",
  "problem_id": "mathcase-problem-id",
  "problem_statement_sha256": "lowercase SHA-256 from MathCase's statement digest",
  "lean_statement_sha256": "lowercase SHA-256 of the exact Lean statement UTF-8 bytes",
  "catalog_snapshot_sha256": "lowercase SHA-256 content digest of the validated M0 catalog snapshot",
  "proof_term": "by\n  exact proof_for_the_pinned_target"
}
```

The statement digest covers the problem ID, informal statement, and Lean statement using MathCase's canonical digest function. The Lean statement digest covers the exact `lean_statement` bytes in the problem JSON. The catalog digest must match the snapshot loaded by MathCase. A worker must receive these pinned values with its task and return them unchanged.

`proof_term` is one Lean `by` block. MathCase rejects whole source files, free-form text, unknown fields, duplicate JSON keys, trailing JSON, mismatched identifiers or digests, blocked proof syntax, and unbalanced grouping delimiters before launching Lean. LF and Windows CRLF line endings are accepted and normalized to LF for generated Lean source; lone carriage returns are rejected. Raw response bytes remain bound by their response hash. A rejected response is saved as a `PROOF_RESPONSE_REJECTED` packet with the response hash and rejection reason; it has no Lean receipt and cannot be attached to a dossier.

## Local verification

Use the structured response path for proof-worker output:

```text
mathcase verify-imported-proof --problem problem.json --catalog-snapshot catalog-snapshot.json --proof-response candidate-response.json --lean-snapshot-manifest snapshot-manifest.json --lean-image sha256:... --receipt-root receipts --packet-output imported-proof-packet.json
```

The alternative `--proof-term` input is for an operator-authored Lean by-block only and requires the explicit `--operator-authored-proof` acknowledgement. Proof-worker output must use `--proof-response` so the candidate and target bindings are checked before Lean. The operator path does not carry a proof-worker response envelope. Both paths remain subject to the pinned M0 source-use decision and the same sealed Lean check. Lean decides whether the candidate proves the exact target; passing the response-format check alone does not establish correctness, novelty, or dossier acceptance.
