"""Check the minimum whole-pack order with an explicit fixed loss per pack."""

from __future__ import annotations

import base64
import hashlib
import json
from typing import Any

from mathcase.connect import projection


CASE_ID = "kit-order"
SCHEMA = "mathcase-kit-order-receipt-v1"
SOURCE = "mathcase/connect/kit_order.py"
BOARD = "https://darthceltic.github.io/mathcase/visitor/kit-order.html#kit-order-receipt="
LIMIT = 10**9
ASSUMPTION = "fixed-per-pack"
FIELDS = {
    "target_kits": "Usable kits required in total.",
    "on_hand_kits": "Usable kits already available.",
    "kits_per_pack": "Kits in each purchased pack before losses.",
    "unusable_per_pack": "Exactly this many kits are unusable in each purchased pack.",
}
EXAMPLE = {
    "target_kits": 120,
    "on_hand_kits": 9,
    "kits_per_pack": 18,
    "unusable_per_pack": 3,
    "loss_assumption": ASSUMPTION,
}


def evidence() -> dict[str, Any]:
    properties = {
        field: {
            "type": "integer",
            "minimum": 1 if field == "kits_per_pack" else 0,
            "maximum": LIMIT,
            "description": description,
        }
        for field, description in FIELDS.items()
    }
    properties["loss_assumption"] = {
        "type": "string",
        "const": ASSUMPTION,
        "description": "Confirm the exact per-pack loss with the user. An average cannot guarantee the yield.",
    }
    return projection.envelope({
        "case_id": CASE_ID,
        "scope": "Minimum number of whole packs under an exact, fixed loss per pack.",
        "input_schema": {
            "type": "object",
            "properties": properties,
            "required": list(properties),
            "additionalProperties": False,
        },
        "example_input": dict(EXAMPLE),
        "citation": SOURCE,
    }, sources=[SOURCE])


def _canonical(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _make_receipt(inputs: Any) -> dict[str, Any]:
    if not isinstance(inputs, dict) or inputs.keys() != {*FIELDS, "loss_assumption"}:
        raise projection.ConnectRefusal("KIT_ORDER_INPUT_INVALID", "Supply all four counts in kits and the loss assumption.")
    if inputs["loss_assumption"] != ASSUMPTION:
        raise projection.ConnectRefusal("KIT_ORDER_ASSUMPTION_REQUIRED", "A guaranteed minimum needs a fixed, exact loss per pack.")
    for field in FIELDS:
        if type(inputs[field]) is not int or not 0 <= inputs[field] <= LIMIT:
            raise projection.ConnectRefusal("KIT_ORDER_INPUT_INVALID", f"{field} must be a whole count from 0 to {LIMIT}.")

    target = inputs["target_kits"]
    on_hand = inputs["on_hand_kits"]
    usable = inputs["kits_per_pack"] - inputs["unusable_per_pack"]
    if usable <= 0:
        raise projection.ConnectRefusal("KIT_ORDER_INPUT_INVALID", "Each pack must provide at least one usable kit.")

    deficit = max(0, target - on_hand)
    packs = (deficit + usable - 1) // usable
    total = on_hand + packs * usable
    prior_total = total - usable if packs else None
    core = {
        "schema": SCHEMA,
        "verdict": "KIT_ORDER_VERIFIED",
        "inputs": dict(inputs),
        "result": {
            "usable_kits_per_pack": usable,
            "deficit_kits": deficit,
            "minimum_packs": packs,
            "total_usable_kits": total,
            "surplus_kits": total - target,
            "one_fewer_total_usable_kits": prior_total,
            "one_fewer_shortfall_kits": target - prior_total if prior_total is not None else None,
        },
    }
    return {**core, "receipt_sha256": hashlib.sha256(_canonical(core)).hexdigest()}


def _result(receipt: dict[str, Any], verdict: str) -> dict[str, Any]:
    token = base64.urlsafe_b64encode(_canonical(receipt)).decode("ascii").rstrip("=")
    return projection.envelope({
        "verdict": verdict,
        "receipt": receipt,
        "board_url": BOARD + token,
    }, sources=[SOURCE])


def check(inputs: dict[str, Any]) -> dict[str, Any]:
    receipt = _make_receipt(inputs)
    return _result(receipt, receipt["verdict"])


def replay(receipt: dict[str, Any]) -> dict[str, Any]:
    try:
        fresh = _make_receipt(receipt.get("inputs"))
        if _canonical(receipt) == _canonical(fresh):
            return _result(fresh, "RECEIPT_VERIFIED")
    except (TypeError, ValueError, projection.ConnectRefusal):
        pass
    raise projection.ConnectRefusal("KIT_ORDER_RECEIPT_MISMATCH", "The receipt differs from exact recomputation.")
