# MathCase

[![MathCase exact checks MCP server](https://mcprush.com/badge/mathcase-fractions-mcp/card.svg)](https://mcprush.com/to/mathcase-fractions-mcp?ref=badge)

The identity `4/157 = 1/40 + 1/2094 + 1/6575160` is exact. Change only the last denominator to `6575161`, and the residual is `1/43232735600760`. Python's default `math.isclose` accepts both comparisons. MathCase checks them by exact integer cross-multiplication in the [fraction checker](mathcase/connect/fractions.py), with focused examples in [its tests](tests/test_fraction_mcp.py).

MathCase turns a question in ordinary words into a bounded, checkable case. It keeps the original wording, proposed assumptions, checker, receipt and replay boundary together so a result can be inspected and changed without silently becoming a stronger claim.

**[Try MathCase in your browser](https://darthceltic.github.io/mathcase/)** · [Connect your AI client to the hosted preview](docs/hosted-mcp.md) · [Recount an 8×8 grid in Python](docs/ising-8x8-replay.md)

[Plain-question scoreboard](docs/MATHCASE-SCOREBOARD.md) · [Arithmetic interpretation correction](docs/MATHCASE-ARITHMETIC-CORRECTION-2026-12-04.md) · [Stable JSON report](docs/scoreboard-20261204.json) · [Cost and consent](https://darthceltic.github.io/mathcase/provider-consent.html) · [Hosting and data boundary](docs/hosted-mcp.md#free-hosting-choices-and-the-data-boundary)

## Try MathCase in your AI client

The same four tools find a case, describe its assumptions, run its checker and replay the result. Choose the connection your client supports.

| Connection | Tools | Setup |
| --- | ---: | --- |
| Hosted preview | 8 | Add a **Streamable HTTP** server at `https://mathcase-mcp.onrender.com/mcp`. No installation or login. Allow about 20 seconds or more on a cold start. [Client instructions and public test record](docs/hosted-mcp.md) |
| Download 1.4.0 | 8 | Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.11+, then open the [MCP bundle](https://github.com/DarthCeltic/MathCase/releases/download/mathcase-fractions-v1.4.0/mathcase-fractions.mcpb). First launch downloads dependencies. [Local instructions](docs/mathcase-mcp-fractions.md#download-a-local-mcp-bundle) |
| Source checkout | 14 | The [local stdio connector](docs/mathcase-mcp-fractions.md) adds project and saved-evidence lookup and tools for checking Lean proof revisions. |

In a new connected chat, ask the following question.

> Call `mathcase_check_case` with `{"case_id":"egyptian-fractions","inputs":{"n":"157","denominators":["40","2094","6575160"]}}`. Give me the verdict and board link. Change the last denominator to `"6575161"` and call the same tool again.

Open each returned board link to inspect its receipt and let someone else replay the comparison.

Ask “If two integer orders are between 0 and 10 units and the first is no larger than the second, could twice the first exceed twice the second?” MathCase can run the translated implication in Z3 and check a changed version that has a counterexample. Save a pipeline checkpoint to carry work into another chat. [Supported cases, solver example and replay](docs/hosted-mcp.md#what-the-service-checks).

To replay someone else’s saved fraction or midpoint case, pass the same [versioned case file](docs/exact-case.md) to Python or to the MCP tool `mathcase_replay`. The checker recomputes the verdict and compares the saved receipt and checker fingerprints.

**[Bring your own problem](docs/hosted-mcp.md#bring-your-own-problem).** [How many kits should we order?](examples/kit-order/README.md) shows how a connected AI can turn an everyday decision into a calculation, check one pack fewer and keep receipts for the answer. [Try the editable kit-order board](https://darthceltic.github.io/mathcase/visitor/kit-order.html).

## Follow a proof

Does 4 dividing a square mean 4 divides its root? Try 2. Its square is 4, yet 4 does not divide 2. The [saved case reader](https://darthceltic.github.io/mathcase/reader.html?scope=public#case/hero-composite-counterexample-r1) follows that counterexample, the corrected theorem about prime divisors, and its reuse in a proof about √2.

The prime-divisibility case is a scaffolded proof repair. The first prompt included the relevant Mathlib signature and a suggested proof. The case preserves the model's first attempt, Lean's rejection and the accepted correction. [Original model request](docs/portable-hero/evidence/proofdesk-ui-hero-prime-divisibility-r1-20261028T152753Z-8d06f9d0e04b/calls/provider-call-03fc4531d62acfb94a871d921ad5bc67.request.json) · [Proof walkthrough](docs/RESULTS_EXPLAINED.md) · [2:57 demo](https://www.youtube.com/watch?v=-zTEJr35Q2k)

For a separate formal check, see the [saved Anthropic proof comparison](reproduction/anthropic-nc-eval-one-line-v1/README.md).

## Reproduce a result

| Question | What you can inspect |
| --- | --- |
| When do four-cycle counts force a dip? | The four-vertex slice in triangle-free cubic graphs, a 64-vertex sharpness witness, and the published counting antecedents. [Note and checker](reproduction/ising-first-cycle-cubic-archive-v1/FOUR-CYCLE-CUTOFF.md) |
| What happens on an 8×8 Ising grid at half filling? | At boundary lengths 116, 118 and 120, a separate row transfer counts 37,504, 2,048 and 1,920 arrangements. [One-command recount and altered-count check](docs/ising-8x8-replay.md) · [Flagship receipt](reproduction/ising-fixed-density-log-concavity-v1/receipt.json) · [Outside replay of the flagship Python checker](https://github.com/DarthCeltic/MathCase/issues/68#issuecomment-7276805216) |
| When must a Collatz trajectory drop? | A Lean-checked sufficient condition for a first drop under a specified parity condition. [23-step result and replay](reproduction/collatz-parity-envelopes-2026-11-v1/README.md#reproduce-the-reviewed-2314-proof) |

[All replay packages](reproduction/README.md) · [Machine-readable case registry](reproduction/CASE_REGISTRY.json) · [Portable package index](reproduction/PACKAGE_INDEX.json) · [Registry view](docs/CASE_REGISTRY.md) · [Integration ledger](docs/MATHCASE-INTEGRATION-LEDGER.md) · [Replay envelope schema](schemas/mathcase-registered-replay-v1.schema.json) · [Datasets](DATASETS.md) · [Research atlas](paper/mathcase-research-atlas-v1/README.md) · [Public wiki and roadmap](docs/MATHCASE-WIKI.md)

The live connector source/citation inventory is also checked offline by
[`scripts/check_citations.py`](scripts/check_citations.py) against the
committed [`reproduction/CITATION_AUDIT.json`](reproduction/CITATION_AUDIT.json).
Its `located` status means that a URL or tracked source path was declared; it
does not claim that an external page was fetched or that the cited passage was
semantically reviewed. `reviewed_supporting` is reserved for a separate pinned
source-review record, and missing locators are `not_found`.

The live connector explanation boundary is checked separately by
[`scripts/check_explanations.py`](scripts/check_explanations.py) against
[`reproduction/EXPLANATION_AUDIT.json`](reproduction/EXPLANATION_AUDIT.json).
It requires every live example to expose a non-empty scope, claim/check
labels, a source locator, and a receipt that replays as `RECEIPT_VERIFIED`.
This is an evidence-contract audit, not a claim of English/formal semantic
equivalence, prose review, or literature review; package and archive records
remain outside its live-connector scope.

## Work on your own claim

Use the [visitor board](https://darthceltic.github.io/mathcase/visitor/) for your inputs. The [local Case Desk](docs/public-case-desk.md) opens saved records with `python -B scripts/start_public_case_desk.py`. For Lean, the checkout's proof workbench has **Save the whole claim** and **Load checker receipt**. The pinned checker binds the submitted statement and source to the compiler verdict and axiom report. [Run a local check](docs/LOCAL_DEVELOPMENT.md)

[Collaborate or report a replay](CONTRIBUTING.md) · [Case catalog](research/public-question-catalog-v1/README.md) · [What ships](PUBLIC_SNAPSHOT_SCOPE.md) · [Cite MathCase](CITATION.cff) · [License](LICENSE) · [Third-party credits](NOTICE)

## Portable package index

The repository currently exposes 60 `mathcase-package-v1` manifests through the committed [portable package index](reproduction/PACKAGE_INDEX.json). From a clean checkout, run `go run ./cmd/mathcase package-index --root . --check reproduction/PACKAGE_INDEX.json` to verify that the checked-in index is exactly reproducible, or omit `--check` to inspect a freshly generated copy. This discovery step rehashes every bound file without executing a checker. Run `go run ./cmd/mathcase verify PACKAGE` for hash-only verification, or add `--run-checker` to opt into the package's recorded checker. A package pass confirms the saved bytes and declared scope; it does not silently turn a saved receipt into a new proof. See [the package format](docs/PACKAGE_FORMAT.md), [the registry view](docs/CASE_REGISTRY.md) and [the integration ledger](docs/MATHCASE-INTEGRATION-LEDGER.md).
