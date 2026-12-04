"""Discover and run supported checks without exposing new MCP tools for each case."""

from __future__ import annotations

import json
import re
from typing import Any

from mathcase import case
from mathcase.connect import (
    calculus,
    concrete_math,
    fractions,
    kit_order,
    midpoint,
    orbital,
    probability,
    projection,
    prime_sqrt2,
    receipt_adapter,
    receipt_tools,
    registered_replay,
    registry,
)


ARITHMETIC = "rational-arithmetic"
LINEAR = "linear-integer-implication"
TITLES = {
    fractions.CASE_ID: "Check a unit-fraction identity",
    midpoint.CASE_ID: "Check a right triangle's midpoint",
    ARITHMETIC: "Check an exact rational equality",
    LINEAR: "Prove an integer linear implication or find a counterexample",
    kit_order.CASE_ID: "Find the minimum whole-pack order for usable kits",
    probability.CASE_ID: "Check an exact fair-trial probability",
    calculus.CASE_ID: "Check an exact derivative of a polynomial",
    orbital.CASE_ID: "Check a units-aware orbital model relation",
    concrete_math.CASE_ID: "Check exact everyday integer and unit operations",
}


def _registry_pointer(case_id: str) -> dict[str, Any]:
    package = registry.package_for_connector(case_id)
    if package is None:
        return {
            "kind": "connector-only",
            "note": "This live connector predates the reproduction registry; no package relationship is inferred.",
        }
    return {
        "kind": "reproduction-package",
        "package_id": package["id"],
        "path": package["path"],
        "status": package["status"],
        "capability": package["capability"],
        "evidence_class": package["evidence_class"],
        "package_contract": package.get("package_contract"),
        "pointers": package["pointers"],
    }


def registry_summary() -> dict[str, Any]:
    return registry.summary()


def _registry_cases() -> list[dict[str, Any]]:
    """Project the package inventory without making archives look live."""
    return [
        _registry_discovery_case(row)
        for row in registry.entries()
    ]


def _registry_discovery_case(row: dict[str, Any]) -> dict[str, Any]:
    """Keep the list response bounded; full pointers belong to get_evidence."""
    package_id = row["id"]
    live = registered_replay.is_live(package_id) and row["status"] == "runnable"
    if live:
        availability = "live"
        tool = "mathcase_check_case"
        checker_surface = "mathcase_check_case with inputs {action: run}"
    elif package_id in registered_replay.FLAGSHIPS or row["status"] == "runnable" or row.get("package_contract"):
        availability = "package-replay"
        tool = "mathcase_get_evidence"
        checker_surface = "package-local replay; not a live catalog checker"
    else:
        availability = "explain-only"
        tool = "mathcase_get_evidence"
        checker_surface = "documentation and source pointers; no live checker"
    return {
        "case_id": package_id,
        "package_id": package_id,
        "title": row["title"],
        "purpose": row["purpose"],
        "status": row["status"],
        "capability": row["capability"],
        "evidence_class": row["evidence_class"],
        "runner_wired": row["runner_wired"],
        "availability": availability,
        "live_checker": live,
        "tool": tool,
        "checker_surface": checker_surface,
        "path": row["path"],
        "replay_command": row["pointers"].get("replay_command", ""),
        "package_contract": registry.package_contract_summary(row.get("package_contract")),
    }


def _registry_case(row: dict[str, Any]) -> dict[str, Any]:
    """Return one honest discovery row for a retained reproduction package."""
    package_id = row["id"]
    # A native adapter is not enough to make a documented/archive entry look
    # live.  The registry status is the release gate; documented packages may
    # still be replayed through the envelope, but remain package-replay in the
    # user-facing catalog until their runnable status is restored.
    live = registered_replay.is_live(package_id) and row["status"] == "runnable"
    if live:
        availability = "live"
        tool = "mathcase_check_case"
        checker_surface = "mathcase_check_case with inputs {action: run}"
    elif package_id in registered_replay.FLAGSHIPS or row["status"] == "runnable" or row.get("package_contract"):
        availability = "package-replay"
        tool = "mathcase_get_evidence"
        checker_surface = "package-local replay; not a live catalog checker"
    else:
        availability = "explain-only"
        tool = "mathcase_get_evidence"
        checker_surface = "documentation and source pointers; no live checker"
    return {
        "case_id": package_id,
        "package_id": package_id,
        "title": row["title"],
        "purpose": row["purpose"],
        "status": row["status"],
        "capability": row["capability"],
        "evidence_class": row["evidence_class"],
        "runner_wired": row["runner_wired"],
        "availability": availability,
        "live_checker": live,
        "tool": tool,
        "checker_surface": checker_surface,
        "path": row["path"],
        "pointers": row["pointers"],
        "replay_command": row["pointers"].get("replay_command", ""),
        "package_contract": row.get("package_contract"),
    }


