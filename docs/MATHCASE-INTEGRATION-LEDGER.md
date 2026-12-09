# MathCase integration ledger

## Documentation index

The short documentation path is [docs/README.md](README.md). It separates
current reference material from frozen dated records; the unreferenced
arithmetic v2 scoreboard pair is preserved byte-for-byte under
[`docs/history/`](history/).

## Release milestone — exact whole-number and counting door

The source profile extends `mathcase_check_math` with the
`mathcase-number-theory-v1` receipt schema. It covers formal gcd/lcm with a
Bezout certificate, modular remainders and inverses, two-row congruences,
divisibility, bounded primality and integer factorization, base conversion,
factorials, combinations, permutations, and bounded arithmetic/geometric
sequence sums and terms. Every receipt is recomputed by `mathcase_replay`;
changed claims and forged packets refuse. This is a formal structured door,
not English interpretation or an unrestricted number-theory theorem. The
coverage map names each boundary and current plain-language follow-up. This
is available through the source connector; hosted availability depends on the
deployed profile.

## Release milestone — exact algebra by substitution

The source profile extends the shared `mathcase_check_math` door
with `roots`, `factorization`, `linear_system` and `inequality`. The algebra
receipt schema is `mathcase-algebra-v1`; replay recomputes the exact result
through the catalog. Roots are limited to degree-one/two rational-root cases,
factorisation is checked by expansion without inferring irreducibility, systems
require a non-zero determinant, and inequalities are one-variable linear
forms. Unsupported irrational roots, singular systems and nonlinear forms
decline with named codes. The hosted profile reports its own availability and
version; this entry describes the source contract.

## Release milestone — structured exact-math door

The source profile adds `mathcase_check_math` to every profile that
offers `mathcase_plain_question`. It accepts only documented formal notation
and supports exact closed evaluation plus polynomial and rational-function
identity/simplification checks over bounded rational variables. Every result
has a `mathcase-structured-math-v1` receipt; `mathcase_replay` recomputes it
through the catalog. Plain-language declines name the matching structured kind
without silently interpreting English. A hosted deployment must be checked
separately against this source contract.

## Local checkpoint — receipt-linked guided sessions

The local source branch `codex/stage4-symbolic-calculus-20261205` at
`7ace0e9a` makes the guided loop an orchestration layer only. It does not
parse claims or implement TS01/TS12/TS14 mathematics: pose names a registered
checker, attack and check accept caller-supplied receipts, and each linked
receipt must replay through the catalog before it is recorded. Guided receipts
use `mathcase-guided-receipt-v2`, retain the caller wording as “not checked,”
and replay every linked digest. The source stdio tools/call regression covers
prose-only refusal, false gcd, the 1681 composite witness, odd-sum checked
instances, changed-receipt rejection, and unsupported write-up claims.

The hosted `extended` profile intentionally remains ten tools and excludes
`mathcase_guided_step` and `mathcase_get_guided_prompt` until this acceptance
slice is released; source stdio retains them for qualification. Windows
normal and optimized suites each pass 345/345. This checkpoint is local only;
no source push, Render deployment or hosted guided-session claim is made.

The same local checkpoint now gives recognised coverage examples an honest
plain-question boundary. Triangle-midpoint wording names the missing integer
coordinates and a working example; the three guided examples name the
receipt-linked session path. The coverage test exercises every map example
through both `start_pipeline` and `mathcase_plain_question`, and rejects the
generic “unique safe proposition” fallback for recognised rows.

The follow-up receipt boundary also accepts the catalog's verified
`REGISTERED_REPLAY_MATCH` status alongside `RECEIPT_VERIFIED`. Package
receipts without a statement use their replayed claim boundary as the
recorded statement; altered receipts remain rejected. The guided-loop tests
cover a real `matrix-exponent-2x2-v1` package receipt and malformed-link
refusals. Windows normal and optimized suites now pass 348/348.

## Milestone 123 — public worker, route and security checkpoint

