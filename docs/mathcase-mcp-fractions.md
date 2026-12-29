# Check a fraction or midpoint case in your MCP client

**Installing a MathCase bundle?** The checked-in [`manifest.json`](../deploy/mcp-bundle/manifest.json) is the source of truth for the current version and tool list; at this revision the bundle is `1.23.0` with 11 tools. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.11 or later before opening it. Restart your client so it can find `uv`. If it reports that the command is missing (`ENOENT` on some clients), check `uv --version` in a new terminal and use the absolute path to the executable in a stdio configuration. Allow internet access for the first dependency download.

For the coordinate midpoint family, see the separate
[midpoint MCP guide](mathcase-mcp-midpoint.md). The same connector now also
exposes the [plain-text pipeline](mathcase-mcp-pipeline.md); its automatic
formalizer is conservative and uses no provider credits.

[Open the worked example on your board](https://darthceltic.github.io/mathcase/visitor/#fraction-receipt=eyJzY2hlbWEiOiJtYXRoY2FzZS1mcmFjdGlvbi1pZGVudGl0eS12MSIsIm4iOiIxNTciLCJkZW5vbWluYXRvcnMiOlsiNDAiLCIyMDk0IiwiNjU3NTE2MCJdLCJ2ZXJkaWN0IjoiSURFTlRJVFlfVkVSSUZJRUQiLCJyZWNlaXB0X3NoYTI1NiI6Ijg5NGU1YTEwYTFlZDkxODk4YmM2ZmQwZjU4ZTI0ZTU0NDlmYzI3NWU1NWEwNzlmNzAzOTU4NmFkNjg0OTViMDIifQ).

Ask your client to check this claim and return the tool's **Open on your board** link.

> Use MathCase MCP to check whether 4/157 equals 1/40 + 1/2094 + 1/6575160. Give me the verdict and the board_url as a clickable link.

Open the returned link. Your board checks the fingerprint and repeats the integer calculation before opening the result as a separate claim. Select **See the exact calculation** to inspect the two integer products. The same receipt can be downloaded and reopened using **Open a fraction receipt**.

### Board source and deployment pin

The [deployment manifest](mathcase-pages-provenance-v1.json) records the Pages commit, byte counts, and SHA-256 digests of the fraction and midpoint board assets. From the repository root, run `python -I -B scripts/verify_mathcase_pages_provenance.py` to compare the live assets with the pinned Git source. A mismatch identifies the asset for review.

For a negative control, replace `6575160` with `6575161`. The board will show that the two sides are unequal.

## Download a local MCP bundle

Install Python 3.11 or newer and uv. On Windows run `winget install --id astral-sh.uv -e`, or use [the installation instructions for your platform](https://docs.astral.sh/uv/getting-started/installation/). Restart the MCP client after installing uv. The first local start needs internet access. For an install-free client connection use the [hosted preview](hosted-mcp.md).

Find **MathCase Exact Checks + Pipeline** in clients that index the [official MCP Registry record](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.DarthCeltic%2Fmathcase-fractions/versions/latest). The registry can lag GitHub. To compare versions, open the [release notes](https://github.com/DarthCeltic/MathCase/releases/latest) and the registry entry. The manifest in this checkout describes the source version.

For a local install, download [mathcase-fractions.mcpb](https://github.com/DarthCeltic/MathCase/releases/latest/download/mathcase-fractions.mcpb) and [SHA256SUMS](https://github.com/DarthCeltic/MathCase/releases/latest/download/SHA256SUMS) from the same release. Run `Get-FileHash ./mathcase-fractions.mcpb -Algorithm SHA256` in PowerShell or `shasum -a 256 mathcase-fractions.mcpb` on macOS. Compare all 64 hex characters with the bundle row, ignoring case. Stop on any mismatch. For a repeatable setup, save the tag, hash and downloaded files together.

Use the [MathCase Exact Checks + Pipeline download](https://github.com/DarthCeltic/MathCase/releases/latest) in a client that supports MCP bundles. The release page shows the version you are downloading. If it is older than the version on this page, build the bundle from source with the two commands in the bundle guide. Install `uv` and Python 3.11 or later first. For other MCP clients, extract the bundle and use the launch configuration in its manifest. [Bundle setup and reproducible build](../deploy/mcp-bundle/README.md)

For a client that takes a command and arguments, extract the `.mcpb` as a ZIP. In its stdio settings, set the command to `uv` (or its absolute path) and enter the arguments below, replacing `C:/path/to/extracted-bundle` with the directory containing `manifest.json`. Keep each array element as one argument, including paths with spaces.

```json
["run", "--project", "C:/path/to/extracted-bundle", "C:/path/to/extracted-bundle/server.py"]
```

To serve MathCase over the network you administer, use the [Streamable HTTP container](../deploy/mcp-http/README.md). Clients connect to that host’s `/mcp` address. MathCase uses exact arithmetic locally in the MCP process, so the model and provider are choices made in the client.

## Connect your client

These examples launch the source connector. To test the current bundle, use its extracted directory and launch arguments above in the same client settings. For the source connector, clone [MathCase](https://github.com/DarthCeltic/MathCase), install [uv](https://docs.astral.sh/uv/getting-started/installation/), and use a local Python 3.11 or later. Replace `C:/path/to/MathCase` below with the absolute path to your checkout. The executable must be visible to the client. You can use the absolute path to `uv.exe` on Windows. The first launch installs the pinned MCP and Z3 dependencies.

In your own project, **Antigravity IDE** can use an enabled workspace plugin containing `.agents/plugins/mathcase/plugin.json` (for example, `{\"name\":\"mathcase\"}`) and `.agents/plugins/mathcase/mcp_config.json`, or you can add the entry through **Manage MCP Servers → View raw config**. For **Kiro**, put the same entry in `.kiro/settings/mcp.json` through **Open workspace MCP config (JSON)**. Preserve any other entries in the file.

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

- `mathcase_find_case(question)` finds `egyptian-fractions` for a fraction question.
- `mathcase_get_evidence(case_id)` returns the case statement, scope, a known example and pinned catalog and citation links.
- `mathcase_check_case` takes the case ID `egyptian-fractions` and an `inputs` object. Supply `n` and the three denominators as decimal strings of up to 80 digits. The checker accepts `n >= 2` and distinct positive denominators, sorts the denominators and returns `IDENTITY_VERIFIED` or `IDENTITY_FALSE` for that equality. The interactive fraction card also exposes `mathcase_check_fraction`.

The bundle also includes `mathcase_start_pipeline`,
`mathcase_continue_pipeline`, and `mathcase_pipeline_status`. Those tools do
not call a model. They return an exact arithmetic candidate or a
`NEEDS_FORMALIZATION_REVIEW` teaching stage, then let a user attach a result,
report a debugging issue, request an explanation, or revise the claim. The [hosted service](hosted-mcp.md) currently exposes its eleven-tool `extended` surface over HTTPS; guided-session tools remain source-stdio only until their receipt-linking acceptance gate is released.

The receipt describes one equality. The checker compares `4*x*y*z` with `n*(x*y + x*z + y*z)`. The receipt fingerprint covers the compact UTF-8 JSON object with fields `schema`, `n`, `denominators`, and `verdict` in that order. The board repeats both checks locally. The fingerprint identifies the receipt contents. The share link carries the receipt in the URL fragment, which the browser keeps out of the HTTP request. Anyone who receives the link can read those inputs.

## Check a fresh installation

1. Install the bundle and open a fresh MCP client session. Verify that the tools it lists match `manifest.json`, including `mathcase_check_case` and `mathcase_replay`.
2. Call `mathcase_check_case` with `{"case_id":"egyptian-fractions","inputs":{"n":"157","denominators":["40","2094","6575160"]}}`. Repeat with the last denominator changed to `"6575161"`. The first call should return `IDENTITY_VERIFIED` and the second `IDENTITY_FALSE`.
3. Open each returned board URL. Check that the board shows the same denominators and verdict the tool returned. To document a replay, record the bundle SHA-256, client and version, both receipt SHA-256 values, and the board outcomes.
