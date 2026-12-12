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
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_RAMSEY_NOTATION = re.compile(r"\br\s*\(\s*([0-9]+)\s*,\s*([0-9]+)\s*\)", re.IGNORECASE)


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
        external_ids = entry.get("external_ids")
        if external_ids is not None:
            source = external_ids.get("formal_conjectures") if isinstance(external_ids, dict) else None
            if (
                not isinstance(source, dict)
                or not all(isinstance(source.get(key), str) and source[key] for key in ("repository", "commit", "declaration", "file"))
                or not re.fullmatch(r"[0-9a-f]{40}", source["commit"])
                or not isinstance(external_ids.get("arxiv"), list)
                or not isinstance(external_ids.get("oeis"), list)
                or not isinstance(external_ids.get("relation"), str)
                or not (external_ids.get("erdos_problem") is None or isinstance(external_ids["erdos_problem"], int))
            ):
                raise RuntimeError("MathCase case registry contains invalid external IDs")
        package_contract = entry.get("package_contract")
        if package_contract is not None:
            required = {
                "schema", "manifest_package_id", "directory_id", "id_matches_directory",
                "version", "path", "sha256", "claim_scope",
                "evidence_class", "checker", "input_count", "output_count",
                "execution_mode",
            }
            if not isinstance(package_contract, dict) or not required.issubset(package_contract):
                raise RuntimeError("MathCase case registry contains an invalid package contract")
            if package_contract.get("schema") != "mathcase-package-v1":
                raise RuntimeError("MathCase case registry contains an unsupported package contract")
            if package_contract.get("directory_id") != entry["id"]:
                raise RuntimeError("MathCase package contract directory ID is invalid")
            if not isinstance(package_contract.get("manifest_package_id"), str) or not package_contract["manifest_package_id"]:
                raise RuntimeError("MathCase package contract manifest ID is invalid")
            if not isinstance(package_contract.get("id_matches_directory"), bool):
                raise RuntimeError("MathCase package contract ID-match flag is invalid")
            if package_contract["id_matches_directory"] != (package_contract["manifest_package_id"] == entry["id"]):
                raise RuntimeError("MathCase package contract directory binding is invalid")
            if not isinstance(package_contract.get("path"), str) or not package_contract["path"].startswith("reproduction/"):
                raise RuntimeError("MathCase package contract path must stay inside reproduction/")
            if not isinstance(package_contract.get("sha256"), str) or not _SHA256.fullmatch(package_contract["sha256"]):
                raise RuntimeError("MathCase package contract digest is invalid")
            if not isinstance(package_contract.get("checker"), dict):
                raise RuntimeError("MathCase package contract checker is invalid")
            if not isinstance(package_contract.get("input_count"), int) or package_contract["input_count"] < 1:
                raise RuntimeError("MathCase package contract input count is invalid")
            if not isinstance(package_contract.get("output_count"), int) or package_contract["output_count"] < 1:
                raise RuntimeError("MathCase package contract output count is invalid")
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


COMMON_WORDS = frozenset((
    "the", "an", "is", "are", "was", "were", "be", "of", "to", "in", "on", "at", "and", "or", "for", "it",
    "this", "that", "what", "which", "who", "how", "why", "when", "where", "do", "does", "can", "you", "me",
    "my", "we", "with", "as", "by", "from", "if", "so", "no", "not", "please", "tell", "about",
))


def ramsey_pairs(text: str) -> set[tuple[str, str]]:
    """Keep both written parameters together when matching saved Ramsey cases."""
    return set(_RAMSEY_NOTATION.findall(text))


def search(query: str = "", *, legacy: bool = False) -> list[dict[str, Any]]:
    needle = query.strip().casefold()
    if not needle:
        return list(load()["entries"])
    # Match meaningful words rather than requiring a whole natural-language
    # question to occur verbatim.  This keeps discovery useful for phrases
    # such as "Paley R(6,6) graph" while avoiding one-letter punctuation noise.
    # Keep both Ramsey parameters together: dropping their single digits
    # would lose R(6,6), or let a Paley query for R(7,7) match R(6,6).
    pairs = set() if legacy else ramsey_pairs(needle)
    token_source = needle if legacy else _RAMSEY_NOTATION.sub(" ", needle)
    tokens = [token for token in re.findall(r"[a-z0-9]+", token_source) if len(token) >= 2]
    if len(pairs) == 1:
        # Navigation words apply only to one explicitly named Ramsey pair.
        # Mathematical qualifiers and numbers still have to match the record.
        search_words = COMMON_WORDS | {
            "find", "show", "prove", "proof", "proofs", "record", "records", "evidence",
            "verify", "check", "recheck", "replay", "reproduce", "validate", "saved", "known", "bounds",
        }
        tokens = [token for token in tokens if token not in search_words]
    if not pairs and (not tokens or all(token in COMMON_WORDS for token in tokens)):
        # Question words alone ("the", "what is") name no package.
        return []
    return [
        row for row in load()["entries"]
        if all(token in " ".join(
            (row.get("id", ""), row.get("title", ""), row.get("purpose", ""), row.get("path", ""))
        ).casefold() for token in tokens)
        and pairs.issubset(ramsey_pairs(" ".join(
            (row.get("id", ""), row.get("title", ""), row.get("purpose", ""))
        ).casefold()))
    ]


# What a visitor is told about the registry.  The other counters in the summary are the
# maintainers' audit of the packages (missing READMEs, receiptless packages, manifest ids);
# they stay in the registry file and in audit_counters(), not in a public reply.
PUBLIC_SUMMARY_KEYS = ("packages", "runnable", "documented", "orphaned", "cataloged", "indexed", "runner_wired")


def summary() -> dict[str, Any]:
    registry = load()
    return {
        "schema": registry["schema"],
        "source_revision": registry["source_revision"],
        **{key: registry["summary"][key] for key in PUBLIC_SUMMARY_KEYS},
    }


def audit_counters() -> dict[str, Any]:
    """The full maintainers' summary, for tests and the registry builder; never put in a reply."""
    registry = load()
    return {
        "schema": registry["schema"],
        "source_revision": registry["source_revision"],
        **registry["summary"],
    }


def package_contract_summary(contract: dict[str, Any] | None) -> dict[str, Any] | None:
    """Return bounded package-v1 metadata safe for discovery responses.

    Full input/output bindings remain in the package index and evidence card.
    Discovery only needs the manifest identity, claim/evidence labels, and the
    recorded checker boundary; keeping it compact prevents a no-query catalog
    response from embedding every file hash.
    """
    if not isinstance(contract, dict):
        return None
    checker = contract.get("checker")
    compact_checker: dict[str, Any] = {}
    if isinstance(checker, dict):
        # Discovery is intentionally bounded.  The full checker binding remains
        # in the package manifest/index; the catalog only needs the runnable
        # command and its runtime identity.
        for key in ("command", "runtime", "version"):
            if key in checker:
                compact_checker[key] = checker[key]
    return {
        key: contract[key]
        for key in (
            "schema", "version", "path", "sha256", "claim_scope", "evidence_class",
            "execution_mode",
        )
        if key in contract
    } | {"checker": compact_checker}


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

