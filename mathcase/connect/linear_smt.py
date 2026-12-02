"""Connect typed linear-integer cases to a fresh Z3 check and a replayable result."""
from __future__ import annotations

import json
from operator import eq, ge, gt, le, lt

from mathcase.connect import formal_verifier as backend
from mathcase.connect import projection

SOURCE = "mathcase/connect/formal_verifier.py"
RELATION = {"<=": le, "<": lt, ">=": ge, ">": gt, "==": eq}


def evidence() -> dict:
    premise = {"type": backend.CONSTRAINT_KIND, "coefficients": {"x": 1, "y": -1},
               "relation": "<=", "constant": 0}
    example = {
        "kind": backend.CLAIM_KIND,
        "variables": [{"name": name, "type": "Int", "lower": 0, "upper": 10} for name in ("x", "y")],
        "premises": [premise],
        "conclusion": {**premise, "coefficients": {"x": 2, "y": -2}},
    }
    return projection.envelope({
        "case_id": "linear-integer-implication", "evidence_type": "live_smt",
        "scope": "For all integers in the supplied closed bounds, do the premises imply the conclusion?",
        "solver": backend.SOLVER_PACKAGE, "example_input": example,
        "assumptions": "At most 8 bounded integer variables and 16 affine premises. Each solver check has a 1-second budget.",
        "interpretation": "TRUE requires feasible premises and unsatisfiability of the negated conclusion. FALSE includes a counterexample. Infeasible premises and unknown outcomes have separate statuses.",
    }, sources=[SOURCE])


def check(inputs: dict) -> dict:
    receipt = backend.verify_affine_integer_claim(inputs)
    if receipt["verdict"] == "INVALID_INPUT":
        raise projection.ConnectRefusal("FORMAL_INPUT_INVALID", receipt["error"])
    return projection.envelope({"verdict": receipt["verdict"], "receipt": receipt}, sources=[SOURCE])


def _witness_valid(witness: object, claim: dict, must_refute: bool) -> bool:
    if not isinstance(witness, dict) or set(witness) != {v["name"] for v in claim["variables"]}:
        return False
    for variable in claim["variables"]:
        value = witness[variable["name"]]
        if type(value) is not int or not variable["lower"] <= value <= variable["upper"]:
            return False

    def holds(constraint: dict) -> bool:
        total = sum(c * witness[name] for name, c in constraint["coefficients"].items())
        return RELATION[constraint["relation"]](total, constraint["constant"])

    return all(holds(p) for p in claim["premises"]) and (not must_refute or not holds(claim["conclusion"]))


def replay(packet: dict) -> dict:
    if not backend.verify_receipt(packet):
        raise projection.ConnectRefusal("REPLAY_MISMATCH", "The receipt digest does not match its contents.")
    fresh = check(packet.get("normalized_claim"))["data"]["receipt"]
    if fresh["verdict"] == "UNKNOWN" or packet.get("verdict") == "UNKNOWN":
        raise projection.ConnectRefusal("REPLAY_INCONCLUSIVE", "A solver returned an inconclusive result.")
    # Multiple assignments can witness the same result. Check supplied models
    # arithmetically so replay works across solver runs and processor types.
    # Z3 4.15.4.0 wheels used two platform-specific display strings in 1.3.0.
    # Validate the original receipt digest first, then compare the normalized metadata.
    solver = packet.get("solver")
    if not isinstance(solver, dict):
        raise projection.ConnectRefusal("REPLAY_MISMATCH", "The receipt is missing solver metadata.")
    solver = dict(solver)
    if solver.get("version") == "Z3 " + fresh["solver"]["version"]:
        solver["version"] = fresh["solver"]["version"]
    if json.dumps(solver, sort_keys=True) != json.dumps(fresh["solver"], sort_keys=True):
        raise projection.ConnectRefusal("REPLAY_MISMATCH", "The saved solver metadata does not match this verifier.")
    models = {"counterexample", "premise_model"}
    if packet.keys() != fresh.keys() or any(
        packet[k] != fresh[k] for k in fresh if k not in models and k not in {"receipt_sha256", "solver"}
    ):
        raise projection.ConnectRefusal("REPLAY_MISMATCH", "The current solver run disagrees with the saved receipt.")
    for key in models.intersection(fresh):
        if not _witness_valid(packet[key], fresh["normalized_claim"], must_refute=(key == "counterexample")):
            raise projection.ConnectRefusal("REPLAY_MISMATCH", "A saved integer assignment fails the stated constraints.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "receipt": packet}, sources=[SOURCE])
