# MathCase tools over Streamable HTTP

This endpoint gives a compatible MCP client the three exact fraction tools plus
three bounded plain-text pipeline tools. Fraction results link to a board
receipt. Pipeline calls are local and model-neutral: no provider key, network
call, or paid credit is used, and ambiguous claims remain in review.

## Run locally

From the MathCase repository root, build the narrow Docker image and bind its port to loopback.

```sh
docker build -f deploy/mcp-http/Dockerfile -t mathcase-fractions-mcp .
docker run --rm -p 127.0.0.1:7860:7860 mathcase-fractions-mcp
```

Enter `http://127.0.0.1:7860/mcp` as a Streamable HTTP server URL in a compatible client. Try asking it to check `4/157` with denominators `40`, `2094` and `6575160`. The result should be `IDENTITY_VERIFIED`, with both cross-products equal to `2202941606400` and a link labeled **Open on your board**. Changing the last denominator to `6575161` should return `IDENTITY_FALSE`.

For source development, install the pinned MCP SDK with `python -m pip install -r requirements-mcp.txt`. Then run the focused tests from the repository root.

```sh
python -B -m unittest discover -s tests -p 'test_fraction_mcp*.py' -v
```

The HTTP tests use a real loopback socket. They cover 2025-11-25 initialization,
2026-07-28 client discovery, all six tools, fraction receipt parity with stdio,
pipeline continuation, and rejection of unsupported tools, invalid arguments,
unlisted origins and requests over 8 KiB. The transport returns JSON and keeps
no protocol sessions; pipeline sessions are bounded in process memory. It
answers standalone stream requests with HTTP 405.

## Host and verify

Deploy the image to an HTTPS container host using internal port 7860 and `GET /healthz` for the health check. Set `MATHCASE_MCP_PUBLIC_HOST` to the exact public hostname, with a port only when the proxy sends one in `Host`. The app enforces that value along with loopback values. Put ingress rate limits and request timeouts at the host. The container runs without credentials and copies only the public catalog, checker, adapter and license files. The visitor uses only the HTTPS endpoint in an MCP client.

Before sharing the URL, run the three-tool sequence above from another network against the deployed `/mcp` URL, including the changed denominator. Confirm the good receipt digest is `894e5a10a1ed91898bc6fd0f58e24e5449fc275e55a079f7039586ad68495b02` and open the returned board link. Allow for a cold start if the host sleeps. The `/healthz` response checks process availability. Use the tool calls to check the deployment itself.

## MCP Registry

The GitHub-owned Registry name is `io.github.DarthCeltic/mathcase-fractions`. MathCase also ships a [local MCP bundle](../mcp-bundle/README.md) under that name. Once the public HTTPS endpoint passes the check above, use the official server schema and a `remotes` entry with type `streamable-http` and that verified URL. An installed `mcp-publisher validate` can check `server.json` before owner publication. [Official remote server metadata guide](https://modelcontextprotocol.io/registry/remote-servers)
