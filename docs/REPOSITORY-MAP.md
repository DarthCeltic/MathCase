# What is in this repository

This map is generated from the top-level tree of the public source checkout. It is a guide, not a second registry. Proofs, receipts, manifests and historical records keep their original bytes.

| Path | What it is | Used by | Frozen history? |
| --- | --- | --- | --- |
| `.agents` | User-discovered agent skills and verification helpers | contributors, CI or site readers | no |
| `.devcontainer` | Development container configuration for CI/local setup | contributors, CI or site readers | no |
| `.gitattributes` | Git normalization and attribute policy | contributors, CI or site readers | no |
| `.github` | Workflows, issue forms and repository automation | contributors, CI or site readers | no |
| `.gitignore` | Ignored local caches and generated scratch output | contributors, CI or site readers | no |
| `.kiro` | Kiro-discovered skills and verification helpers | contributors, CI or site readers | no |
| `.nojekyll` | Static-site marker for the case desk | contributors, CI or site readers | no |
| `.vscode` | Editor settings and launch helpers | contributors, CI or site readers | no |
| `ARCHITECTURE.md` | Architecture facts for readers and maintainers | contributors, CI or site readers | no |
| `CITATION.cff` | Citation metadata | contributors, CI or site readers | no |
| `CODE_OF_CONDUCT.md` | Contributor conduct policy | contributors, CI or site readers | no |
| `CONTRIBUTING.md` | Contribution workflow | contributors, CI or site readers | no |
| `DATASETS.md` | Dataset inventory and provenance | contributors, CI or site readers | no |
| `LICENSE` | License terms | contributors, CI or site readers | no |
| `NOTICE` | Third-party notices | contributors, CI or site readers | no |
| `PUBLIC_SNAPSHOT_SCOPE.md` | Public snapshot scope and limits | contributors, CI or site readers | no |
| `README.md` | First-screen product entry point | contributors, CI or site readers | no |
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
| `requirements-mcp.txt` | Pinned Python/MCP dependencies | contributors, CI or site readers | no |
| `research` | Versioned research records and provenance | research records and replay readers | yes where a manifest/receipt cites it |
| `saved-demo` | Saved reader/demo assets | static case desk | no |
| `schemas` | Receipt and interchange schemas | CLI, host, MCP and CI | no |
| `scripts` | Build, replay, audit and release scripts | CLI, host, MCP and CI | no |
| `tests` | Python and Go regression suites | CLI, host, MCP and CI | no |
| `ui` | Workbench and connector UI assets | contributors, CI or site readers | no |
| `visitor-examples` | Example visitor inputs and outputs | contributors, CI or site readers | no |
| `visitor` | Generated visitor/catalog assets | contributors, CI or site readers | no |

The static case desk is the root `index.html`, `app.js`, `app.css`, `public-case-desk.json` and `saved-demo/` set. The versioned Egyptian-fraction scripts under `scripts/` are frozen when run manifests cite them; use the newest documented version for a new range and preserve older versions.

