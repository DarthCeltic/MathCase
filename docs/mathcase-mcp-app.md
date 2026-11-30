# Check a fraction inline

Connect MathCase using the [MCP setup guide](mathcase-mcp-fractions.md). In a host that supports MCP Apps, ask it to run the fraction tool with the worked example.

> Use MathCase to check whether 4/157 equals 1/40 + 1/2094 + 1/6575160.

The card opens with the tool inputs and exact verdict. Edit any of the four inputs and select **Check equality**. Changing the last denominator to 6575161 should give **False**. The card sends decimal strings to the same MathCase tool used for the initial check.

Select **Open on your board** to replay the result in MathCase. If your host does not open external links, the card selects the exact link for copying. **Exact calculation and board link** also shows both integer products. The link carries the supplied inputs, verdict and receipt fingerprint in the URL fragment.

The check covers one proposed equality with n ≥ 2 and three distinct positive denominators, each at most 80 digits. Clients without MCP Apps can use the tool's text and structured results, including **board_url**.

## Replay the connector checks

Run the focused tests from the repository root using the pinned MCP dependency.

```powershell
uv run --no-project --with-requirements requirements-mcp.txt python -B -m unittest discover -s tests -p "test_fraction_mcp*.py"
```

The suite checks UI metadata, the HTML resource and identical tool results in clients with and without MCP Apps. The client renders `ui://mathcase/fraction-identity-v1.html` in its sandbox and proxies checks and board navigation over the MCP Apps protocol. The resource has no external dependencies or direct network requests. [MCP Apps specification](https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx) · [Python SDK guide](https://py.sdk.modelcontextprotocol.io/advanced/apps/)
