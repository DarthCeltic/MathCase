# MathCase hosted MCP preview

Use MathCase from a client that supports Streamable HTTP. Set the server URL to `https://mathcase-mcp.onrender.com/mcp`. You can [wake the instance or check its health](https://mathcase-mcp.onrender.com/healthz) in a browser. The public tools work without a MathCase account.

Try asking your client to check whether 4/157 equals 1/40 + 1/2094 + 1/6575160. Ask it to open the board link from the receipt. Increase the last denominator by one and run it again to see the verdict change.

The eleven tools cover Egyptian fractions, coordinate midpoints, exact rational arithmetic, arithmetic receipt replay, and a three-step workflow for preparing a Lean candidate. A candidate still needs a separate Lean compiler check. The [downloadable MathCase distribution](https://github.com/DarthCeltic/MathCase/releases) has its own version history.

## Self-host and verify

The Render Blueprint provisions one free Docker web service, generates its diagnostics token, and sets the extended toolset. Its health route is `/healthz`. Free instances can sleep. Pipeline sessions live in memory and expire on restart. Save the receipts you want to keep.

Run the following with Python 3 after replacing HOST with the assigned hostname. It checks MCP discovery, both fraction verdicts and the board receipt fingerprints.

```sh
python -I -B verify_host.py https://HOST/mcp
```

## Operator diagnostics

Use the service's Environment settings to obtain `MATHCASE_DEBUG_TOKEN`. Send it as an Authorization bearer token to `GET /diagnostics` over HTTPS. Keep it out of client configurations and support tickets. When reporting a problem, include the response's `X-Request-ID`. Diagnostics report aggregate outcomes and timings since startup. The application log omits claims, receipt contents and request bodies.