The [MathCase main branch](https://github.com/DarthCeltic/MathCase/tree/main) carries the provider-free ten-form arithmetic expansion, `SECURITY.md`, Dependabot configuration, and the Render blueprint guard; its current CI status is reported by the repository workflows. The [Pages main branch](https://github.com/DarthCeltic/DarthCeltic.github.io/tree/main) carries the worker and support/security surface. The raw-source typed-board qualification matched 30/30 statuses, 30/30 visible answers and 20/20 changed-input controls at its dated checkpoint.

The current source inventory is 82 registry rows (25 runnable, 57 documented,
0 true orphans), 34 shared adapters (23 live, 11 package-replay), and 60
portable package-v1 manifests (59 top-level rows plus one nested companion).
The release candidate is source version 1.21.0 with eleven MCP tools and
eighteen catalog entries. The deployed Render service remains version 1.20.0
until the owner deploys this candidate. Registry publication and the daily
parity job remain owner-reviewed follow-ups; the archived fourteen-entry
verifier label below is not a current-service count.

## Current host release boundary — source 1.21.0 prepared, host 1.20.0

The main-built source now advertises eighteen catalog case IDs. The hosted
verifier computes its status suffix from the IDs returned by discovery, so a
current deployment is expected to report `PASS_PUBLIC_HTTPS_CATALOG_18`.
`PASS_PUBLIC_HTTPS_CATALOG_FOURTEEN` belongs only to the archived 1.9.1
receipt below. The source includes `render.yaml` for the owner’s deployment
review; registry publication remains a separate owner action and is not claimed
by this source preparation PR.

## Milestone 122 — historical breadth-packet integration

The [historical 90-question hosted audit](../reproduction/mcp-question-coverage-v1/README.md)
adds one documented evidence package to the generated registry. The registry
now lists 82 packages, including 25 runnable through the main runner.

The audit checker validates the frozen fixture, the version 1.9.0 capture and
the recorded replay outcomes offline. The source-link test checks that the
visitor index points to paths that exist at their pinned Git revisions.

## Milestone 120 — live Render 1.9.1 acceptance boundary

The deployed public Render endpoint was checked on 4 December 2026 with the
pinned verifier from the hosted guide at commit
`b63e8b7f71381f6303798b14f9d1ef2d00e4e365` (downloaded script SHA-256
`bf4c9c8cebc5a6a9dc430ac7280c9d87f8cb4d6281f5ed4c2e5c060602cb1260`). The
command was:

```powershell
python -I -B verify_host.py https://mathcase-mcp.onrender.com/mcp --expect-version 1.9.1
```

It returned `PASS_PUBLIC_HTTPS_CATALOG_FOURTEEN`, with server version `1.9.1`
and 181 HTTP requests covering initialization, tools/list, fourteen catalog
entries, check/replay controls, pipeline calls and refusal paths. The captured
report SHA-256 is
`e4f7ff9a3b8f52f856d385d11c13db7707dc9af37cea822291f7800a5a7a4aae`.
This verifies the live hosted 1.9.1 surface; the downloadable source bundle
remains the separately versioned 1.4.0 surface, so this check is not a claim
that Render was rebuilt from the current source commit.

## Milestone 119 — current suite-count reconciliation

The public source at that dated checkpoint was rerun from a clean worktree with
the same commands used by CI:

```powershell
uv run --no-project --with-requirements requirements-mcp.txt python -I -B -m unittest discover -s tests -t .
uv run --no-project --with-requirements requirements-mcp.txt python -I -B -O -m unittest discover -s tests -t .
```

Both modes completed **315 tests, OK**, with no skipped-test suffix. Earlier
ledger rows reporting 150/26, 166/24, 169/24, 268, 274 or 276 tests are
historical checkpoints from smaller trees or dependency-gated runs; they are
not the denominator for this release. The increase is test growth across the
exact HTTP/stdio contract, registered replay and checkpoint controls, consent,
meaning, explanation and citation audits, trust labels, and the typed
plain-question front door. The current count is therefore reproducible rather
than a silent test-discovery change; each historical count remains dated and
unchanged for provenance.

## Milestone 118 — immutable external citation revisions

The citation audit now pins the three live Wikipedia references to immutable
revision `oldid` URLs and records the retrieved HTML byte SHA-256 for each:
Binomial distribution, Escape velocity, and Derivative. The audit accepts
only these immutable Wikipedia revision URLs or immutable GitHub blobs for
offline external review; mutable URLs remain located-only. All 11 live
connector rows are now `reviewed_supporting`, with 0 partial and 0
not-reviewed rows. The review remains source support, not a theorem claim.

The changed locators and source-bound review records pass the same offline
check without a network or provider call.

## Milestone 117 — trust labels on replay responses

The shared catalog now carries the two machine-readable trust labels on both
fresh checks and replay responses: `claim_class` (`lean_kernel_checked` or
`bounded_computation`) and `check_class` (`independently_recomputed` or
`historical_saved_receipt`). This includes native connector receipts,
historical adapter packets, saved exact-case packets, and registered package
replays exposed through the MCP `mathcase_replay` tool. The labels are response
metadata; receipt bytes and historical payloads are unchanged. The older
`evidence_class` list remains search metadata and is not used to upgrade a
saved Lean record. Focused catalog, registry and native-wire tests cover the
new contract, including a legacy polynomial receipt and a registered matrix
replay.

## Milestone 116 — source-bound citation review states

The offline citation audit consumes the immutable
`reproduction/CITATION_REVIEWS.json` record. It binds current local
implementation source SHA values, four immutable GitHub blob URLs, and three
immutable Wikipedia revision URLs to retrieved-byte SHA values. The review
record names the source title, authors, support note and digest, and the audit
refuses stale, mutable or unknown review entries. This is a source-bound
review, not a claim that connector code or a catalog record is an external
theorem citation.

Replay from a clean checkout with:

```powershell
uv run --no-project --with-requirements requirements-mcp.txt python -I -B scripts/check_citations.py --check reproduction/CITATION_AUDIT.json
```

The audit reports 11 located connectors, 11 reviewed-supporting, 0 partially
reviewed and 0 not reviewed. A changed source digest, mutable external review,
or changed review record is rejected. No network or provider call is made by
this build step.

## Milestone 115 — local consent preview for optional provider routes

The provider-free default now has a copy-pasteable disclosure command at
`scripts/create_provider_consent.py`. It emits a `mathcase-provider-consent-v1`
record with the provider, purpose, fields, OAuth scopes, network permission,
hard per-call ceiling, status and digest. The record contains no token, key,
prompt or provider response. Without `--confirm` it is
`PENDING_CONFIRMATION`; a confirmed record still has to match the injected
router's provider, prompt field, network policy and ceiling. The command makes
no network or paid call, and malformed/secret-looking fields are refused by
the companion static consent page on Pages.

Source commits `51b5d05` and `07f31abb` add the command and overwrite guard.
The Pages candidate `3492b92` adds `mathcase/provider-consent.html` with a
local-only form, JSON download and free-hosting limits, linked from the home
page and scoreboard. Rendered checks showed `CONSENT_GRANTED` with an
inspectable digest, `PENDING_CONFIRMATION` when the review box is cleared, and
rejection of an `api_key` field; no request was sent. Source focused tests
(`test_provider_consent_cli.py` and `test_router.py`) pass, and the Pages
Node/syntax suite passes 73/73. The broader source suite reached 276 tests but
two existing Lean revision checks timed out on this host; the new consent
tests are independent of that environment gate. No provider call or paid
credit was used.

## Milestone 114 — typed meaning controls and public release `fc7e80ab`

The public source now carries a typed, provider-free meaning check for the
result-producing factor and rational-root routes. `Factor 1001` records the
original factor list and a nearby changed-input comparison (`1002`) whose
factor list differs. `Solve x^2 - 5x + 6 = 0` records roots `2,3` and a
changed coefficient vector `[1,-6,5]` with roots `1,5`. These controls are
labelled `TYPED_RESULT_TRUE`/`TYPED_RESULT_FALSE` and
`MACHINE_TYPED_MATCH_HUMAN_REVIEW_PENDING`; they are not a claim that English
wording and a formal target are semantically equivalent. A route without a
safe changed-result control remains `MEANING_REVIEW_REQUIRED`.

Release `fc7e80ab` passed the normal and optimized Python suites (274 tests in
each mode), registry and visitor checks, explanation and citation audits, Go
tests/vet, and the provider-free scoreboard: **20 checked/right, 0
checked/wrong, 10 useful declines, 20/20 changed-input controls, and 0
provider calls/paid credits**. Historical receipt bytes and schemas were not
changed. The remaining gates are deliberately explicit: the frozen 90-question
scoreboard is still private, fresh weekly Lean compilation is not universal,
citations are located but not semantically reviewed, durable cross-device
storage is not deployed, and 22 top-level registry rows remain outside the
portable package contract.

## Milestone 110 — committed portable package index

The public release now carries the deterministic package discovery artifact at
[`reproduction/PACKAGE_INDEX.json`](../reproduction/PACKAGE_INDEX.json). It
contains the same **60** `mathcase-package-v1` records discovered from the
release tree (59 top-level registry rows and one nested companion), including
manifest digests, exact input/output bindings, claim/evidence labels and the
explicit opt-in checker boundary. A clean checkout verifies the artifact with:

```powershell
go run ./cmd/mathcase package-index --root . --check reproduction/PACKAGE_INDEX.json
```

The command rehashes every bound file and compares canonical JSON bytes; it does
not execute package checkers. The workflow runs this check on both supported
operating-system runners, so an added, removed or modified manifest cannot drift
silently. The static index is a discovery artifact, not a fresh proof receipt;
`mathcase verify PACKAGE --run-checker` remains an explicit opt-in execution.

## Milestone 109 — public package-index and front-door release

The package-index and plain-question integration is now public at
[`eafcc98d`](https://github.com/DarthCeltic/MathCase/tree/eafcc98d). The source
registry remains **81 packages** (**25 runnable, 56 documented, 0 true
orphans**); the portable `mathcase-package-v1` index discovers **60 manifests**
(59 top-level registry rows plus the nested integer-CW companion), while the
record-driven bridge remains **34 adapters** (**23 live, 11 package-replay**).
The release preserves historical receipt bytes and keeps checker execution
explicitly opt-in.

The merged release gates passed before publication: registry 81, visitor index
89, package-index 60, Go tests and vet, Python normal and optimized suites
**268/268** each, representative package replays, changed-input/tamper
controls, and `git diff --check`. The front-door scoreboard remains **20
checked/right, 0 checked/wrong, 10 useful declines, 20/20 changed controls,
and 0 provider calls/paid credits**. The hosted preview and static Pages site
remain separate deployment surfaces; this source release does not claim a
fresh hosted Lean compile or turn package archives into live checkers.
## Milestone 48 — record-driven bridge and first proof-revision loop

The local integration spine now drives discovery and replay from the
machine-readable `reproduction/CASE_BRIDGE.json` records rather than a second
hard-coded flagship list. The bridge contains **34 explicit records**: **24
live** bounded routes and **10 package-replay** routes. Every one of the **25
`runnable` registry packages** is represented; documented archives remain
review/replay entries and are never presented as live checkers. The shared
MCP, CLI and visitor metadata read the same record fields for purpose, input
schema, replay command, receipt format, evidence class and claim boundary.

The same local spine also carries a small allowlisted Lean proof-revision
route. It records a flawed attempt and the actual diagnostic, accepts a
corrected source against the frozen target, rejects a changed target, and
replays the accepted receipt in a fresh process. This is a proof-workflow
demonstration, not an English-to-Lean formalizer.

Local verification at `e58bb447` is green: the full Python suite reports 190
tests with 26 dependency-gated skips in both normal and optimized modes; the
registered-replay suite reports 44/44; registry and visitor generated-index
checks pass; Node visitor checks, Go tests/vet and whitespace checks pass. The
branch is local pending the owner’s public release decision.

## Milestone 45 — M31 selection replay joins the bridge

The existing `collatz-m31-lift-v1` selection checker is now declared in
`reproduction/CASE_BRIDGE.json`. Its record binds the 3,860-row membership
table, 860-row family certificate, saved-data receipt paths, source revision,
Python runtime and the finite representative-family claim boundary. The
registered route runs the selection checker and replays the resulting envelope;
it does not recompile Lean or turn the selected families into a global Collatz
claim. A changed envelope is still rejected by the common replay gate.

This is a consolidation of the existing M31 evidence, not a new trajectory
search or theorem.

## Milestone 46 — six-mark cubic census is replayable from the bridge

The owner-audited derived table for all 251 order-28 cubic graph rows now has
its own portable checker and explicit bridge record. The checker fetches the
pinned graph6 input from the original host, verifies its hash, recomputes all
94,561,740 six-subset pairs with NumPy, and compares the committed derived
table and summary. A changed table fails at the pinned table hash before any
result is accepted. The route is finite derived evidence: 32 positive cut-6
margins, not a theorem about all cubic graphs and not a priority claim.

The upstream graph bytes are not copied into MathCase; attribution and source
terms remain attached to the record.

## Milestone 47 — six-mark cycle-chain thresholds are replayable

The explicit triangle/square cycle-chain packet now has a portable bridge
record. It checks exact 56- and 70-dimensional operators, rational tail
polynomials, direct six-mark counts, and normal/optimized byte identity. The
first positive adjacent-bin margins are `m=29` for triangle chains and `m=34`
for square chains. A changed receipt is rejected. This is a bounded result for
the two named bridged-cycle families, not an arbitrary-graph theorem or a
priority claim.

## Current checkpoint — 2026-12-03 release candidate

The registry now contains **81 packages** (**25 runnable, 56 documented,
0 true orphans**), with **34 shared adapters** (**23 live, 11 package-replay**)
and **34 explicit bridge records**. The six-mark census and cycle-chain
certificate are intentionally package-replay because they are not wired into
the top-level runner; their common MCP/CLI envelopes remain available for
explicit local replays. The audit still reports **7 receiptless-with-evidence**
entries and **0** without evidence. Historical duplicate hashes remain
retained rather than deleted.

The focused registered-replay suite is green in normal and optimized modes;
the full integration suite is the final publication gate for this candidate.

## Milestone 38 — Hadamard arithmetic gate moves into the shared bridge

The existing `hadamard-2396-legendre-gate-v1` package is now declared in
`reproduction/CASE_BRIDGE.json`. Its record binds the fail-closed verifier and
`result.json`, the finite arithmetic-gate schema, source revision
`4d1aea2f1124e60371a50265e739b740f03bcdbe`, Python runtime and the exact
Legendre-pair/even-multiplier claim boundary. The registered route is still
`package-replay`; it does not turn a conditional arithmetic obstruction into
unrestricted Hadamard nonexistence or a constructed matrix. The native result
and damaged control remain untouched.

The authentic registered replay passes and the catalog envelope replays as a
match. This is consolidation only, with no new theorem or priority claim.

## Milestone 37 — saved Lean record moves into the shared bridge

The existing `anthropic-nc-eval-one-line-v1` package is now declared in
`reproduction/CASE_BRIDGE.json`. Its record binds the no-input saved-record
checker, the package-evidence receipt paths, the pinned upstream revision
`11b6c7e3c927df2658f513b6b68ea7f8929c62c5`, the recorded Lean/Mathlib
toolchain, upstream license/notice and its narrow claim boundary. It remains
`package-replay`: the checker validates the accepted target, changed-target
diagnostic and saved metadata without pretending to perform a fresh Mathlib
build. The native evidence files are unchanged and the generated visitor
index reads the record directly.

This is a record-and-replay consolidation, not a new Lean proof or an
English-to-Lean formalizer.

## Milestone 36 — cubic short-cycle replay moves into the shared bridge

The existing `ising-first-cycle-cubic-archive-v1` package is now declared in
`reproduction/CASE_BRIDGE.json`, rather than requiring a Python adapter-table
entry. The record binds its exact local checker command, empty input schema,
native `mathcase-first-girth-cut-counts-v1` receipt, source revision
`5579b4738e39c7d9d6334a0f153bc6340434cea2`, Python runtime and finite
claim boundary. The route remains `package-replay`: it checks the pinned
synthetic controls without presenting the external Markström archive as a
live service. A registered envelope replays successfully, and a changed
output hash is rejected after rehashing the envelope. The generated visitor
index now carries the same record-driven metadata.

This is a wiring change only. It does not rewrite the native receipt, broaden
the cubic theorem, or claim priority for the short-cycle consequence.

## Milestone 35 — local Lean proof revision through MCP

The local MCP now exposes one deliberately allowlisted proof-revision case,
`r0b-nat-add-assoc-v1`. It freezes the plain target “for all natural numbers
`n`, `m`, and `k`, `(n + m) + k = n + (m + k)`”, runs the installed Lean
4.33.1 core compiler with no network or provider calls, returns the actual
diagnostic for a rejected source, and returns a receipt for an accepted source.
The receipt carries source and target hashes, compiler output hashes, the
reported helper lemma `Nat.add_succ`, and the exact claim boundary. The replay
tool reruns a saved receipt in a fresh process and refuses a changed target or
rehashed result. The private two-process packet archives both attempts and is
replayed with `uv run --no-project --with-requirements requirements-mcp.txt
python -I -B scripts/replay_lean_revision_mcp.py --output PATH`.

This is a proof-and-revision demonstration for one fixed Lean-core theorem,
not an English formalizer, arbitrary proof search service, or general theorem
prover. The proof source and its kernel result remain separate from the
original informal question.

## Milestone 34 — machine-readable bridge records

The two retained Ising D28 routes, the VP/VNP source-audit route, and the
Riemann source/statement audit are now declared in
`reproduction/CASE_BRIDGE.json`, rather than requiring an adapter-table edit
for each compatible package. The record schema requires the checker command,
input schema, native receipt format, evidence class, source/license pointer,
toolchain and claim boundary, and rejects package IDs absent from the generated
79-entry registry. Catalog, CLI, MCP and visitor discovery expose that same
metadata; each record retains its own finite/source-replay claim boundary.

## Milestone 33 — Ising D28 package replay and cross-platform receipts

The retained `ising-d28-transition-v1` package now travels through the shared
catalog as an explicit **package-replay** route. Its finite 4-by-C
triangular-torus D28 sign transition is rechecked from the pinned receipt; it
is not an all-width theorem or a thermodynamic claim. The Linux container and
Windows host use the same normalized LF envelope, so CRLF transport does not
create a false mismatch. The private image replay passed health, MCP HTTP,
authentic D28 replay, and the changed-receipt boundary; the container was
removed after the check. No historical receipt bytes were rewritten.

The current bridge therefore reports **24 live** and **8 package-replay**
entries, with **32** explicit adapters. Public publication remains frozen.

## Milestone 32 — documented bridge records stay non-live (historical)

The shared replay summary now requires a registry row to be `runnable` before
it can report `availability=live`. This closes a status leak in which a
documented package with a subprocess recipe could appear executable in compact
discovery even though the catalog correctly refused it. The current bridge
therefore reports **24 live** and **6 package-replay** entries. The regression
is covered for every documented flagship, and the normal/optimized suites each
report **150 tests, 26 skipped, OK**. No archive code is executed by the
static board, and no native receipt bytes changed.


This is the consolidation view for the five-step MathCase loop. It is an
integration status document, not a claim that every area of mathematics has a
generic solver.

Baseline: `de78adeac5ea52ad9b307b2b3ff27fdb7ae9a190`.

## Registry checkpoint

The generated [case registry](../reproduction/CASE_REGISTRY.json) covers all
79 tracked `reproduction/` package directories.

| Inventory fact | Count | Meaning |
| --- | ---: | --- |
| Top-level runnable packages | 25 | The public runner names a package path. |
| Documented/package-local packages | 54 | A retained README/index or replay exists, but it is not a top-level route. |
| True zero-reference orphans | 0 | The four former zero-reference packages now have explicit catalog dispositions. |
| Packages without a literal root README | 1 | `m20-public-source-replay-v1`; it has `ORIGINAL_REPLAY.md`. |
| Exact duplicate hash groups | 80 | 743 tracked files participate; 663 are extras beyond one representative. |

The four former orphans—`collatz-coefficient-cutoff-v1`,
`collatz-m20-23-14-cross-analysis-v1`, `ising-d28-transition-v1`, and
`visitor-board-lean-check-v1`—are now explicitly documented in the retained
package disposition table in [the case catalog](../reproduction/CASE_CATALOG.md).
The coefficient-cutoff record now also has a package-v1 contract; the other
dispositions remain archive/replay records rather than live catalog checkers.
The duplicate count includes preserved receipts, logs, toolchains and
historical copies; deduplication must be reviewed package by package.

## Five-step status

| Step | Current state | Remaining integration work |
| --- | --- | --- |
| 1. Pin the statement | Working for saved cases and bounded plain-text intake; original wording is retained. The versioned `clarify_claim` action records meaning, domain, assumptions and an optional target in MCP, CLI and portable checkpoints. | A richer host UI for those fields and a hosted/durable clarification queue; the current action is intentionally model-neutral and local. |
| 2. Propose | Working for arithmetic and selected case families; MCP exposes the same bounded catalog. After `clarify_claim`, the pipeline records up to five bounded catalog suggestions without selecting or running one, and explicitly records `NO_MATCH` with a next-step explanation when none applies. | Richer semantic matching and domain-specific disambiguation remain open; category labels and keyword suggestions are never presented as formalization. |
| 3. Check | Strong Lean, exact finite, Z3, graph, Ising, Collatz, Dahan and Ramsey evidence exists; thirty-four package adapters now share one replay envelope, with twenty-three runnable/live routes and eleven documented package-replay routes. The pinned prime/√2 parent and child now also have a strict generic package-native receipt verifier: it binds saved source bytes, revisions, compiled hashes, axioms and the rejected-primality control without rewriting historical receipt bytes. The finite Ising D28 transition, its algebra-only sign audit, and the fixed D5 local-maximality audit are available as package replays. | The prime/√2 package is still outside the shared live adapter because a hosted runtime cannot assume or download its large Mathlib cache; this route verifies saved native receipts only. Fresh Lean/Mathlib compilation remains package-local. |
| 4. Record | Receipts, manifests, source pins, failures, board packets and portable checkpoints are established. A private operator can opt into atomic file-backed checkpoint IDs with `MATHCASE_PIPELINE_STORE` and bearer-authenticated tenant namespaces; the public preview remains portable/stateless. | A hosted account service and real second-device walkthrough remain open. |
| 5. Explain/reuse | Saved reader, activities, board, MCP evidence, teaching copy and the claim-tree reuse path are live for flagship cases. Probability, rational-point calculus and SI-unit orbital connectors have now each passed the shared CLI check/replay path with changed-input false controls. Registry evidence cards include a status-aware README/receipt replay pointer and an explicit changed-input boundary. | Add richer package-specific explanation prose and changed-input controls where a package’s own checker supports them; never invent an archive action. |

## Current integration checkpoint

The whole-system audit now tracks **81** reproduction directories, **25** with a
top-level runnable route, **56** documented/package-local, and **0 true
zero-reference orphans** after the four former omissions received explicit
catalog dispositions. Exact-byte deduplication found **80 hash groups** across
**743 files** (**663 extras** beyond one representative); these include
receipts, logs, toolchains and historical inputs, so they are not safe bulk
deletion targets. One retained package lacks a literal root README but has an
`ORIGINAL_REPLAY.md` entry.

The current local integration spine is `3bdb5f0c` on the
`codex/spine-package-integration-20261206` branch (local and not published;
its history includes the shared bridge, package verifier/index, provenance
repairs, and the current finite Collatz/Ising evidence packages). Its shared
replay bridge exposes **34** existing packages across arithmetic, geometry,
discrete mathematics, research physics, number theory and formal research:
twenty-three runnable/live routes and eleven documented package-replay routes.
The current clean checks include registry check **81 packages**, visitor index
check **89 cases**, package-index check **60 manifests**, `go test ./...`,
`go vet ./...`, and whitespace checks. A changed receipt or output hash is
rejected, and a natural-language registry query returns the package status
without making a package-local replay look live. These are local integration
results; the publication freeze, hosted account deployment, and real
mobile/second-device walkthrough gates remain in force.

The bridge does not cover every registry entry yet. There are **0** runnable
packages outside the live/shared bridge, **29** documented `package-replay`
entries outside it, and **10** `explain-only` entries. The registry also records **15** entries
with a concrete default replay command and **74** with native receipt pointers; the
remaining **7** have no package-native receipt pointer. The seven are not missing
evidence: the registry now binds explicit retained evidence files for the
23/14 envelope, parity-basis screen, parity-window atlases, Egyptian-fraction
inventory, wrapped-rectangle formulas/control, square-grid comparison, and Riemann
source check. Thus the receiptless audit is **7
with evidence / 0 without evidence**, while entries without a default command
still point to package-local README instructions or preserve source/context
without a single default receipt. This is the honest adapter backlog, not a new
orphan count.

## Coverage boundary

| Area | What a person can do now | Honest limit |
| --- | --- | --- |
| Arithmetic / rational decisions | Run exact fraction, rational, kit-order and small matrix checks; preserve receipts. | No arbitrary-language theorem formalizer. |
| Number theory | Follow prime, Egyptian-fraction, Collatz and source-replay cases. | Coverage is selected and bounded, not all number theory. |
| Geometry | Run midpoint/right-triangle cases and saved Lean records. | No general geometry engine. |
| Discrete mathematics | Run Ramsey, graph, Ising and finite combinatorial packages. | Each package has its own scope until adapted. |
| Probability | Run an exact fair-Bernoulli binomial case through the generic catalog, receipt replay, and MCP/CLI/board route. | This is a finite probability model, not an empirical-frequency or arbitrary-distribution engine. |
| Calculus | Run an exact derivative of a finite integer-coefficient polynomial at a rational point through the generic route. | This is a bounded rational calculation, not a symbolic/general calculus engine or proof of a new theorem. |
| Physical/orbital models | Run an exact two-body escape-speed-squared relation with SI units and explicit assumptions. | The result is an exact model calculation, not a prediction of a measured trajectory or a physical-world certification. |
| Open research | Preserve partial progress, counterexamples, timeouts and `UNKNOWN`. | A miss is never promoted to impossibility or a theorem. |

## Acceptance path

The consolidation target is one repeatable path:

1. Preserve the question and proposed interpretation.
2. State assumptions, units/domain and the exact target.
3. Select a registry entry and run its native checker.
4. Store a versioned receipt without rewriting historical bytes.
5. Show the result, one changed input, the claim boundary and a replay link.
6. Reopen the case on another device and reuse a checked step with its source.

Current implementation work wires the registry into catalog discovery, the
overview/read models, the Go backend, and the resumable plain-language
pipeline. A fresh checkout can validate the
same inventory without executing package code:

`go run ./cmd/mathcase registry-validate --registry reproduction/CASE_REGISTRY.json`

The catalog discovery response also projects every registry entry with its
status, capability, replay command, package-native receipt format and an
explicit availability label:
`live`, `package-replay`, or `explain-only`. A question-specific search now
returns matching registry entries in `registry_matches` (and in `matches` with
the same status label), while the empty search remains the compact live-case
list plus the full inventory. Package-local, documented and orphaned entries
are therefore discoverable and explainable, but `mathcase_check_case` refuses
non-flagship packages with `PACKAGE_NOT_LIVE`; no archive is presented as a
live checker. `mathcase_get_evidence` also supplies the same four-step
presentation card for every package—quick answer, why it matters, guided path,
and technical detail—without inventing a result for an unrun archive.

The plain-language pipeline can also propose bounded registry matches after a
structured clarification. These suggestions are keyword/catalog matches only:
they are limited to five, carry the same `live`/`package-replay` labels, and
are recorded in the claim tree with a digest. They never select or execute a
checker. A question can then bind to a registry ID with the `select_case`
continuation action, or use `accept_case` when one reviewed suggestion is
unambiguous (a named suggestion must still be in the proposed list). The
selected title, availability, path and next action are recorded in the
portable receipt and claim tree. A `live`
selection points to the bounded checker action; a `package-replay` or
`explain-only` selection remains an explicit review/replay route and is never
pretended to have run. The static visitor now loads the generated
`visitor/case-index.js` derivative, which is bound to the registry bytes and
offers the same status-aware search without copying checker logic or hiding
package provenance. It contains the 79 package entries plus eight explicitly
marked live connector entries (fractions, midpoint, arithmetic, linear SMT,
kit-order, probability, calculus and orbital). Selecting one preserves the
question and exposes a copyable MCP/CLI request; a static page never claims
that it executed a backend. Verify the derivative with
`python -B scripts/build_visitor_case_index.py --check`.

The shared replay bridge now allowlists thirty-two
existing flagship packages: twenty-four runnable/live routes and eight documented
package-replay routes. Inspect them with
`python -B scripts/replay_registered_case.py list`, run one with
`python -B scripts/replay_registered_case.py create matrix-exponent-2x2-v1`,
and replay the resulting envelope with `verify`. The bridge records process
status and output hashes; the package's own checker remains authoritative and
the envelope never upgrades a finite result into a theorem. The publication
freeze remains in force until the full normal/optimized release checks and a
real mobile/second-device walkthrough are recorded.

The two Ising D28 records are declared in the machine-readable
`reproduction/CASE_BRIDGE.json` contract. That record carries each checker
command, input schema, native receipt format, evidence class, source/license
pointer, toolchain and claim boundary; adding a compatible retained record
does not require editing the Python adapter table.

The current bridge has thirty-two explicit adapters: the original arithmetic,
geometry, Ramsey, Ising, Collatz, kissing, Hadamard, graph and Lean records;
the general coordinate-midpoint package; finite Ising width-six through
width-nine checks; the Paley R(6,6) certificate; the VP/VNP and Riemann source
audits; the twelve-of-twenty, M31-selection, at-most-twelve,
at-most-seventeen, at-most-thirteen-of-twenty-one, at-most-thirteen-of-twenty-two,
six-of-ten and parity-envelope Collatz replays, plus saved-native prime/√2,
finite Ising D28, and algebra-only D28 sign-audit receipt adapters that revalidate their pinned source and
dependency metadata without compiling Mathlib or widening their claims. The width-five/ten, width-six
through width-nine, and bounded Collatz adapters declare only their native runtime-only JSON fields
(timings, output paths, and self-excluded runtime digests) and hash a
canonical projection. Counts, formulas, controls, source pins, and claim
boundaries remain bound. Historical native receipt bytes are not rewritten.

The plain-text pipeline can now be carried between processes without relying
on its in-memory session ID. Save a start or continuation envelope, then pass
that file to a fresh process:

```sh
python -B -m mathcase.connect.pipeline_cli start "What is 2+3?" --output case.json
python -B -m mathcase.connect.pipeline_cli continue accept_formalization --checkpoint-file case.json --output next.json
python -B -m mathcase.connect.pipeline_cli status --checkpoint-file next.json
```

The checkpoint is independently hashed and replayed; a changed claim or title
is refused. This is a portable file handoff, not yet a hosted account-backed
case store.

The dependency-free CLI now exposes the same continuation actions as MCP,
including `select_case`, `accept_case` and `reuse_checked_step`. A clean-checkpoint test covers
both actions across process boundaries: a registry selection retains its
live/package-replay status, and a second case carries the first case's receipt
digest into its claim tree. This closes the CLI/MCP action-parity seam without
changing native receipt bytes.

The generic catalog has the same terminal entry point as the MCP tools:
`python -B scripts/mathcase_case_cli.py find`,
`python -B scripts/mathcase_case_cli.py evidence <case-id>`,
`python -B scripts/mathcase_case_cli.py check <case-id> --inputs '<json>'`,
and `python -B scripts/mathcase_case_cli.py replay receipt.json`. It emits
the same `mathcase-connect-v1` envelope, makes no provider calls, and returns
nonzero with a structured refusal for invalid JSON or a changed receipt.
For one of the thirty-one bridged packages, use the explicit bounded action
`python -B scripts/mathcase_case_cli.py check matrix-exponent-2x2-v1 --inputs '{"action":"run"}'`;
then replay the returned `data.receipt` with the same command. Package-local
entries outside the bridge remain explain/replay-only and refuse as
`PACKAGE_NOT_LIVE`.

`python -B scripts/mathcase_case_cli.py package receipt.json --out <new folder> --target erdos-problems|formal-conjectures|palomar --statement ... --source-wording ... --source-ref ... --found-by ...`
prepares a review folder for a confirmed check: the statement, the source's wording
and where it is (with its version), the original receipt bytes, the one replay command,
a counterexample object (for `erdos-problems`) or a Lean file passed with `--lean-file`
(for `formal-conjectures` and `palomar`), a hash manifest, and a README marked "NOT sent".
It first replays the receipt and refuses if it does not replay, if the target's required
piece is missing, if a description field is empty, or if the folder already holds files.
The command contains no network code; a person reads the folder and decides whether to
send anything, and to whom.

A finite claim (`kind=finite_claim`) can also read a saved OEIS b-file with `oeis(<A-number>, n)`,
for example `oeis(45, n) == oeis(45, n-1) + oeis(45, n-2)`. The file is read from the folder
named by `MATHCASE_OEIS_CACHE`, never fetched by the checker; the receipt records the file's
SHA-256 and its first and last `n`, and replays only against the same bytes. A claim that holds
is evidence up to the file's last term, not a proof, and the answer says so.
`python scripts/oeis_bfile_sweep.py links --snapshot <formal-conjectures folder>` lists the
Erdős-problem / A-number pairs a local snapshot names; `fetch A005185 --cache <folder>` downloads
b-files one request at a time (at least 2 seconds apart, at most 50 per run) with a hash manifest;
`check --preset erdos-422` restates the side conditions of Erdős problem 422's
`IsHofstadterQ` over A005185's saved terms. Only that script touches the network.

The transport contract is [mathcase-registered-replay-v1](../schemas/mathcase-registered-replay-v1.schema.json).
It is deliberately an envelope, not a replacement for package-native receipts:
old receipt bytes remain unchanged, the adapter version is explicit, and a
changed result must fail the replay comparison. The Go validator and Python
bridge therefore share the inventory/contract boundary while keeping their
runtime-specific checkers and historical compatibility paths intact.

The first coverage-extension cases are connector-only catalog entries rather
than retroactively invented reproduction packages:
`finite-binomial-probability`, `polynomial-derivative`, and
`orbital-escape-speed-squared`. Their native receipts are versioned, exact,
and fail closed on changed inputs. The registry remains the source of truth
for the 79 retained reproduction directories; these three entries are
explicitly connector-only until a standalone package, source pin, and
package-level replay are warranted.

## Milestone 16 — connector cases visible in the board

The generated visitor index now contains the 79 registry packages plus eight
connector-only live entries: fractions, midpoint, rational arithmetic, linear
integer implication, kit-order, finite probability, polynomial derivative and
orbital escape-speed. A selection keeps the visitor's original wording and
shows one exact example input plus a copyable MCP/CLI request. The static board
does not claim to have executed a backend; the returned receipt must come from
the shared catalog checker and can then be replayed with the same generic
`mathcase_replay`/CLI path. This closes the discoverability seam for the first
coverage-extension cases while preserving the 79-package registry counts.

## Milestone 17 — shared catalog results return to the board

The visitor now accepts either a full `mathcase-connect-v1` envelope or a
native catalog receipt produced by the MCP/CLI checker. It preserves the
receipt schema, declared verdict, exact receipt digest, sources, scope, board
link, original imported JSON text, and imported-file digest inside the exported case packet. The board
labels this as an imported shared-check result and explicitly says that the
static page did not recompute it; a reader can replay the same bytes through
`scripts/mathcase_case_cli.py replay` or `mathcase_replay`. A selected case
must match the imported case ID when both are declared. This closes the
MCP/CLI/board handoff without rewriting native receipt bytes or pretending an
archive is a live checker.

## Milestone 18 — resumable claim continuation

The shared pipeline now exposes the same bounded continuation actions through
MCP, the dependency-free CLI, and portable checkpoint files: structured
clarification, bounded catalog suggestions, reviewed case selection, and reuse
of a checked step in a second claim. A selection records its availability
(`live` or `package-replay`) and source pointer; it never executes a checker
implicitly. A reused step carries the first receipt digest into the second
claim tree so the dependency is visible and replayable. The portable share
fragment carries the original wording, review state, selected case identity,
a bounded continuation-event summary, and (when available) the pipeline receipt
digest. Full receipt diagnostics, imported inputs, and private paths stay out
of the URL; those remain in the exported case packet or native receipt.

The local integration spine has **79 registry packages** (25 runnable,
54 documented/package-replay), **29 shared adapters** (24 live, 5 replay),
and eight connector-only exact cases. The authoritative registry reports zero
true orphans; the earlier larger orphan count was stale documentation.

## Milestone 19 — clarification routing is explicit and fail-closed

The visitor board now explains the two outcomes after clarification. If the
bounded keyword catalog has matches, it says that they are review routes and
that choosing one does not run a checker. If it has no match, it says that the
target remains open and asks the user to choose a checker or proof source
explicitly. In either case the original question and clarification remain
visible. This is intentionally conservative keyword routing, not semantic
English formalization or automatic checker selection.

The current local-only check is:

```sh
uv run --no-project --with-requirements requirements-mcp.txt python -B -m unittest discover -s tests
uv run --no-project --with-requirements requirements-mcp.txt python -B -O -m unittest discover -s tests
python -B scripts/build_case_registry.py --check
python -B scripts/build_visitor_case_index.py --check
node scripts/test_pipeline_visitor.cjs
node --check visitor/workbench.js
```

Both test modes report **163 tests, OK**; the registry reports 79 packages and
the visitor index 87 cases. The local browser check covered one matched and one
genuinely unmatched clarification. Hosted durable storage, a true second-device
walkthrough, richer semantic routing, and public release remain open. No
historical receipt bytes or public references are changed by this milestone.

## Milestone 20 — changed-input boundaries on board cards

Every selected registry card now exposes a separate changed-input boundary in
the visitor UI. A live connector tells the reader to alter one bounded input,
run the shared checker, and compare the resulting receipt; a package-replay or
explain-only entry points to its documented negative control and explicitly
says that the board will not execute package code. The examples and replay
commands remain copyable, while the board continues to preserve the original
question and never presents a static selection as a result.

The focused visitor/syntax checks and the full MCP-aware normal/optimized
regressions both pass (**163 tests, OK** in each mode). A local browser
selection of the live midpoint connector rendered the new boundary text next
to its example request and source link. This is a local rendered check; it
does not close hosted second-device acceptance or the public-release gate.

## Milestone 21 — bounded portable evidence summary

Share links now retain the bounded continuation history (including clarification
and short user notes) and the pipeline receipt identity when one exists. A
fresh tab reconstructs the same claim, selected case, unresolved status and
receipt digest. The link deliberately omits full diagnostics and imported
receipt payloads; the board tells the user to share the exported case/native
receipt for those bytes. This is portable evidence exchange, not account-backed
storage, and it does not execute a checker while reopening a link.

The share encoder has an explicit regression guard for the two wire/local
field pairs that must survive a browser reopen: `formalization_status` maps
from local `status`, and `deterministic_verdict` maps from local
`deterministicVerdict`. This prevents a checked stage or verdict from being
downgraded when a fresh tab consumes a locally produced share state.

## Milestone 22 — receipt contracts travel with case discovery

The generated visitor case index now carries each retained package's declared
`receipt_format` beside its status, evidence class, and replay pointer. The
eight connector-only entries use an explicit `connector-native` contract. When
someone selects a route on the board, the case card shows the contract kind and
the package/checker verification instruction before any command is copied.
This makes the distinction between a live bounded route and a package replay
visible at the point of choice; it does not execute a checker or turn a static
archive into a live service.

The focused visitor checks, generated-index check, and the current MCP-aware
normal/optimized suites pass (**166 tests, 24 skipped** in each mode). The
remaining gates are unchanged: hosted durable storage and a genuine
second-device walkthrough, richer semantic routing, and a fresh Mathlib cache
for the prime/√2 package.

## Milestone 23 — fresh-context share resume

Using the current worktree served on a temporary localhost port, a clean second
browser tab opened the copied pipeline fragment without the first tab's case
selection. It reconstructed the original claim, arithmetic category, proposed
target, teaching text, and claim digest. The same tab then selected the midpoint
connector and displayed its `connector-native` receipt contract and changed-input
boundary. This proves the fragment-based handoff in a fresh browser context;
it is not being promoted to hosted second-device acceptance or durable account
storage.

## Milestone 24 — selected routes explain their evidence

The selected-case card now carries the registry purpose and evidence class into
the visitor board, alongside the live/replay status, receipt contract, source
pointer, and changed-input boundary. A reader can see why a route is relevant
and what kind of evidence it represents before copying an input or replay
command. This remains explanatory metadata; it does not execute or strengthen
the underlying mathematical claim.

## Milestone 25 — opt-in durable pipeline IDs

The pipeline now has a narrow self-hosted persistence boundary. When an
operator sets `MATHCASE_PIPELINE_STORE` to a private directory, the current
checkpoint for each pipeline ID is written atomically as the same canonical,
64 KiB-limited packet returned by MCP and the CLI. A fresh process can recover
an ID, replay the checkpoint, and continue it; corrupt, oversized, symlinked,
or non-replayable records fail closed. The default remains the bounded
in-memory cache plus portable checkpoints, so the public stateless service
does not silently create an account database. Explicit checkpoint continuations
remain independent branches and do not overwrite the ID-backed current state.

The new persistence tests cover memory removal, a separate Python process,
tampered stored JSON, and the unchanged stateless default. The package is a
local operator trust boundary only: it does not provide authentication,
tenant isolation, backups, or a public multi-user store. A hosted second-device
account service and the required human walkthrough therefore remain open.

## Milestone 26 — receiptless evidence audit

The registry generator now distinguishes package-native receipts from retained
audit evidence. The eight entries that have no native receipt pointer are the
23/14 envelope, parity-basis screen, parity-window atlases, Egyptian-fraction
inventory, wrapped-rectangle formulas/control, square-grid comparison, Riemann
source check, and Weak-Schur search record. Each has explicit machine-readable
evidence paths in `pointers.evidence`; no file was renamed, rewritten, or
promoted to a receipt. The resulting audit is **79 packages / 0 orphans / 8
receiptless-with-evidence / 0 receiptless-without-evidence**, with the existing
**73 duplicate groups / 725 files / 652 extras** preserved.

Python and Go registry readers, the generated visitor index, normal and
optimized full suites (**169 tests, 24 skipped, OK** each), Node visitor
checks, Go tests, Go vet, and manifest/diff checks all pass locally. This
closes the inventory ambiguity; it does not make an evidence-only package a
live checker.

## Milestone 27 — archive evidence cards on the board

The visitor index now carries the registry's explicit retained-evidence paths,
and the selected-case card renders them in a collapsed **Retained evidence
files** section. Archive/package-replay entries therefore expose the exact
files a researcher should inspect alongside the README and replay command,
while the card still says that the static board did not execute a checker.
Live connectors keep their existing input/CLI/MCP actions and changed-input
boundary. This is a presentation and provenance connection, not a new checker
or a claim that archive evidence is live.

## Milestone 28 — opt-in authenticated tenant persistence

The self-hosted pipeline store now has a separate, opt-in bearer boundary for
operators who need ID-only recovery across trusted tenant namespaces. A JSON
`MATHCASE_PIPELINE_TENANT_TOKENS` map is required together with
`MATHCASE_PIPELINE_STORE`; `/mcp` rejects missing or invalid credentials before
MCP processing, binds the authenticated tenant only for the request, and stores
its checkpoints below a hashed tenant directory. The default public service is
unchanged: no account database, no token, and portable checkpoints remain the
cross-client path.

The real loopback test starts two tenant-authenticated HTTP clients, proves an
alpha pipeline survives a fresh app/process, proves beta cannot read it, and
checks that the beta namespace contains no checkpoint. Normal and optimized
focused tests pass. This closes the private operator isolation seam; a hosted
second-device walkthrough, secret rotation runbook, and public multi-user
deployment remain open and are not implied by this code.

## Milestone 29 — close the last package README gap

The M20 public-source replay package now has a root `README.md` that points to
its hash-bound `ORIGINAL_REPLAY.md`, clean-clone commands, source/toolchain
pins, preserved failure and recovery evidence, and exact claim boundary. The
generated registry therefore classifies it honestly as `documented` and
`package-replay` rather than `explain-only`, without making it live or adding a
shared checker. The authoritative inventory now reports **79 packages / 0
root-README gaps / 0 true orphans / 39 package-replay entries / 10
explain-only entries**. Registry and visitor derivatives plus catalog and
pipeline tests pass in both modes.

## Milestone 30 — deployment image parity and writable private store

The HTTP image now includes every connector module imported by the current
catalog and pipeline (`calculus`, `orbital`, `probability`, `prime_sqrt2`,
`registered_replay`, `registry`, and `pipeline_store`), rather than the older
fraction-only copy list. It also creates `/var/lib/mathcase/pipeline` as the
non-root service UID before a new Docker volume is mounted. This closes two
deployment-only failures that source/uvicorn tests could not see: the image
previously exited on `cannot import name 'calculus'`, and a fresh named volume
was root-owned and therefore rejected by the UID-1000 process.

The private image replay built from this spine and ran over loopback with
`MATHCASE_MCP_TOOLSET=extended`, a two-tenant bearer map, and a named volume.
It passed health and discovery, rejected unauthenticated `/mcp` with
`MATHCASE_AUTH_REQUIRED`, started an alpha pipeline, denied beta's lookup,
restarted the container, recovered alpha's ID, and left beta's tenant
directory without a checkpoint. This is a deployment-layer operator check,
not public Render acceptance or a hosted account service. The public
credential-free service remains stateless and unchanged.

The same image now bundles the generated `reproduction/CASE_REGISTRY.json` so
catalog discovery and evidence lookup are available inside a clean container.
The discovery projection is deliberately compact (full pointers stay behind
`get_evidence`) so the response remains below the MCP transport limit. The
loopback release verifier covers all eight live catalog cases in the 1.4.0
surface, including probability, calculus, and orbital checks, and still tests
changed receipts and the unauthenticated operator-diagnostics boundary. This
extends the private deployment check; it does not change the public Render
configuration.

## Milestone 31 — saved-native prime/√2 bridge

The one runnable registry package that was still outside the shared bridge,
`prime-sqrt2-source-replay-v1`, now has a registered package-replay adapter.
The adapter calls the existing strict native receipt verifier; it does not
compile Lean or download Mathlib. Its envelope records the native receipt
path, source revision, claim boundary, and `saved-native-receipt` mode, while
the catalog and visitor continue to label it `package-replay`, not `live`.

The authentic envelope replays successfully through the generic CLI and
catalog, and a changed output-file hash with a recomputed envelope digest is
refused. The source package and two pinned proof files are included in the
private operator image so this read-only replay remains available there; a
fresh Mathlib compilation and a public second-device walkthrough remain open.

## Integration repair gate — semantic invalidation, wire contract, provenance

Commit `4e51946d` closes three review findings without rewriting historical
receipts. Clarifying a claim now marks dependent formal targets, Lean sources,
selected checkers and prior results stale; the pipeline refuses `run_check` until
the new proposal is reviewed. The dependency-complete MCP wire test asserts the
actual 14-tool compatibility surface and runs the fraction/midpoint altered-input
controls. The cubic bridge provenance pin resolves to Git commit
`5579b4738e39c7d9d6334a0f153bc6340434cea2`, and a regression test resolves that
object and compares its tracked `verify.py` and `receipt.json` blobs byte-for-byte
with the working package.

Normal and optimized dependency-complete suites each pass 193 tests. Registry and
visitor checks report 79 packages and 87 cases; the SHA manifest audit reports 69
manifests and 773 entries. This remains local pending the publication freeze.

## Milestone 39 — fixed D5 audit moves into the shared bridge

The documented `kissing-5d-d5-local-max-v1` packet now has a record-driven
package-replay adapter. Its exact checker replays the pinned 40-vector D5
configuration and keeps the claim boundary explicit: no single extra unit vector
extends that fixed configuration, but this is not the unrestricted five-dimensional
kissing-number problem. The source revision and tracked `verify.py`/`result.json`
blobs are checked against Git, and the native receipt remains unchanged.

The registered envelope and catalog replay match, the evidence card remains
`package-replay` rather than live, and the bridge is now **24 live / 8 package-replay**
with **32** explicit adapters. The remaining documented package-replay entries stay
package-local until their commands and receipt contracts are individually audited.

## Milestone 41 — matrix flagship provenance becomes record-driven

The `matrix-exponent-2x2-v1` flagship now loads its command, receipt contract,
source citation, toolchain and claim boundary from `CASE_BRIDGE.json`; its
hard-coded adapter row was removed. The package verifier still passes through
the same registered envelope and catalog replay, and a rehashed stdout control
is refused. This is a bounded ordinary-versus-Strassen 2x2 example and file
identity audit, not a matrix-exponent theorem replay. The total bridge remains
**32 adapters** (24 live / 8 package-replay); nine of those are now explicit
records and the remaining live routes are unchanged pending incremental review.

The exact-case native wire regression now calls the advertised `mathcase_replay`
tool rather than the hidden legacy `mathcase_verify_case` alias, so its fraction
and midpoint positive/changed-input controls execute under the listed contract.
The test workflow fetches both historical Git objects required by the cubic and
D5 provenance tests (`5579b473...4cea2` and `4d1aea2...bcdbe`) before running
the integrity checks. The matrix slice and these focused repairs remain local
under the publication freeze.

The current local replay after this slice is 194 tests in both normal and
optimized mode, with registry, visitor, manifest, Node, Go and whitespace
checks green. The workflow's depth-one fetch now names both provenance commits;
the historical receipt bytes remain unchanged.

## Milestone 42 — Paley certificate becomes a record-driven live route

The existing `ramsey-r66-paley101-v1` finite certificate now loads its command,
certificate input, receipt normalization, source citation, toolchain and claim
boundary from `reproduction/CASE_BRIDGE.json`. Its previous hard-coded adapterrow was removed. The registered runner still executes the independent Python
search over the 101-vertex Paley graph and its complement, and the catalog
replays the resulting envelope. A rehashed stdout alteration is rejected.

This remains a finite certificate with no monochromatic K6, not the exact valueof `R(6,6)`, a global Ramsey proof, or a fresh Lean build. The bridge remains
**32 adapters** (**24 live / 8 package-replay**); ten routes are now explicit
machine-readable records. The native certificate and recorded run are unchanged.

## Milestone 43 — R(5,5) graph6 route becomes record-driven

The existing `ramsey-r55-lean-v1` route now loads its corrected graph6 input,
Lean-row comparison, evidence pointers, source revision and finite claim
boundary from `CASE_BRIDGE.json`. Its hard-coded adapter row was removed. The
shared runner still performs the standard-library graph6 check against all 42
Lean adjacency rows and every 5-set; it does not compile Lean or reinterpret the
historical theorem record. The registered envelope replays successfully and its
changed-result boundary remains the generic receipt hash check.

This preserves the distinction between a finite witness check and a fresh Lean
build, independent review, or exact Ramsey-number claim. The bridge remains
**32 adapters** (**24 live / 8 package-replay**); eleven routes are now explicit
machine-readable records.

## Current checkpoint — 2026-12-03

The current local spine is `008c5aeaac200452910c3c200fc213dfc926d1ed` on
`codex/integration-spine`; publication remains frozen. The generated inventory
has **79 packages**: **25 runnable**, **54 documented**, and **0 true orphans**.
The shared bridge has **32 adapters** (**24 live / 8 package-replay**), with
**11** machine-readable records. The registry has **44 package-replay** entries
in total (**36 outside the bridge**) and **10 explain-only** entries. Exact-byte
audit grouping finds **73 duplicate hash groups**, **725 participating files**,
and **652 extras**; these are retained evidence/log/input files, not a deletion
list. The **8** entries without native receipt pointers each bind retained
evidence, so the audit is **8 receiptless-with-evidence / 0 without evidence**.

Normal and optimized dependency-complete suites each pass **196 tests**. Registry
and visitor checks report 79 packages and 87 cases; the SHA audit reports 69
manifests and 773 entries; Node visitor, Go tests, Go vet and whitespace checks
pass. The Paley and R(5,5) record-driven routes each pass an authentic catalog
replay and reject a rehashed changed result. A true unfiltered depth-one checkout
also fetched and resolved both historical provenance commits required by CI.

## Milestone 40 — shallow provenance and invalidated-evidence display repair

Commit `935807d3` adds a targeted fetch of the pinned cubic source revision to
the public test workflow. A genuine depth-one checkout fails the Git object
integrity test before that fetch and passes after it; the source and receipt
blob comparison remains mandatory.

The Python claim tree now marks observations stale after a semantic
clarification, while the board share encoder/decoder carries bounded
`evidence_status` and `evidence_invalidated` context and displays invalidated
evidence as non-current. Normal and optimized dependency-complete suites each
pass **193 tests**; registry/index, manifest, Node visitor, Go test/vet and
diff checks pass. This remains local under the publication freeze.

## Milestone 44 — current-spine portable package verifier (local)

On the current integration spine, the portable `mathcase-package-v1` verifier
and read-only `mathcase package-index` were integrated without merging the
older package branch. That older branch referenced moved files and stale hashes,
so its manifests were not copied. Three manifests were generated from current
bytes and current registry records: `ramsey-r66-paley101-v1`,
`matrix-exponent-2x2-v1`, and `collatz-at-most-thirteen-of-twenty-two-v2`.

`go run ./cmd/mathcase package-index --root .` discovers exactly those three
records. Each passes `PASS_INTEGRITY`; explicit `--run-checker` replay passes
for all three (the Collatz route runs the four Lean 4.33.1 modules and its
arithmetic audit). Mutating a bound graph, statement, or expected matrix
control in a copied package exits nonzero on the manifest mismatch; the matrix
checker’s deliberate wrong-result control also exits nonzero. The index says
`EXPLICIT_OPT_IN_RECORDED_CHECKER`; discovery never executes a checker.

Local tip: `75c3e1f7966abcd893a92128738555943115f4c7` (the following wiki-only
note is `c093312`). `go test ./...`, `go vet ./...`, registry/index checks, and
whitespace checks are green. The package migration is intentionally incomplete:
the remaining registry/bridge records stay in their existing evidence classes
until each current path, receipt, and checker is rebound deliberately.

## Milestone 45 — generated registry synchronized with current package manifests

Adding a `mathcase-package-v1` file changes the generated registry's package
input inventory. The committed `reproduction/CASE_REGISTRY.json` was therefore
regenerated from the current bytes; it now binds the three manifests above as
inputs without changing any historical receipt or checker output. The
registry still reports **81 packages**, **25 runnable**, **56 documented**, and
**0 true orphans**. The separate package index remains intentionally narrow:
exactly **3** current package manifests, each `PASS_INTEGRITY` with checker
execution explicit opt-in. `python scripts/build_case_registry.py --check`,
`go run ./cmd/mathcase package-index --root .`, `go test ./...`, `go vet ./...`,
and `git diff --check` all pass on this local branch.

## Milestone 46 — general coordinate midpoint package contract

The current general coordinate midpoint package now has a portable
`mathcase-package-v1` manifest. It binds the exact statement, Lean 4.33.1
project inputs, checker, saved OLEAN/axiom output, public-clone receipt,
independent integer controls, and preserved setup failure. Hash-only
verification returns `PASS_INTEGRITY`; the package-local checker returns
`PASS`; changing the statement in a copied package is rejected by the manifest.
The package remains a saved Lean-kernel/evidence record: the checker does not
pretend to be an independent stranger build, and the two historical timeout
records remain visible. The package index now discovers **4** current
manifests; the remaining registry/bridge rows are still not promoted.

## Milestone 47 — parity-envelope package contract

The saved parity-envelope release now has a package-v1 contract. Its checker
revalidates the nested release hashes, pinned 23/14 target, Lean output and
axiom record, preserved exploratory receipts, and the original setup failure;
it does not silently turn the three exploratory companions into reviewed
theorems. Hash-only verification returns `PASS_INTEGRITY`; the nested release
checker returns `PASS`; changing `STATEMENTS.md` in a copied package is
rejected by the manifest. The package index now discovers **5** current
manifests, with the same explicit checker opt-in boundary.

## Milestone 48 — normalized coordinate midpoint package contract

The normalized right-triangle midpoint package now has its own package-v1
contract, separate from the general dot-product package. It binds the exact
Lean source/project, saved theorem and axiom outputs, the public-clone replay,
and both the setup-failure and successful replay records. Hash-only verification
returns `PASS_INTEGRITY`; the package-local verifier returns `PASS`; changing
the README in a copied package is rejected by the manifest. This is a known
coordinate identity in the displayed model, not a claim about every abstract
Euclidean plane. The package index now discovers **6** current manifests.

## Milestone 49 — R(6,6) Lean witness package contract

The current R(6,6) Lean witness replay now has a package-v1 contract. It binds
the three source modules, current Lake lock, source manifest, recorded current
replay, public-clone replay, axiom audit, and the preserved encoding/cache
failure records. `replay_r66.py --verify-recorded` is the bounded checker: it
verifies saved bytes and does not start a fresh Lean build. Hash-only
verification returns `PASS_INTEGRITY`; the recorded-replay checker returns
`PASS`; changing the README in a copied package is rejected by the manifest.
The result remains the known finite lower bound, not an exact Ramsey number or
a new theorem. The package index now discovers **7** current manifests.
The generated registry remains at **81** package directories (**25 runnable**,
**56 documented**, **0 true orphans**); **73** are still outside the portable
package-v1 index and retain their existing CASE_REGISTRY/bridge or archive
status.

## Milestone 50 — periodic 6x3 Ising package contract

The existing periodic 6x3 Ising finite computation now has a portable
`mathcase-package-v1` contract. It binds the README, primary exact checker,
independent Gray-code checker, original SHA256SUMS and the preserved primary
and independent receipts. Hash-only verification returns `PASS_INTEGRITY`;
the opt-in primary checker returns `PASS` in about two seconds and writes its
fresh receipt outside the bound evidence set. The saved independent replay
records the all-262144-assignment cross-check and rejects a deliberately
incremented histogram. Changing the README in a copied package exits nonzero
on the manifest mismatch. This is one finite 6x3 torus and a separate
fixed-up-spin screen, not a general Ising theorem or thermodynamic claim.
The package index now discovers **8** current manifests; the remaining **73**
registry rows stay in their existing evidence classes until migrated.

## Milestone 51 — periodic width-five Ising package contract

The existing periodic width-five Ising finite computation now has a portable
`mathcase-package-v1` contract. It binds the README, exact width-five checker,
original SHA256SUMS.txt, and preserved receipt. Hash-only verification returns
`PASS_INTEGRITY`; the opt-in checker returns `PASS` after completing the 5x3
and 5x4 finite tori and its omitted-vertical-bond control. Changing the
README in a copied package exits nonzero on the manifest mismatch. The result
is limited to those two finite tori and makes no thermodynamic, general
theorem, novelty, or priority claim. The package index now discovers **9**
current manifests; the remaining **72** registry rows stay in their existing
evidence classes until migrated.

## Milestone 52 — periodic width-seven Ising package contract

The existing periodic 7x3 Ising finite computation now has a portable
`mathcase-package-v1` contract. It binds the README, exact Gray-code/transfer
checker, original SHA256SUMS, and preserved receipt. Hash-only verification
returns `PASS_INTEGRITY`; the opt-in checker returns `PASS` after enumerating
all 2097152 assignments, checking the fixed-up-spin profiles, and rejecting
the omitted-vertical-bond transfer. Changing the README in a copied package
exits nonzero on the manifest mismatch. This is one finite 7x3 torus, not a
general Ising theorem, thermodynamic claim, novelty claim, or priority claim.
The package index now discovers **10** current manifests; the remaining **71**
registry rows stay in their existing evidence classes until migrated.

## Milestone 53 — width-ten Ising package gate held for checksum repair

The existing width-ten Ising directory was audited before migration. Its
primary 10x3 transfer check, width-3-through-40 sweep, direct 120-vertex
three-up cross-check, and formula screen all completed successfully in the
bounded local runs. The package gate is intentionally held: the committed
`SHA256SUMS.txt` records `receipt.json` as
`c4c2fc4b3500e0a4bc4ca56340e70a735f5742f4ebe1f57aef4718cd8d8c43ba`, while
the actual committed receipt bytes hash
`555bfd8633d9c52345ff983e4bcacd3d0f2b59be51ee9eb5967923dc1896bf98`.
No receipt bytes were changed and no package-v1 manifest was added. The old
checksum line remains a preserved failure until a deliberate metadata repair
can bind the original bytes and correction record together.

## Milestone 54 — width-ten Ising checksum correction and package contract

The width-ten package gate is now closed with metadata-only repair. The
original stale `SHA256SUMS.txt` is preserved byte-for-byte as
`SHA256SUMS-HISTORICAL.txt`; the current checksum file corrects all six stale
receipt lines and binds the historical file. An independent byte audit reports
12 listed files and 0 mismatches. The new package-v1 contract binds the
corrected sums, historical sums, four checkers, README, and six preserved
receipts. Hash-only verification returns `PASS_INTEGRITY`; its opt-in primary
10x3 checker returns `PASS`; changing the README in a copied package exits
nonzero on the manifest mismatch. The mathematical claim remains finite:
10x3 transfer, width-3-through-40 pattern screen, direct width-40 three-up
cross-check, and formula screen. The package index now discovers **11**
current manifests; the remaining **70** registry rows stay in their existing
evidence classes until migrated.

## Milestone 55 — fixed-density Ising package contract

The existing fixed-density Ising replay now has a portable `mathcase-package-v1`
contract. It binds the cited paper/source, metadata, Python checker, Lean
source/replay, source sums and the saved Python and Lean receipts. Hash-only
verification returns `PASS_INTEGRITY`; the opt-in Python checker returns
`PASS` and exercises the named finite rectangles, the 8x8 positive violation,
and changed-hypothesis controls. Changing the README in a copied package
exits nonzero on the manifest mismatch. The package preserves the saved Lean
receipt as a separate evidence class; the portable checker does not claim a
fresh Lean build. This is finite fixed-density evidence, not a general
thermodynamic theorem or priority claim. The package index now discovers
**12** current manifests; the remaining **69** registry rows stay in their
existing evidence classes until migrated.

## Milestone 56 — rectangular fixed-density Ising replay contract

The existing rectangular half-filled Ising control now has a portable
`mathcase-package-v1` contract. It binds the C++ transfer source, independent
Python transfer, review/staging notes, source sums, five saved rectangle
receipts, both normal/optimized verifier receipts, the damaged receipt, and
the independent 6x8/6x10/8x6 outputs. Hash-only verification returns
`PASS_INTEGRITY`; the opt-in Python verifier returns `PASS` with 56/56
conditions. A damaged 6x8 receipt is rejected. The package is labeled
`historical_saved_receipt`: its portable checker replays saved outputs rather
than claiming a fresh C++ compilation. The finite scope is 6x8, 6x10, 8x6,
8x10, and 10x8 half-filled rectangular tori; no general theorem,
thermodynamic claim, or priority claim is made. The package index now
discovers **13** current manifests; the remaining **68** registry rows stay
in their existing evidence classes until migrated.

## Milestone 57 — square fixed-density transfer replay contract

The existing square fixed-density transfer control now has a portable
`mathcase-package-v1` contract. It binds the C++ producer, Python verifier,
source sums, three exact fixture receipts, and the saved 40/40 verification
report. A clean MinGW C++17 producer replay reproduced all three fixture bytes
exactly; normal and optimized Python verification also reproduced the saved
40/40 report. Hash-only package verification returns `PASS_INTEGRITY`; the
opt-in verifier returns `PASS`. A copied receipt with one changed count is
rejected with a nonzero exit. The package is labeled `historical_saved_receipt`:
the portable checker replays the bounded saved outputs, while the producer
source and clean compile evidence are preserved separately. Scope is exactly
the half-filled 6x6, 8x8, and 10x10 square tori; no general result,
thermodynamic claim, or priority claim is made. The package index now
discovers **14** current manifests; the remaining **67** registry rows stay
in their existing evidence classes until migrated.

## Milestone 58 — width-four Ising transfer contract

The existing width-four Ising transfer check now has a portable
`mathcase-package-v1` contract. Its standalone checker recomputes direct
enumeration and a separate 16-state dynamic program for periodic 4xL tori at
L=3, 4, and 5, checks the structural invariants, and rejects an omitted-
vertical-bonds control. A fresh normal run completed in 6.44 seconds; the
optimized run also passed. Hash-only package verification returns
`PASS_INTEGRITY`; the opt-in checker returns `PASS`. The saved receipt and
checkout-bound square-L4 comparison are preserved as supplemental evidence.
This is finite width-four computation only, not a new Ising result,
thermodynamic claim, or priority claim. The package index now discovers
**15** current manifests; the remaining **66** registry rows stay in their
existing evidence classes until migrated.

## Milestone 59 — width-three Ising transfer identity contract

The standalone width-three Ising checker now has a portable
`mathcase-package-v1` contract. Its eight-state transfer calculation agrees
with direct enumeration for every periodic width-three length `L=3,4,5,6`,
and its `L=10` trace agrees with both saved public rows. The checker also
contains a damaged-transition control and rejects it. Normal and optimized
replays each passed all 17 checks; package verification returns
`PASS_INTEGRITY`, and the explicit checker run returns `PASS`. This is an
elementary finite identity check, not a new Ising result, thermodynamic claim,
or priority claim. The package index now discovers **16** current manifests;
the remaining **65** registry rows stay in their existing evidence classes
until their inputs and checker boundaries are migrated honestly.

## Milestone 60 — 3x3 fixed-up-spin Ising package contract

The existing 3x3 fixed-up-spin Ising checker now has a portable
`mathcase-package-v1` contract. It enumerates all `2^9` assignments and
independently reproduces every fixed-up-spin row with an 8-state column
transfer. The finite positive-middle profile `45,36,45` at 8,10,12 broken
bonds gives `36^2 < 45*45`; the checker also exercises the binomial row totals,
the raw profile, and a deliberately damaged interior-zero control. Normal and
optimized runs pass, package verification returns `PASS_INTEGRITY`, and the
opt-in checker returns `PASS_EXACT_FINITE_SCREEN`. This is one finite torus,
not a general Ising theorem, thermodynamic claim, novelty claim, or priority
claim. The package index now discovers **17** current manifests; the remaining
**64** registry rows stay in their existing evidence classes until migrated
honestly.

## Milestone 61 — algebra-only D28 sign-audit package contract

The existing CAP30 algebra-only sign audit now has a portable
`mathcase-package-v1` contract. It expands the supplied `B26`, `B28`, and
`B30` formulas, checks the exact `D28(C) = -16 C^2 q(C)` factorization, verifies
positive margins for every even `C=10..64`, and checks `q(66)`, `q'(66)`, and
`q''(66)` for the monotone positive tail. Normal and optimized runs return
`PASS_EXACT_D28_SIGN`; the deliberately changed `B30` coefficient returns
`REJECTED_DAMAGED_FORMULA` with exit 1. Package verification returns
`PASS_INTEGRITY`, and the checker is explicit opt-in. This is an algebraic
consequence check for the released formulas, not a board enumeration, proof
of those combinatorial formulas, thermodynamic claim, novelty claim, or
priority claim. The package index now discovers **18** current manifests; the
remaining **63** registry rows stay in their existing evidence classes until
migrated honestly.

## Milestone 62 — finite 4xC D28 transition package contract

The saved 4xC triangular-torus D28 transition packet now has a portable
`mathcase-package-v1` contract. Its pinned independent C++ producer source and
captured receipt cover positive rows at `C=46,48,...,64` and the sealed negative
`C=66` row. The package binds the fail-closed Python verifier and the captured
damaged-receipt control, but the fresh C=66 recomputation is intentionally an
explicit opt-in: on this host it exceeded the short replay budget, so no fresh
normal/optimized run is claimed here. Hash-only package verification returns
`PASS_INTEGRITY`, and the evidence class is `historical_saved_receipt` rather
than a fresh producer result. This locates a finite 64/66 boundary only; it is
not an all-width theorem, a proof of the transfer formulas, or a priority claim.
The package index now discovers **19** current manifests; the remaining **62**
registry rows stay in their existing evidence classes until migrated honestly.

## Milestone 69 — Hadamard 2396 arithmetic-gate package contract

The existing order-2396 Legendre-pair arithmetic gate now has a portable
`mathcase-package-v1` contract. It binds the exact prime/mod-4 checks and
finite search for integer solutions of `x^2+y^2=599`, plus the fail-closed
verifier and deliberately damaged result. Normal and optimized checks pass;
the altered metadata is rejected. The evidence remains
`historical_saved_receipt`: this is only the arithmetic premise for one cited
even-multiplier route, not a reproving of the cyclotomic norm theorem, an
order-2396 construction, or an unrestricted Hadamard nonexistence result. The
package index now discovers **26** current manifests; the remaining **55**
registry rows stay in their existing evidence classes until migrated honestly.

## Milestone 68 — two-window Collatz first-drop package contract

The existing two-window Collatz comparison now has a portable
`mathcase-package-v1` contract. It binds the exact Python dynamic program,
affine all-start bounds, finite small-start controls, residue witnesses, and
the independent C++ residue scan for the `9+6`, `6+9`, and `6+12` filters.
Normal and optimized Python runs agree on the stated counts and maxima, and
the C++ CSV matches the saved independent scan. The evidence class is
`historical_saved_receipt`: the runner regenerates a timestamped receipt, so
replay belongs in a scratch copy and does not replace the archived bytes. This
is a bounded parity-filter result, not a Lean theorem or a global Collatz
convergence claim. The package index now discovers **25** current manifests;
the remaining **56** registry rows stay in their existing evidence classes
until migrated honestly.

## Milestone 67 — binomial branch-intersection package contract

The existing binomial plane-curve intersection case now has a portable
`mathcase-package-v1` contract. It binds the eleven explicit Macaulay quotient
checks and the independent monomial-graph sweep over 1,701 finite parameter
choices in `F2`, `F3`, and `F5`. Normal and optimized runs agree; common
components are separated from isolated intersections, and the graph control
provides the independent finite-length check. The package is
`historical_saved_receipt`: the primary checker regenerates its JSON receipt,
so reviewers should use a scratch copy to preserve the archived bytes. This
reproduces a classical resultant/local-intersection formula for the listed
cases, not a general symbolic-algebra system or a new theorem. The package
index now discovers **24** current manifests; the remaining **57** registry
rows stay in their existing evidence classes until migrated honestly.

## Milestone 63 — 4x66 triangular boundary receipt contract

The existing 4x66 triangular-torus boundary packet now has a portable
`mathcase-package-v1` contract. It binds the saved half-filled receipt, the
physical-edge producer and independent verifier sources, the literature note,
and the altered-`B30` receipt. Hash-only verification returns
`PASS_INTEGRITY`. The portable checker remains explicit opt-in and is labeled
`historical_saved_receipt`: its fresh transfer recomputation exceeded the short
local replay budget, so this migration does not claim a new normal/optimized
run. The retained finite values are `D28=-56,961,425,664` and
`D30=129,454,972,365,312`; no all-width, thermodynamic, novelty, or priority
claim follows. The package index now discovers **20** current manifests; the
remaining **61** registry rows stay in their existing evidence classes until
migrated honestly.

## Milestone 64 — CAP=30 D28 proof-candidate package contract

The existing CAP=30 proof-candidate audit now has a portable
`mathcase-package-v1` contract. Its saved exact receipt covers the C=8/C=10
boundary classes, compressed gap enumeration at cuts 26/28/30, composition
validity, and formula expansion through even C=100; the verifier accepts the
authentic receipt and rejects the damaged one in normal and optimized mode.
The audit itself also passes in both modes. The package remains
`historical_saved_receipt`: it records a finite proof candidate whose opposite
and equal-gap arguments, labeled run count, and specialist review are still
open. No accepted theorem, all-height result, thermodynamic claim, novelty, or
priority claim follows. The package index now discovers **21** current
manifests; the remaining **60** registry rows stay in their existing evidence
classes until migrated honestly.

## Milestone 66 — integer CW surface-homology package contract

The integer cellular companion to the finite F2 surface case now has a
portable `mathcase-package-v1` contract. It binds four explicit one-vertex,
one-face models (sphere, real projective plane, torus, and Klein bottle), the
models file, primary and independent arithmetic checkers, focused tests, and
the saved receipts. Normal and optimized primary/independent runs pass all
model checks and wrong-model or invalid-symbol controls; package integrity and
a copied-package mutation control also pass. The evidence class is
`historical_saved_receipt`: checker output should be directed to a scratch
receipt path so archived evidence is not overwritten. This is exact arithmetic
for four listed CW models, not a general topology prover or a new theorem. The
package index now discovers **23** current manifests; the remaining **58**
registry rows stay in their existing evidence classes until migrated honestly.

## Milestone 65 — finite F2 surface-homology package contract

The existing three-surface F2 homology computation now has a portable
`mathcase-package-v1` contract. It binds the explicit triangulations and
checker for the tetrahedral sphere, periodic 3x3 torus, and six-vertex real
projective plane. The checker verifies boundary-squared-zero, closed-surface
edge incidence, connectivity, orientability, Euler characteristics, and ranks
by both elimination and explicit XOR-image enumeration; normal and optimized
runs agree on the saved result. The package is
`historical_saved_receipt`: the checker regenerates `verification.json`, so
reviewers should run it in a scratch copy to preserve the original bytes.
This is an exact finite calculation, not a general topology prover or a claim
about every surface triangulation. The package index now discovers **22**
current manifests; the remaining **59** registry rows stay in their existing
evidence classes until migrated honestly.

## Milestone 70 — five-dimensional kissing certificate packages

Two existing five-dimensional kissing records now have portable
`mathcase-package-v1` contracts. The D5 package independently reconstructs the
40 integer roots, checks all 40 norms and 780 pairwise bounds, and replays the
elementary exact inequality that prevents adding one more unit vector to that
specific configuration. Normal and optimized verifiers and the independent
audit pass; the damaged pair-summary receipt is rejected. The separate
antipodal package replays the exact rational Boyvalenkov/Anstreicher
certificate: the LP bound is 42 before integrality, and the equality moment
calculation forces `128/5` half-inner-product neighbors. Normal and optimized
replays pass and the damaged certificate is rejected. These packages preserve
the restricted scopes: they do not prove the unrestricted five-dimensional
kissing number, construct a 41-vector code, or make a priority claim. The
portable package index now discovers **28** current manifests; the remaining
**53** registry rows stay in their existing evidence classes until their inputs
and checker boundaries are migrated honestly.

## Milestone 71 — pinned Riemann-source audit package

The external Riemann-hypothesis source audit now has a portable package
contract. Its checker fetches four immutable, commit-pinned Mathlib/community
files and compares their exact lengths and SHA-256 digests; it explicitly
reports that it did not replay the proof or elaborate the statement. Normal
and optimized source checks pass, and the three offline unit controls reject
mutated, truncated, and unavailable references. The package is
`historical_saved_receipt` with a bounded-computation scope because the
checker intentionally performs source identity checks rather than a theorem
verification. The package index now discovers **29** current manifests; the
remaining **52** registry rows stay in their existing evidence classes until
their inputs and checker boundaries are migrated honestly.

## Milestone 72 — finite 14-of-23 residue arithmetic package

The existing 14-of-23 Collatz residue control now has a portable
`mathcase-package-v1` contract. Its saved receipt binds the exact vector scan
over every residue modulo `2^23` and three progression representatives, with
the binomial qualifying count, shifted parity invariance, and ordinary-endpoint
control. The dependency-free verifier passes in normal and optimized mode;
the damaged receipt is rejected in both modes, and the scalar sample
cross-check covers 8,423 residues and 25,269 representatives. The package is
`historical_saved_receipt`: this remains finite arithmetic evidence, not a Lean
proof, a progression theorem, or a global Collatz claim. The package index now
discovers **30** current manifests; the remaining **51** registry rows stay in
their existing evidence classes until their inputs and checker boundaries are
migrated honestly.

## Milestone 73 — finite actual-state parity bridge package

The actual-state Collatz parity bridge now has a portable
`mathcase-package-v1` contract. Its independent verifier recomputes all
2,097,150 states for `1 <= J <= 20`, checks the ordinary/accelerated bridge,
the scaled coefficient inequality, the complete binomial histograms, and the
full parity-word counts. Normal and optimized runs each complete in about 12
seconds; the built-in changed-histogram control rejects the altered receipt.
This is finite state-machine evidence only: it is not a Lean attempt, a
convergence theorem, or a global Collatz result. The package index now
discovers **31** current manifests; the remaining **50** registry rows stay in
their existing evidence classes until their inputs and checker boundaries are
migrated honestly.

## Milestone 74 — twelve-of-twenty Lean parity package

The existing twelve-of-twenty Collatz target now has a portable
`mathcase-package-v1` contract. It binds the README, verifier, and four pinned
Lean 4.33.1 modules proving the exact residue count and the associated
parity-conditioned strict 32-step descent. The package checker passes through
the shared verifier and the direct normal and optimized runs produce the same
receipt (`47bffda67288f09fd520e4251b52fe62fa1307fe3c353fbe6c04b0ffcf95fe58`);
the built-in off-by-one count control is rejected. This is a finite
kernel-checked, parity-conditioned result, not a global Collatz theorem. The
package index now discovers **32** current manifests; the remaining **49**
registry rows stay in their existing evidence classes until their inputs and
checker boundaries are migrated honestly.

## Milestone 75 — at-most-twelve Lean parity package

The existing at-most-twelve Collatz target now has a portable
`mathcase-package-v1` contract. It binds the eight Lean/Python source modules,
the pinned Lean toolchain, the historical source sums, and the saved replay
receipt. The opt-in checker passes the fresh Lean 4.33.1 axiom audits and the
exhaustive residue census: exactly 910,596 of 1,048,576 classes qualify, all
910,593 positive representatives with `r >= 3` descend at the variable
endpoint `20+h`, and the formal 13-odd family sharpness control is present.
Normal and optimized runs pass; their timing-bearing generated reports are not
treated as byte-identical receipts. A copied package with a changed Lean
source is rejected by its bound SHA. This remains a finite parity-conditioned
result, not global Collatz convergence. The package index now discovers **33**
current manifests; the remaining **48** registry rows stay in their existing
evidence classes until their inputs and checker boundaries are migrated
honestly.

## Milestone 76 — at-most-seventeen Lean parity package

The existing at-most-seventeen-of-twenty-seven Collatz target now has a
portable `mathcase-package-v1` contract. Its package-local launcher selects
the pinned Lean 4.33.1 toolchain before invoking the preserved historical
runner, so a clean copied package no longer depends on the caller's current
directory. The checker passes all five Lean modules and the arithmetic audit;
the exact finite count is 126,025,204 of 134,217,728 residue classes, with
threshold 26,018 and the explicit 13-through-17 coefficient boundary. Normal
and optimized wrapper replays pass, and a copied source mutation is rejected
by its bound SHA. This remains a bounded parity-conditioned first-drop result,
not a global Collatz theorem. The package index now discovers **34** current
manifests; the remaining **47** registry rows stay in their existing evidence
classes until their inputs and checker boundaries are migrated honestly.

## Milestone 77 — at-most-thirteen-of-twenty-one Lean parity package

The existing at-most-thirteen-of-twenty-one Collatz target now has a portable
`mathcase-package-v1` contract. Its package-local launcher selects the pinned
Lean 4.33.1 toolchain before invoking the preserved runner. The checker passes
the five Lean modules, exact axiom audits, the exhaustive `2^21` residue
census, and the 14-odd boundary: 1,898,712 qualifying classes, 1,898,709
positive representatives checked, zero endpoint mismatches, and zero
non-descent cases. Normal and optimized replays pass; a copied source
mutation is rejected by its bound SHA. This remains a finite
parity-conditioned first-drop result, not global Collatz convergence. The
package index now discovers **35** current manifests; the remaining **46**
registry rows stay in their existing evidence classes until their inputs and
checker boundaries are migrated honestly.

## Milestone 78 — 2,652-family / 456-row affine Collatz Lean replay package

The existing compact affine-family replay now has a portable
`mathcase-package-v1` contract. It binds the five-module Lean 4.33.1 core,
the pinned 2,652 coefficient pairs, the separate 456-row prespecified sample,
the deterministic generators, source-byte cleanup record, and the supplied and
fresh historical receipts. A clean normal and optimized run compiled all five
modules, passed the recorded axiom audits, and checked the finite endpoint and
strict-decrease claims; the generator replay also reproduced both generated
Lean sources byte-for-byte. The package checker and integrity verifier pass,
and a copied package with one changed README byte is rejected by its bound
SHA. The evidence class remains `historical_saved_receipt`: this is a finite
parity-conditioned descent result for the listed families, not global Collatz
convergence, a claim about every natural number, or a priority result. The
package index now discovers **36** current manifests; the remaining **45**
registry rows stay in their existing evidence classes until their inputs and
checker boundaries are migrated honestly.

## Milestone 79 — saved Anthropic `Nc.eval_one_line` record package

The existing external Lean example now has a portable
`mathcase-package-v1` contract. It binds the upstream license and notice, the
unchanged and changed Lean wrappers, both board packets, the saved receipts,
axiom and diagnostic reports, the pinned upstream run record, and the
dependency-free `verify_record.py` checker. Normal and optimized checker runs
pass the source, packet, verdict, axiom and changed-target relationships; a
copied packet mutation is rejected by its bound SHA. The package deliberately
does not claim a fresh Lean/Mathlib replay: the README records the external
cache and long upstream compile as a separate, optional operation. Its scope
is this one saved lemma and control, not a 13-million-line formalization or a
general proof assistant. The package index now discovers **37** current
manifests; the remaining **44** registry rows stay in their existing evidence
classes until their inputs and checker boundaries are migrated honestly.

## Milestone 80 — 23/14 monotone-envelope arithmetic package

The existing 23/14 monotone-envelope control now has a portable
`mathcase-package-v1` contract. It binds the derivation note, three
stdlib-only arithmetic checkers, the package-local aggregator, the historical
receipts, and the original file-sum record. Normal and optimized aggregator
runs pass: the large-start increment and endpoint constants are exact, all 674
starts in `3 <= n < 677` are audited, 548 qualify for the filter, and the
independent ordinary-step cross-check reports no mismatches. A copied README
mutation is rejected by its bound SHA. The evidence class remains
`historical_saved_receipt`: this is a finite control for the existing bounded
argument, not a new theorem, convergence claim, density result, or Lean
formalization. The package index now discovers **38** current manifests; the
remaining **43** registry rows stay in their existing evidence classes until
their inputs and checker boundaries are migrated honestly.

## Milestone 81 — triangle/square cycle-chain operator certificate package

The existing cycle-chain packet now has a portable `mathcase-package-v1`
contract. Its standard-library producer and independent verifier bind the
operator formulas, normal and optimized receipts, replay summary, and source
sum record. The verifier directly recomputes every six-mark count for
`m=2,...,6`, checks the saved polynomial identities and first-positive tails,
and exercises the deliberately damaged coefficient control. Both normal and
optimized runs pass with byte-identical receipts; the shared package verifier
returns `PASS_INTEGRITY` and opt-in `PASS`, while a copied README mutation is
rejected by its bound SHA. The result is restricted to the named path of
triangle and square cycles joined by bridges: it is not a theorem for general
graphs, all cactus families, or a priority claim. The package index now
discovers **39** current manifests; the remaining **42** registry rows stay in
their existing evidence classes until their inputs and checker boundaries are
migrated honestly.

## Milestone 82 — six-mark order-28 cubic archive census package

The existing Markström archive-derived six-mark census now has a portable
`mathcase-package-v1` contract. The package binds the README, NumPy checker,
derived table and saved result summary; the graph6 source remains at the
original archive URL under its stated terms and is verified by its pinned
SHA-256 rather than redistributed. Normal and optimized checker runs both
recompute all `251 * binom(28,6) = 94,561,740` graph/subset pairs and return
`PASS_ALL_251_INDEPENDENT_NUMPY_PAIR_COUNTS`: 32 rows have a positive cut-6
margin and the largest is 14,684. A changed derived-table row fails the
package SHA binding. This is a finite census of the named archive, not a
theorem about all cubic graphs or a priority claim. The package index now
discovers **40** current manifests; the remaining **41** registry rows stay in
their existing evidence classes until their inputs and checker boundaries are
migrated honestly.

## Milestone 83 — triangular-torus transfer and compression package

The existing half-filled triangular-torus packet now has a portable
`mathcase-package-v1` contract. It binds the statement/proof and citation
notes, the compressed-template and physical transfer checkers, a package-local
wrapper, the source sums, and both saved finite receipts. The wrapper runs each
checker in normal and optimized Python, compares the parsed outputs, and emits
`PASS`; the shared verifier returns `PASS_INTEGRITY` and opt-in `PASS`, while a
copied transfer-receipt mutation is rejected by its bound SHA. The named
boards include the 4x42, 4x44, and 4x66 rows, but the package does not claim a
general fixed-height theorem, a thermodynamic result, or priority. The package
index now discovers **41** current manifests; the remaining **40** registry
rows stay in their existing evidence classes until their inputs and checker
boundaries are migrated honestly.

## Milestone 84 — VP/VNP pinned source-audit package

The existing VP/VNP source-audit record now has a portable
`mathcase-package-v1` contract. The package binds the worked-example checker,
four offline fail-closed tests, the byte-manifest verifier, the wrapper, and
the saved hash-only audit receipt. The wrapper runs normal and optimized
Python, checks the local permanent/determinant example and wrong-answer
control, verifies the package inventory, and fetches the seven files at the
pinned `anthropics/formal-math` commit; both modes return `PASS` with source
identity and example parity. The evidence deliberately records Lean,
Comparator, nanoda, and axiom checks as `NOT_RUN`: this is a source identity
and worked-arithmetic audit, not an independent replay of the VP/VNP theorem.
A copied README mutation is rejected by its bound SHA. The package index now
discovers **42** current manifests; the remaining **39** registry rows stay in
their existing evidence classes until their inputs and checker boundaries are
migrated honestly.

## Milestone 85 — square-torus DOS package with provenance repair

The finite periodic square-torus Ising DOS packet now has a portable
`mathcase-package-v1` contract. The package binds the current README, transfer
and Gray-code sources, the saved `L=3,4,5` density receipt, the retained
historical verification record, and a corrected `verification-current.json`.
The corrected record binds the current density bytes (`0cb4edc0...`), while the
historical record preserves its earlier embedded receipt digest
(`d6ec2e1c...`) unchanged; the package checker requires both facts and refuses
to collapse the provenance distinction. It also replays the odd-square formula,
the `3<=W,H<=5` rectangular check, and the wider finite rectangle check in
normal and optimized Python, comparing each generated record with the saved
bytes. Both modes pass, the shared verifier returns `PASS_INTEGRITY` and opt-in
`PASS`, and a copied README mutation is rejected by its bound SHA. The checker
explicitly reports `fresh_cpp_enumeration: NOT_RUN`; this is a finite saved
record and formula replay, not a fresh C++ run, thermodynamic result, general
Ising theorem, or priority claim. The package index now discovers **43** current
manifests; the remaining **38** registry rows stay in their existing evidence
classes until their inputs and checker boundaries are migrated honestly.

## Milestone 86 — Dahan launcher/audit record package

The saved Dahan Theorem 3.9 launcher verification now has a portable
`mathcase-package-v1` contract. Its standard-library checker validates the
path-free receipt's pinned launcher commit, case ID, 500,000-row count,
generation and independent-audit success, exact embedded/final/audit digests,
and zero external calls or spend against the local `SHA256SUMS`. Normal and
optimized runs both return `PASS_SAVED_LAUNCHER_RECORD`; the shared verifier
returns `PASS_INTEGRITY` and opt-in `PASS`, while a copied receipt mutation is
rejected by its bound SHA. The checker explicitly reports
`producer_rerun: NOT_RUN`: this package does not regenerate the canonical
500,000-row result, prove the Erdős–Straus conjecture, or make an asymptotic,
novelty, or priority claim. The package index now discovers **44** current
manifests; the remaining **37** registry rows stay in their existing evidence
classes until their inputs and checker boundaries are migrated honestly.

## Milestone 87 — Collatz parity-window atlas package

The finite Collatz parity-window atlas now has a portable
`mathcase-package-v1` contract. The package binds the direct C++ scanner, the
independent affine-audit source, the small Python oracle, the builder, and the
saved `12+12`, `8+16`, and `16+8` atlas/CSV records. Its package-local checker
recompiles `window_atlas.cpp` with C++17 and runs the existing `3+5` oracle over
all 256 residues and 24 cap pairs; it also validates each saved atlas's horizon,
modulus, cell/gate counts, and affine-row cardinality. Normal and optimized
Python runs both return `PASS_SAVED_ATLASES_AND_SMALL_ORACLE`; the shared
verifier returns `PASS_INTEGRITY` and opt-in `PASS`, and a copied atlas mutation
is rejected by its bound SHA. The full 2^24 curated atlas regeneration is
explicitly `NOT_RUN`; this is finite first-drop evidence, not a Lean proof,
global Collatz convergence result, novelty claim, or priority claim. The
package index now discovers **45** current manifests; the remaining **36**
registry rows stay in their existing evidence classes until their inputs and
checker boundaries are migrated honestly.

## Milestone 88 — Collatz 24/15 two-method residue screen package

The existing exploratory 24/15 Collatz residue screen now has a portable
`mathcase-package-v1` contract. The package binds the two saved producer
implementations (Python low/high 12-bit split and direct C++17), the saved
results, verifier, receipt, logs and timing record. Its package-local checker
replays the saved cross-method verifier in normal and optimized Python and
requires byte-identical verification output; the accepted screen covers
15,505,590 of 16,777,216 residue classes and retains the zero-margin and
wrong-residue rejection controls. Normal and optimized runs return
`PASS_SAVED_CROSS_METHOD_SCREEN`; the shared verifier returns
`PASS_INTEGRITY` and opt-in `PASS`, and a copied result mutation is rejected by
the package binding. The full 2^24 producer rerun is explicitly `NOT_RUN`, the
associated Lean target remains exploratory/M0-unreviewed, and no global
Collatz, novelty, or priority claim is made. The package index now discovers
**46** current manifests; the remaining **35** registry rows stay in their
existing evidence classes until their inputs and checker boundaries are
migrated honestly.

## Milestone 89 — Collatz envelope frontier through 128 steps

The finite Collatz parity-envelope frontier through 128 accelerated steps now
has a portable `mathcase-package-v1` contract. The package binds the saved
producer/verifier sources, receipt and independent verification record. Its
package-local checker replays the independent verifier in normal and optimized
Python, recomputing all 128 rows, strict threshold boundaries, monotonicity
checks and density milestones without overwriting the saved files. Both modes
return `PASS_SAVED_FRONTIER_REPLAY`; the shared verifier returns
`PASS_INTEGRITY` and opt-in `PASS`, and a copied receipt mutation is rejected
by the package binding. This is exact finite envelope arithmetic only: producer
regeneration, Lean/M0 review and global convergence are `NOT_RUN`/not claimed,
and no novelty or priority claim is made. The package index now discovers
**47** current manifests; the remaining **34** registry rows stay in their
existing evidence classes until their inputs and checker boundaries are
migrated honestly.

## Milestone 90 — Collatz J=21 actual-state bridge package

The finite actual-state Collatz bridge through J=21 now has a portable
`mathcase-package-v1` contract. The package binds the saved bridge producer,
independent verifier, receipt, normal/optimized verification records and
source sums. Its package-local checker replays the independent verifier in
normal and optimized Python over all 4,194,302 states, checking the
accelerated/ordinary bridge, scaled upper inequality, complete parity-word
histograms and the saved damaged-histogram control. Both modes return
`PASS_SAVED_ACTUAL_STATE_BRIDGE`; the shared verifier returns `PASS_INTEGRITY`
and opt-in `PASS`, and a copied receipt mutation is rejected by the package
binding. This is finite state evidence only: no Lean attempt, global
convergence theorem, new bound, novelty or priority claim is made. The package
index now discovers **48** current manifests; the remaining **33** registry
rows stay in their existing evidence classes until their inputs and checker
boundaries are migrated honestly.

## Milestone 91 — Collatz J=22 actual-state bridge package

The finite actual-state Collatz bridge through J=22 now has a portable
`mathcase-package-v1` contract. The package binds the saved bridge producer,
independent verifier, receipt, normal/optimized verification records and
source sums. Its package-local checker replays the independent verifier in
normal and optimized Python over all 8,388,606 states, checking the
accelerated/ordinary bridge, scaled upper inequality, complete parity-word
histograms and the saved damaged-histogram control. Both modes return
`PASS_SAVED_ACTUAL_STATE_BRIDGE`; the shared verifier returns `PASS_INTEGRITY`
and opt-in `PASS`, and a copied receipt mutation is rejected by the package
binding. The two-mode wrapper takes roughly 211 seconds combined on the
release host and uses a 300-second outer package timeout. This is finite state
evidence only: no Lean attempt, global convergence theorem, new bound,
novelty or priority claim is made. The package index now discovers **49**
current manifests; the remaining **32** registry rows stay in their existing
evidence classes until their inputs and checker boundaries are migrated
honestly.

## Milestone 92 — Collatz J=23 actual-state bridge package

The finite actual-state Collatz bridge through J=23 now has a portable
`mathcase-package-v1` contract. The package binds the saved bridge producer,
independent verifier, receipt, normal/optimized verification records and
source sums. Its package-local checker replays the independent verifier in
normal and optimized Python over all 16,777,214 states, checking the
accelerated/ordinary bridge, scaled upper inequality, complete parity-word
histograms and the saved damaged-histogram control. Both modes return
`PASS_SAVED_ACTUAL_STATE_BRIDGE`; the shared verifier returns `PASS_INTEGRITY`
and opt-in `PASS`, and a copied receipt mutation is rejected by the package
binding. The two-mode wrapper takes roughly 207 seconds combined on the
release host and uses a 360-second outer package timeout. This is finite state
evidence only: no Lean attempt, global convergence theorem, new bound,
novelty or priority claim is made. The package index now discovers **50**
current manifests; the remaining **31** registry rows stay in their existing
evidence classes until their inputs and checker boundaries are migrated
honestly.

## Milestone 93 — Collatz J=24 actual-state bridge package

The finite actual-state Collatz bridge through J=24 now has a portable
`mathcase-package-v1` contract. The package binds the saved bridge producer,
independent verifier, receipt, normal/optimized verification records and
source sums. Its package-local checker replays the independent verifier in
normal and optimized Python over all 33,554,430 states, checking the
accelerated/ordinary bridge, scaled upper inequality, complete parity-word
histograms and the saved damaged-histogram control. Both modes return
`PASS_SAVED_ACTUAL_STATE_BRIDGE`; the shared verifier returns `PASS_INTEGRITY`
and opt-in `PASS`, and a copied receipt mutation is rejected by the package
binding. The two-mode wrapper takes roughly 424 seconds combined on the
release host and uses a 600-second outer package timeout. This is finite state
evidence only: no Lean attempt, global convergence theorem, new bound,
novelty or priority claim is made. The package index now discovers **51**
current manifests; the remaining **30** registry rows stay in their existing
evidence classes until their inputs and checker boundaries are migrated
honestly.

## Milestone 94 — Collatz J=25 actual-state bridge package

The finite actual-state Collatz bridge through J=25 now has a portable
`mathcase-package-v1` contract. The package binds the saved bridge producer,
independent verifier, receipt, normal/optimized verification records and
source sums. Its package-local checker replays the independent verifier in
normal and optimized Python over all 67,108,862 states, checking the
accelerated/ordinary bridge, scaled upper inequality, complete parity-word
histograms and the saved damaged-histogram control. Both modes return
`PASS_SAVED_ACTUAL_STATE_BRIDGE`; the shared verifier returns `PASS_INTEGRITY`
and opt-in `PASS`, and a copied receipt mutation is rejected by the package
binding. Parallel two-mode execution takes roughly 512 seconds combined on
the release host and uses a 600-second outer package timeout. This is finite
state evidence only: no Lean attempt, global convergence theorem, new bound,
novelty or priority claim is made. The package index now discovers **52**
current manifests; the remaining **29** registry rows stay in their existing
evidence classes until their inputs and checker boundaries are migrated
honestly.

## Milestone 95 — Collatz coefficient-cutoff package

The existing coefficient-cutoff record now has a portable
`mathcase-package-v1` contract. The package binds the two Lean source modules,
the deliberately false 23/14 cutoff control, source pins, saved Lean 4.33.1
receipt, axiom/log evidence, failed setup record, and independent eight-row
arithmetic table. Its package-local checker replays that table in normal and
optimized Python and requires byte identity with the saved result; the saved
Lean receipt records compilation of `EnvelopeLemma` and `CoefficientCutoff`
and rejection of cutoff 678. A copied source mutation exits nonzero at the
manifest boundary. Fresh Lean compilation is explicitly `NOT_RUN` because the
portable package does not ship the pinned executable or generated OLEAN files;
this is a finite inequality/proof-structure aid, not a new Collatz descent
family, M0-reviewed theorem, global convergence result, novelty claim or
priority claim. The package index now discovers **53** current manifests; the
remaining **28** registry rows stay in their existing evidence classes until
their inputs and checker boundaries are migrated honestly.

## Milestone 96 — Weak-Schur five-color near-miss package

The existing weak-Schur candidate checker now has a portable
`mathcase-package-v1` contract. The package keeps an exact copy of the saved
208-number assignment, its bounded adaptive-run record, the checker source,
tests and the generated verification JSON. The package-local checker replays
all **10,712** distinct-addend triples in normal and optimized Python and
requires the same single conflict, `4+8=12` in color 3, in both modes. The
nested candidate checker exits 1 because this is a finite near-miss, not a
valid 208-coloring; fresh search is `NOT_RUN`, and no WS(5) theorem, global
impossibility, novelty or priority claim is made. A copied candidate or source
mutation is rejected by the manifest boundary. The package index now discovers
**54** current manifests; the remaining **27** registry rows stay in their
existing evidence classes until their inputs and checker boundaries are
migrated honestly.

## Milestone 97 — 4x3 fixed-magnetization Ising counterexample package

The existing finite Ising counterexample now has a portable
`mathcase-package-v1` contract. The package preserves the native recorded
receipt and an exact copy of the pinned width-4 joint-density receipt, while a
package-local checker recomputes all **792** five-up-spin subsets of the
periodic 4x3 square grid. It reproduces the profile counts at 14, 16 and 18
broken bonds as `276, 60, 24`, so `60^2 = 3,600 < 6,624 = 276*24`; positive
and one-count-damage controls are checked in both normal and optimized Python.
The external producer is `NOT_RUN`, no Lean proof is claimed, and this remains
one finite fixed-magnetization counterexample rather than a general or
thermodynamic result, novelty claim or priority claim. A copied reference
receipt is rejected by the package manifest. The package index now discovers
**55** current manifests; the remaining **26** registry rows stay in their
existing evidence classes until their inputs and checker boundaries are
migrated honestly.

## Milestone 98 — Collatz J=26 actual-state bridge package

The finite actual-state Collatz bridge through J=26 now has a portable
`mathcase-package-v1` contract. The package binds the saved producer receipt,
independent verifier, normal/optimized verification records, damaged control,
and source sums. Its package-local checker reruns the independent verifier in
normal and optimized Python over all **67,108,864** states, checking the
accelerated/ordinary bridge, scaled upper inequality, complete binomial
parity-word histogram, and byte identity with the saved verification. Both
modes return `PASS_SAVED_ACTUAL_STATE_BRIDGE`; the shared verifier returns
`PASS_INTEGRITY`, and a copied package mutation is rejected at the manifest
boundary. This is finite state evidence only: no Lean run, global convergence
theorem, new bound, novelty, or priority claim is made. The package index now
discovers **56** manifests: **54** correspond to top-level registry rows and
two are nested companions; **27** top-level registry rows remain in their
existing evidence classes until their inputs and checker boundaries are
migrated honestly.

## Milestone 99 — R(5,5) finite witness package

The existing corrected Exoo(42) Ramsey witness now has a portable
`mathcase-package-v1` contract. Its package-local checker rechecks all 57
source/chunk/composition hashes named by `evidence/public-evidence.json`,
validates the saved warm-cache composition receipt, and independently decodes
the corrected standard graph6 file against all 42 Lean adjacency rows. It
exhaustively checks all **850,668** five-vertex subsets and finds zero
monochromatic K5s; changing a graph6 byte is rejected. Normal and optimized
Python runs agree, and shared hash-only/opt-in package verification returns
`PASS_INTEGRITY`/`PASS`. This is the known finite lower bound `R(5,5) >= 43`,
not a new construction, exact Ramsey-number result, fresh Lean/Mathlib build,
M4 promotion, independent mathematical review, or signature. The package index
now discovers **57** manifests: **56** correspond to top-level registry rows
and one is a nested companion; **25** top-level registry rows remain in their
existing evidence classes until their inputs and checker boundaries are
migrated honestly.

## Milestone 100 — 23/14 residue-aware finite screen package

The existing 23/14 Collatz record now has a portable `mathcase-package-v1`
contract. Its package-local checker validates all 25 entries in the source
`SHA256SUMS.txt`, reruns the independent Python split-word and C++17
direct-mask implementations, and requires agreement on all **7,507,638**
parity masks with at most 14 odd bits. It rechecks all 15 minimum-margin rows,
the worst-mask trajectory/coefficient/residue controls, the damaged zero-margin
control, and the altered-residue control; normal and optimized checker output
is byte-identical. The failed coefficient-only compression remains recorded,
as do the Lean 16,384-mask prefix and the two earlier failed prototypes. This
is finite computational evidence for the existing bounded result: the full
screen is not Lean-checked, the residue-to-parity bridge is not a separate
Lean theorem in this package, and no global convergence, novelty or priority
claim is made. A copied package mutation is rejected by the manifest. The
package index now discovers **58** manifests: **57** correspond to top-level
registry rows and one is a nested companion; **24** top-level registry rows
remain in their existing evidence classes until their inputs and checker
boundaries are migrated honestly.

## Milestone 101 — 64-row Collatz envelope frontier package

The finite 64-row parity-envelope control now has a portable
`mathcase-package-v1` contract, distinct from the later 128-row frontier. Its
package-local checker validates the six source/checksum entries, reruns the
independent verifier in normal and optimized Python in a temporary directory,
and requires byte identity with the saved verification for all **64** rows,
threshold boundaries and the 90%, 95% and 98% density milestones. The saved
damaged boundary/count controls remain rejected, and a copied package README
mutation is rejected by the manifest. This is exact finite envelope arithmetic
only: it does not replace the 23/14 Lean result, run Lean, establish global
Collatz convergence, or make a novelty or priority claim. The package index
now discovers **59** manifests: **58** correspond to top-level registry rows
and one is a nested companion; **23** top-level registry rows remain in their
existing evidence classes until their inputs and checker boundaries are
migrated honestly.

## Milestone 102 — visitor-board Lean packet record package

The saved visitor-board Lean demonstration now has a portable
`mathcase-package-v1` contract. The package binds the three exported board
packets and their saved Lean receipts: an accepted `(2 + 2 : Nat) = 4`
equality, an accepted negated proposition for the false `2 + 3 = 6` claim, and
the changed-target `(2 + 2 : Nat) = 5` rejection. Its package-local
standard-library checker verifies packet digests, original wording and source
bindings, exact target fingerprints, Lean 4.33.1 receipt metadata, and the
`Type mismatch` diagnostic without invoking Lean, Mathlib, a provider, or a
network. Normal and optimized checks return
`PASS_SAVED_VISITOR_LEAN_RECORD`; the shared verifier returns
`PASS_INTEGRITY`/`PASS`, and a bound packet mutation is rejected at the
manifest boundary. This is saved board evidence, not a fresh Lean build or a
claim that the English wording was formally interpreted. The package index now
discovers **60** manifests: **59** correspond to top-level registry rows and
one is a nested companion; **22** top-level registry rows remain in their
existing evidence classes until their inputs and checker boundaries are
migrated honestly.

## Milestone 103 — package-v1 metadata crosses the shared discovery path

The package verifier/index remains the only source of package-v1 file bindings;
the generated `CASE_REGISTRY.json` now carries one compact `package_contract`
projection for each of its 59 top-level manifests. It binds the exact manifest
path and SHA-256, manifest/package ID relationship, version, claim scope,
evidence class, checker command/runtime and explicit opt-in execution mode.
Historical package IDs that differ from their directory name are retained and
flagged (currently one) rather than rewritten. The Python registry validates the
projection, the Go registry reader accepts and checks it, and catalog/MCP plus
the static visitor expose a bounded form in discovery while full file bindings
remain in `mathcase-package-index-v1` and evidence cards. Package-v1 rows are
shown as `package-replay`, never as live `check_case` routes; the 23 existing
live/11 package-replay bridge split is unchanged.

Focused normal and optimized catalog/registry tests, registry and visitor
generation checks, Go tests/vet, and whitespace checks pass. This is metadata
consolidation only: no package bytes, receipts, checker outputs, or historical
IDs were rewritten, and no public push is implied.

## Milestone 104 — typed everyday front door and scoreboard baseline

The plain-text pipeline now has one conservative typed connector for exact
everyday operations: primality, gcd/lcm, factorial, combinations, percentages
and allowlisted unit conversion. Fair-coin probability questions and rational
arithmetic expressions reuse existing native connectors. Each recognized form
attaches typed inputs, a native receipt digest and a catalog replay boundary;
unknown units, symbolic calculus, broad universal claims and ambiguous wording
remain useful declines. No provider or paid call is made.

`docs/MATHCASE-SCOREBOARD.md` and `scripts/plain_question_scoreboard.py` add a
30-question deterministic baseline. The current run is 20 checked/right, 0
checked/wrong, 10 useful declines, 20/20 changed-input controls, all checked
receipts replayed, and 0 provider calls/paid credits. It now includes exact
finite-decimal equality, one factorization, one linear and one quadratic
rational equation, an exact arithmetic mean, and a symbolic circle-area
coefficient. This is measurement and front-door coverage; the remaining ten
rows stay as explicit declines until their assumptions and checkers are ready.

Focused concrete/catalog/pipeline/scoreboard tests pass; existing registry,
visitor and Go checks remain the release gates. No package or historical
receipt bytes were changed.

## Milestone 105 — separate statement meaning checks and fail-closed reuse

Typed arithmetic and probability intake now emits a separate
`mathcase-statement-check-v1` record containing the original wording, proposed
formal target, domain, assumptions, one true control and one changed false
control. Its status is `MACHINE_TYPED_MATCH_HUMAN_REVIEW_PENDING`: these
controls exercise the typed parser and checker, but do not claim English/formal
semantic equivalence. Factorization and rational-root routes now carry a typed
positive result plus a nearby changed-input result comparison while remaining
`MACHINE_TYPED_MATCH_HUMAN_REVIEW_PENDING`; a route with no safe accepted
changed-result control remains `MEANING_REVIEW_REQUIRED`. Clarifying a claim
removes stale native receipts
and marks the earlier evidence invalidated before a new target can be checked.

`reuse_checked_step` now replays a supported source receipt and binds its
original target before recording reuse. A digest-only link is explicitly
`REFERENCE_ONLY_NOT_REPLAYED`, and unknown or wrong-target links are refused.
Historical checkpoints remain readable through their compatibility path. No
historical receipt bytes or package manifests were rewritten.

## Milestone 106 — explicit provider consent boundary

The optional injected Python model router now accepts a versioned
`mathcase-provider-consent-v1` record. Before a network or paid route runs, the
record must bind the provider, disclose `prompt` among the data fields, show
the purpose and OAuth scopes, allow network transfer when applicable, and set a
hard per-call ceiling at least as high as the provider cost. Pending, tampered,
wrong-provider, missing-prompt and over-ceiling records fail closed; changing
the scope or ceiling requires a new confirmed record. The record
contains no credentials, prompts or provider responses. The public pipeline and
MCP remain provider-free; no external call or paid credit was used here.

## Milestone 107 — role-labelled AI handoffs

The plain-language continuation path now exposes four answer-free role
contracts (`proposer`, `formalizer`, `critic`, and `explainer`) and an optional
role label on each new event; old calls default to `user`. Responses report a
per-role event/checker summary, including accepted, rejected, not-run and
unknown outcomes. Native checker events bind their observed verdict and
receipt digest; broad arithmetic pre-checks remain `not_run` until a pinned
checker is actually invoked. Role metadata is deliberately outside historical
receipt hashes, so old checkpoints still reopen byte-for-byte. Invalid role
labels are refused, and no role grants provider, OAuth, network or paid-credit
authority. Focused pipeline/checkpoint/MCP tests pass; no evidence bytes were
changed.

## Milestone 108 — byte-stable public scoreboard and CI gate

The 30-question front-door baseline now has checked-in JSON and Markdown
artifacts generated with `--stable`, which omits machine-dependent wall time.
The public-tests workflow rebuilds both files on pushes, pull requests,
scheduled runs and manual dispatch, then compares their bytes with the
committed release artifacts. The baseline remains **20 checked/right, 0
checked/wrong, 10 useful declines, 20/20 changed-input controls, and 0
provider calls/paid credits**. This makes the scoreboard stranger-replayable
without pretending it is a model benchmark or an arbitrary-English prover.

## Milestone 111 — offline live-connector citation audit

The live connector catalog now has a deterministic offline citation inventory
at `reproduction/CITATION_AUDIT.json`, rebuilt and checked with
`python -I -B scripts/check_citations.py --check reproduction/CITATION_AUDIT.json`.
It covers all 11 live connector cases and currently records 11 `located`, 0
`not_found`, and 0 `reviewed_supporting` rows. A `located` row means that the
connector declared a URL or tracked local source path; the audit intentionally
does not fetch network URLs or claim title/author/quoted-passage review. The
`reviewed_supporting` state is reserved for a future pinned source-review
record, so this slice cannot be mistaken for a complete literature audit.
The command fails closed on a changed locator or source hash and is covered by
`tests/test_citation_audit.py`; no receipt bytes or provider calls are changed.

## Milestone 112 — live explanation evidence boundary

The live connector catalog now has a deterministic offline evidence-contract
audit at `reproduction/EXPLANATION_AUDIT.json`, rebuilt and checked with
`python -I -B scripts/check_explanations.py --check reproduction/EXPLANATION_AUDIT.json`.
It covers all 11 live examples and requires a non-empty scope, the connector's
`claim_class` and `check_class`, at least one declared source locator, and a
receipt which the catalog replays as `RECEIPT_VERIFIED`. The artifact records
the exact receipt schema/digest, result field, source count and scope for each
row. It does not fetch the network, parse arbitrary prose, claim English/formal
semantic equivalence, or review literature; package/archive records remain
outside this live-only audit. A changed receipt digest is rejected by the
canonical artifact check and covered by `tests/test_explanation_audit.py`.
No receipt bytes or provider calls were changed.

## Milestone 113 — typed meaning controls for factorization and roots

The plain-language pipeline now gives the two result-producing number routes a
separate typed statement control when a safe nearby witness exists. `Factor
1001` records the original factor list as a positive result and checks
`1002` as a changed input whose factor list is different. `Solve x^2 - 5x + 6
= 0` records roots `2,3` and checks the nearby accepted equation with
coefficients `[1,-6,5]`, whose roots are `1,5`. The controls are labeled
`TYPED_RESULT_TRUE` and `TYPED_RESULT_FALSE`, remain
`MACHINE_TYPED_MATCH_HUMAN_REVIEW_PENDING`, and are not a claim of
English/formal semantic equivalence. If the bounded connector cannot find a
safe accepted changed-result control, the record remains
`MEANING_REVIEW_REQUIRED`. Historical receipt bytes and schemas are unchanged;
the focused pipeline and catalog tests cover the positive and changed controls.