def find_case(question: str = "") -> dict:
    if not isinstance(question, str) or len(question) > 500:
        raise projection.ConnectRefusal("QUESTION_INVALID", "Use at most 500 characters.")
    query = question.strip().casefold()
    registry_matches = []
    if query:
        candidates = []
        for module in (fractions, midpoint, probability, calculus, orbital, concrete_math):
            if module.find_case(query)["data"]["matches"]:
                candidates.append(module.CASE_ID)
        if ARITHMETIC in query or "=" in query or re.search(r"\b(arithmetic|rational|equality|calculate)\b", query):
            candidates.append(ARITHMETIC)
        if LINEAR in query or re.search(r"\b(smt|z3|linear|implication|inequality|counterexample)\b", query):
            candidates.append(LINEAR)
        if kit_order.CASE_ID in query or re.search(r"\b(kit|kits|pack|packs)\b", query):
            candidates.append(kit_order.CASE_ID)
        registry_matches = [_registry_discovery_case(row) for row in registry.search(query)]
    else:
        candidates = list(TITLES)
    matches = [{"case_id": key, "title": TITLES[key], "tool": "mathcase_check_case", "availability": "live"} for key in candidates]
    known = {row["case_id"] for row in matches}
    matches.extend(row for row in registry_matches if row["case_id"] not in known)
    return projection.envelope(
        {
            "matches": matches,
            "registry_matches": registry_matches,
            "registry": registry.summary(),
            "registry_cases": _registry_cases(),
            "flagship_replays": registered_replay.summary(),
        },
        sources=["reproduction/CASE_REGISTRY.json"],
    )


def _unsupported() -> projection.ConnectRefusal:
    return projection.ConnectRefusal("CASE_UNSUPPORTED", "Use mathcase_find_case to list supported case IDs.")


def get_evidence(case_id: str) -> dict:
    if case_id == fractions.CASE_ID:
        result = fractions.get_evidence(case_id)
        result["data"]["registry"] = _registry_pointer(case_id)
        return result
    if case_id == midpoint.CASE_ID:
        result = midpoint.get_evidence(case_id)
        coordinate = {"type": "array", "minItems": 2, "maxItems": 2, "items": {"type": "integer"}}
        result["data"]["input_schema"] = {
            "type": "object", "properties": {key: coordinate for key in ("A", "B", "C")},
            "required": ["A", "B", "C"], "additionalProperties": False,
        }
        result["data"]["registry"] = _registry_pointer(case_id)
        return result
    if case_id in (probability.CASE_ID, calculus.CASE_ID, orbital.CASE_ID):
        module = {
            probability.CASE_ID: probability,
            calculus.CASE_ID: calculus,
            orbital.CASE_ID: orbital,
        }[case_id]
        result = module.get_evidence(case_id)
        result["data"]["registry"] = _registry_pointer(case_id)
        return result
    if case_id == concrete_math.CASE_ID:
        result = concrete_math.get_evidence(case_id)
        result["data"]["registry"] = _registry_pointer(case_id)
        return result
    if case_id == LINEAR:
        from mathcase.connect import linear_smt
        result = linear_smt.evidence()
        result["data"]["registry"] = _registry_pointer(case_id)
        return result
    if case_id == kit_order.CASE_ID:
        result = kit_order.evidence()
        result["data"]["registry"] = _registry_pointer(case_id)
        return result
    if registry.get(case_id) is not None:
        return _package_evidence(case_id)
    if case_id != ARITHMETIC:
        raise _unsupported()
    result = projection.envelope({
        "case_id": ARITHMETIC, "scope": "Closed equalities of exact rational expressions.",
        "example_input": {"claim": "(7/12 + 5/18) * 36 = 31"},
        "citation": receipt_tools.SOURCE,
    }, sources=[receipt_tools.SOURCE])
    result["data"]["registry"] = _registry_pointer(case_id)
    return result


