"""Offline outputs and exact scoring for the receipt evaluation controls."""
import json
import sys
from pathlib import Path

PACKAGE = (Path(__file__).resolve().parents[2]
           / "research/number-theory/egyptian-fractions/prime-envelope-v1")
sys.path.insert(0, str(PACKAGE))

from check_input import evaluate, verify


def call_api(_prompt, options, context):
    case = context["vars"]
    prime, offset = case["prime"], case["offset"]
    if options["config"]["mode"] == "browser":
        path = PACKAGE / "fixtures" / f"browser-v1-{prime}-s{offset}.json"
        receipt = json.loads(path.read_bytes())
    else:
        receipt = evaluate(prime, offset)
    if case["damaged"]:
        receipt["receipt_sha256"] = "0" * 64
    return {"output": json.dumps(receipt)}


def get_assert(output, context):
    try:
        receipt = json.loads(output)
        if not isinstance(receipt, dict):
            raise ValueError("receipt must be an object")
        accepted, status = verify(receipt)
    except (TypeError, ValueError, KeyError):
        return {"pass": False, "score": 0, "reason": "malformed receipt"}
    case = context["vars"]
    expected = "RECEIPT_DIGEST_MISMATCH" if case["damaged"] else "REPLAY_MATCH"
    inputs = receipt["input"]
    matched = (
        inputs.get("p", inputs.get("prime")) == case["prime"]
        and inputs.get("s", inputs.get("offset")) == case["offset"]
    )
    passed = matched and status == expected and accepted is not case["damaged"]
    return {"pass": passed, "score": int(passed), "reason": status if matched else "wrong input"}
