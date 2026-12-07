# MathCase public edition map

This forkable source snapshot combines the MathCase Go command-line workbench, a Python MCP connector for bounded tools, a Lean-core proof example, and a static saved-case site.

The Go command is an explicit workflow runner. It includes source-catalog validation, local solver and Lean-verification orchestration, optional user-authorized provider dispatch, retrieval, evidence handling, and review/gate commands. Each workflow has its own inputs and evidence requirements; a successful command does not qualify unrelated workflows.

The [hosted service](hosted-mcp.md) and current self-hosted adapter expose the bounded catalog, exact checks, case/receipt replay and pipeline actions documented by the current connector. The [1.4.0 bundle](../deploy/mcp-bundle/README.md) is a historical release, not the current surface. The source stdio connector also exposes the project overview, system map and saved R0b receipt. The [exact case format](exact-case.md) supports fractions and midpoints over all three connections. The package-level [case registry](../reproduction/CASE_REGISTRY.json) distinguishes live/package-local/explain-only evidence from orphans. The Python connector and Go CLI read the same generated registry; `go run ./cmd/mathcase registry-validate --registry reproduction/CASE_REGISTRY.json` is the Go-side inventory check. Registered package replay uses the [versioned envelope schema](../schemas/mathcase-registered-replay-v1.schema.json) while each package-native checker remains authoritative. The separate Python routing foundation requires an injected provider adapter.

The static site contains three selected saved cases and a source-free summary of a separate Tavily search. Opening it performs no network request and no computation. The historical prime proof candidate came from Nebius Token Factory; Lean's kernel and configured axiom audit are the verification boundary. The Tavily search was not part of that proof context.

The local setup command builds the Go CLI and recompiles the Lean-core `Nat.add_assoc` proof, with an axiom audit. It makes no paid or provider calls. The local proof is a known theorem reconstruction, not a novelty claim.

This edition excludes the full local Case Desk preview UI/backend, experimental campaign records, source catalogs and corpora, uncleared explanation/dossier records, and local run archives. It does not claim those materials were reviewed or cleared.