def _package_evidence(case_id: str) -> dict:
    package = registry.get(case_id)
    if package is None:
        raise _unsupported()
    row = _registry_case(package)
    live = row["live_checker"]
    bridge = registered_replay.describe(case_id) if case_id in registered_replay.BRIDGE_RECORDS else None
    bridge_contract = None
    if bridge is not None:
        bridge_contract = {
            "command": bridge["command"],
            "input_schema": bridge.get("input_schema"),
            "receipt_format": bridge.get("receipt_format"),
            "evidence_class": bridge.get("evidence_class"),
            "source": bridge.get("source"),
            "toolchain": bridge.get("toolchain"),
            "claim_boundary": bridge.get("claim_boundary"),
        }
    readme = package["pointers"].get("readme", "")
    replay_command = bridge["command"] if bridge is not None else package["pointers"].get("replay_command", "")
    if live:
        changed_input = {
            "available": True,
            "mode": "live-checker",
            "instruction": (
                "Change one declared input in a disposable request, run the bounded checker again, "
                "and replay the new receipt. Keep the original receipt unchanged."
            ),
        }
    elif row["availability"] == "package-replay":
        changed_input = {
            "available": False,
            "mode": "package-local",
            "instruction": (
                "This catalog does not expose a changed-input action. If the package README permits it, "
                "use a disposable copy and its pinned command; do not present the archive as a live check."
            ),
        }
    else:
        changed_input = {
            "available": False,
            "mode": "explain-only",
            "instruction": "No checker action is exposed; inspect the source pointers and leave the claim open.",
        }
    return projection.envelope(
        {
            "case_id": case_id,
            "package_id": case_id,
            "title": package["title"],
            "purpose": package["purpose"],
            "status": package["status"],
            "capability": package["capability"],
            "evidence_class": package["evidence_class"],
            "package_contract": package.get("package_contract"),
            "path": package["path"],
            "pointers": package["pointers"],
            "bridge": bridge_contract,
            "availability": row["availability"],
            "live_checker": row["live_checker"],
            "presentation": {
                "quick_answer": f"{package['title']} ({row['availability']}).",
                "why_it_matters": package["purpose"],
                "guided_path": [
                    "Read the package purpose and evidence class.",
                    "Open the pinned README and inputs before running anything.",
                    "Use the package replay command and keep its receipt unchanged.",
                    "Compare the result with the stated claim boundary.",
                ],
                "technical_detail": {
                    "status": package["status"],
                    "capability": package["capability"],
                    "evidence_class": package["evidence_class"],
                    "package_contract": package.get("package_contract"),
                    "replay_command": replay_command,
                    "receipt_format": (bridge_contract or {}).get("receipt_format", package["pointers"].get("receipt_format", {
                        "kind": "package-native-undisclosed",
                        "extensions": [],
                        "verification": "Use the package README and its pinned checker.",
                    })),
                },
                "replay": {
                    "availability": row["availability"],
                    "readme_path": readme,
                    "command": replay_command,
                    "receipt_paths": list(package["pointers"].get("receipts", [])),
                    "receipt_format": (bridge_contract or {}).get("receipt_format", package["pointers"].get("receipt_format")),
                    "bridge": bridge_contract,
                },
                "changed_input": changed_input,
            },
            "action": (
                "Call mathcase_check_case with inputs {action: run}, then pass data.receipt to mathcase_replay."
                if live
                else "Read the package README and run its pinned replay command; this inventory entry is not a live check_case route."
            ),
        },
        sources=["reproduction/CASE_REGISTRY.json"],
    )


