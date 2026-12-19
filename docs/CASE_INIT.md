# M0 case intake

`mathcase case-init` creates an unsigned M8 DRAFT dossier from one problem in a validated M0 catalog snapshot. It is the local catalog-to-case intake step used before V3 review.

```powershell
go run ./cmd/mathcase case-init `
  --snapshot data/local/staging/catalog/catalog.snapshot.json `
  --problem-id problem-id `
  --case-id case-problem-id `
  --created-at 2026-10-20T20:00:00Z `
  --output data/local/staging/case-problem-id-dossier.json
```

The command requires an exact problem ID and a recorded case-creation time. It validates the snapshot digest, finds the selected problem and all linked source records, and requires every linked source to be cleared for `LOCAL_STORAGE`. The output directory must already exist. It refuses missing source links, unknown items, invalid identifiers, and an existing output file.

The dossier preserves the catalog snapshot digest, the source problem status in `problem.m0_status`, the informal and any supplied Lean statement, and each linked source's M0 revision, locator, content digest, license, allowed uses, attribution, and rights-evidence ID. The source records remain `PENDING` for fetch and `UNAUDITED`; reading catalog metadata does not claim a fresh source fetch or audit.

All seven verification gates are initialized as `PENDING`. The case stays in `DRAFT`, with an unresolved verdict, no proof attempts, no evidence or exposition records, no claim class, and no M7 receipt. A missing Lean statement stays missing. A supplied Lean statement does not pass V3. Later M7 work must still create and review all five exposition tiers together.

`case-init` is local-only. It makes no provider, solver, training, or signing calls and grants no `PROVIDER_INPUT`, `TRAINING`, or public-export permission. It verifies the M0 snapshot and its recorded rights fields; it does not re-fetch or independently hash the raw upstream source file. Run `python scripts/verify_source_pins.py` for the repository's separate source-byte and revision checks where an item pin is registered. A candidate-only NL-to-Lean frontend and append-only M8 candidate-reference path now exist, but neither produces V3 evidence by itself. An approved model adapter, target-specific clearance, tracked Lean source, independent review, and execution-bound boundary probes are still required before any formalizer-lane campaign.
