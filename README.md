# MathCase hosted MCP preview

Use MathCase from a client that supports Streamable HTTP. Set the server URL to `https://mathcase-mcp.onrender.com/mcp`. You can [wake the instance or check its health](https://mathcase-mcp.onrender.com/healthz) in a browser. The public tools work without a MathCase account.

Try asking your client to check whether 4/157 equals 1/40 + 1/2094 + 1/6575160. Ask it to open the board link from the receipt. Increase the last denominator by one and run it again to see the verdict change.

The eleven tools cover Egyptian fractions, coordinate midpoints, exact rational arithmetic, arithmetic receipt replay, and a three-step workflow for preparing a Lean candidate. A candidate still needs a separate Lean compiler check. The [downloadable MathCase distribution](https://github.com/DarthCeltic/MathCase/releases) has its own version history.

## Connect your client

Use the name `mathcase_preview` to keep this connection distinct from a local installation. The public MCP uses Streamable HTTP and requires no token.

| Client | Connection |
| --- | --- |
| Kiro IDE | Open **Kiro: Open user MCP config (JSON)** from the command palette. Add `"mathcase_preview": {"url": "https://mathcase-mcp.onrender.com/mcp"}` under `mcpServers` and save. [Kiro configuration](https://kiro.dev/docs/mcp/configuration/) |
| Antigravity IDE | In the Agent pane open **… → MCP Servers → Manage MCP Servers → View raw config**. Add `"mathcase_preview": {"serverUrl": "https://mathcase-mcp.onrender.com/mcp"}` under `mcpServers`, save, and refresh. [Antigravity MCP](https://antigravity.google/docs/mcp?tab=ide) |
| Claude Code | In the IDE terminal run `claude mcp add --transport http --scope user mathcase_preview https://mathcase-mcp.onrender.com/mcp`. Open a fresh Claude Code session and check `/mcp`. [Claude Code MCP](https://code.claude.com/docs/en/mcp) |
| Codex | Run `codex mcp add mathcase_preview --url https://mathcase-mcp.onrender.com/mcp`, check `codex mcp list`, and open a fresh chat. [Codex MCP](https://developers.openai.com/codex/mcp) |

Paste this in the fresh chat to test the connection:

> Use the mathcase_preview server to call mathcase_check_fraction with n=157 and denominators 40, 2094, 6575160. Return its verdict, receipt SHA-256 and original board link. Change only the last denominator to 6575161, call the same tool again, and return the second verdict and board link. If the tool is unavailable, tell me.

## Self-host and verify

The Render Blueprint provisions one free Docker web service, generates its diagnostics token, and sets the extended toolset. Its health route is `/healthz`. Free instances can sleep. Pipeline sessions live in memory and expire on restart. Save the receipts you want to keep.

Run the following with Python 3.11 or later. It calls each of the eleven tools, verifies the receipt fingerprints and checks the changed-input controls.

```sh
python -I -B verify_preview.py https://mathcase-mcp.onrender.com/mcp
```

## Operator diagnostics

Use the service's Environment settings to obtain `MATHCASE_DEBUG_TOKEN`. Send it as an Authorization bearer token to `GET /diagnostics` over HTTPS. Keep it out of client configurations and support tickets. When reporting a problem, include the response's `X-Request-ID`. Diagnostics report aggregate outcomes and timings since startup. The application log omits claims, receipt contents and request bodies.

## Public verification

The [hosted tool run](verification/hosted-tools.json) records the deployed revision, tool discovery, 19 protocol calls, and receipt hashes. The test exposed its own example inputs. The public run record keeps the pipeline receipt digest and omits its temporary session ID. The [signed-out Chrome run](verification/fraction-boards.json) shows the two fraction results as a visitor sees them. Share a board using the original link returned by the tool. After reading a receipt the board replaces its URL fragment with `#board`.
