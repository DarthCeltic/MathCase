# MathCase public wiki

The [documentation index](README.md) separates current reference material
from frozen dated records. The unreferenced arithmetic v2 scoreboard pair is
preserved byte-for-byte under [`docs/history/`](history/).

_Updated 5 December 2026. Public status follows the [MathCase source main
branch](https://github.com/DarthCeltic/MathCase/tree/main); the hosted
connection guide describes the deployed service, and package checkers remain
explicit opt-in replays._

> MathCase is a public mathematical workbench: a visitor can state a question, inspect a checker or proof, run a bounded computation, and carry the exact evidence into a second review. The project records what was checked, what failed, and what remains unknown.

## Start here

- **Try the product:** [MathCase on GitHub Pages](https://darthceltic.github.io/mathcase/)
- **Read the cases:** [public case explorer](https://darthceltic.github.io/mathcase/cases.html)
- **Run the local reader:** `python -B scripts/start_public_case_desk.py`
- **Read the evidence map:** [research atlas](MATHCASE-RESEARCH-ATLAS-2026-12.md)
- **See practical uses:** [applications matrix](MATHCASE-APPLICATIONS-2026-12.md)
- **See the plain-question baseline:** [scoreboard](MATHCASE-SCOREBOARD.md)
- **Inspect primary sources:** [source inventory](MATHCASE-SOURCE-INVENTORY-2026-12.md)
- **Check live citations:** [offline citation audit](../reproduction/CITATION_AUDIT.json) · [audit command](../scripts/check_citations.py)
- **Read the citation review record:** [source-bound reviews](../reproduction/CITATION_REVIEWS.json)
- **Check live explanation boundaries:** [offline evidence audit](../reproduction/EXPLANATION_AUDIT.json) · [audit command](../scripts/check_explanations.py)
- **See the complete package inventory:** [machine-readable case registry](../reproduction/CASE_REGISTRY.json) · [generated registry view](CASE_REGISTRY.md)
- **Read the methods paper:** [MathCase: A Public Evidence Atlas](../paper/mathcase-research-atlas-v1/README.md) · [aiXiv:2612.00663](https://aixiv.online/abs/2612.00663)
- **Reproduce or challenge a result:** [collaboration issue #68](https://github.com/DarthCeltic/MathCase/issues/68)
- **Cite the software:** [CITATION.cff](../CITATION.cff)

## Where we are now

### Product

The current public release anchor is [source main](https://github.com/DarthCeltic/MathCase/tree/main)
and [Pages main](https://github.com/DarthCeltic/DarthCeltic.github.io/tree/main).
The source catalog lists 18 case IDs, the generated registry has 86 rows
(25 runnable, 61 documented, 0 true orphans), and the package index has 64
portable manifests (63 top-level rows plus one nested companion). The Pages
worker qualification matched all 30 source rows and all 30 visible answers;
the host remains an owner deployment boundary.

The public site offers three useful doors:

1. **Try an activity.** The six-dot Ramsey activity gives a concrete coloring task and a finite verdict.
2. **Find a case.** The explorer and saved-case reader separate examples, Lean-checked statements, finite arithmetic, and open questions.
3. **Check your own claim.** The visitor workbench exports a case packet, a named theorem target, and a receipt that binds the checked bytes.

The local Case Desk is deliberately provider-free. It reads saved public records without an API key, model call, Lean installation, or paid service. The visitor pipeline and MCP connector also accept a bounded plain-text claim locally, teach back the interpretation, and expose explicit user/AI continuation actions; they do not silently translate arbitrary English or spend paid credits. The public MCP fraction and midpoint tools, CLI/notebook wrappers, schemas, receipt checks, malformed-input controls, and registry bundle are also in the repository. The [generated case registry](CASE_REGISTRY.md) is the source of truth for what is runnable, package-local, explain-only, or orphaned. A question can be routed to a registry case with explicit `select_case`, or an unambiguous reviewed suggestion can be accepted through `accept_case`; MathCase records the selected title, scope and availability in the claim tree and portable receipt, while package-local archives remain review/replay paths rather than live checkers. The public source on main carries 34 record-driven adapters: 23 live bounded routes and 11 package-replay routes. Separately, the portable `mathcase-package-v1` index discovers sixty current manifests: 59 correspond to top-level registry rows and one is a nested companion (integer-CW homology); the other 23 registry rows remain documented in the generated registry and have not been silently promoted into that package contract. The current plain-question release adds exact geometry and ratio/rate routes; outside set 02 was 97 questions, 64 right, 0 wrong and 33 declined, and was not used to tune the routes. The visitor-board Lean packet is now a saved-record package with an accepted equality, a checked negated proposition, and an explicit changed-target rejection; its checker does not invoke Lean or a provider. The retained Ising D28 route, its algebra-only sign audit, the fixed D5 local-maximality audit, the cycle-chain certificate, the cubic six-mark census, the triangular-torus packet, the VP/VNP source audit, the square-torus DOS provenance repair, the Dahan launcher record, the Collatz parity-window atlas, the exploratory 23/14 residue-aware screen and 24/15 residue screen, the 64-row and 128-step envelope frontiers, the J=21/J=22/J=23/J=24/J=25/J=26 actual-state bridges, the coefficient-cutoff Lean record, and the weak-Schur five-color near-miss checker are finite exact replays, not unrestricted theorems. The public source release preserves these finite scope boundaries; it does not claim a global theorem or fresh hosted Lean run. The source connector documents the 1.4.0 eight-tool bundle as historical and the current 1.22.0 hosted profile as an eleven-tool surface in [hosted MCP instructions](hosted-mcp.md); older bundle and Registry records remain historical unless their exact release is named. The [hosted preview](hosted-mcp.md) is the current protocol entry point.

The [public scoreboard](MATHCASE-SCOREBOARD.md) links the local plain-question
baseline and the frozen 90-question version 1.9.0 hosted audit. The audit
adds one historical evidence package to the registry.

Current-source links on this page use the public main branches; commit hashes in
dated milestone prose are historical checkpoints and are not the active release.

The visitor stays free by default. GitHub Pages is suitable for the static reader,
Render hosts the MCP endpoint as a Starter-plan web service (see `render.yaml`), and Cloudflare Pages
is a possible static/very-light-function alternative; none of these is claimed to
provide durable account storage or long-running Lean/Z3 execution. See the
[hosting and data boundary](hosted-mcp.md#free-hosting-and-privacy-limits)
before enabling an operator deployment. Paid or OAuth-backed calls require an
explicit consent record; the default public path makes no provider call and uses
no paid credit.

The citation audit is deliberately two-level: every live connector must first
declare a locator, then a current local source, immutable GitHub blob URL, or
immutable Wikipedia revision URL with a pinned revision and retrieved-byte
digest may be marked `reviewed_supporting`. Mutable external URLs remain only
`located`. The current audit has 11 reviewed-supporting rows, 0 partially
reviewed rows and 0 not-reviewed rows: six local implementations, four
immutable GitHub locators and three immutable Wikipedia revisions. It does not
turn a code citation or catalog record into a proof or literature claim.

Every current check and replay response also exposes exactly two trust labels:
`claim_class` says whether the claim is `lean_kernel_checked` or
`bounded_computation`, while `check_class` says whether the result was
`independently_recomputed` or is a `historical_saved_receipt`. A registry entry
whose data came from outside with no receipt and nothing replayed is
`recorded_not_checked`. These fields
are shown outside the native receipt so historical bytes stay byte-for-byte
reopenable. The older `evidence_class` values remain search tags; they never
promote a saved Lean record into a fresh kernel check.

Every registry row also declares a package-native receipt-format boundary and
verification instruction. This describes historical bytes without pretending
that package-local receipts share the `mathcase-connect-v1` envelope.
The retained D28, VP/VNP, Riemann-source, cubic short-cycle, saved Lean-record and Hadamard-gate adapters additionally use the machine-readable
`reproduction/CASE_BRIDGE.json` contract for checker command, input schema,
receipt format, source/license, toolchain and claim-boundary metadata.
The local MCP also has one fixed saved proof record: `mathcase_r0b_receipt`
reads the recorded R0b gate receipt for `r0b-nat-add-assoc-v1` (its Lean
version, printed axioms and proof hash) and `mathcase_get_evidence` reads its
saved goal states. Neither tool starts Lean. It is a saved demonstration, not a
general English formalizer or proof-search service.

## Whole-system audit: the five-step loop

**Registry checkpoint (4 December 2026)**. The generated registry
tracks 82 packages (25 runnable, 57 documented, 0 true orphans), with 34
shared adapters (23 live, 11 package-replay) and 34 explicit bridge records.
The six-mark cubic census and the six-mark triangle/square cycle-chain
certificates are public, bounded package-replay evidence; neither is presented
as a general theorem or priority claim.

**Current figures (23 December 2026).** The generated registry tracks 86
packages (25 runnable, 61 documented, 0 true orphans).

The portable `mathcase-package-v1` migration is intentionally incremental. The
committed [`reproduction/PACKAGE_INDEX.json`](../reproduction/PACKAGE_INDEX.json)
is the public machine-readable artifact; from a clean checkout,
`go run ./cmd/mathcase package-index --root . --check reproduction/PACKAGE_INDEX.json`
discovers and rehashes
sixty-four current manifests (the four intake-record packages, the Paley finite graph certificate, the 2x2 matrix
worked example, the 13-of-22 Collatz Lean replay, the general and normalized
coordinate-midpoint Lean evidence packages, the bounded parity-envelope
package, the twelve-of-twenty, at-most-twelve, at-most-seventeen, and at-most-thirteen-of-twenty-one Collatz Lean replays, the R(6,6) and R(5,5) Lean witness replays, periodic width-three through
width-seven Ising checks, the repaired width-ten check, the fixed-density
Ising checks, the finite Hadamard/kissing certificates, the pinned Riemann
source audit, the 2,652-family/456-row Collatz affine Lean replay, and the
saved Anthropic `Nc.eval_one_line` record, the 23/14 monotone-envelope
arithmetic control, the standalone coefficient-cutoff Lean record and its
eight-row arithmetic replay, the triangle/square cycle-chain certificate, the
six-mark cubic archive census, the triangular-torus transfer packet, and the
VP/VNP pinned-source audit, the square-torus DOS provenance-repair package, the Dahan launcher record, the Collatz parity-window atlas, the saved 23/14 residue-aware finite screen, the saved 24/15 two-method residue screen, the 128-step envelope frontier, the J=21 actual-state bridge, the J=22 actual-state bridge, the J=23 actual-state bridge, the J=24 actual-state bridge, the J=25 actual-state bridge, the J=26 actual-state bridge, the weak-Schur five-color near-miss checker, and the 4x3 fixed-magnetization Ising counterexample). Each passes
`PASS_INTEGRITY`; executing a recorded checker remains an explicit opt-in.
The other **22** top-level registry rows are not silently promoted by this
index: they remain CASE_REGISTRY/bridge records until their current bytes and
checker boundaries are migrated deliberately. One additional package manifest
is a nested companion rather than a top-level registry row, and the new visitor
board packet is a saved-record package rather than a live backend route. That
is an integration backlog, not an orphan count: the generated registry still
reports **0 true orphans**.

Each of the 63 top-level manifests is also projected into the generated
registry as a compact package contract: exact manifest path/digest, claim and
evidence labels, checker runtime/command, and the explicit opt-in boundary.
The catalog and provider-free visitor expose that compact status for discovery;
the full input/output bindings remain in `mathcase-package-index-v1` and the
package evidence card. A package contract is a package-local replay route, not
a live `check_case` backend.

The registry is the inventory, not a promise that every directory is a live
checker. The current integration checkpoint is deliberately explicit:

| Step | Working today | Still needed to call it system-wide |
| --- | --- | --- |
| 1. Pin the question | Original wording, category, assumptions/domain, exact target, clarification status, claim tree and portable checkpoint are preserved. | A durable clarification queue and registry-backed assumptions editor for non-arithmetic questions. |
| 2. Propose | The pipeline, MCP, CLI and board expose the same bounded interpretation and case-selection path; after clarification the pipeline and provider-free board can propose up to five status-aware catalog matches without executing one. An unambiguous single suggestion can now be accepted through `accept_case`; multiple matches still require an explicit reviewed ID. A `NO_MATCH` result now explains that the claim remains open and asks for a revised assumption, target, or checker. Connector examples cover arithmetic, probability, calculus and units-aware orbital modeling. | Richer semantic matching and domain-specific disambiguation remain open; acceptance never executes a checker or turns an archive into a live route. |
| 3. Check | Lean, exact Python/C++, Z3, graph, Ising, Collatz, Dahan and Ramsey checks exist; 34 selected adapters carry results through one replay envelope (23 live and 11 package-replay). The pinned prime/√2 parent and child remain strict saved-native package-replay records that bind source bytes, revisions, compiled hashes, axioms and the removed-primality control without changing historical receipt bytes. The finite Ising D28 transition, algebra-only sign audit, fixed D5 local-maximality audit, cycle-chain certificate, cubic six-mark census, triangular-torus packet, VP/VNP source audit, square-torus DOS repair, Dahan launcher record, parity-window atlas, 23/14 residue-aware screen, 24/15 cross-method screen, 64-row and 128-step envelope frontiers, and J=21/J=22/J=23/J=24/J=25/J=26 actual-state bridges plus the standalone coefficient-cutoff Lean record, weak-Schur five-color near-miss checker, 4x3 fixed-magnetization Ising counterexample, and visitor-board Lean packet record are also available as package-replay routes with explicit claim boundaries. | The prime/√2 route remains package-replay only: fresh Lean/Mathlib compilation is still package-local, 22 top-level registry rows remain outside the sixty-manifest `mathcase-package-v1` index (one manifest is a nested companion), and no archive is presented as a live checker without an explicit adapter. |
| 4. Record | Receipts, manifests, source pins, failures, timeouts, claim trees, exported checkpoints and changed-input controls are present. | A hosted durable cross-device case store and a real second-device walkthrough. |
| 5. Explain and reuse | Saved cases, activities, Explore, evidence cards, teaching copy, board import and checked-step reuse work for the flagship surfaces. | A short explanation card, changed-input action and exact replay link for every retained package. |

### Inventory numbers, not impressions

- **86** reproduction packages are tracked: **25 runnable**, **61 documented**;
  **0 true zero-reference orphans**. The four former omissions have explicit
  package-local dispositions.
- **34** shared replay adapters exist: **23 runnable/live** and **11
  documented/package-replay**. The registry has **0 runnable packages
  outside that live/shared bridge**, **41 package-replay packages outside it**,
  **4 intake packages outside it** (statements and bounds from outside
  collections; three have some parts checked here and the bounds package has
  none; not a formal or Lean check), and **7
  explain-only entries**.
- The registry has **50 cataloged**, **54 indexed**, and **25 runner-wired**
  entries. Every package has a README or equivalent except one
  (`m20-public-source-replay-v1`, which has `ORIGINAL_REPLAY.md`).
- Exact-byte grouping finds **85 duplicate hash groups**, **756 participating
  files**, and **671 extras**. These are preserved evidence, logs, manifests,
  toolchains and copied inputs—not a deletion list.
- The current bridge metadata has a default command for **16** package entries;
  the rest point readers to package-local README instructions. **74** entries
  expose native receipt pointers; **12** do not. Those twelve now expose explicit
  retained evidence pointers in the machine-readable registry (audit outputs,
  atlases, inventories, source checks, formulas, or search records), so the
  audited count is **12 receiptless-with-evidence / 0 receiptless-without-evidence**.
  These are adapter/documentation boundaries, not evidence that the underlying
  work is absent.

MathCase therefore has the five stages for selected cases, not a general
English-to-theorem engine or “all normal math.” Unsupported questions stop at
clarification; finite misses, timeouts and open claims remain open. The next
work is consolidation: adapters, replay links, explanation cards, durable
resume and acceptance measurement—not another pile of independent cases.

## Coverage of recent AI-lab mathematics results

A supplied **1 December 2026** field guide summarizes recent mathematics results from several AI labs.
MathCase can be useful around such claims, but it should not imply that it has independently
reproduced the labs' headline results:

| Topic | What MathCase can do now | What it cannot honestly claim |
| --- | --- | --- |
| Navier–Stokes, matrix-exponent and synthetic-data claims | Preserve a source-backed question, classify it, and route a finite or formal artifact when one is supplied. | No Navier–Stokes, matrix-exponent or synthetic-data result is implemented as a MathCase checker. |
| Riemann hypothesis Lean record, and what it records about the generalized hypothesis | Run the pinned Riemann source/statement audit and preserve the Lean-record context. | No proof replay or human validation; a Lean/source audit is not peer review or Clay acceptance. |
| Fermat's Last Theorem formalization | Replay the small pinned `Nc.eval_one_line` Lean target and its changed-target rejection. | No 13-million-line FLT formalization replay; no claim that the upstream redo is available or independently rebuilt. |
| Lab proof-search systems and their papers | Reuse the same graph, Lean, receipt and changed-input infrastructure for a supplied public artifact. | No AlphaProof Nexus/AlphaProof Code run, cost claim, or independent reproduction of the named papers. |
| Formal-math benchmarks | Explain the formal-math benchmark question and accept a pinned finite artifact through the registry when one exists. | No ATLAS, AutoformBot, h1, PutnamBench or IMO benchmark is currently wired as a MathCase checker. |

In other words, the field guide gives MathCase **reusable verification patterns**, not
completed integrations. The nearest public capabilities are exact finite
computation, pinned Lean/source replay, graph certificates, receipt tamper
rejection, and evidence cards. Each new lab result still needs its own public
input, checker, source/license review, changed-input control and claim-boundary
entry before it becomes a live case. This matrix is a routing aid, not a
literature or priority survey.
The board also accepts a full connector envelope or native receipt from that same MCP/CLI path and stores it in the exported case packet with its original receipt digest and imported-file digest. It labels the result as shared evidence and says that the static board did not recompute it; the matching replay command remains the authority. A mismatched selected case is refused rather than silently attaching the result to another question.

### How a visitor starts a problem

Open the [visitor board](https://darthceltic.github.io/mathcase/visitor/), type the question in **Put the problem in your words**, and pause for about 1.4 seconds—or press **Ctrl+Enter** or select **Start the local pipeline**. MathCase keeps the original sentence, assigns a routing category, explains the next checks, and either proposes a small exact arithmetic target or opens a review card with the missing assumptions. The answer, subject, assumptions, and candidate are shown beside the working board, so the visitor can inspect the Lean candidate, add a result, report a bug, ask for an explanation, or revise the question. Nothing is sent to a provider and no paid credit is consumed. General English is deliberately not silently “corrected”: the user and a connected AI can refine the exact proposition before a pinned Lean checker is allowed to produce a proof receipt.

The local integration spine also offers a bounded share link after a pipeline
starts. It carries the original wording, selected route, short continuation
history and (when available) the pipeline receipt digest into a fresh tab. Full
diagnostics and imported receipt bytes remain in the exported case/native
receipt; reopening the link never runs a checker.

### Latest public release state

| Surface | Verified revision | What is live |
| --- | --- | --- |
| MathCase source | [public main](https://github.com/DarthCeltic/MathCase/tree/main) | Public source now carries phrase-aware registry discovery, typed plain-question routing, the 23/30 provider-free scoreboard, separate typed meaning controls for factor and root results, honest package evidence cards, registry-bound pipeline selection, static registry search, connector request preparation, flagship routing, portable checkpoints, reviewed catalog acceptance, shared catalog-result import, bounded portable evidence summaries, 34 record-driven replay adapters (23 live, 11 package-replay), strict saved-receipt verification for prime/√2, finite Ising D28/sign-audit and fixed-D5 routes, record-driven VP/VNP/Riemann/cubic/saved-Lean/Hadamard audits, archive evidence cards, opt-in tenant-scoped persistence, root-README package coverage, the committed deterministic `reproduction/PACKAGE_INDEX.json` checked on both CI runners, and the source-bound citation review record. The portable `mathcase-package-v1` contract is deliberately incremental: sixty-four current manifests are indexed and verified; 63 correspond to top-level registry rows, one is a nested companion, and 23 top-level registry rows remain documented until their inputs and checker boundaries are migrated honestly. |
| MathCase Pages | [public main](https://github.com/DarthCeltic/DarthCeltic.github.io/tree/main) | Verified web-worker engine, compact board, smaller hero, calmer home metadata, evidence discovery links, hidden support link, Add MathCase to your chat guidance, and count-check wording |
| Case registry | [Generated JSON](../reproduction/CASE_REGISTRY.json) · [human view](CASE_REGISTRY.md) · [Go validator](../cmd/mathcase/reproduction_registry.go) | 86 packages: 25 runnable, 61 documented, 0 true orphans; four former orphans have explicit package-local dispositions, and the Go/Python readers share the same generated inventory |
| MCP surface | [Current hosted instructions](hosted-mcp.md) | Source and hosted 1.22.0: eleven MCP tools and eighteen catalog entries; prior bundle/Registry records are historical where explicitly labeled |

These are release anchors, not a claim that every open research question is solved. Each mathematical item below keeps its own evidence class and review gate.

### Evidence discipline

Every public result belongs to one of these classes:

| Class | Meaning | What it does **not** mean |
| --- | --- | --- |
| Lean/formal check | A pinned theorem target compiled and its axiom/dependency surface was recorded | That the English summary is automatically faithful |
| Exact finite computation | A stated finite input set was enumerated or transferred exactly, with hashes and controls | A theorem about all sizes, all integers, or a limiting model |
| Source replay | MathCase reproduced a published criterion or table and identified the source | Independent proof, novelty, or priority |
| Proof candidate | A written argument plus exact checks exists and is ready for specialist attack | Accepted mathematics or a priority claim |
| Exploratory search | A bounded search returned a witness, miss, or `UNKNOWN` with its cap | Impossibility, optimality, or a global nonexistence result |
| Product/protocol check | A board, CLI, notebook, MCP tool, or receipt round-trip works | Mathematical correctness beyond the checked input and schema |

The public cards and tool responses also carry two non-search labels. `claim_class`
is either `lean_kernel_checked` (an explicit pinned Lean executable was run for
the target) or `bounded_computation` (finite arithmetic, a source audit, or a
saved record without that fresh kernel run). `check_class` is either
`independently_recomputed` (the declared checker reran its finite inputs) or
`historical_saved_receipt` (the bytes and provenance were reopened without
claiming a new computation), or `recorded_not_checked` (data carried from
outside, with no receipt and nothing replayed). The older `evidence_class` values remain search
tags; a `lean/formal-check` tag alone never upgrades a saved record into a Lean
kernel check.

A meaningful package includes a pinned source revision, exact inputs, a receipt or manifest, a negative control when one is available, and a claim boundary. A failed setup, timeout, malformed input, or unsupported host is preserved as such rather than silently converted into a pass.

The public source inventory is a focused, dated sweep of primary sources and
official data/software pages, not a claim that every paper ever written has
been exhaustively searched. Each comparison states what was actually read,
what was reproduced, the reuse terms, and what remains a priority question.
The current review also checked the [official MCP specification](https://modelcontextprotocol.io/specification/2025-11-25)
(JSON-RPC, tools, resources, consent, and tool-safety boundaries),
Kirkpatrick--Corneil's [forest-embedding theorem for regular graphs of large
girth](https://www.sciencedirect.com/science/article/pii/0095895681900903),
and the [fixed-density Ising paper](https://aixiv.online/abs/2611.03408).
Those sources provide protocol rules or mathematical context; they do not by
themselves establish MathCase priority. A literal all-papers search is not
claimed.

For exact environment anchors, the current Lean checks use core commit
`819816b2e0a3bf405af45ae5c7af2491d8f5bee6`, Mathlib revision
`0df444a360eaa60ab8c11dca51a86af692955474`, and image digest
`sha256:ec3377f34aaf0b83502e6755d5403ca36382adb99e4c7ab1470d42a1ac5abdc7`.
The public repository carries source and replay instructions; it does not
pretend that a compiled image or package cache is bundled in Git.

## What MathCase has

### Public product and evidence plumbing

- A browser Case Desk and visitor workbench with saved public examples.
- Public case catalog and reproduction index.
- Lean 4.33.1 checks with named targets and printed axiom reports.
- Python and C++ finite checkers with normal and optimized-mode replays.
- SHA-256 manifests, immutable source pins, damaged-input controls, and clean-clone instructions.
- Fraction and midpoint MCP tools with strict raw-wire validation, CLI/notebook paths, and registry metadata.
- A public research atlas, applications matrix, source inventory, and independent-review checklist.

### Mathematical and computational packages

The repository contains many more packages than can be summarized in one page. The [generated case registry](../reproduction/CASE_REGISTRY.json), [reproduction index](../reproduction/README.md), [case catalog](../reproduction/CASE_CATALOG.md), and [research frontier index](../research/frontier-2026-11/README.md) are the authoritative inventory. The registry is the integration baseline; the older catalog/index files remain human-curated context and are intentionally compared by the audit.

#### Ising and finite statistical mechanics

- **Fixed-density square tori:** a focused paper and executable finite count checks show a half-filled boundary-count log-concavity failure on even square tori with both sides at least six. This is an Ising result/count check, not a Lean proof. The exact classification, prior-art comparison, proof review, and priority remain separate questions.
- **Triangular fixed-height tori:** pinned transfer/replay packages cover fixed heights and state their sufficient circumference ranges. The narrow-width and all-height arguments are proof candidates pending specialist review.
- **Square/triangular transfer fixtures:** small exact rows and independent implementations make useful regression inputs for transfer matrices, density-of-states code, and adversarial log-concavity tests.
- **Historical comparison:** selected published energy/magnetization tables are linked and compared without copying third-party archives.
- **Published table comparison:** the [square-grid comparison package](../reproduction/ising-square-grid-data-comparison-v1/README.md) reports an exact 4×4 all-energy match (33 bins) and a bounded 8×8 low-energy match (13 bins), keeping all-spin tables distinct from fixed-magnetization counts and crediting the original archive.

Real-world use: regression tests for statistical-physics software, finite-size density-of-states benchmarks, and deliberate counterexamples to over-broad finite log-concavity assumptions. These are finite-lattice artifacts, not thermodynamic-limit claims.

#### Graphs, cycles, and induced-edge statistics

- Four-cycle formulas relate early fixed-cardinality induced-edge rows to short-cycle data in regular triangle-free graphs.
- A connected 64-vertex cubic witness has eleven squares and passes every fixed-size row in the published all-slices check.
- A degree-four construction supplies a finite sharpness/control example at order 1,268.
- The public packages include direct edge accounting, graph hashes, and altered-histogram rejection.
- The [C7 root-0 degree-eight package](../research/frontier/c7-rooted-degree8-v1/README.md) is a bounded exact search over connected deleted unions of at most eight base words, with eight outsiders and an exact degree-eight mask: 334,029 unions and 17 anchored pools, no gain. It is not a global 368-word impossibility result.

Real-world use: motif counters, graph generators, regular-network samplers, and local-structure-sensitive regression tests. No finite witness is presented as a classification of all regular graphs.

#### Collatz and formal theorem engineering

- The public 23/14 and 13/22 packages are bounded, parity-conditioned first-drop statements with Lean and arithmetic routes.
- The M20 and related bridge packages bind finite residue or progression data to their recorded endpoints.
- The envelope/frontier audits and parity bridges are finite controls; they do not prove convergence or a universal descent theorem.
- The public clone replay records compiler/toolchain assumptions and distinguishes source replay from an independent stranger run.

Real-world use: proof-assistant build tests, theorem-target/English-statement audits, axiom-surface checks, and reproducible benchmark design.

#### Number theory and certificate filters

- The Dahan Theorem 3.9 package now has a public million-row release asset and an exact-sieve checker.
- Weak Schur and coloring packages preserve finite near-misses and altered-input controls.
- Hadamard, spherical, and antipodal packages check restricted arithmetic/LP gates.
- Egyptian-fraction packages provide exact filters for stated finite criteria.

Real-world use: cheap exact filters before expensive searches, certificate regression, and transparent separation of a published criterion from a new theorem. None of these packages is a global proof merely because a finite receipt passes.

#### AI-assisted mathematics and interfaces

- The MCP tools expose bounded fraction/midpoint checks plus the generic catalog, which now includes exact probability, polynomial-derivative, and units-aware orbital examples with schemas, receipts, and fail-closed invalid-input handling.
- CLI and notebook examples exercise the same arithmetic outside a model chat.
- The registry bundle and local Docker/loopback tests verify packaging; HTTPS hosting and external client acceptance remain separate until actually observed.
- The Case Desk makes the question, working math, result, and evidence visible in one flow.

Real-world use: model-neutral tool evaluation, receipt-aware agent workflows, education, and reproducibility training.

#### Plain-text pipeline (new)

The visitor workbench and MCP connector now share a deliberately conservative
plain-text pipeline. A user can write a sentence, choose **Start MathCase
pipeline**, and receive a teaching explanation, a proposed exact target, and a
Lean source candidate when the sentence is unambiguously small arithmetic. The
browser path stays local; it does not send the sentence to a provider. The MCP
tools `mathcase_start_pipeline`, `mathcase_continue_pipeline`, and
`mathcase_pipeline_status` expose the same model-neutral flow to any compatible
AI client.

Every response also carries a problem category (arithmetic, number theory,
geometry, probability, calculus, discrete mathematics, or an unmatched
question needing clarification),
a six-step breakdown, and bounded AI guidance: preserve the user's wording and
assumptions, ask clarifying questions, explain results, and never invent a
formal proposition or claim a proof without a receipt.

The categories are routing labels, not automatic theorem classifications. The
catalog now has one deliberately narrow exact/model-backed example for the
three former gap categories; its connector-only status is visible in the
evidence response and does not change the 79-package reproduction registry:

| Category | First questions the pipeline teaches | Useful first check |
| --- | --- | --- |
| Arithmetic | What numbers, operations, and equality are intended? | Exact integer evaluation; then a pinned Lean target |
| Number theory | Which divisibility, primality, or modular assumptions are in scope? | Define the domain and test a small counterexample |
| Geometry | Which points, lengths, angles, and diagram conventions are fixed? | State coordinates or a construction before proving |
| Probability | What is the sample space, event, and probability model? | Enumerate a finite model or write the exact random variable |
| Calculus | What is the domain, regularity assumption, and quantified limit statement? | Check hypotheses and a symbolic/local example |
| Discrete mathematics | What are the vertices, edges, colors, or finite constraints? | Build a finite instance and preserve the exact constraints |
| Needs clarification | Which mathematical kind, inputs, and exact result are still missing? | Ask a clarifying question; do not invent a theorem |

The new examples are `finite-binomial-probability`,
`polynomial-derivative`, and `orbital-escape-speed-squared`. Each preserves
the input, states assumptions/domain, returns an exact receipt, and rejects a
changed input or receipt. The probability case is an exact fair Bernoulli
calculation; the calculus case evaluates a finite polynomial derivative over
rational numbers; the orbital case computes `v^2 = 2 mu/r` under a stated
two-body SI model. None claims a general solver, an empirical law, or a
measured-world prediction.

Each iteration keeps the original sentence, category, assumptions, proposed
target, result, explanation request, and debugging note together. A compatible
AI may help with questions or a candidate formalization, but the local pipeline
does not call a model, send text to a provider, or spend credits.

The pipeline records an event log so a user can attach a result, report a
debugging issue, request an explanation, clarify the meaning/domain/assumptions,
or revise the claim and continue. The visitor board exposes that clarification
step in a compact disclosure; its optional exact target is still labeled a
proposal. A receipt binds the claim, iteration, formalization status, and
candidate source, with the clarification digest included when one is recorded.
Each new event may also carry a producer role (`user`, `proposer`, `formalizer`,
`critic`, or `explainer`). The response publishes the role prompts and a
per-role checker summary; these labels are audit metadata, never proof
authority, and they do not alter historical receipt bytes or unlock providers.
The default session store is intentionally bounded and in-memory; export the
returned JSON when durable evidence is needed. A self-hosted operator may opt
into `MATHCASE_PIPELINE_STORE=/private/path` for a small file-backed current
checkpoint per pipeline ID. It uses the same hash-checked checkpoint packet,
survives a process restart, and rejects corrupt, oversized, symlinked, or
non-replayable records. It is not an account database, tenant boundary,
backup, or public multi-tenant store; the portable checkpoint remains the
cross-device interchange. No provider calls or paid credits are used.
General English is never silently converted into Lean: unsupported or
ambiguous wording is labeled `NEEDS_FORMALIZATION_REVIEW` with questions that
teach the next step. A generated source becomes a proof only after the pinned
Lean checker produces its own receipt.

The current plain-question scoreboard is a deterministic local baseline:
**23 checked/right, 0 checked/wrong, 7 useful declines, 23/23 changed-input
controls, and 0 provider calls or paid credits**. Typed arithmetic and
probability responses carry a separate `mathcase-statement-check-v1` record
with the original words, proposed formal target, domain, assumptions, one true
control and one changed false control. Its status is
`MACHINE_TYPED_MATCH_HUMAN_REVIEW_PENDING`; this is a parser/checker control,
not a proof of English/formal semantic equivalence. Factorization and
rational-root routes now also carry a typed positive result plus a nearby
changed-input result comparison; they remain human-review pending and do not
claim that the English sentence and formal target are semantically equivalent.
If no safe nearby accepted result exists, the route stays
`MEANING_REVIEW_REQUIRED`. Changing a clarification clears stale native
receipts and marks earlier evidence invalidated. Full receipt reuse is equally
fail-closed: the source receipt is replayed and target-bound before
`REUSED_CHECKED_RECEIPT`; a digest-only link is
`REFERENCE_ONLY_NOT_REPLAYED`, and unknown or wrong-target links are refused.
See the [scoreboard](MATHCASE-SCOREBOARD.md) and
[stable JSON report](scoreboard-20261206.json), rebuilt and byte-compared by
the public-tests workflow, and the
[pipeline contract](mathcase-mcp-pipeline.md) for the shortest reproducible
description.

Optional provider routing is a separate, explicit opt-in. Its
`mathcase-provider-consent-v1` record shows the provider, purpose, data fields,
OAuth scopes and hard per-call ceiling before dispatch; it never stores tokens,
keys, prompts or provider responses. Pending, tampered, wrong-provider or
over-ceiling consent is refused; changing the scope or ceiling requires a new
confirmed record. The public pipeline remains provider-free.

The copy-pasteable `python -I -B scripts/create_provider_consent.py` command
now makes that disclosure easy to review before a user grants it. It writes
only a secret-free record and makes no network or paid call. The Pages
candidate `3492b92` adds a matching local form with JSON download,
secret-looking-field refusal, free-hosting limits and a link to the current
scoreboard. This is a consent preview, not an OAuth login or provider
dispatcher; durable accounts, cross-device storage and paid execution remain
separate owner-controlled choices.

For a process-independent handoff, the same checkpoint can be saved and
reopened by the provider-free CLI:

```sh
python -B -m mathcase.connect.pipeline_cli start "What is 2+3?" --output case.json
python -B -m mathcase.connect.pipeline_cli continue accept_formalization --checkpoint-file case.json --output next.json
python -B -m mathcase.connect.pipeline_cli status --checkpoint-file next.json
```

The file is hashed and replayed on load, so a changed claim or title is
refused. This is portable evidence exchange. The optional self-hosted store
survives an operator restart, but authenticated durable accounts and a public
second-device service remain open integration gates.

## What is verified versus still open

### Verified public strengths

- Public source pins and clean-clone replays exist for the main released packages.
- Authentic and damaged receipts are tested for representative cases.
- Finite arithmetic, graph, Ising, coloring, geometry, and formal-methods examples have explicit scope labels.
- The registry package, MCP schemas, and local protocol checks are public.
- Primary-source links and rights/handling notes are collected in the [source inventory](MATHCASE-SOURCE-INVENTORY-2026-12.md).
- The methods paper is public on aiXiv with repository, PDF, source, and manifest links.

### Open gates

- Independent human mathematical review of the new Ising and graph arguments.
- Independent outside replay of more than the already reported cases.
- Priority/novelty review against the full relevant literature.
- An unaided walkthrough of the hosted MCP connection in a fresh IDE session.
- Measurements of latency, memory, user error, and scientific or classroom impact.
- More public-safe coverage of everyday mathematics beyond the current worked examples.
- Better separation of “source replay,” “finite computation,” “proof candidate,” and “new theorem” in every future package.

An outside replay should identify the person or group, the input version, and which check they ran.

## How to reproduce something

### Smallest useful route

Use the fixed-density Ising package linked from [issue #68](https://github.com/DarthCeltic/MathCase/issues/68). From the repository root:

```sh
python -I -B reproduction/ising-fixed-density-log-concavity-v1/verify.py --verify reproduction/ising-fixed-density-log-concavity-v1/receipt.json
python -I -B -O reproduction/ising-fixed-density-log-concavity-v1/verify.py --verify reproduction/ising-fixed-density-log-concavity-v1/receipt.json
```

Expected output is `PASS_EXACT_FINITE_CHECKS`. Change one saved 8-by-8 `B10` count from 2048 to 2049 and the checker should exit nonzero with an exact recomputation mismatch.

### Public proof/replay route

The triangular fixed-height package has a self-contained replay from the repository root:

```sh
python -I -B reproduction/ising-triangular-fixed-height-v1/replay.py
```

The expected status is `PASS_FIXED_HEIGHT_PUBLIC_REPLAY`; its one-count mutation must fail. Challenge the uniform-run classification, cross-seam diagonal accounting, labeled-board multiplicity, and stated cutoff.

### Local product route

From a clean checkout:

```sh
python -B scripts/start_public_case_desk.py
```

Then open `http://127.0.0.1:55135/ui/prototype/index.html`. No provider key or paid call is required for the saved public cases.

### Broader review route

Use the [independent-review checklist](../reproduction/INDEPENDENT_REVIEW_CHECKLIST.md). It names the commands, controls, hashes, and claim boundaries for the main public cases. The full [research atlas](MATHCASE-RESEARCH-ATLAS-2026-12.md) explains why each result is classified as it is.

## How to contribute

Start with one bounded task rather than “review everything”:

1. Reproduce a small package from an immutable commit.
2. Save stdout, stderr, exit code, platform, tool version, and receipt digest.
3. Change one input or receipt field and confirm fail-closed behavior.
4. Compare the statement with its cited primary source.
5. Report a pass, discrepancy, counterexample, or setup limitation on [issue #68](https://github.com/DarthCeltic/MathCase/issues/68).

A useful report names the exact command and bytes. A useful mathematical review attacks a lemma, counts a boundary case independently, or identifies a prior theorem. Contributions can be credited by name with permission.

## Roadmap

### Now: make independent checking easy

- Keep every public package runnable from a clean checkout.
- Prefer a small first replay and a real negative control that a reader can run independently.
- Improve the public source inventory and link each mathematical claim to its primary literature.
- Collect independent human reports on the fixed-density Ising, triangular Ising, graph, and Dahan packages.
- Keep the aiXiv methods paper and focused mathematical papers distinct.

### Next: turn artifacts into useful benchmarks

- Add measured runtime, memory, and portability data for representative packages.
- Publish compact benchmark fixtures for transfer matrices, graph motif counters, Lean theorem-target audits, and receipt-aware agent tools.
- Expand everyday math coverage: exact arithmetic/algebra first, then geometry/trigonometry, calculus, discrete math, and probability.
- Add a small number of public-safe examples with explicit assumptions, changed-condition controls, and downloadable checks.
- Record a cold-start walkthrough in a fresh IDE session using the [public hosted endpoint](hosted-mcp.md).

### Later: research, not just infrastructure

- Subject the Ising and graph proof candidates to specialist review before making priority language stronger.
- Pursue new fixed-density results only when they change the mathematical picture, not merely the width cap.
- Compare additional lattices and graph families using independent implementations and exact source attribution.
- Build a reproducible classroom or lab study measuring whether receipts and claim labels improve review quality.
- Track accepted, rejected, and unresolved claims in a dated changelog so the public history remains legible.

## Status vocabulary

Use these words literally:

- **Checked:** a specified checker accepted the specified bytes.
- **Replayed:** a published source or result was run again.
- **Exact finite:** all inputs in a stated finite set were covered.
- **Bounded miss:** a search cap ended without a witness.
- **Unknown:** the evidence does not decide the broader question.
- **Proof candidate:** a written argument is available for review.
- **Open:** independent proof, priority, deployment, or adoption has not yet closed.
- **Not claimed:** MathCase is deliberately not asserting the stronger theorem.

## Public licenses and attribution

MathCase source is Apache-2.0 where marked; the website and public explanatory materials retain their stated Creative Commons terms. Third-party papers, tables, archives, and code remain under their own terms. MathCase links to primary sources and records reuse restrictions rather than silently mirroring material. See [NOTICE](../NOTICE), [SOURCE_NOTICE.md](../SOURCE_NOTICE.md), and the [source inventory](MATHCASE-SOURCE-INVENTORY-2026-12.md).

## Changelog

- **2026-12-01:** Public wiki page assembled from the atlas, applications matrix, source inventory, reproduction index, public package READMEs, and published paper. Native GitHub Wiki is not enabled; this page is the versioned substitute.
- **2026-12-01:** The no-credit plain-text pipeline reached MathCase main and the active MCP Registry release: local arithmetic candidates, problem categories, six-step teaching breakdowns, user result/debug/explanation events, and explicit no-provider/no-paid-credit boundaries are now public. General English remains a review stage until an exact target is proposed and checked.
- **2026-12-03:** The registry-backed visitor case picker now carries and displays each route's declared receipt contract and verification instruction. Live connectors, package replays, and explanation-only entries remain visibly distinct; the board still never executes a checker implicitly.
- **2026-12-03:** A fresh-browser-tab walkthrough reconstructed a shared plain-language claim, exact target, category, teaching state, and digest, then displayed the selected connector's receipt contract and changed-input boundary. Hosted durable storage and true second-device acceptance remain open.
- **2026-12-03:** Self-hosted operators can opt into an atomic file-backed pipeline checkpoint store with `MATHCASE_PIPELINE_STORE`, plus bearer-authenticated tenant namespaces; the default public service remains stateless and portable-checkpoint based. A hosted account service and public second-device walkthrough remain open.
- **2026-12-03:** The registry audit resolved the apparent receipt gap: all **8** entries without native receipt pointers now bind explicit retained evidence files, leaving **0** receiptless-without-evidence entries and no change to the **0** true-orphan count. Native receipt bytes and the **73** duplicate hash groups remain preserved.
- **2026-12-03:** The visitor board now renders retained evidence paths for package-replay entries in a collapsed card section beside the README, replay command, receipt contract, and changed-input boundary. It remains explicit that the static board does not execute archive checkers.
- **2026-12-03:** Private self-hosted operators can opt into bearer-authenticated tenant namespaces for durable pipeline IDs. Each tenant is isolated below a hashed store directory; the public credential-free preview remains stateless and portable-checkpoint based. A real two-tenant restart/recovery test passes in normal and optimized modes; hosted account storage and second-device acceptance remain open.
- **2026-12-03:** The final package directory without a root README (`m20-public-source-replay-v1`) now has a concise pointer to its hash-bound replay instructions. The registry remains at **79 packages / 0 true orphans**, with **39 package-replay** and **10 explain-only** entries; the M20 source replay is still documented evidence, not a live checker.
- **2026-12-03:** The self-hosted HTTP image now copies the complete connector dependency set and initializes its private file-backed store for the UID-1000 service user. A clean named-volume container replay passed health, tenant auth, alpha recovery after restart, beta isolation, and the no-checkpoint beta control. This is private deployment evidence; public Render remains credential-free/stateless and hosted account storage is still open.
- **2026-12-03:** The private HTTP image now also bundles the generated 79-entry case registry and keeps discovery rows compact enough for the MCP response limit; full pointers remain behind evidence lookup. The loopback verifier replays all eight live catalog cases, including probability, calculus, and orbital checks, with changed-input controls and the unauthenticated diagnostics gate. This is local image evidence only; public Render remains unchanged.
- **2026-12-03:** The prime/√2 source package now travels through the shared registered-replay envelope as a saved-native, package-replay route. It revalidates the pinned source bytes, dependency revisions, compiled hashes, axioms, and rejected-primality control without claiming a fresh Mathlib compile. The adapter is explicit about remaining package-local compilation and passes authentic plus changed-envelope controls.
- **2026-12-03:** Replay discovery now requires a registry row to be `runnable` before it can say `live`. Documented flagship records remain visibly `package-replay`; the pre-D28 bridge was **24 live / 6 package-replay**, with a regression covering every documented entry.
- **2026-12-03:** The finite `ising-d28-transition-v1` receipt now has a shared package-replay adapter. Its Linux image and Windows host replay use normalized LF envelopes and reject changed receipts; the current bridge is **24 live / 7 package-replay**. This remains a finite D28 sign-transition check, not an all-width theorem.
- **2026-12-03:** The retained algebra-only `ising-d28-sign-audit-v1` now also travels through the shared package-replay envelope. Its native normal/optimized controls pass and its deliberately damaged formula is rejected; the current bridge is **24 live / 8 package-replay**.
- **2026-12-03:** The existing `ising-first-cycle-cubic-archive-v1` research package now travels through the same record-driven bridge. Its native finite receipt is unchanged; the registered replay passes and a rehashed changed-output envelope is rejected. The package remains a finite Markström-archive/source-replay result, not a live archive service or unrestricted graph theorem.
- **2026-12-03:** The saved `anthropic-nc-eval-one-line-v1` Lean record now travels through the same record-driven bridge. Its accepted target, changed-target rejection, source revision, and recorded toolchain remain package evidence; no fresh Mathlib build or broader formalization claim is implied.
- **2026-12-03:** The flagship `matrix-exponent-2x2-v1` now loads its command, receipt contract, source citation, and bounded claim from the machine-readable bridge record. Its ordinary-versus-Strassen example still replays through the same catalog path; a rehashed stdout alteration is rejected. This is a finite example and file-identity audit, not a matrix-exponent theorem replay.
- **2026-12-03:** The conditional `hadamard-2396-legendre-gate-v1` arithmetic gate now travels through the same record-driven bridge. Its finite verifier and damaged control remain intact; the route does not claim unrestricted Hadamard nonexistence or an order-2396 construction.
- **2026-12-03:** The existing `ramsey-r66-paley101-v1` finite certificate now travels through the machine-readable bridge. Its independent Paley/complement K6 search, receipt normalization, source citation and finite claim boundary are preserved; a rehashed output alteration is rejected. This does not claim the exact value of `R(6,6)` or a fresh Lean theorem build.
- **2026-12-03:** The existing `ramsey-r55-lean-v1` corrected graph6 witness now travels through the machine-readable bridge. The shared route checks every 5-set and compares all 42 Lean adjacency rows without compiling Lean; the finite R(5,5) witness scope and fresh-build limitation remain explicit.
- **2026-12-03:** The existing `collatz-m31-lift-v1` selection replay now travels through the machine-readable bridge. It checks the pinned 3,860-candidate membership table against the 860 selected progression families; the finite representative-family scope and separate Lean rebuild limitation remain explicit.
- **2026-12-03:** The six-mark order-28 cubic census is now a public derived-data packet and bridge route. Its NumPy checker fetches and hashes the original 251-row graph archive, recomputes all 94,561,740 six-subset pairs, and rejects a changed derived table; 32 rows have a positive cut-6 margin. The graph bytes remain at the cited upstream host, and no general theorem or priority claim is made.
- **2026-12-03:** Current local integration checkpoint: 80 packages (25 runnable, 55 documented, 0 true orphans), 33 shared adapters (24 live, 9 package-replay), 13 explicit bridge records, 8 receiptless-with-evidence entries and 0 receiptless-without-evidence. The six-mark census is intentionally package-replay rather than a top-level live action.
- **2026-12-03:** Public research release advanced to 81 packages (25 runnable, 56 documented, 0 true orphans), 34 shared adapters (24 live, 10 package-replay), and 14 explicit bridge records. The six-mark cubic census and the triangle/square cycle-chain operator packet are bounded package-replay evidence with exact source, receipt and changed-input boundaries.
- **2026-12-03:** Current local audit checkpoint `008c5aea` reports 79 packages (25 runnable, 54 documented, 0 true orphans), 32 shared adapters (24 live, 8 package-replay), 44 package-replay entries total with 36 still package-local, 10 explain-only entries, 73 duplicate hash groups across 725 files (652 extras retained), and 8 receiptless-with-evidence entries with none receiptless without evidence. Normal and optimized suites each pass 196 tests; publication remains frozen.
- **2026-12-03:** The current local release candidate regenerates the registry from 81 tracked packages: 25 runnable, 56 documented, 0 true orphans, 8 receiptless-with-evidence entries and 0 without evidence. Its exact-byte audit records 78 duplicate groups across 739 files (661 extras retained). The bounded C7 four-conflict packet and 375-row six-mark rectangle scan are now cataloged with their own receipts, changed-input controls and finite non-theorem scopes; no public push is implied by this local checkpoint.
- **2026-12-03:** The record-driven integration spine is now locally green at `e58bb447`: 34 explicit bridge records (24 live, 10 package-replay) cover all 25 runnable registry packages; the full Python suite is 190 tests with 26 dependency-gated skips in normal and optimized modes, the registered-replay suite is 44/44, and registry/index, Node visitor, Go test/vet and whitespace checks pass. This is a local release candidate pending owner review, not a claim that archives or explanation-only entries are live.
- **2026-12-03:** The cycle-chain Ising certificate now has a portable package contract. Its independent verifier recomputes direct six-mark counts for triangle and square chains, checks the saved transfer-operator formulas and normal/optimized receipt identity, and rejects a changed coefficient. The first positive margins are finite family thresholds at 29 triangles and 34 squares; no arbitrary-graph theorem or priority claim follows. The package index now discovers **39** manifests, with **42** registry rows deliberately left outside the portable contract.
- **2026-12-03:** The six-mark cubic archive census now has a portable package contract. Its NumPy checker fetches and hashes Markström's 251-row graph6 source, recomputes all 94,561,740 six-subset pairs, and rejects a changed derived-table row. The finite result has 32 positive cut-6 margins and a maximum of 14,684; the graph archive remains externally sourced and no all-cubic theorem or priority claim follows. The package index now discovers **40** manifests, with **41** registry rows deliberately left outside the portable contract.
- **2026-12-03:** The triangular-torus packet now has a portable package contract. A package-local wrapper runs the compressed-template and cyclic-transfer verifiers in normal and optimized Python and requires their parsed outputs to agree; the saved finite receipts cover the named half-filled boards and the 4x66 boundary row. A changed receipt is rejected by the manifest binding. The result remains a bounded proof candidate for the named triangular strips, not a general fixed-height theorem or thermodynamic claim. The package index now discovers **41** manifests, with **40** registry rows deliberately left outside the portable contract.
- **2026-12-03:** The VP/VNP source-audit packet now has a portable package contract. The package runs the exact 2x2 permanent/determinant example and its wrong-answer control, four offline source-audit tests, the package byte manifest in normal and optimized Python, and seven pinned upstream source/configuration checks in both modes. It records `NOT_RUN` for Lean, Comparator, nanoda, and proof-axiom validation; it does not validate the upstream theorem. The package index now discovers **42** manifests, with **39** registry rows deliberately left outside the portable contract.
- **2026-12-03:** The finite square-torus Ising DOS packet now has a portable package contract with an explicit provenance repair. Normal and optimized Python replays agree for the saved density, odd-square formula, rectangular ground-state, and wider-rectangle checks; the historical verification record remains byte-preserved with its old embedded receipt digest, while `verification-current.json` binds the current density receipt. The package checker reports `fresh_cpp_enumeration: NOT_RUN`, so this is a finite saved-record replay rather than a fresh C++ or thermodynamic claim. A copied README mutation is rejected by the package binding. The package index now discovers **43** manifests, with **38** registry rows deliberately left outside the portable contract.
- **2026-12-03:** The Dahan Theorem 3.9 launcher record now has a portable package contract. Its standard-library checker validates the pinned launcher commit, 500,000-row PASS status, independent audit status, exact saved digests and zero-spend boundary against the local `SHA256SUMS`; normal and optimized runs agree. The checker explicitly reports `producer_rerun: NOT_RUN`, so this is a saved launcher/audit record rather than a new 500,000-row generation or an Erdős–Straus proof. A copied receipt mutation is rejected by the package binding. The package index now discovers **44** manifests, with **37** registry rows deliberately left outside the portable contract.
- **2026-12-03:** The Collatz parity-window atlas now has a portable package contract. Its checker recompiles the direct C++ scanner and runs the existing independent Python 3+5 oracle over 256 residues and 24 cap pairs, while validating the saved 12+12, 8+16, and 16+8 atlas/affine-table shapes. Full curated-atlas regeneration is explicitly `NOT_RUN`; the result remains finite first-drop evidence with no global Collatz, Lean, novelty, or priority claim. A copied atlas mutation is rejected by the package binding. The package index now discovers **45** manifests, with **36** registry rows deliberately left outside the portable contract.
- **2026-12-03:** The exploratory Collatz 24/15 residue screen now has a portable package contract. Its checker replays the saved Python low/high-12-bit and direct C++17 verification outputs in normal and optimized modes, requiring byte-identical verification and preserving the zero-margin and wrong-residue controls. It records **15,505,590** accepted classes out of **2^24**; full producer regeneration and the associated Lean/M0 review remain `NOT_RUN`/unreviewed. No global Collatz, novelty, or priority claim is made. The package index now discovers **46** manifests, with **35** registry rows deliberately left outside the portable contract.
- **2026-12-03:** The Collatz envelope frontier through 128 steps now has a portable package contract. Its independent verifier recomputes all 128 threshold rows, boundary inequalities, monotonicity checks and density milestones in normal and optimized Python, with a copied receipt mutation rejected by the package binding. This is exact finite envelope arithmetic only: no Lean/M0 theorem, global convergence, novelty or priority claim. The package index now discovers **47** manifests, with **34** registry rows deliberately left outside the portable contract.
- **2026-12-03:** The J=21 actual-state Collatz bridge now has a portable package contract. Its checker replays the independent verifier in normal and optimized Python over **4,194,302** states, confirms the ordinary/accelerated bridge, scaled inequality and complete parity-word histograms, and rejects a copied receipt mutation. This is finite state evidence only; it is not a Lean attempt, global convergence theorem, new bound, novelty claim or priority claim. The package index now discovers **48** manifests, with **33** registry rows deliberately left outside the portable contract.
- **2026-12-03:** The J=22 actual-state Collatz bridge now has a portable package contract. Its checker replays the independent verifier in normal and optimized Python over **8,388,606** states, confirms the ordinary/accelerated bridge, scaled inequality and complete parity-word histograms, and rejects a copied receipt mutation. The two-mode wrapper takes roughly 211 seconds combined on the release host and uses a 300-second outer package timeout. This is finite state evidence only; it is not a Lean attempt, global convergence theorem, new bound, novelty claim or priority claim. The package index now discovers **49** manifests, with **32** registry rows deliberately left outside the portable contract.
- **2026-12-03:** The J=23 actual-state Collatz bridge now has a portable package contract. Its checker replays the independent verifier in normal and optimized Python over **16,777,214** states, confirms the ordinary/accelerated bridge, scaled inequality and complete parity-word histograms, and rejects a copied receipt mutation. The two-mode wrapper takes roughly 207 seconds combined on the release host and uses a 360-second outer package timeout. This is finite state evidence only; it is not a Lean attempt, global convergence theorem, new bound, novelty claim or priority claim. The package index now discovers **50** manifests, with **31** registry rows deliberately left outside the portable contract.
- **2026-12-03:** The J=24 actual-state Collatz bridge now has a portable package contract. Its checker replays the independent verifier in normal and optimized Python over **33,554,430** states, confirms the ordinary/accelerated bridge, scaled inequality and complete parity-word histograms, and rejects a copied receipt mutation. The two-mode wrapper takes roughly 424 seconds combined on the release host and uses a 600-second outer package timeout. This is finite state evidence only; it is not a Lean attempt, global convergence theorem, new bound, novelty claim or priority claim. The package index now discovers **51** manifests, with **30** registry rows deliberately left outside the portable contract.
- **2026-12-03:** The J=25 actual-state Collatz bridge now has a portable package contract. Its checker replays the independent verifier in normal and optimized Python over **67,108,862** states, confirms the ordinary/accelerated bridge, scaled inequality and complete parity-word histograms, and rejects a copied receipt mutation. Parallel two-mode execution takes roughly 512 seconds combined on the release host and uses a 600-second outer package timeout. This is finite state evidence only; it is not a Lean attempt, global convergence theorem, new bound, novelty claim or priority claim.
- **2026-12-03:** The Collatz coefficient-cutoff record now has a portable package contract. Its standard-library checker replays the independent eight-row integer table in normal and optimized Python, preserves the saved Lean 4.33.1 receipt and the rejected false 23/14 cutoff 678, and rejects a copied source mutation. Fresh Lean compilation is explicitly **NOT_RUN**; the package is a reusable finite inequality/proof-structure aid, not a new descent theorem, global convergence result, novelty claim or priority claim. The package index now discovers **53** manifests, with **28** registry rows deliberately left outside the portable contract.
- **2026-12-03:** The weak-Schur five-color candidate checker now has a portable package contract. It keeps an exact copy of the saved 208-color assignment and replays all **10,712** distinct-addend triples in normal and optimized Python, reproducing the single `4+8=12` color-3 conflict. The nested checker exits 1 because this is a finite near-miss; no valid 208-coloring, fresh search, or WS(5) theorem is claimed. A copied candidate or source mutation is rejected at the package boundary. The package index now discovers **54** manifests, with **27** registry rows deliberately left outside the portable contract.
- **2026-12-03:** The periodic 4x3 fixed-magnetization Ising counterexample now has a portable package contract. Its local checker recomputes all **792** five-up-spin subsets, compares the profile with an exact copied width-4 joint receipt, and reproduces `60^2 = 3,600 < 6,624 = 276*24` with positive and damaged controls. It is one finite counterexample only: no external producer rerun, Lean proof, general or thermodynamic claim, novelty or priority claim. The package index now discovers **55** manifests, with **26** registry rows deliberately left outside the portable contract.
- **2026-12-03:** The J=26 actual-state Collatz bridge now has a portable package contract. Its checker reruns the independent verifier in normal and optimized Python over **67,108,864** states, confirms the ordinary/accelerated bridge, scaled inequality and complete parity-word histogram, and requires byte-identical saved verification; the damaged receipt remains rejected. This is finite state evidence only: no Lean run, global convergence theorem, new bound, novelty or priority claim. The package index now discovers **56** manifests; 55 are top-level registry rows and one is a nested companion, leaving **26** top-level registry rows outside the portable contract.
- **2026-12-03:** The existing 23/14 Collatz result now has a portable residue-aware package contract. Its checker reruns the independent Python split-word and C++ direct-mask screen over **7,507,638** parity masks with at most 14 odd bits, confirms all 15 minimum-margin rows and both damaged/altered-residue controls, and keeps the failed coefficient-only compression and Lean-prefix limits visible. This is finite computational evidence only: the full screen is not Lean-checked, the residue-to-parity bridge is not a separate Lean theorem here, and no global convergence, novelty or priority claim is made. The package index now discovers **58** manifests; **57** are top-level registry rows and one is a nested companion, leaving **24** top-level registry rows outside the portable contract.
- **2026-12-03:** The R(5,5) finite witness now has a portable package contract. Its checker rechecks all 57 source/chunk/composition hashes named by the saved evidence projection, verifies the corrected standard graph6 encoding against all 42 Lean adjacency rows, and exhaustively checks all **850,668** five-vertex subsets with zero monochromatic K5s. A changed graph6 byte is rejected. The Lean composition remains a warm-cache saved receipt: fresh Lean/Mathlib rebuild, M4 promotion, independent mathematical review, signature and any exact Ramsey-number determination remain explicitly **NOT_RUN/NOT_MADE**.
- **2026-12-03:** The 64-row Collatz envelope frontier now has a portable package contract distinct from the 128-row frontier. Its standard-library checker recomputes all **64** rows, threshold boundaries and 90/95/98% density milestones in normal and optimized Python, requiring byte-identical saved verification; a copied README mutation is rejected. It remains exact finite envelope arithmetic rather than a replacement for the 23/14 proof, a Lean run, a global convergence theorem, a novelty claim or a priority claim. The package index now discovers **59** manifests; **58** are top-level registry rows and one is a nested companion, leaving **23** top-level registry rows outside the portable contract.
- **2026-12-04:** The no-credit plain-text front door now routes only unambiguous forms to typed, replayable connectors: exact primality, gcd/lcm, factorial, combinations, percentages, arithmetic means and circle areas represented as an exact coefficient of pi use `bounded-concrete-math`; finite-decimal/rational equalities use the exact arithmetic connector; linear/quadratic rational equations use the existing roots checker; fair-coin probability reuses its native connector. Broad claims, symbolic calculus, unknown units, missing kit-yield assumptions and ambiguous wording remain useful clarification declines. The 30-question scoreboard now reports **20 checked/right, 0 checked/wrong, 10 useful declines, 20/20 changed-input controls, and 0 provider calls/paid credits**. The first 20/30 front-door target is met; the remaining ten remain deliberate declines until their assumptions and checkers are ready.
- **2026-12-04:** The front door now emits a separate `mathcase-statement-check-v1` record for typed arithmetic and probability: original words, formal target, domain, assumptions, one true control and one changed false control, with human review explicitly pending. Factorization and rational-root routes remain `MEANING_REVIEW_REQUIRED` until they gain a truthful expected-value false-control. Clarifying a claim clears stale native receipts, and receipt reuse now replays and target-binds the source receipt; digest-only reuse is visibly reference-only or refused. These records and controls do not rewrite historical receipt bytes.
- **2026-12-04:** Pipeline step reuse now replays a supported native or registered receipt and binds it to the receipt's original target before recording `STEP_REUSED`. A digest-only link is visibly `REFERENCE_ONLY_NOT_REPLAYED` (or refused when its source is unavailable), and never transfers an old result to a different current claim. Historical v1 checkpoints with the older digest-only action remain readable through an explicit compatibility path.
- **2026-12-04:** Optional provider routing now has a versioned consent record that discloses the provider, purpose, data fields, OAuth scopes and per-call ceiling. The router refuses pending, tampered, wrong-provider, incomplete or over-ceiling consent; changing scope or ceiling requires a new confirmed record. The public pipeline still makes no provider calls or paid-credit requests.
- **2026-12-04:** The live connector catalog now has an offline citation audit at [`reproduction/CITATION_AUDIT.json`](../reproduction/CITATION_AUDIT.json). It covers all 11 live connectors and reports 11 declared/located locators, 11 `reviewed_supporting` records, and no partial or not-reviewed rows. The audit binds each review to a local source hash or immutable retrieved source bytes; it does not claim that a citation proves more than the connector scope or that implementation code is an external theorem.
- **2026-12-04:** The live connector catalog now has a separate explanation evidence audit at [`reproduction/EXPLANATION_AUDIT.json`](../reproduction/EXPLANATION_AUDIT.json). It checks all 11 live examples for a declared scope, claim/check boundary, source locator, and a receipt replaying as `RECEIPT_VERIFIED`. It is deliberately not an English/formal semantic-equivalence or literature-review claim, and it does not upgrade package/archive records.
- **2026-12-04:** Factorization and rational-root plain-language routes now add a separate typed meaning control when a safe nearby accepted result exists: the original result must match, and the changed input must produce a different result. These remain `MACHINE_TYPED_MATCH_HUMAN_REVIEW_PENDING`, not English/formal semantic equivalence; routes without a safe control remain `MEANING_REVIEW_REQUIRED`.
- **2026-12-04:** Public release `fc7e80ab` carries the typed factor/root controls and green cross-platform gates: 274 Python tests in normal and optimized modes, registry/visitor/package audits, Go tests/vet, and the provider-free 20-question scoreboard. This closes a concrete meaning-check gap without changing historical receipts; human semantic review, the frozen 90-question scoreboard, fresh weekly Lean builds, full citation review, durable cross-device storage, and the remaining 22 registry migrations remain open.
- **2026-12-19:** Version 1.22.0 (source and hosted profile; the published bundle on the release page stays 1.21.0 until a new release is cut). Beyond the 1.21.0 release it adds exact checks for idoneal numbers, the Robin inequality, prime counts and bounded finite claims; sample variance, standard deviation, quartiles, interquartile range, five-number summary, outliers and z-scores; domain-aware verdicts and exact surd values for symbolic calculus, with plain derivative questions routed to the symbolic checker; answers for two-traveler motion questions, Ramsey-record lookups and primality answers that name the method their receipt records; registered check results that show their scope and a working evidence link; compact tool results; and paged coverage sections (`registry`, `replays`, `session`) through `mathcase_get_coverage`. `linear_system` is the one canonical kind, and `linear_systems` and `linear_solve` stay as aliases.
