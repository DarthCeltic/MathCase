# Local MathCase MCP bundle

The bundle starts the three public fraction tools and the three plain-text
pipeline tools as a local MCP server. It uses the same exact checker and
receipt schema as the [HTTP service](../mcp-http/README.md). Pipeline calls
make no provider request or paid-credit call; each result explains whether it
is a deterministic pre-check, a Lean candidate, or a human-review queue.

## Connect

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and have Python 3.11 or later available. Download the active [release bundle and checksums](https://github.com/DarthCeltic/MathCase/releases/tag/mathcase-fractions-v1.1.0). If your client supports MCP bundles, open the `.mcpb` file in the client. A client that accepts raw MCP configuration can extract the bundle and use the launch arguments in `manifest.json`, replacing `${__dirname}` with the absolute extraction directory. Use the absolute `uv` executable path when the client omits it from `PATH`. The earlier 1.0.1 fraction-only bundle remains available as a historical release.

The first launch may download the pinned MCP SDK and its dependencies. MathCase checks the fractions locally, without a provider key. Ask the client to verify `4/157` using `40`, `2094`, and `6575160`. The verdict is `IDENTITY_VERIFIED` and both exact cross-products are `2202941606400`. Open the board URL in the result. Then try `mathcase_start_pipeline` with `What is 2 + 2?` and continue it with `add_result` or `report_issue`.

## Build and publish

From a checkout of the exact release revision, run the build with a new destination directory.

```sh
python -B deploy/mcp-bundle/build.py ../mathcase-mcp-release
```

The build reads a fixed allowlist of committed Git blobs and is reproducible across checkouts. It produces the bundle, `server.json`, and `SHA256SUMS`. Attach these three files to the GitHub release tag reported by the build. The Registry publishing workflow rebuilds the tagged source and compares all three public assets before publishing metadata through GitHub OIDC.

[MCP bundle documentation](https://github.com/modelcontextprotocol/mcpb) · [MCP Registry package documentation](https://modelcontextprotocol.io/registry/package-types#mcpb-packages)
