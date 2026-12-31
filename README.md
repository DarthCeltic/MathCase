# MathCase

<img src="assets/mathcase-branding-kit/mathcase-lockup-960.png" alt="MathCase logo showing an open case with glowing mathematical symbols" width="330">

MathCase checks math your AI gives it. Every checked answer comes with a receipt
anyone can re-check, and a changed receipt is refused. The AI does not grade its
own work, and when MathCase cannot check something it says so instead of guessing.

Try it in one minute: [open the browser board](https://darthceltic.github.io/mathcase/)
or [check setup and test results for Claude, ChatGPT, Gemini and Codex](https://darthceltic.github.io/mathcase/connect/#apps-title).

MathCase is not a general calculator or proof assistant. The coverage table says
exactly what it checks.

[Keep receipts locally and check finite witnesses](docs/LOCAL_RECEIPTS.md) · [Explore the Rule 30 proof map and recorded ticks](https://darthceltic.github.io/rule30/)

## Try MathCase in your AI client

Claude, Gemini and an existing Codex connector returned the expected receipt for 91.
ChatGPT desktop could add the server but the chat check is still unconfirmed.
Choose the connection your client supports.

[What is in this repository?](docs/REPOSITORY-MAP.md) · [Plain-question scoreboard](docs/MATHCASE-SCOREBOARD.md) · [Arithmetic interpretation correction](docs/MATHCASE-ARITHMETIC-CORRECTION-2026-12-04.md) · [Stable JSON report](docs/scoreboard-20261206.json) · [Cost and consent](https://darthceltic.github.io/mathcase/provider-consent.html) · [Hosting and data limits](docs/hosted-mcp.md#free-hosting-and-privacy-limits)

Developers: the complete provider-free release gate and the test commands are in [local development](docs/LOCAL_DEVELOPMENT.md#run-the-release-gate).

| Connection | Tools | Setup |
| --- | ---: | --- |
| Hosted preview | 11 | Add a **Streamable HTTP** server at `https://mathcase-mcp.onrender.com/mcp`. No MathCase account or local installation is required. Allow extra time after a restart. Verify the version and tools with [`verify_hosted.py`](deploy/mcp-http/verify_hosted.py). [Client instructions](docs/hosted-mcp.md) |
| Downloadable MCP bundle | 11 | [Download the latest bundle](https://github.com/DarthCeltic/MathCase/releases/latest/download/mathcase-fractions.mcpb) · [SHA256SUMS](https://github.com/DarthCeltic/MathCase/releases/latest/download/SHA256SUMS) · [Release notes and version](https://github.com/DarthCeltic/MathCase/releases/latest). Check the file against SHA256SUMS before opening. The [source manifest](deploy/mcp-bundle/manifest.json) describes this checkout. Registry updates can arrive later. [Local instructions](docs/mathcase-mcp-fractions.md#download-a-local-mcp-bundle) |
| Source checkout | 16 | The [local stdio connector](docs/mathcase-mcp-fractions.md) adds project and saved-evidence lookup and the guided prompt and step tools. |

In a new connected chat, ask the following question.

> Call `mathcase_check_case` with `{"case_id":"egyptian-fractions","inputs":{"n":"157","denominators":["40","2094","6575160"]}}`. Give me the verdict and board link. Change the last denominator to `"6575161"` and call the same tool again.

Open each returned board link to inspect its receipt and let someone else replay the comparison.

[Try four examples you can check yourself](docs/check-and-repair.md). Change an assumption in a divisibility proof, compare two modular equations, search a 101-vertex graph or recount a finite Ising grid. Each example explains exactly what the result establishes.

Ask whether `x ≤ y` implies `2x ≤ 2y` for integers from 0 to 10. MathCase checks it with Z3, then tests a changed claim and saves a pipeline checkpoint. [Supported cases, solver example and replay](docs/hosted-mcp.md#what-the-service-checks).

## Two engines, one record

The Python checker is the first path to read: it routes a question, runs the
bounded checker and returns a replayable receipt. The local Go workbench builds
and audits the evidence that the checker serves.

```text
question -> checker -> receipt
claim -> workbench -> evidence -> registry -> checker
```

The two paths meet at the generated case registry. A registry check and an
end-to-end walk compare the same record before a release; neither path turns
bounded evidence into an unrestricted theorem. See [the architecture facts](ARCHITECTURE.md)
and [the two-engine walk](docs/END-TO-END.md#two-engine-ci-walk).

<!-- GENERATED-STRUCTURED-DOOR:START -->
## The structured door

6 of the 60 kinds, as examples. "Ask in plain words" rows go through `mathcase_plain_question`. "Ask in a set form" rows go through `mathcase_check_math` with a `kind`, a `problem` and an `answer`. Every kind is in [the full list](docs/structured-door.md).

Coverage states (from `mathcase_get_coverage`): answers in plain words: 14; checked in set form: 43; recognised, not yet checkable: 2; not yet: 1.

| Kind | How to ask | Example | Checked by |
| --- | --- | --- | --- |
| exact arithmetic | ask in plain words | What is 2 + 2?<br>Is 7 times 8 equal to 54? | bounded-concrete-math and decimal-rational receipt replay |
| polynomial roots | ask in a set form | kind=roots, problem='x^2 - 5*x + 6', answer='2, 3' | mathcase_check_math exact substitution and quadratic discriminant |
| symbolic polynomial calculus | ask in plain words | What is the derivative of x^3? | bounded polynomial coefficient differentiation receipt |
| rational matrix sums and products | ask in a set form | kind=matrix_sum, problem='{"A": [[1,2]], "B": [[3,4]]}', answer='[[4,6]]'<br>kind=matrix_product, problem='{"A": [[1,2]], "B": [[3],[4]]}', answer='[[11]]' | mathcase_check_math exact row/column arithmetic over Fraction |
| descriptive statistics | ask in a set form | kind=mean, problem='[1,2,4]', answer='7/3'<br>kind=median, problem='[1,2,4,8]', answer='3'<br>kind=mode, problem='[1,2,2,3]', answer='[2]'<br>kind=range, problem='[-2,1,5]', answer='7'<br>kind=variance, problem='[1,2,3]', answer='2/3'<br>kind=sample_standard_deviation, problem='[2,4,4,4,5,5,7,9]', answer='sqrt(32/7)'<br>kind=iqr, problem='[1,3,5,7,9,11]', answer='6'<br>kind=outliers, problem='[1,2,3,4,40]', answer='[]'<br>kind=z_score, problem='{"x":85,"mean":70,"sd":10}', answer='3/2' | mathcase_check_math exact Fraction sums, order statistics, frequencies, population and sample variance, exact square roots, median-of-halves quartiles and 1.5 x IQR fences |
| geometry basics | ask in plain words | What is the area of a rectangle with width 5 and height 3?<br>A rectangle is 5 by 3. What is its area?<br>What is the perimeter of a rectangle with width 5 and height 3?<br>A rectangle is 5 by 3. What is its perimeter?<br>What is the area of a triangle with base 6 and height 4? | exact rectangle and triangle geometry receipts with replay |


If a question does not fit one of these forms, MathCase says so, names the nearest kind and what is missing, and gives an example it can check. It does not answer open research questions.
<!-- GENERATED-STRUCTURED-DOOR:END -->

To replay someone else’s saved fraction or midpoint case, pass the same [versioned case file](docs/exact-case.md) to Python or to the MCP tool `mathcase_replay`. The checker recomputes the verdict and compares the saved receipt and checker fingerprints.

**[Bring your own problem](docs/hosted-mcp.md#bring-your-own-problem).** [How many kits should we order?](examples/kit-order/README.md) shows how a connected AI can turn an everyday decision into a calculation, check one pack fewer and keep receipts for the answer. [Try the editable kit-order board](https://darthceltic.github.io/mathcase/visitor/kit-order.html).

## Research side

The sections below hold saved evidence, research records, the local Go workbench,
and project history. They are separate from the hosted plain-question door.

MathCase is built by one person directing AI coding agents. Changes are run
through the test suite before they are merged, and each pull request states how
it was checked and what it does not claim (see the
[pull request template](.github/pull_request_template.md)).

## Follow a proof

Does 4 dividing a square mean 4 divides its root? Try 2. Its square is 4, yet 4 does not divide 2. The [saved case reader](https://darthceltic.github.io/mathcase/reader.html?scope=public#case/hero-composite-counterexample-r1) follows that counterexample, the corrected theorem about prime divisors, and its reuse in a proof about √2.

The prime-divisibility case is a scaffolded proof repair. The first prompt included the relevant Mathlib signature and a suggested proof. The case preserves the model's first attempt, Lean's rejection and the accepted correction. [Original model request](docs/portable-hero/evidence/proofdesk-ui-hero-prime-divisibility-r1-20261028T152753Z-8d06f9d0e04b/calls/provider-call-03fc4531d62acfb94a871d921ad5bc67.request.json) · [Proof walkthrough](docs/RESULTS_EXPLAINED.md) · [2:57 demo](https://www.youtube.com/watch?v=-zTEJr35Q2k)

For a separate formal check, see the [saved Anthropic proof comparison](reproduction/anthropic-nc-eval-one-line-v1/README.md).

## Reproduce a result

| Question | What you can inspect |
| --- | --- |
| When do four-cycle counts force a dip? | The four-vertex part in triangle-free cubic graphs, a 64-vertex sharpness witness, and the published counting antecedents. [Note and checker](reproduction/ising-first-cycle-cubic-archive-v1/FOUR-CYCLE-CUTOFF.md) |
| What happens on an 8×8 Ising grid at half filling? | At boundary lengths 116, 118 and 120, a separate row transfer counts 37,504, 2,048 and 1,920 arrangements. [One-command recount and altered-count check](docs/ising-8x8-replay.md) · [Flagship receipt](reproduction/ising-fixed-density-log-concavity-v1/receipt.json) · [Outside replay of the flagship Python checker](https://github.com/DarthCeltic/MathCase/issues/68#issuecomment-7276805216) |
| When must a Collatz trajectory drop? | A Lean-checked sufficient condition for a first drop under a specified parity condition. [23-step result and replay](reproduction/collatz-parity-envelopes-2026-11-v1/README.md#reproduce-the-reviewed-2314-proof) |

[All replay packages](reproduction/README.md) · [Machine-readable case registry](reproduction/CASE_REGISTRY.json) · [Portable package index](reproduction/PACKAGE_INDEX.json) · [Registry view](docs/CASE_REGISTRY.md) · [Replay envelope schema](schemas/mathcase-registered-replay-v1.schema.json) · [Datasets](DATASETS.md) · [Research atlas](paper/mathcase-research-atlas-v1/README.md) · [Public wiki and roadmap](docs/MATHCASE-WIKI.md)

The live connector source/citation inventory is also checked offline by
[`scripts/check_citations.py`](scripts/check_citations.py) against the
committed [`reproduction/CITATION_AUDIT.json`](reproduction/CITATION_AUDIT.json).
Its `located` status means that a URL or tracked source path was declared; it
does not claim that an external page was fetched or that the cited passage was
semantically reviewed. `reviewed_supporting` is reserved for a separate recorded
source-review record, and missing locators are `not_found`.

The live connector explanation check is checked separately by
[`scripts/check_explanations.py`](scripts/check_explanations.py) against
[`reproduction/EXPLANATION_AUDIT.json`](reproduction/EXPLANATION_AUDIT.json).
It requires every live example to expose a non-empty scope, claim/check
labels, a source locator, and a receipt that replays as `RECEIPT_VERIFIED`.
This is an evidence-contract audit, not a claim of English/formal semantic
equivalence, prose review, or literature review; package and archive records
remain outside its live-connector scope.

## Published records

The records behind the results above are published in a separate repository, pinned here to one commit (see [`records.lock.json`](records.lock.json)). Each bundle states what it shows, what it does not, and how to replay it, and carries a SHA-256 manifest of its files.

| Bundle | What it shows |
| --- | --- |
| [`lean-kernel-14576-regression`](https://github.com/DarthCeltic/MathCase-records/tree/588a4f5acaf009ddc7dc8848d0e4289a76bc0512/bundles/lean-kernel-14576-regression) | A regression test that Lean's kernel rejects the reproducer from a closed soundness issue (14576), on two toolchains that contain the fix. |
| [`catchup-even-totals`](https://github.com/DarthCeltic/MathCase-records/tree/588a4f5acaf009ddc7dc8848d0e4289a76bc0512/bundles/catchup-even-totals) | Exact values of the game Catch-Up for N = 0 to 28 from three separately written programs; every even total tested is a draw. |
| [`zarankiewicz-k33-lower-bounds`](https://github.com/DarthCeltic/MathCase-records/tree/588a4f5acaf009ddc7dc8848d0e4289a76bc0512/bundles/zarankiewicz-k33-lower-bounds) | Two lower bounds, Z(11,21;3,3) >= 116 and Z(11,22;3,3) >= 121, given as matrices with no 3 x 3 all-ones submatrix and checked by an independent program and by the Lean kernel. |
| [`conway-99-t27-orbit-matrix`](https://github.com/DarthCeltic/MathCase-records/tree/588a4f5acaf009ddc7dc8848d0e4289a76bc0512/bundles/conway-99-t27-orbit-matrix) | Two SAT refutations, each checked with a proof checker, for the two cycle layouts of the T = 27 case of an order-3 symmetry of a Conway 99-graph. |
| [`beal-lean-static-audit`](https://github.com/DarthCeltic/MathCase-records/tree/588a4f5acaf009ddc7dc8848d0e4289a76bc0512/bundles/beal-lean-static-audit) | A source-only audit of a public Lean formalization of Beal's conjecture at one commit. |
| [`erdos-396-lean-file-check`](https://github.com/DarthCeltic/MathCase-records/tree/588a4f5acaf009ddc7dc8848d0e4289a76bc0512/bundles/erdos-396-lean-file-check) | A third-party Lean file for Erdos problem 396 compiled with Mathlib: three standard axioms only; the record states what was and was not kept of the compiled copy. |
| [`navier-stokes-statement-brief`](https://github.com/DarthCeltic/MathCase-records/tree/588a4f5acaf009ddc7dc8848d0e4289a76bc0512/bundles/navier-stokes-statement-brief) | A text-only comparison of two public Lean repositories' Navier-Stokes statements with the Clay problem text; not a check of any proof. |

## Work on your own claim

Use the [visitor board](https://darthceltic.github.io/mathcase/visitor/) for your inputs. The [local Case Desk](docs/public-case-desk.md) opens saved records with `python -B scripts/start_public_case_desk.py`. For Lean, the checkout's proof workbench has **Save a backup** and **Load checker receipt**. The recorded checker binds the submitted statement and source to the compiler verdict and axiom report. [Run a local check](docs/LOCAL_DEVELOPMENT.md)

[Collaborate or report a replay](CONTRIBUTING.md) · [Case catalog](research/public-question-catalog-v1/README.md) · [What ships](PUBLIC_SNAPSHOT_SCOPE.md) · [Cite MathCase](CITATION.cff) · [License](LICENSE) · [Third-party credits](NOTICE)

## Portable package index

The repository currently exposes 64 `mathcase-package-v1` manifests through the committed [portable package index](reproduction/PACKAGE_INDEX.json). From a clean checkout, run `go run ./cmd/mathcase package-index --root . --check reproduction/PACKAGE_INDEX.json` to verify that the checked-in index can be rebuilt exactly, or omit `--check` to inspect a freshly generated copy. This discovery step rehashes every bound file without executing a checker. Run `go run ./cmd/mathcase verify PACKAGE` for hash-only verification, or add `--run-checker` to opt into the package's recorded checker. A package pass confirms the saved bytes and declared scope; it does not silently turn a saved receipt into a new proof. See [the package format](docs/PACKAGE_FORMAT.md) and [the registry view](docs/CASE_REGISTRY.md).

[![MathCase exact checks MCP server](https://mcprush.com/badge/mathcase-fractions-mcp/card.svg)](https://mcprush.com/to/mathcase-fractions-mcp?ref=badge)
