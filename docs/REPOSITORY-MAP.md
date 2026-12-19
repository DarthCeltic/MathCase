# What is in this repository

This map is generated from the top-level tree of the public source checkout. It is a guide, not a second registry. Proofs, receipts, manifests and historical records keep their original bytes.

| Path | What it is | Used by | Frozen history? |
| --- | --- | --- | --- |
| `.devcontainer` | Development container configuration for CI/local setup | contributors, CI or site readers | no |
| `.gitattributes` | Git normalization and attribute policy | contributors, CI or site readers | no |
| `.github` | Workflows, issue forms and repository automation | contributors, CI or site readers | no |
| `.gitignore` | Ignored local caches and generated scratch output | contributors, CI or site readers | no |
| `.nojekyll` | Static-site marker for the case desk | contributors, CI or site readers | no |
| `.vscode` | Editor settings and launch helpers | contributors, CI or site readers | no |
| `ARCHITECTURE.md` | Architecture facts for readers and maintainers | contributors, CI or site readers | no |
| `CITATION.cff` | Citation metadata | contributors, CI or site readers | no |
| `CODE_OF_CONDUCT.md` | Contributor conduct policy | contributors, CI or site readers | no |
| `CONTRIBUTING.md` | Contribution workflow | contributors, CI or site readers | no |
| `DATASETS.md` | Dataset inventory and provenance | contributors, CI or site readers | no |
| `DCO` | Developer Certificate of Origin that outside commits certify with a sign-off | contributors, CI or site readers | no |
| `LICENSE` | License terms | contributors, CI or site readers | no |
| `NOTICE` | Third-party notices | contributors, CI or site readers | no |
| `PUBLIC_SNAPSHOT_SCOPE.md` | Public snapshot scope and limits | contributors, CI or site readers | no |
| `README.md` | First-screen product entry point | contributors, CI or site readers | no |
| `records.lock.json` | The published records repository pinned to one commit, with each bundle's manifest hash | contributors, CI or site readers | no |
| `SECURITY.md` | Security reporting and boundaries | contributors, CI or site readers | no |
| `SOURCE_NOTICE.md` | Source and evidence notices | contributors, CI or site readers | no |
| `app.css` | Static case-desk stylesheet | static case desk | no |
| `app.js` | Static case-desk browser application | static case desk | no |
| `assets` | Shared static assets | contributors, CI or site readers | no |
| `cmd` | Go command-line workbench and MCP support | CLI, host, MCP and CI | no |
| `config` | Versioned contracts and configuration | CLI, host, MCP and CI | no |
| `deploy` | Host and bundle deployment files | CLI, host, MCP and CI | no |
| `docs` | Neutral product documentation, guides and frozen history | contributors, CI or site readers | no |
| `examples` | Small runnable examples | contributors, CI or site readers | no |
| `go.mod` | Go module manifest | contributors, CI or site readers | no |
| `index.html` | Static case-desk entry point | static case desk | no |
| `internal` | Go implementation packages | CLI, host, MCP and CI | no |
| `lean-toolchain` | Pinned Lean toolchain declaration | contributors, CI or site readers | yes where a manifest/receipt cites it |
| `llms.txt` | Machine-readable project orientation | contributors, CI or site readers | no |
| `mathcase` | Python checker, connector and plain-question engine | CLI, host, MCP and CI | no |
| `paper` | Research atlas and paper materials | research records and replay readers | yes where a manifest/receipt cites it |
| `proofs` | Pinned Lean proof sources | research records and replay readers | yes where a manifest/receipt cites it |
| `public-case-desk.json` | Static case-desk data | static case desk | no |
| `render.yaml` | Render service definition | contributors, CI or site readers | no |
| `reproduction` | Saved receipts, replay packages and generated registry | research records and replay readers | yes where a manifest/receipt cites it |
| `requirements-corpus.txt` | Optional parsers for the reference corpus indexer | contributors, CI or site readers | no |
| `requirements-mcp.txt` | Pinned Python/MCP dependencies | contributors, CI or site readers | no |
| `requirements-research.txt` | Numerical dependency for the research verifiers and their tests | contributors, CI or site readers | no |
| `requirements-smt.txt` | Optional local SMT checker dependency | contributors, CI or site readers | no |
| `research` | Versioned research records and provenance | research records and replay readers | yes where a manifest/receipt cites it |
| `sandbox` | Pinned Lean and Pantograph sandbox image definitions | CLI and CI | no |
| `saved-demo` | Saved reader/demo assets | static case desk | no |
| `schemas` | Receipt and interchange schemas | CLI, host, MCP and CI | no |
| `scripts` | Build, replay, audit and release scripts | CLI, host, MCP and CI | no |
| `tests` | Python and Go regression suites | CLI, host, MCP and CI | no |
| `tools` | Lean declaration indexer, a development tool that is not part of the hosted service | contributors and CI | no |
| `ui` | Workbench and connector UI assets | contributors, CI or site readers | no |
| `visitor` | Generated visitor/catalog assets and example visitor inputs | contributors, CI or site readers | no |