def check_case(case_id: str, inputs: dict[str, Any]) -> dict:
    if not isinstance(inputs, dict):
        raise projection.ConnectRefusal("CASE_INPUT_INVALID", "Supply inputs as a JSON object.")
    if case_id in case.CASES:
        # Use the packet checker as the single input validator for these two cases.
        result, packet = case.check_and_capture(case_id, inputs)
        result["data"]["case_packet"] = packet
        return result
    if case_id == ARITHMETIC:
        if inputs.keys() != {"claim"}:
            raise projection.ConnectRefusal("ARITHMETIC_INPUT_INVALID", "Supply one field named claim.")
        return receipt_tools.check_arithmetic(inputs["claim"])
    if case_id == LINEAR:
        from mathcase.connect import linear_smt
        return linear_smt.check(inputs)
    if case_id == kit_order.CASE_ID:
        return kit_order.check(inputs)
    if case_id == probability.CASE_ID:
        return probability.check(inputs)
    if case_id == calculus.CASE_ID:
        return calculus.check(inputs)
    if case_id == orbital.CASE_ID:
        return orbital.check(inputs)
    if case_id == concrete_math.CASE_ID:
        return concrete_math.check(inputs)
    package = registry.get(case_id)
    if package is not None:
        if registered_replay.is_live(case_id) and package["status"] == "runnable":
            if inputs != {"action": "run"}:
                raise projection.ConnectRefusal(
                    "REGISTERED_INPUT_INVALID",
                    "Registered package checks require exactly {\"action\": \"run\"}; package-native inputs are documented separately.",
                )
            receipt = registered_replay.run(case_id)
            return projection.envelope(
                {
                    "case_id": case_id,
                    "status": receipt["status"],
                    "verdict": "REGISTERED_REPLAY_PASS" if receipt["status"] == "PASS" else receipt["status"],
                    "receipt": receipt,
                    "board_url": None,
                    "claim_boundary": receipt["claim_boundary"],
                },
                sources=[f"reproduction/{case_id}/README.md"],
            )
        raise projection.ConnectRefusal(
            "PACKAGE_NOT_LIVE",
            f"{case_id} is {package['status']} ({package['capability']}); run its package-local replay command instead of check_case.",
        )
    raise _unsupported()


def replay(packet: dict[str, Any]) -> dict:
    if not isinstance(packet, dict):
        raise projection.ConnectRefusal("REPLAY_INVALID", "Supply the whole receipt or case packet.")
    schema = packet.get("schema", packet.get("schema_version"))
    if schema == kit_order.SCHEMA:
        return kit_order.replay(packet)
    if schema == receipt_adapter.SCHEMA:
        return receipt_adapter.verify_packet(packet, replay)
    if schema == case.SCHEMA:
        return case.verify_case(packet)
    if schema == receipt_tools.SCHEMA:
        return receipt_tools.verify_arithmetic_receipt(packet)
    if schema == registered_replay.SCHEMA:
        return registered_replay.verify(packet)
    if schema == probability.SCHEMA:
        return probability.replay(packet)
    if schema == calculus.SCHEMA:
        return calculus.replay(packet)
    if schema == orbital.SCHEMA:
        return orbital.replay(packet)
    if schema == concrete_math.SCHEMA:
        return concrete_math.replay(packet)
    if schema == prime_sqrt2.SCHEMA:
        return prime_sqrt2.replay(packet)
    if schema == fractions.SCHEMA:
        inputs = {key: packet.get(key) for key in ("n", "denominators")}
        result = check_case(fractions.CASE_ID, inputs)
    elif schema == midpoint.SCHEMA:
        result = check_case(midpoint.CASE_ID, packet.get("input"))
    elif schema == "mathcase-formal-affine-int-v1":
        from mathcase.connect import linear_smt
        return linear_smt.replay(packet)
    else:
        raise projection.ConnectRefusal("REPLAY_UNSUPPORTED", "This receipt schema has no registered verifier.")
    fresh = result["data"]["receipt"]
    if json.dumps(packet, sort_keys=True) != json.dumps(fresh, sort_keys=True):
        raise projection.ConnectRefusal("REPLAY_MISMATCH", "The saved receipt differs from exact recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "receipt": fresh,
                                "board_url": result["data"]["board_url"]}, sources=result["sources"])
