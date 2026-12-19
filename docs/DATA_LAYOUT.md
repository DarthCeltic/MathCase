# Data and source layout

| Location | Contents |
|---|---|
| `cmd/`, `internal/` | Go commands and application/domain/verification code. |
| `mathcase/`, `scripts/` | Python tools, saved readers, local API and dispatch controls. |
| `ui/prototype/` | Case Desk reading workspace and Intake. |
| `schemas/`, `config/` | Configuration/data schemas and checked-in non-secret configuration. |
| `proofs/` | Lean sources and original mathematical evidence. |
| `data/reference/` | Checked-in reference catalogue and its metadata. |
| `data/local/` | Ignored machine-local configuration, drafts, journals, generated receipts and tool outputs. |

The no-key fallback uses the curated bundle at `ui/prototype/data/case-library/`: two raw saved proof examples with their exact source/check artifacts, zero proof-pair records, and no training or evaluation role. Three separate hero-story records retain the parent, counterexample and compiled-child evidence under `docs/portable-hero/` and their original proof paths. A configured internal workspace takes priority over this fallback. Nested `data/local` names inside fixed evidence preserve original artifact paths; they are not live account configuration.

Raw sources, curated data and derived artifacts remain distinct. Each derived item retains its exact source revision, permitted uses and content digest. A source filename or repository license does not replace item-level permission. Reference-only material cannot become provider input, training data or public export without its required use record.

Locked evaluation material remains separate from retrieval, global content search, provider input, training and pair mining. A reference index returns permitted locators rather than clearing source content. Source snapshots and receipts are checked as exact bytes; an unavailable or changed artifact stays unavailable rather than being recreated from prose.

Credentials, account evidence, grants, keys, full journals, environments and caches stay outside the tracked source payload. Local profiles name environment variables instead of containing secret values. See [source-use policy](CORPUS_SOURCE_POLICY.md), [budget reconciliation](CAMPAIGN_BUDGET_RECONCILIATION.md) and [verification](VERIFICATION.md).