One file is a named exception to the rule that the system tree carries one version of each part. `scripts/serve_ui_preview.py` is the saved-case server of the public edition; `public-case-desk.json` pins its exact bytes and the case desk starts only if they match, so it is kept as the public edition's server, plus two defect fixes taken from the fuller rewrite (a Lean receipt is read as a proof by one shared rule that also accepts an audited version-4 receipt, and a closed browser connection no longer raises) with their tests, and the manifest was refreshed for exactly those two files. Reason: the fuller local server rewrite needs research data and owner-local records that this tree does not carry. It names the desk launcher in a start-up message and one optional evidence file in its route list; neither is part of this tree, and `tests/test_no_dangling_references.py` lists both as the only allowed references. Two other pinned public-edition files, `scripts/problem_queue.py` and `ui/prototype/index.html`, name the campaign proposal file `config/pyramid_campaign_proposal.json`, which is published with the research data and is not in this tree; the queue reports it as unavailable when it is absent, and the same test allows that one name there and nothing else. The exception closes when the research data is published with the full local server, or when the server is changed to start without an evidence package as its own reviewed change, whichever is first.

Two Z3 versions are pinned on purpose. `requirements-mcp.txt` pins `z3-solver==4.15.4.0`: the hosted service, the product's linear-integer checks (`mathcase/connect/linear_smt.py`) and CI use it, and the receipts those checks save record that version. `requirements-smt.txt` pins `z3-solver==5.3.1.0` for the local SMT search scripts (`scripts/z3_smt_search.py`) and the Go solver bridge, which are used for research runs. The two pins cannot be installed into one environment, so use a separate environment for each. A saved Z3 receipt replays only on the solver version it records: replay refuses a receipt whose recorded solver metadata differs from the installed solver instead of giving a different answer (`tests/test_concrete_math.py` checks both facts). Unifying the two pins is a separate decision.

The static case desk is the root `index.html`, `app.js`, `app.css`, `public-case-desk.json` and `saved-demo/` set. The versioned Egyptian-fraction scripts under `scripts/` are frozen when run manifests cite them; use the newest documented version for a new range and preserve older versions.

The discovery loop is `mathcase/discovery/` (runbook: `docs/DISCOVERY-RUNBOOK.md`, tests: `tests/test_discovery_*.py`). It runs a bounded round of proposals through an exact oracle and critics and records every attempt in a hash-chained ledger; it makes no network or model calls, ships no run data, and promotes nothing without a separate decision. Its adapters wrap checkers, the falsifier and the Lean certificate path that already exist in this repository. Ledgers are byte-exact, and `.gitattributes` turns off line-end conversion for `*.ledger.jsonl` and `*.ledger.jsonl.head`.

Research campaign code and records (the Collatz, Egyptian-fraction and M3 benchmark builders, their tests and run records) are published separately with their data. The programs in this repository run on any input; nothing here imports or calls a campaign script, and `tests/test_no_dangling_references.py` fails if a kept file names a script, tool or interface file that is not in the tree.

The board front end is sourced here, in `visitor/`; the site's home page and root assets are maintained in the site repository. `visitor/SERVED-ASSETS.json` lists every file the published board serves, the one mechanical stamp that separates the source from the served bytes, the engine revision the board loads its Python from, and the few presentation files outside `visitor/` that it also loads. `python scripts/build_visitor_manifest.py --check` verifies the manifest, and `--compare-live URL` or `--compare-site-root DIR` compares a published copy with it using read-only requests. The manifest also records the import it started from (the site commit and the hash of every imported file) and lists, under `changes_since_import`, the files whose served bytes differ from that import and why; `tests/test_visitor_served_assets.py` pins that list, pins that the Python modules the browser loads exist in the repository and cover everything the pipeline imports, and runs the pipeline from only those files. The live comparison is not part of the per-commit checks: between a merge and the next site publication it reports the files listed under `changes_since_import`, and after publication it must pass. Publishing order for a change to the board: merge to main; redeploy the hosted service when the change touches it; publish the site from main with the engine revision in `visitor/pyodide-engine.js` set to the merged revision; run `--compare-live` and expect a pass; walk the live board in a clean browser profile.

Plain arithmetic and the other board questions are answered by the Python pipeline in `mathcase/connect/`, which the board loads in the browser at the pinned engine revision; there is no JavaScript arithmetic checker. One activity is the exception: the weak-Schur partition checker on the Lab page (`visitor/lab.js`) is checked in the browser by JavaScript, not by the Python engine. `scripts/test_lab_visitor.cjs` tests it against an independent count, against the Python reproduction checker on 208-position colorings, at its boundaries and with tampered receipts.
