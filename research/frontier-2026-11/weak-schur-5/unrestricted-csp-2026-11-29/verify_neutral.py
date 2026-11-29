"""Fail-closed check for the archived neutral-order CSP record."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).parent


def need(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FAIL: {message}")


def main() -> int:
    data = json.loads((ROOT / "neutral-result.json").read_text(encoding="utf-8"))
    need(data.get("schema") == "mathcase-ws5-neutral-csp-search-v1", "schema")
    need(data.get("method") ==
         "all positions free; ascending color order; no published-seed preference",
         "method")
    row = data.get("result", {})
    need(row.get("n") == 208 and row.get("fixed_prefix") == 0, "scope")
    need(row.get("node_cap") == 500000 and row.get("nodes") == 500000,
         "exact node cap")
    need(row.get("status") == "UNKNOWN_NODE_LIMIT", "bounded status")
    need(row.get("most_fixed_after_propagation") == 141, "propagation record")
    need("candidate" not in row, "unexpected candidate")
    need(data.get("network") == "none" and data.get("lean_invoked") is False,
         "execution scope")
    print("PASS: archived neutral-order CSP record")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
