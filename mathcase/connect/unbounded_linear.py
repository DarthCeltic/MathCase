"""Replayable quantifier-free affine integer checks over all of Z."""

from __future__ import annotations

import hashlib
import json
from operator import eq, ge, gt, le, lt
from typing import Any

import z3

from mathcase.connect import formal_verifier as backend
from mathcase.connect import projection

CASE_ID = "linear-integer-implication"
SCHEMA = "mathcase-formal-affine-int-unbounded-v1"
CLAIM_KIND = "universally_quantified_unbounded_affine_integer_inequality"
SOURCE = "mathcase/connect/unbounded_linear.py"
BACKEND_SOURCE = "mathcase/connect/formal_verifier.py"
MAX_TIMEOUT_MS = 10_000
RELATIONS = {"<=": le, "<": lt, ">=": ge, ">": gt, "==": eq}


def _canonical(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n").encode()


def _sha(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _normalize_claim(claim: Any) -> dict[str, Any]:
    if not isinstance(claim, dict):
        raise backend.ClaimError("claim must be an object")
    backend._keys(claim, {"kind", "variables", "premises", "conclusion"}, "claim")
    if claim["kind"] != CLAIM_KIND:
        raise backend.ClaimError(f"claim.kind must be {CLAIM_KIND}")
    variables = claim["variables"]
    if not isinstance(variables, list) or not 1 <= len(variables) <= backend.MAX_VARIABLES:
        raise backend.ClaimError(f"claim.variables must contain 1 to {backend.MAX_VARIABLES} variables")
    normalized_variables = []
    for index, variable in enumerate(variables):
        if not isinstance(variable, dict):
            raise backend.ClaimError(f"variables[{index}] must be an object")
        # A v1 bounded variable can never silently lose its bounds.
        backend._keys(variable, {"name", "type"}, f"variables[{index}]")
        name = variable["name"]
        if not isinstance(name, str) or not backend.NAME_RE.fullmatch(name):
            raise backend.ClaimError(f"variables[{index}].name must be a short identifier")
        if variable["type"] != "Int":
            raise backend.ClaimError(f"variables[{index}].type must be Int")
        normalized_variables.append({"name": name, "type": "Int"})
    names = [variable["name"] for variable in normalized_variables]
    if len(set(names)) != len(names):
        raise backend.ClaimError("variable names must be unique")
    premises = claim["premises"]
    if not isinstance(premises, list) or len(premises) > backend.MAX_CONSTRAINTS:
        raise backend.ClaimError(f"claim.premises must contain at most {backend.MAX_CONSTRAINTS} constraints")
    normalized_premises = [
        backend._normalize_constraint(item, f"premises[{index}]", set(names))
        for index, item in enumerate(premises)
    ]
    conclusion = backend._normalize_constraint(claim["conclusion"], "conclusion", set(names))
    return {"kind": CLAIM_KIND, "variables": normalized_variables,
            "premises": normalized_premises, "conclusion": conclusion}


def _claim(inputs: Any) -> dict[str, Any]:
    if not isinstance(inputs, dict):
        raise backend.ClaimError("inputs must be an object")
    return _normalize_claim(inputs)


def example_input(x_bound: int = 5, y_bound: int = 3, sum_bound: int = 8) -> dict[str, Any]:
    return {
        "kind": CLAIM_KIND,
        "variables": [{"name": "x", "type": "Int"}, {"name": "y", "type": "Int"}],
        "premises": [
            {"type": backend.CONSTRAINT_KIND, "coefficients": {"x": 1}, "relation": "<", "constant": x_bound},
            {"type": backend.CONSTRAINT_KIND, "coefficients": {"y": 1}, "relation": "<", "constant": y_bound},
        ],
        "conclusion": {"type": backend.CONSTRAINT_KIND, "coefficients": {"x": 1, "y": 1},
                       "relation": "<", "constant": sum_bound},
    }


def parse_question(question: Any) -> dict[str, Any] | None:
    """Parse only the fixed two-variable strict-upper-bound question form."""
    import re

    if not isinstance(question, str) or len(question) > 500:
        return None
    text = " ".join(question.casefold().strip().rstrip("?.! ").split())
    match = re.fullmatch(
        r"if x\s*<\s*(-?[0-9]+) and y\s*<\s*(-?[0-9]+),? is x\s*\+\s*y\s*<\s*(-?[0-9]+) for integers",
        text,
    )
    if not match:
        return None
    x_bound, y_bound, sum_bound = map(int, match.groups())
    if max(abs(x_bound), abs(y_bound), abs(sum_bound)) > backend.MAX_ABS_CONSTANT:
        return None
    return example_input(x_bound, y_bound, sum_bound)


def _constraints(claim: dict[str, Any], variables: dict[str, Any], ctx: z3.Context) -> list[Any]:
    return [backend._expression(item, variables, ctx) for item in claim["premises"]]


def _solver(timeout_ms: int, ctx: z3.Context) -> z3.Solver:
    solver = z3.Solver(ctx=ctx)
    solver.set(timeout=timeout_ms)
    return solver


def check(inputs: Any, timeout_ms: int = 1_000) -> dict[str, Any]:
    try:
        timeout_ms = backend._integer(timeout_ms, "timeout_ms")
        if not 1 <= timeout_ms <= MAX_TIMEOUT_MS:
            raise backend.ClaimError(f"timeout_ms must be between 1 and {MAX_TIMEOUT_MS}")
        normalized = _claim(inputs)
    except backend.ClaimError as exc:
        raise projection.ConnectRefusal("UNBOUNDED_INPUT_INVALID", str(exc)) from exc

    ctx = z3.Context()
    variables = {row["name"]: z3.Int(row["name"], ctx=ctx) for row in normalized["variables"]}
    premises = _constraints(normalized, variables, ctx)
    meta = backend._solver_metadata(timeout_ms)
    premise_solver = _solver(timeout_ms, ctx)
    premise_solver.add(premises)
    premise_status = premise_solver.check()
    if premise_status == z3.unknown:
        body = {"schema": SCHEMA, "normalized_claim": normalized, "solver": meta,
                "premises_status": "unknown", "verdict": "UNKNOWN",
                "unknown_phase": "premises", "unknown_reason": premise_solver.reason_unknown()}
    elif premise_status == z3.unsat:
        body = {"schema": SCHEMA, "normalized_claim": normalized, "solver": meta,
                "premises_status": "unsat", "verdict": "VACUOUS_PREMISES_UNSAT"}
    else:
        body = {"schema": SCHEMA, "normalized_claim": normalized, "solver": meta,
                "premises_status": "sat",
                "premise_model": backend._model(premise_solver.model(), variables)}
        counterexample_solver = _solver(timeout_ms, ctx)
        counterexample_solver.add(premises)
        counterexample_solver.add(z3.Not(backend._expression(normalized["conclusion"], variables, ctx)))
        status = counterexample_solver.check()
        if status == z3.unknown:
            body.update(verdict="UNKNOWN", unknown_phase="conclusion_counterexample_search",
                        unknown_reason=counterexample_solver.reason_unknown())
        elif status == z3.sat:
            body.update(verdict="FALSE", counterexample=backend._model(counterexample_solver.model(), variables))
        else:
            body["verdict"] = "TRUE"
    receipt = {**body, "receipt_sha256": _sha(body)}
    return projection.envelope({"verdict": receipt["verdict"], "receipt": receipt},
                               sources=[SOURCE, BACKEND_SOURCE])


def _holds(constraint: dict[str, Any], witness: dict[str, int]) -> bool:
    total = sum(coefficient * witness[name] for name, coefficient in constraint["coefficients"].items())
    return RELATIONS[constraint["relation"]](total, constraint["constant"])


def _valid_witness(witness: Any, claim: dict[str, Any], *, counterexample: bool) -> bool:
    names = {row["name"] for row in claim["variables"]}
    if not isinstance(witness, dict) or set(witness) != names:
        return False
    if any(type(value) is not int for value in witness.values()):
        return False
    if not all(_holds(item, witness) for item in claim["premises"]):
        return False
    return not counterexample or not _holds(claim["conclusion"], witness)


def replay(packet: Any) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA or not backend.verify_receipt(packet):
        raise projection.ConnectRefusal("UNBOUNDED_REPLAY_MISMATCH", "The unbounded receipt digest does not match its contents.")
    fresh = check(packet.get("normalized_claim"))["data"]["receipt"]
    if packet.get("verdict") == "UNKNOWN" or fresh.get("verdict") == "UNKNOWN":
        raise projection.ConnectRefusal("UNBOUNDED_REPLAY_INCONCLUSIVE", "The solver returned an inconclusive result.")
    if set(packet) != set(fresh):
        raise projection.ConnectRefusal("UNBOUNDED_REPLAY_MISMATCH", "The receipt fields differ from the schema for this verdict.")
    model_fields = {"premise_model", "counterexample"}
    stable = {key: value for key, value in fresh.items() if key not in model_fields | {"receipt_sha256"}}
    supplied = {key: value for key, value in packet.items() if key not in model_fields | {"receipt_sha256"}}
    if _canonical(stable) != _canonical(supplied):
        raise projection.ConnectRefusal("UNBOUNDED_REPLAY_MISMATCH", "Receipt metadata differs from recomputation.")
    claim = fresh["normalized_claim"]
    for key in model_fields.intersection(packet):
        if not _valid_witness(packet[key], claim, counterexample=(key == "counterexample")):
            raise projection.ConnectRefusal("UNBOUNDED_REPLAY_MISMATCH", "A saved integer witness fails the stated constraints.")
    if packet["verdict"] == "TRUE" and "counterexample" in packet:
        raise projection.ConnectRefusal("UNBOUNDED_REPLAY_MISMATCH", "A proven implication cannot include a counterexample.")
    if packet["verdict"] == "FALSE" and "counterexample" not in packet:
        raise projection.ConnectRefusal("UNBOUNDED_REPLAY_MISMATCH", "A false implication must include its witness.")
    if packet["verdict"] == "VACUOUS_PREMISES_UNSAT" and "premise_model" in packet:
        raise projection.ConnectRefusal("UNBOUNDED_REPLAY_MISMATCH", "Infeasible premises cannot include a model.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "receipt": packet}, sources=[SOURCE, BACKEND_SOURCE])
