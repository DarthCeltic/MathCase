# MathCase paid-dispatch budget gate

The paid Proof Desk route has a cumulative **$10 OpenAI/Nebius ceiling**. It accepts owner-owned prepaid funds only. Pay-as-you-go, shared funds, and top-ups are out of scope. The local call ledger is only a check against the account report; it cannot establish account balance or complete prior use.

## Owner input needed before paid dispatch

The gate reads `data/local/config/campaign-budget-reconciliation.json`, which is ignored local configuration. No positive reconciliation file is checked into the repository or created by tests. The required shape is [owner-campaign-budget-reconciliation-v1.schema.json](../schemas/owner-campaign-budget-reconciliation-v1.schema.json).

The reconciliation lists the providers enabled for paid dispatch. Each enabled provider must have fresh account evidence; a disabled provider is not fabricated to satisfy the schema. Add that provider to `enabled_providers` only after its own account and prepaid balance are verified. Regardless of route enablement, include every prior OpenAI/Nebius campaign charge and unfinished reservation in the combined $10 accounting.

For each enabled provider account, provide:

- a redacted account label, owner-owned prepaid status, and confirmation that pay-as-you-go and top-ups are disabled;
- all prior use covered by the $10 limit and the amount of cumulative use in micro-USD;
- the current remaining owner-owned prepaid amount in micro-USD;
- a fresh redacted dashboard evidence file at `data/local/verification/campaign-budget-evidence/<label>` and its SHA-256 digest.

Do not put API keys, tokens, full payment details, or unredacted screenshots in either local file. The gate rejects missing providers, duplicate accounts, future or stale readings, paths outside the private evidence directory, hash changes, malformed call ledgers, unfinished reservations, and headroom below the full $0.02 run reservation.

The gate reconciles usage separately for each provider: for each provider it takes the greater of the account's cumulative-usage bound and that provider's deduplicated local ledger total, then sums those provider totals under the combined $10 ceiling. This avoids adding overlapping account and ledger reports twice while retaining charges reported by one provider and logged only for another. A prepaid balance is also a snapshot; local finished charges for that provider after its observation time are debited before computing current route headroom. Each route receives only the remaining headroom backed by that same provider's verified prepaid balance; Nebius credit cannot fund OpenAI calls. A cross-process start lock and unfinished-run check prevent a second dispatch while the first run remains unresolved.

This file schema and hash check do not independently authenticate a provider dashboard. `READY` means fresh owner-attested evidence passed the local validation rules for the enabled providers only. Route-specific item clearance, a current provider grant, and verification that the active credential belongs to the reconciled account remain separate requirements.
