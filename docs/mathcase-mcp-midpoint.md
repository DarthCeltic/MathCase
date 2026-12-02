# Check a coordinate-midpoint case in your MCP client

The local MathCase MCP connector now has a second, local-only family for the
right-triangle midpoint question. It uses the same exact integer calculation as
the public board at
[`visitor/midpoint.html`](https://darthceltic.github.io/mathcase/visitor/midpoint.html).
The family is not exposed by the hosted HTTP service or the installable fraction
bundle yet; no endpoint is advertised for it.

Ask a connected local client:

> Find the MathCase right-triangle midpoint case, then check A=[0,0], B=[1,0], C=[0,2].

The client can call `mathcase_find_midpoint_case`,
`mathcase_get_midpoint_evidence`, and `mathcase_check_midpoint`. The last tool
takes three two-item integer lists, with each coordinate in `[-1000000,1000000]`.
For the worked input it returns `RIGHT_ANGLE_EQUAL_DISTANCES`, the exact dot
product and doubled-midpoint squared distances, a receipt, and the board URL.

Use this negative control:

```json
{"A":[0,0],"B":[1,0],"C":[1,2]}
```

It returns `NOT_RIGHT_ANGLE` with a distinct receipt. A shifted-origin example,
`A=[7,-3], B=[8,-3], C=[7,-1]`, returns the same exact distances as the worked
input. Invalid, non-integer, or out-of-range coordinates are refused with the
stable code `MIDPOINT_INPUT_INVALID`.

The connector keeps each raw coordinate value at the pinned MCP SDK boundary:
the generated schema still advertises a two-item integer array, while the
checker—not Pydantic's coercion—decides whether each supplied value is an
actual integer coordinate. JSON-text containers such as `"[0,0]"`, booleans,
numeric strings, and floats are therefore refused rather than silently
converted.

The receipt pins checker version `mathcase-coordinate-midpoint-case-v1`, the
public theorem source
[`GeometryGeneral.lean`](https://github.com/DarthCeltic/MathCase/blob/5c581a3d79b49eaba2ed40ed028b66c4d384eb1c/reproduction/coordinate-right-triangle-midpoint-general-v1/GeometryGeneral.lean),
and source SHA-256
`5c681f34857d51e38e23f8de86aeea29a38eb685c20a5d692d09ff32cf8e0261`. The
receipt says `exact integer arithmetic; no Lean process run`: it checks the
supplied integer example and does not create a new formal proof for each input.

The local tool's `board_url` is a share link containing the compact receipt in
the URL fragment. The board verifies that fingerprint and recomputes the stored
result on load. You can also use **Load a result receipt** for a downloaded JSON
file; after loading, **Check this case** recomputes the arithmetic.

The deployed midpoint HTML and JavaScript are pinned in the
[Pages provenance manifest](mathcase-pages-provenance-v1.json). Run `python -I -B scripts/verify_mathcase_pages_provenance.py` from the repository root to compare the live and pinned bytes before relying on a copied board asset.

## Local setup

Use the same local stdio entry from the fraction guide:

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

The existing fraction tools and their hosted HTTP service are unchanged. This
local midpoint addition is a product prototype until a separately reviewed
receipt/import contract and a hosting decision exist.
