# Local MathCase MCP bundle

The checked-in `manifest.json` is the source of truth for this bundle's version
and tool list. At this revision, version `1.23.0` lists 11 tools over stdio.
Ask your client to find a case,
read its assumptions, run it with your inputs, and replay its receipt. The
bundle also exposes the generated coverage map, the plain-question front door,
and the structured exact-math checker. Compatibility aliases keep earlier
fraction, midpoint, arithmetic and packet prompts working.

The standalone download omits the optional research records index. Use the hosted service or a checkout with the records installed for those lookups. The bundled examples below work without that index.

## Connect

For the fastest start, add the hosted Streamable HTTP endpoint
`https://mathcase-mcp.onrender.com/mcp` to your client. It is the same
receipt-backed checker exposed by this bundle and needs no local install.

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and have Python 3.11 or later available. Download the bundle from the [latest release](https://github.com/DarthCeltic/MathCase/releases/latest), or build it from this checkout with the two commands under "Build and publish". The version and tool list in `manifest.json` describe this checkout. If your client supports MCP bundles, open the `.mcpb` file in the client. A client that accepts raw MCP configuration can extract the bundle and use the launch arguments in `manifest.json`, replacing `${__dirname}` with the absolute extraction directory. Use the absolute `uv` executable path when the client omits it from `PATH`. For a connection by URL, see the [hosted service](../../docs/hosted-mcp.md).

On first launch, uv installs the pinned MCP SDK, Z3 solver and their dependencies. MathCase checks inputs locally without a provider key. Ask the client to verify `4/157` using `40`, `2094`, and `6575160`. The verdict is `IDENTITY_VERIFIED` and both exact cross-products are `2202941606400`. Open the board URL in the result. Change the last denominator to `6575161` and check again to see a false identity.

To replay a saved result, pass the entire [example fraction case](../../examples/exact-case-v1/fraction-157-true.json) as the `packet` argument to `mathcase_replay`. A match returns `REPLAY_MATCH`, the verdict, and the checker and receipt digests. A changed expected verdict returns `CASE_REPLAY_MISMATCH`. The bundle includes this packet, a midpoint example and their JSON schema. The [case format](../../docs/exact-case.md) describes those two packet types.

To try the solver, ask for the example input for `linear-integer-implication`.
It asks whether `x ≤ y` implies `2x − 2y ≤ 0` when both variables are integers
from 0 to 10. Ask the client to change the conclusion's right-hand side to −1.
The checker returns a counterexample you can inspect and replay.

For pipeline work, save `data.checkpoint` if you want to continue after closing
the client. Pass it to `mathcase_pipeline_status` to reconstruct the history
or to `mathcase_continue_pipeline` with the next action. The checkpoint
includes the original claim and any notes you added.

## Build and publish

From a checkout of the exact release revision, run the build with a new destination directory.

```sh
python -B deploy/mcp-bundle/build.py ../mathcase-mcp-release
python -B deploy/mcp-bundle/smoke.py ../mathcase-mcp-release/mathcase-fractions.mcpb
```

The build reads a fixed allowlist of committed Git blobs and is reproducible across checkouts. The smoke check extracts the bundle into an empty directory, launches the configured command, and exercises every listed tool and compatibility name. It also solves the two integer examples and rejects a counterexample with a changed value and recomputed hash. The build produces the bundle, `server.json`, and `SHA256SUMS`. Attach these three files to the GitHub release tag reported by the build. The Registry publishing workflow rebuilds the tagged source and compares all three public assets before publishing metadata through GitHub OIDC.

[MCP bundle documentation](https://github.com/modelcontextprotocol/mcpb) · [MCP Registry package documentation](https://modelcontextprotocol.io/registry/package-types#mcpb-packages)
