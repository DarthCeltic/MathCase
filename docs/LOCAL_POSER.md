# Local M2 Poser

`mathcase pose-local` runs MathCase's zero-cost structural proposal generator. Each parent must come from an immutable, delivery-ready M8 dossier with a valid Ed25519 signature from an explicitly trusted signer. The loader checks the signed dossier hash, its provenance-artifact/catalog-snapshot digest, exact problem statements and source identities, the catalog's passed human statement audit, local-storage and derivative rights for every source, and the exact proof bytes against a signed passing solver attempt and V1/V2 records. It then derives the V1/V2/V3 parent receipts from that signed dossier. Caller-supplied verification records are rejected. Hybridization requires a second parent that independently passes the same checks.

## Run

```powershell
go run ./cmd/mathcase pose-local --request path\to\poser-request.json --dossier-root data\local\dossiers --trusted-signers data\local\trusted-signers.json
```

The request contains parent references, not claimed receipts. For example:

```json
{
  "primary": {
    "case_id": "case-known-theorem",
    "dossier_sha256": "<64 lowercase hex characters>",
    "signer_id": "local-signer",
    "catalog_snapshot_path": "data/local/catalog.snapshot.json",
    "verified_proof_path": "data/local/proofs/known-theorem.lean",
    "lean_declaration": "theorem known_theorem (n : Nat) : n = n"
  },
  "operators": ["RELAX"],
  "generated_at": "2026-10-20T18:00:00Z"
}
```

The separate signer key file uses this strict format:

```json
{
  "schema_version": "mathcase-trusted-signers-v1",
  "signers": [
    {"signer_id": "local-signer", "public_key_base64": "<base64 Ed25519 public key>"}
  ]
}
```

The keyring is the trust root for this local command; keep it under the ignored local-data directory and do not take a key from the dossier itself. The dossier store root must already exist. Problem/proposal JSON, catalog snapshots, proof files, key files, and request files must be bounded regular files; symlinks, unknown JSON fields, trailing documents, noncanonical dossier hashes, untrusted signers, statement mismatches, or missing rights refuse the run. Relative paths resolve from the command's working directory. `generated_at` is required so a saved request can be replayed deterministically. `operators` may contain `RELAX`, `SHARPEN`, `HYBRID`, and `DUAL`; if omitted, all four are attempted. `max_proposals` defaults to 32 and cannot exceed 128.

The loader does not rerun Lean: the trusted signature attests to the delivery-ready dossier, and the supplied proof file must match its signed passing attempt and V1/V2 proof digest byte for byte. Rebuild or re-audit the proof through the normal local verification workflow when current-environment evidence is required. The M2 command has no network or provider route.

Each response includes statement-only Lean declarations, the operator and mutation diff, deterministic proposal ID, parent lineages, signed dossier case/hash/signer references, the lineage digest, generator version, and generation time. Unsupported operators/syntax or incompatible hybrid parents appear in `refusals`; `limit_reached` reports truncation. Exit code 1 means the request ran but yielded no proposal. Exit code 2 means invalid input or a generator error.

## Current transformation boundary

The template engine parses theorem/lemma declarations and a bounded proposition fragment into a structural tree. It preserves binders and recognizes quantifiers, negation, implication, equivalence, conjunction, disjunction, equality, and order relations. It tracks implication polarity when relaxing or sharpening logical conditions. Order dualization swaps `<`/`>` and `≤`/`≥`. Hybridization composes matching implication chains when their middle terms and binders match; otherwise it forms a joint conjecture from distinct parents with identical binders.

This is not Lean's complete parser. Unrecognized syntax remains opaque and may yield no proposal. The `falsify-local` command adds a bounded first check for a saved proposal:

```powershell
go run ./cmd/mathcase falsify-local --proposal path\to\proposal.json --parents-request path\to\poser-request.json --dossier-root data\local\dossiers --trusted-signers data\local\trusted-signers.json --lean-project proofs\r0b --imports Mathlib --random-samples 64 --smt-timeout 10s
```

The parent-verification options are an all-or-none group. The request supplies the exact signed dossiers' catalog snapshots, theorem declarations, and proof files used to generate the proposal. Before running the sieve, `falsify-local` reloads each dossier, verifies its signature against the trusted keyring, derives its parent lineage again, and compares every field in proposal order. The in-memory verification token is bound to that proposal ID and lineage digest. Omitting the three options is allowed for diagnostic falsification runs; those receipts cannot become human-review eligible, even when every local search check passes.

