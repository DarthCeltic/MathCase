# Public snapshot scope

The [Case Desk manifest](public-case-desk.json) lists the permitted routes and exact source and evidence files used by the local reader. Its three case IDs cover a composite-divisor counterexample, a corrected prime-divisibility proof, and a child proof that √2 is irrational. [Run the reader](docs/public-case-desk.md)

The repository also includes a Go CLI, a local Python MCP connector, provider authorization schemas, optional Tavily search with a user-supplied key, Lean sources and replay packages. The public reader serves the saved records using Python alone.

The [static reader manifest](saved-demo/site-manifest.json) inventories the export for static hosting. The export includes the saved mathematics and a source-free summary of the separate search example. [Export instructions](docs/static-case-desk.md)
