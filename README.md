# MathCase hosted MCP preview

Use MathCase from a client that supports Streamable HTTP. Set the server URL to `https://mathcase-mcp.onrender.com/mcp`. You can [wake the instance or check its health](https://mathcase-mcp.onrender.com/healthz) in a browser. The public tools work without a MathCase account.

Try asking your client to check whether 4/157 equals 1/40 + 1/2094 + 1/6575160. Ask it to open the board link from the receipt. Increase the last denominator by one and run it again to see the verdict change.

Version 1.9.2 keeps eight generic tools and fourteen live cases. It also uses a versioned exact-arithmetic receipt: finite decimals such as `.5` are preserved, while factorial and recurring-decimal notation is declined instead of rewritten. Ask for the half-filled 8×8 Ising counts, an exact finite word problem, or whether `5y^2 - 4x^2 = 2z^2` has a nonzero integer solution. Exact checks return portable receipts; the word-problem route names the finite subtask and model assumptions. Saved Lean artifacts and the R0b fresh local worker are reported as evidence, not as a compiler running on the hosted service. [Client guide and full scope](https://github.com/DarthCeltic/MathCase/blob/main/docs/hosted-mcp.md)

For a checked explanation, use `quadratic-rational-roots` with coefficients `[1, -5, 6]`. The receipt now includes the discriminant, exact formula values and root substitutions. Replay recomputes the witness and returns the same explanation. A pipeline explanation reports whether current checker evidence exists.

Ask for the saved Lean goal trace for natural-number addition associativity. The evidence tool returns three recorded goal states and the failed rewrite control. The original and instrumented proofs passed in pinned Lean, which can rerun the public packet locally. [Lean trace and replay](https://github.com/DarthCeltic/MathCase/tree/c119a1eaf85cfd5014f5428f1410e35c8ff75e8e/proofs/r0b/teaching-trace-v1)

## Connect your client

Use the name `mathcase_preview` to keep this connection distinct from a local installation. The public MCP uses Streamable HTTP and requires no token.

| Client | Connection |
| --- | --- |
| Kiro IDE | Open **Kiro: Open user MCP config (JSON)** from the command palette. Add `"mathcase_preview": {"url": "https://mathcase-mcp.onrender.com/mcp"}` under `mcpServers` and save. [Kiro configuration](https://kiro.dev/docs/mcp/configuration/) |
| Antigravity IDE | In the Agent pane open **â€¦ â†’ MCP Servers â†’ Manage MCP Servers â†’ View raw config**. Add `"mathcase_preview": {"serverUrl": "https://mathcase-mcp.onrender.com/mcp"}` under `mcpServers`, save, and refresh. [Antigravity MCP](https://antigravity.google/docs/mcp?tab=ide) |
| Claude Code | In the IDE terminal run `claude mcp add --transport http --scope user mathcase_preview https://mathcase-mcp.onrender.com/mcp`. Open a fresh Claude Code session and check `/mcp`. [Claude Code MCP](https://code.claude.com/docs/en/mcp) |
| Codex | Run `codex mcp add mathcase_preview --url https://mathcase-mcp.onrender.com/mcp`, check `codex mcp list`, and open a fresh chat. [Codex MCP](https://developers.openai.com/codex/mcp) |

Paste this in the fresh chat to test the connection:

> Use the mathcase_preview server to call mathcase_check_fraction with n=157 and denominators 40, 2094, 6575160. Return its verdict, receipt SHA-256 and original board link. Change only the last denominator to 6575161, call the same tool again, and return the second verdict and board link. If the tool is unavailable, tell me.

## Self-host and verify

The Render Blueprint provisions one free Docker web service, generates its diagnostics token, and sets the extended toolset. Its health route is `/healthz`. Free instances can sleep. An ID-only pipeline uses the process cache. Save its latest checkpoint to restore it after a restart.

Run the following with Python 3.11 or later. It checks the fourteen catalog cases, exact-decimal receipts, the fixed finite Ising recomputation and replay, the exact modular-descent prompt and replay, the eight advertised tools, the operator diagnostics gate, changed-input controls, and separately pinned R66 source and public artifact snapshot links. Historical verification profiles remain available for archived deployments.

```sh
python -I -B verify_host.py https://mathcase-mcp.onrender.com/mcp --expect-version 1.9.2
```

## Operator diagnostics

Use the service's Environment settings to obtain `MATHCASE_DEBUG_TOKEN`. Send it as an Authorization bearer token to `GET /diagnostics` over HTTPS. Keep it out of client configurations and support tickets. When reporting a problem, include the response's `X-Request-ID`. Diagnostics report aggregate outcomes and timings since startup. The application log omits claims, receipt contents and request bodies.

## Public verification

The [previous eleven-tool run](verification/hosted-tools.json) records the deployed revision, tool discovery, 19 protocol calls, and receipt hashes. The test exposed its own example inputs. The public run record keeps the pipeline receipt digest and omits its temporary session ID. The [signed-out Chrome run](verification/fraction-boards.json) shows the two fraction results as a visitor sees them. Share a board using the original link returned by the tool.
