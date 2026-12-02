# Connect MathCase to your AI client

Add a Streamable HTTP server named `mathcase_preview` at **`https://mathcase-mcp.onrender.com/mcp`**. The free public preview needs no MathCase account or installation. It may take 20 seconds or longer to wake. If the first connection times out, [wake the service](https://mathcase-mcp.onrender.com/healthz) and retry.

| Client | Add the server |
| --- | --- |
| Claude Code | Run `claude mcp add --transport http --scope user mathcase_preview https://mathcase-mcp.onrender.com/mcp`. Start a new conversation and check `/mcp`. |
| Kiro | Add `"mathcase_preview": {"url": "https://mathcase-mcp.onrender.com/mcp"}` under `mcpServers` in the user MCP config. |
| Antigravity | Add `"mathcase_preview": {"serverUrl": "https://mathcase-mcp.onrender.com/mcp"}` under `mcpServers` in the server manager's raw config. Refresh the server list. |
| Codex | Run `codex mcp add mathcase_preview --url https://mathcase-mcp.onrender.com/mcp`, check `codex mcp list` and open a new chat. |

Ask your client to do this in a new conversation.

> Use mathcase_preview to call mathcase_check_fraction with n=157 and denominators 40, 2094, 6575160. Return the verdict, receipt SHA-256, and original board link. Increase the last denominator by one and return the second verdict and board link.

Open the first board and check that the verdict is `IDENTITY_VERIFIED`. The changed claim gives `IDENTITY_FALSE`. Each link contains the inputs, so its recipient can repeat the calculation. The hosted service receives the data you submit. Use the [local bundle](mathcase-mcp-fractions.md#download-a-local-mcp-bundle) for offline calculations after installation.

## What the service checks

Its eleven tools cover fractions, coordinate midpoints, exact rational arithmetic, receipt replay, and preparing a candidate Lean statement. To compile a Lean candidate, use a compatible local toolchain. Save any pipeline receipts you need before the free service restarts.

The [public protocol test record](https://github.com/DarthCeltic/MathCase/blob/2c3d9c87cc9ce936f3cde3967bc13a7cba5c2fbc/verification/hosted-tools.json) gives the serving revision, discovered tools and results across 19 calls. The [browser record](https://github.com/DarthCeltic/MathCase/blob/2c3d9c87cc9ce936f3cde3967bc13a7cba5c2fbc/verification/fraction-boards.json) checks both board verdicts. The protocol test exercises an MCP client directly. The table above gives setup instructions for each IDE.

For self-hosting and diagnostics, see the [pinned preview source and Render blueprint](https://github.com/DarthCeltic/MathCase/tree/2c3d9c87cc9ce936f3cde3967bc13a7cba5c2fbc). Download the [standalone verification script](https://raw.githubusercontent.com/DarthCeltic/MathCase/2c3d9c87cc9ce936f3cde3967bc13a7cba5c2fbc/verify_preview.py) and run it with Python 3.11 or newer.

```sh
python -I -B verify_preview.py https://mathcase-mcp.onrender.com/mcp
```

Expected final status is `PASS_PUBLIC_HTTPS_ELEVEN`. If a call fails, record the client, tool name, time, and request ID so a maintainer can trace the error. [Report a problem](https://github.com/DarthCeltic/MathCase/issues)
