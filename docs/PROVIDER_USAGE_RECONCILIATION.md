# Provider usage reconciliation

The API-billing reconciliation contract checks exact per-call usage against a normalized provider export.

The M4 budget package exposes `ReconcileProviderUsageJSONL` and a `RunBudget` wrapper. The reconciler accepts a closed local cost JSONL ledger and a strict normalized JSON export with one provider row per call. It checks provider/account identity, call IDs, model, input/output tokens, billed micro-USD, and that both sides fall within the declared half-open time window. The timestamp in the normalized export must represent request creation/start for window selection. `ProviderUsageReconciliationStore` can persist a validated report as an immutable, content-addressed local snapshot.

Example normalized export:

```json
{
  "schema_version": "mathcase-provider-usage-export-v1",
  "provider_id": "provider-name",
  "account_profile": "account-profile",
  "period_start": "2026-10-20T00:00:00Z",
  "period_end": "2026-10-21T00:00:00Z",
  "records": [
    {
      "provider_call_id": "request-id",
      "model": "model-name",
      "input_tokens": 100,
      "output_tokens": 25,
      "billed_cost_micros": 42,
      "occurred_at": "2026-10-20T15:30:00Z"
    }
  ]
}
```

Costs must be normalized to integer micro-USD without rounding away a difference. Aggregate-only exports cannot satisfy the per-call contract. Extra or missing calls, any field mismatch, unknown ledger usage, unfinished calls, or a recorded charge above its call ceiling make the report inconsistent. The `RunBudget` wrapper halts future reservations on inconsistent or invalid evidence; it cannot cancel work already in flight. The report includes SHA-256 hashes of the exact ledger and export input bytes.

These hashes establish which bytes were compared; they do not prove that the export came from the provider. A provider-specific fetch/import adapter and an independent balance or billing check are still required for a separately configured provider-API run. Process isolation remains a separate gate for locally executed code, so external local proof-generation stays disabled until that gate passes. If the provider offers only aggregate rows, keep API-billed spending paused until the accounting path can reconcile them without weakening per-call ceilings.
