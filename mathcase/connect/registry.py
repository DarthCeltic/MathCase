"""Read-only access to the generated reproduction-package registry."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = PROJECT_ROOT / "reproduction" / "CASE_REGISTRY.json"
SCHEMA = "mathcase-case-registry-v1"


@lru_cache(maxsize=1)
def load() -> dict[str, Any]:
    """Load and validate the committed registry without executing package code."""
    try:
        registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("MathCase case registry is unavailable or invalid") from exc
    if registry.get("schema") != SCHEMA or not isinstance(registry.get("entries"), list):
        raise RuntimeError("MathCase case registry has an unsupported schema")
    ids: list[str] = []
    for entry in registry["entries"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            raise RuntimeError("MathCase case registry contains an invalid entry")
        ids.append(entry["id"])
    if len(ids) != len(set(ids)):
        raise RuntimeError("MathCase case registry contains duplicate IDs")
    return registry


def entries(*, status: str | None = None, capability: str | None = None) -> list[dict[str, Any]]:
    rows = load()["entries"]
    return [
        row for row in rows
        if (status is None or row["status"] == status)
        and (capability is None or row["capability"] == capability)
    ]


def get(package_id: str) -> dict[str, Any] | None:
    if not isinstance(package_id, str):
        return None
    return next((row for row in load()["entries"] if row["id"] == package_id), None)


def search(query: str = "") -> list[dict[str, Any]]:
    needle = query.strip().casefold()
    if not needle:
        return list(load()["entries"])
    # Match meaningful words rather than requiring a whole natural-language
    # question to occur verbatim.  This keeps discovery useful for phrases
    # such as "Paley R(6,6) graph" while avoiding one-letter punctuation noise.
    tokens = [token for token in re.findall(r"[a-z0-9]+", needle) if len(token) >= 2]
    if not tokens:
        return []
    return [
        row for row in load()["entries"]
        if all(token in " ".join(
            (row.get("id", ""), row.get("title", ""), row.get("purpose", ""), row.get("path", ""))
        ).casefold() for token in tokens)
    ]


def summary() -> dict[str, Any]:
    registry = load()
    return {
        "schema": registry["schema"],
        "source_revision": registry["source_revision"],
        **registry["summary"],
    }


def package_for_connector(case_id: str) -> dict[str, Any] | None:
    """Return the package most closely tied to an existing generic connector.

    The connector has a few live cases that predate the reproduction registry
    (rational arithmetic, linear SMT, and kit-order).  They intentionally return
    no package rather than inventing a relationship.
    """
    mapping = {
        "egyptian-fractions": "egyptian-fractions-v9",
        "right-triangle-midpoint": "coordinate-right-triangle-midpoint-v1",
        "right-triangle-midpoint-general": "coordinate-right-triangle-midpoint-general-v1",
        "ising-fixed-density": "ising-fixed-density-log-concavity-v1",
        "ramsey-r55": "ramsey-r55-lean-v1",
        "ramsey-r66": "ramsey-r66-paley101-v1",
        "collatz-23-14": "collatz-parity-envelopes-2026-11-v1",
    }
    package_id = mapping.get(case_id)
    return get(package_id) if package_id else None

