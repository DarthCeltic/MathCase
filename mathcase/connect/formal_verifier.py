"""Bounded, typed affine-integer implication checking with Z3.

The verifier accepts JSON-like Python data only.  It intentionally
does not accept Python, SMT-LIB, Lean, or arbitrary expression strings.  A
claim is universally quantified over the declared finite integer boxes:

    premises(x) -> conclusion(x)

The verifier first checks that the premises have a model, so an implication
with impossible premises is reported as ``VACUOUS_PREMISES_UNSAT`` rather than
being presented as a substantive proof.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

import z3


SCHEMA = "mathcase-formal-affine-int-v1"
CLAIM_KIND = "universally_quantified_affine_integer_inequality"
CONSTRAINT_KIND = "affine_integer_inequality"
SOLVER_PACKAGE = "z3-solver==4.15.4.0"
MAX_VARIABLES = 8
MAX_CONSTRAINTS = 16
MAX_ABS_BOUND = 1_000_000
MAX_ABS_COEFFICIENT = 1_000_000
MAX_ABS_CONSTANT = 10_000_000
MAX_TIMEOUT_MS = 60_000
RELATIONS = {"<=", "<", ">=", ">", "=="}
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,31}$")


class ClaimError(ValueError):
    """A typed claim failed validation."""


def _canonical(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _sha256(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _integer(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ClaimError(f"{label} must be an integer")
    return value


def _keys(value: dict[str, Any], expected: set[str], label: str) -> None:
    unknown = set(value) - expected
    missing = expected - set(value)
    if unknown:
        raise ClaimError(f"{label} has unsupported fields: {sorted(unknown)}")
    if missing:
        raise ClaimError(f"{label} is missing fields: {sorted(missing)}")


def _normalize_variable(raw: Any, index: int) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ClaimError(f"variables[{index}] must be an object")
    _keys(raw, {"name", "type", "lower", "upper"}, f"variables[{index}]")
    name = raw["name"]
    if not isinstance(name, str) or not NAME_RE.fullmatch(name):
        raise ClaimError(f"variables[{index}].name must be a short identifier")
    if raw["type"] != "Int":
        raise ClaimError(f"variables[{index}].type must be Int")
    lower = _integer(raw["lower"], f"variables[{index}].lower")
    upper = _integer(raw["upper"], f"variables[{index}].upper")
    if lower > upper:
        raise ClaimError(f"variables[{index}] lower must not exceed upper")
    if max(abs(lower), abs(upper)) > MAX_ABS_BOUND:
        raise ClaimError(f"variables[{index}] exceeds the closed bound limit")
    return {"name": name, "type": "Int", "lower": lower, "upper": upper}


def _normalize_constraint(raw: Any, label: str, variable_names: set[str]) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ClaimError(f"{label} must be an object")
    _keys(raw, {"type", "coefficients", "relation", "constant"}, label)
    if raw["type"] != CONSTRAINT_KIND:
        raise ClaimError(f"{label}.type must be {CONSTRAINT_KIND}")
    coefficients = raw["coefficients"]
    if not isinstance(coefficients, dict):
        raise ClaimError(f"{label}.coefficients must be an object")
    normalized_coefficients: dict[str, int] = {}
    for name, value in coefficients.items():
        if not isinstance(name, str) or name not in variable_names:
            raise ClaimError(f"{label}.coefficients contains an undeclared variable")
        coefficient = _integer(value, f"{label}.coefficients.{name}")
        if abs(coefficient) > MAX_ABS_COEFFICIENT:
            raise ClaimError(f"{label}.coefficients.{name} exceeds the coefficient limit")
        if coefficient:
            normalized_coefficients[name] = coefficient
    relation = raw["relation"]
    if not isinstance(relation, str) or relation not in RELATIONS:
        raise ClaimError(f"{label}.relation must be one of {sorted(RELATIONS)}")
    constant = _integer(raw["constant"], f"{label}.constant")
    if abs(constant) > MAX_ABS_CONSTANT:
        raise ClaimError(f"{label}.constant exceeds the constant limit")
    return {
        "type": CONSTRAINT_KIND,
        "coefficients": {name: normalized_coefficients[name] for name in sorted(normalized_coefficients)},
        "relation": relation,
        "constant": constant,
    }


def normalize_claim(claim: Any) -> dict[str, Any]:
    if not isinstance(claim, dict):
        raise ClaimError("claim must be an object")
    _keys(claim, {"kind", "variables", "premises", "conclusion"}, "claim")
    if claim["kind"] != CLAIM_KIND:
        raise ClaimError(f"claim.kind must be {CLAIM_KIND}")
    variables = claim["variables"]
    if not isinstance(variables, list) or not variables:
        raise ClaimError("claim.variables must be a non-empty list")
    if len(variables) > MAX_VARIABLES:
        raise ClaimError(f"claim.variables is limited to {MAX_VARIABLES} variables")
    normalized_variables = [_normalize_variable(raw, index) for index, raw in enumerate(variables)]
    names = [item["name"] for item in normalized_variables]
    if len(set(names)) != len(names):
        raise ClaimError("variable names must be unique")
    variable_names = set(names)
    premises = claim["premises"]
    if not isinstance(premises, list):
        raise ClaimError("claim.premises must be a list")
    if len(premises) > MAX_CONSTRAINTS:
        raise ClaimError(f"claim.premises is limited to {MAX_CONSTRAINTS} constraints")
    normalized_premises = [
        _normalize_constraint(raw, f"premises[{index}]", variable_names)
        for index, raw in enumerate(premises)
    ]
    conclusion = _normalize_constraint(claim["conclusion"], "conclusion", variable_names)
    return {
        "kind": CLAIM_KIND,
        "variables": normalized_variables,
        "premises": normalized_premises,
        "conclusion": conclusion,
    }


def _expression(constraint: dict[str, Any], variables: dict[str, Any], ctx: z3.Context) -> Any:
    expression = z3.IntVal(0, ctx=ctx)
    for name, coefficient in constraint["coefficients"].items():
        expression = expression + coefficient * variables[name]
    constant = constraint["constant"]
    relation = constraint["relation"]
    if relation == "<=":
        return expression <= constant
    if relation == "<":
        return expression < constant
    if relation == ">=":
        return expression >= constant
    if relation == ">":
        return expression > constant
    return expression == constant


def _model(model: z3.ModelRef, variables: dict[str, z3.IntNumRef]) -> dict[str, int]:
    result: dict[str, int] = {}
    for name in sorted(variables):
        value = model.eval(variables[name], model_completion=True)
        if not z3.is_int_value(value):
            raise RuntimeError(f"solver returned a non-integer model value for {name}")
        result[name] = value.as_long()
    return result


def _solver(timeout_ms: int, ctx: z3.Context) -> z3.Solver:
    solver = z3.Solver(ctx=ctx)
    solver.set(timeout=timeout_ms)
    return solver


def _base_constraints(claim: dict[str, Any], variables: dict[str, Any], ctx: z3.Context) -> list[Any]:
    constraints: list[Any] = []
    for variable in claim["variables"]:
        symbol = variables[variable["name"]]
        constraints.extend((symbol >= variable["lower"], symbol <= variable["upper"]))
    constraints.extend(_expression(item, variables, ctx) for item in claim["premises"])
    return constraints


def _solver_metadata(timeout_ms: int) -> dict[str, Any]:
    return {
        "engine": "z3",
        "package": SOLVER_PACKAGE,
        "version": ".".join(map(str, z3.get_version())),
        "timeout_ms": timeout_ms,
    }


def verify_affine_integer_claim(claim: Any, timeout_ms: int = 1_000) -> dict[str, Any]:
    """Verify a bounded universal affine-integer implication.

    Returns ``TRUE`` only when the premises are satisfiable and Z3 proves the
    conclusion.  ``FALSE`` includes an exact integer counterexample model.
    ``VACUOUS_PREMISES_UNSAT`` is separated from proof.  ``UNKNOWN`` covers a
    solver timeout/unknown result.  Invalid typed input is fail-closed.
    """
    try:
        timeout_ms = _integer(timeout_ms, "timeout_ms")
        if timeout_ms < 1 or timeout_ms > MAX_TIMEOUT_MS:
            raise ClaimError(f"timeout_ms must be between 1 and {MAX_TIMEOUT_MS}")
        normalized = normalize_claim(claim)
    except ClaimError as exc:
        return {"schema": SCHEMA, "verdict": "INVALID_INPUT", "error": str(exc)}

    ctx = z3.Context()
    variables = {item["name"]: z3.Int(item["name"], ctx=ctx) for item in normalized["variables"]}
    metadata = _solver_metadata(timeout_ms)
    premises_solver = _solver(timeout_ms, ctx)
    premises_solver.add(_base_constraints(normalized, variables, ctx))
    premise_status = premises_solver.check()
    if premise_status == z3.unknown:
        body = {
            "schema": SCHEMA,
            "normalized_claim": normalized,
            "solver": metadata,
            "premises_status": "unknown",
            "verdict": "UNKNOWN",
            "unknown_phase": "premises",
            "unknown_reason": premises_solver.reason_unknown(),
        }
        body["receipt_sha256"] = _sha256(body)
        return body
    if premise_status == z3.unsat:
        body = {
            "schema": SCHEMA,
            "normalized_claim": normalized,
            "solver": metadata,
            "premises_status": "unsat",
            "verdict": "VACUOUS_PREMISES_UNSAT",
        }
        body["receipt_sha256"] = _sha256(body)
        return body

    premise_model = _model(premises_solver.model(), variables)
    counterexample_solver = _solver(timeout_ms, ctx)
    counterexample_solver.add(_base_constraints(normalized, variables, ctx))
    counterexample_solver.add(z3.Not(_expression(normalized["conclusion"], variables, ctx)))
    counterexample_status = counterexample_solver.check()
    if counterexample_status == z3.unknown:
        body = {
            "schema": SCHEMA,
            "normalized_claim": normalized,
            "solver": metadata,
            "premises_status": "sat",
            "premise_model": premise_model,
            "verdict": "UNKNOWN",
            "unknown_phase": "conclusion_counterexample_search",
            "unknown_reason": counterexample_solver.reason_unknown(),
        }
    elif counterexample_status == z3.sat:
        body = {
            "schema": SCHEMA,
            "normalized_claim": normalized,
            "solver": metadata,
            "premises_status": "sat",
            "premise_model": premise_model,
            "verdict": "FALSE",
            "counterexample": _model(counterexample_solver.model(), variables),
        }
    else:
        body = {
            "schema": SCHEMA,
            "normalized_claim": normalized,
            "solver": metadata,
            "premises_status": "sat",
            "premise_model": premise_model,
            "verdict": "TRUE",
        }
    body["receipt_sha256"] = _sha256(body)
    return body


def verify_receipt(receipt: Any) -> bool:
    """Recompute the receipt digest and reject altered result fields."""
    if not isinstance(receipt, dict) or not isinstance(receipt.get("receipt_sha256"), str):
        return False
    body = dict(receipt)
    expected = body.pop("receipt_sha256")
    return _sha256(body) == expected