It asks the selected pinned Lean project to elaborate the proposal as Prop, then evaluates reproducible, seeded instances for explicit nondependent declaration binders and leading universal binders over sampleable Nat, Int, and Bool types. For an outer right-associated implication chain, it can also lift leading sampleable universal binders from the final conclusion into model values, provided they neither shadow an existing binder nor occur in an antecedent. A generated Lean equivalence proves this normalization before samples count. Any proposed counterexample goes through the Lean kernel and V2 axiom audit. A separate bounded SMT-LIB query checks the candidate negation with local Z3 and exposes the same final-conclusion binder values. UNSAT records a completed search over the supported exact translation; a SAT model is only a counterexample after Lean and V2 verify its proof term. UNKNOWN, timeout, unavailable Z3, or unsupported syntax stays incomplete. Install the optional pinned MIT dependency from the repository root with .\.venv\Scripts\python.exe -m pip install -r requirements-smt.txt. A frozen easy-solver profile (pantograph-local-easy-v1, 8 states, depth 2, 5 seconds) checks whether a small local search already proves the candidate. The command also runs bounded local Pantograph search against the proposal's negation. --random-samples accepts 1–256 cases and defaults to 64; --smt-timeout accepts 1–30 seconds and defaults to 10. The statement check, randomized evaluations, SMT-LIB digest and result, proof verifications, baseline, Pantograph attempts, and overall result are recorded as local append-only receipts.

The SMT query assigns deterministic `mc_arg_N` symbols to source binders rather than emitting Lean identifiers directly. This avoids collisions with SMT-LIB commands and built-ins, including Boolean names such as `true`. The final model receipt records each solver symbol's Lean name and type alongside the raw model values.

Results distinguish `COUNTEREXAMPLE_PROVED`, `NO_COUNTEREXAMPLE_FOUND`, `SEARCH_BOUNDED`, `SEARCH_INCOMPLETE`, and `PROPOSITION_REJECTED`. A verified proof of the negation is a counterexample to the proposed claim. Sampled instances that all hold do not prove the universal claim. A missing sampled hypothesis witness does not prove the hypotheses unsatisfiable. Unsupported binder syntax or nondecidable sampled expressions are recorded as unsupported/incomplete; negation search still runs.

Exit code 0 means the bounded workflow completed, including when it found no counterexample; exit code 1 means Lean rejected the proposal as a proposition; exit code 2 means invalid input or an incomplete local execution. Use the returned status and receipts to interpret the attempt.

The final receipt also runs the `SieveEvidence` eligibility check. Each required check carries typed evidence references into the complete evidence list. The randomized result status must be `SAMPLES_PASS`; a positive test count alone is insufficient. An observed randomized counterexample must pass the Lean kernel and V2 axiom audit to count as a counterexample, and an observed but unverified witness blocks eligibility. For an unconditional proposition, the randomized receipt explicitly records that hypothesis satisfiability is not applicable. The frozen easy-solver baseline must finish; its attempt IDs are retained when present, and the append-only parent receipt links the full profile and search result even when a no-progress attempt has no separate evidence ID. An execution error blocks eligibility. It records `BLOCKED` with the missing gate requirements, `REJECTED` when a counterexample or easy-baseline proof is found, or `ELIGIBLE_FOR_HUMAN_REVIEW` when the trusted signed parents and every configured check are present. Eligibility still does not accept or promote a candidate.

This is not the complete V4 falsification sieve. The SMT translator supports explicit and leading universal nondependent Nat, Int, and Bool binders; nested nondependent Nat, Int, and Bool quantifiers; arithmetic over +, -, and *; and Boolean connectives, equality, Unicode disequality (≠), and order comparisons. Nested Nat binders are encoded as integers with guards that preserve Lean's nonnegative domain. Dependent binder types, casts, functions, and mixed numeric types fail closed. Nat variables have nonnegative constraints and Nat subtraction uses its truncated semantics. Local Z3 acceptance tests exercise nested Nat/Int universal and existential queries and check expected SAT/UNSAT outcomes. Randomized and SMT witness extraction also supports leading sampleable universal binders in the final conclusion of an outer implication chain, when those names are fresh and absent from every antecedent; the plan records their count and Lean checks the equivalence. Quantifiers elsewhere, including inside an antecedent or retained under another connective, are not returned as model witnesses, so a SAT result for those shapes may remain SEARCH_INCOMPLETE unless the existing proof constructor can prove the complete negation. Any claimed counterexample still needs a Lean kernel and V2 proof. More generally, a bounded SAT model is not trusted until Lean and V2 verify its counterexample proof, and an UNSAT result only means no model was found in the translated fragment. Dependent binder analysis, proof construction for other quantified formulas retained inside connectives, full Lean AST coverage, source-backed calibration, a first trusted signed dossier, and human review remain open. The easy baseline is a low-budget profile of the current local Pantograph engine, not an independent solver family. A generated proposal is only a candidate and cannot be promoted or sent to expensive solver work on this evidence alone.

The local generator has no network or provider route and does not ingest or persist corpus content.
