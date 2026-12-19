# Telescope feature evidence

`telescope-rank` accepts feature values only when each value points to a separate, hash-pinned evidence artifact. The rank formula remains `taste × (1 + sum(conditional taste)) × boundary tension × max(technique compatibility)`; this contract adds traceability and does not assign, infer, or calibrate any feature values.

Every artifact is a strict `mathcase-telescope-feature-evidence-v1` JSON file named `<evidence_id>.json` under the directory passed as `--evidence-root`. Its `evidence_id`, scored `problem_id`, feature `kind`, optional related-problem or technique ID, numeric `value`, M0 snapshot digest, source IDs and source digests, method, and rationale must match the feature row and exact M0 catalog. An artifact can cite multiple sources. The feature row stores the artifact ID and SHA-256 of the exact file bytes. Each evidence artifact is consumed once.

The four feature kinds are `TASTE`, `CONDITIONAL_TASTE`, `BOUNDARY_TENSION`, and `TECHNIQUE_COMPATIBILITY`. Conditional taste names a different problem already present in M0. Technique compatibility names a caller-defined technique ID. Every cited source must be linked to the scored problem; conditional taste evidence may also cite sources linked to the related problem. Each source must match the recorded M0 content hash and have explicit `INDEX` permission. `INDEX` permission does not imply `TRAINING` permission.

Example artifact:

```json
{
  "schema_version": "mathcase-telescope-feature-evidence-v1",
  "evidence_id": "taste-example-001",
  "problem_id": "example-problem-001",
  "kind": "TASTE",
  "value": 0.42,
  "catalog_snapshot_sha256": "<exact M0 snapshot SHA-256>",
  "sources": [
    {
      "source_id": "source-example-001",
      "source_sha256": "<exact source content SHA-256>"
    }
  ],
  "method": "<record how the value was obtained>",
  "rationale": "<explain the source-backed observation>"
}
```

The matching feature reference is:

```json
{
  "evidence_id": "taste-example-001",
  "artifact_sha256": "<SHA-256 of the exact artifact file bytes>"
}
```

Run the ranker only with an exact validated M0 snapshot and the evidence directory:

```powershell
go run ./cmd/mathcase telescope-rank --snapshot data/local/catalog.snapshot.json --features data/local/telescope/features.json --evidence-root data/local/telescope/evidence --output data/local/telescope/rank.json
```

One Formal Conjectures candidate remains in M0 with pending rights and no `INDEX` permission. M1 still has no broader V3-reviewed candidate pool, populated feature values, calibration set, or evaluation against outcomes. These are input requirements, not fabricated defaults.
