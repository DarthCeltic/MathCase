# Check a fraction or midpoint case in your MCP client

**Installing the published 1.1.0 bundle?** Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.11 or later before opening the bundle. Restart your client so it can find `uv`. If it reports that the command is missing (`ENOENT` on some clients), check `uv --version` in a new terminal and use the absolute path to the executable in a stdio configuration. Allow internet access for the first dependency download.

For the local-only coordinate midpoint family, see the separate
[midpoint MCP guide](mathcase-mcp-midpoint.md). The same connector now also
exposes the [plain-text pipeline](mathcase-mcp-pipeline.md); its automatic
formalizer is conservative and uses no provider credits.

[Open the worked example on your board](https://darthceltic.github.io/mathcase/visitor/#fraction-receipt=eyJzY2hlbWEiOiJtYXRoY2FzZS1mcmFjdGlvbi1pZGVudGl0eS12MSIsIm4iOiIxNTciLCJkZW5vbWluYXRvcnMiOlsiNDAiLCIyMDk0IiwiNjU3NTE2MCJdLCJ2ZXJkaWN0IjoiSURFTlRJVFlfVkVSSUZJRUQiLCJyZWNlaXB0X3NoYTI1NiI6Ijg5NGU1YTEwYTFlZDkxODk4YmM2ZmQwZjU4ZTI0ZTU0NDlmYzI3NWU1NWEwNzlmNzAzOTU4NmFkNjg0OTViMDIifQ).

Ask your client to check this claim and return the tool's **Open on your board** link.

> Use MathCase MCP to check whether 4/157 equals 1/40 + 1/2094 + 1/6575160. Give me the verdict and the board_url as a clickable link.

Open the returned link. Your board checks the fingerprint and repeats the integer calculation before opening the result as a separate claim. Select **See the exact calculation** to inspect the two integer products. The same receipt can be downloaded and reopened using **Open a fraction receipt**.

### Board source and deployment pin

The board is served by the companion public Pages repository
[`DarthCeltic/DarthCeltic.github.io`](https://github.com/DarthCeltic/DarthCeltic.github.io/tree/ab06b5ceb04f77129b41b4b329fd7231e9119239), not by this Python checkout. At Pages commit `ab06b5ceb04f77129b41b4b329fd7231e9119239`, the deployed
[`visitor/index.html`](https://github.com/DarthCeltic/DarthCeltic.github.io/blob/ab06b5ceb04f77129b41b4b329fd7231e9119239/mathcase/visitor/index.html)
matches the served bytes (SHA-256
`fa2a7792022a04d2058e2176f66df7bf1463ea8fea0de70bb132f38c9e1e1c03`) and
[`visitor/fraction-receipt.js`](https://github.com/DarthCeltic/DarthCeltic.github.io/blob/ab06b5ceb04f77129b41b4b329fd7231e9119239/mathcase/visitor/fraction-receipt.js)
matches the served bytes (SHA-256
`1b65c94598e0f03f1eb6cbaa0294f24607096009c1ed790406b94919b8cf8023`). The
supporting board assets are pinned in the same commit. Reproduce the board
layer from that Pages commit; reproduce the exact arithmetic and receipt from
this MathCase repository. The machine-readable pin is
[`mathcase-pages-provenance-v1.json`](mathcase-pages-provenance-v1.json); run
`python -I -B scripts/verify_mathcase_pages_provenance.py` from a clean
checkout to compare all four live/raw asset pairs.

For a negative control, replace `6575160` with `6575161`. The board will show that the two sides are unequal.

## Download a local MCP bundle

Find **MathCase Fractions + Pipeline** in clients that index the [official MCP Registry record](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.DarthCeltic%2Fmathcase-fractions/versions/1.1.0). The active 1.1.0 bundle includes the exact-fractions tools and the no-credit pipeline described below; the earlier 1.0.1 record remains available as a historical fraction-only release.

Use the [MathCase Fractions + Pipeline download](https://github.com/DarthCeltic/MathCase/releases/tag/mathcase-fractions-v1.1.0) in a client that supports MCP bundles. Install `uv` and Python 3.11 or later first. For other MCP clients, extract the bundle and use the launch configuration in its manifest. [Bundle setup and reproducible build](../deploy/mcp-bundle/README.md)

For a client that takes a command and arguments, extract the `.mcpb` as a ZIP. In its stdio settings, set the command to `uv` (or its absolute path) and enter the arguments below, replacing `C:/path/to/extracted-bundle` with the directory containing `manifest.json`. Keep each array element as one argument, including paths with spaces.

```json
["--directory", "C:/path/to/extracted-bundle", "run", "--no-project", "--with-requirements", "requirements-mcp.txt", "python", "-B", "-m", "mathcase.connect.fraction_server"]
```

To serve MathCase over the network you administer, use the [Streamable HTTP container](../deploy/mcp-http/README.md). Clients connect to that host’s `/mcp` address. MathCase uses exact arithmetic locally in the MCP process, so the model and provider are choices made in the client.

## Connect your client

These examples launch the broader source connector. To test the published six-tool bundle, use its extracted directory and launch arguments above in the same client settings. For the source connector, clone [MathCase](https://github.com/DarthCeltic/MathCase), install [uv](https://docs.astral.sh/uv/getting-started/installation/), and use a local Python 3.11 or later. Replace `C:/path/to/MathCase` below with the absolute path to your checkout. The executable must be visible to the client. You can use the absolute path to `uv.exe` on Windows. The first launch installs the pinned MCP dependency.

For **Antigravity IDE**, use an enabled workspace plugin containing `.agents/plugins/mathcase/plugin.json` (for example, `{"name":"mathcase"}`) and `.agents/plugins/mathcase/mcp_config.json`, or add the entry through **Manage MCP Servers → View raw config**. For **Kiro**, put the same entry in `.kiro/settings/mcp.json` through **Open workspace MCP config (JSON)**. Preserve any other entries in the file.

If Antigravity does not discover a workspace entry after reload, use **View
raw config** in the user-level MCP settings, add the same `mathcase` entry,
then use **Refresh** and start a new chat. Kiro must trust the demo workspace
before a fresh chat can load its MCP server; its untrusted-workspace warning is
not a MathCase tool failure.

```json
{
  "mcpServers": {
    "mathcase": {
      "command": "uv",
      "args": ["--directory", "C:/path/to/MathCase", "run", "--no-project", "--with-requirements", "requirements-mcp.txt", "python", "-B", "-m", "mathcase.connect.mcp_server"]
    }
  }
}
```

For **Codex** in the ChatGPT desktop app, add a local STDIO server in the MCP settings or use this table in your project configuration at `.codex/config.toml`. Restart the client session to load it. `/mcp` shows the connected server.

```toml
[mcp_servers.mathcase]
command = "uv"
args = ["--directory", "C:/path/to/MathCase", "run", "--no-project", "--with-requirements", "requirements-mcp.txt", "python", "-B", "-m", "mathcase.connect.mcp_server"]
```

[Codex MCP setup](https://learn.chatgpt.com/docs/extend/mcp?surface=cli) · [Antigravity MCP setup](https://antigravity.google/docs/mcp) · [Kiro MCP setup](https://kiro.dev/docs/mcp/configuration/)

## What the demo checks

- `mathcase_find_fraction_case(question)` matches a fraction question to the public case ID `egyptian-fractions`.
- `mathcase_get_fraction_evidence(case_id)` returns the case statement, scope, a known example and pinned catalog and citation links.
- `mathcase_check_fraction(n, denominators)` takes decimal strings up to 80 digits. It accepts `n >= 2` and three distinct positive denominators, sorts the denominators, and returns `IDENTITY_VERIFIED` or `IDENTITY_FALSE` for that supplied equality.

The 1.1.0 bundle also includes `mathcase_start_pipeline`,
`mathcase_continue_pipeline`, and `mathcase_pipeline_status`. Those tools do
not call a model. They return a deterministic arithmetic candidate or a
`NEEDS_FORMALIZATION_REVIEW` teaching stage, then let a user attach a result,
report a debugging issue, request an explanation, or revise the claim. The
MCP HTTP source and local bundle are updated to version 1.1.0; the
[public release assets](https://github.com/DarthCeltic/MathCase/releases/tag/mathcase-fractions-v1.1.0)
are available now, and the [official Registry listing](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.DarthCeltic%2Fmathcase-fractions/versions/1.1.0)
is active. No hosted HTTPS endpoint is advertised until it is reachable.

The receipt describes one equality. The checker compares `4*x*y*z` with `n*(x*y + x*z + y*z)`. The receipt fingerprint covers the compact UTF-8 JSON object with fields `schema`, `n`, `denominators`, and `verdict` in that order. The board repeats both checks locally. The fingerprint identifies the receipt contents. The share link carries the receipt in the URL fragment, which the browser keeps out of the HTTP request. Anyone who receives the link can read those inputs.

## Check a fresh installation

1. Install the published 1.1.0 bundle and open a fresh MCP client session. Verify that it lists the three fraction tools and three pipeline tools.
2. Ask the client to use `mathcase_check_fraction` for `n = 157` with denominators `40, 2094, 6575160`. Repeat with only the last denominator changed to `6575161`. The first call should return `IDENTITY_VERIFIED` and the second `IDENTITY_FALSE`.
3. Open each returned board URL. Check that the board shows the same denominators and verdict the tool returned. To document a replay, record the bundle SHA-256, client and version, both receipt SHA-256 values, and the board outcomes.
