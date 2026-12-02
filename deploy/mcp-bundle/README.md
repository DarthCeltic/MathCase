# Local MathCase MCP bundle

Version 1.2.0 runs twelve tools over stdio. A client can check a fraction,
triangle midpoint or rational equality, replay a saved arithmetic receipt or
exact-case packet, and turn a plain-text claim into a proof candidate. Fraction
and midpoint checks return a link to reopen the result on the MathCase board.
The [hosted service](../../docs/hosted-mcp.md) runs the same checks over HTTPS.

## Connect

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and have Python 3.11 or later available. Download [the 1.2.0 bundle and checksums](https://github.com/DarthCeltic/MathCase/releases/tag/mathcase-fractions-v1.2.0). If your client supports MCP bundles, open the `.mcpb` file in the client. A client that accepts raw MCP configuration can extract the bundle and use the launch arguments in `manifest.json`, replacing `${__dirname}` with the absolute extraction directory. Use the absolute `uv` executable path when the client omits it from `PATH`.

The first launch may download the pinned MCP SDK and its dependencies. MathCase checks the fractions locally, without a provider key. Ask the client to verify `4/157` using `40`, `2094`, and `6575160`. The verdict is `IDENTITY_VERIFIED` and both exact cross-products are `2202941606400`. Open the board URL in the result. Change the last denominator to `6575161` and check again to see a false identity.

To replay a saved result, pass the entire [example fraction case](../../examples/exact-case-v1/fraction-157-true.json) as the `packet` argument to `mathcase_verify_case`. A match returns `REPLAY_MATCH`, the verdict, and the checker and receipt digests. A changed expected verdict returns `CASE_REPLAY_MISMATCH`. The bundle includes this packet, a midpoint example and their JSON schema. The [case format](../../docs/exact-case.md) describes the supported inputs.

## Build and publish

From a checkout of the exact release revision, run the build with a new destination directory.

```sh
python -B deploy/mcp-bundle/build.py ../mathcase-mcp-release
python -B deploy/mcp-bundle/smoke.py ../mathcase-mcp-release/mathcase-fractions.mcpb
```

The build reads a fixed allowlist of committed Git blobs and is reproducible across checkouts. The smoke check extracts the bundle into an empty directory, launches the configured command and exercises every declared tool. It checks both exact-case examples and rejects deliberately changed expectations. The build produces the bundle, `server.json`, and `SHA256SUMS`. Attach these three files to the GitHub release tag reported by the build. The Registry publishing workflow rebuilds the tagged source and compares all three public assets before publishing metadata through GitHub OIDC.

[MCP bundle documentation](https://github.com/modelcontextprotocol/mcpb) · [MCP Registry package documentation](https://modelcontextprotocol.io/registry/package-types#mcpb-packages)
