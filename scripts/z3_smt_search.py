"""Run a bounded generated SMT-LIB query through the optional local Z3 package."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any

if __package__:
    from .local_runtime_identity import build_runtime_identity
else:
    from local_runtime_identity import build_runtime_identity


ENGINE = "z3-python-smtlib-v1"
REQUEST_SCHEMA = "mathcase-z3-smt-request-v1"
RESPONSE_SCHEMA = "mathcase-z3-smt-response-v1"
MAX_REQUEST_BYTES = 128 * 1024
MAX_QUERY_BYTES = 128 * 1024
MAX_BINDERS = 64
MAX_TIMEOUT_MS = 30_000
MAX_SUMMARY_CHARS = 512
IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
NAT_VALUE = re.compile(r"^(0|[1-9][0-9]*)$")
INT_VALUE = re.compile(r"^(0|-?[1-9][0-9]*)$")
_RUNTIME_IDENTITY: dict[str, Any] | None = None


def _object_without_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("request contains a duplicate key")
        result[key] = value
    return result


def _response(
    status: str,
    query_digest: str,
    *,
    version: str = "",
    values: dict[str, str] | None = None,
    summary: str,
) -> dict[str, Any]:
    result = {
        "schema_version": RESPONSE_SCHEMA,
        "engine": ENGINE,
        "status": status,
        "query_sha256": query_digest,
        "solver_version": version,
        "counterexample_values": values or {},
        "summary": summary[:MAX_SUMMARY_CHARS],
    }
    if _RUNTIME_IDENTITY is not None:
        result["runtime_identity"] = _RUNTIME_IDENTITY
    return result


def _model_values(z3: Any, model: Any, binders: list[dict[str, str]]) -> dict[str, str]:
    values: dict[str, str] = {}
    for binder in binders:
        name = binder["name"]
        if binder["lean_type"] == "Bool":
            value = model.eval(z3.Bool(name), model_completion=True)
            values[name] = "true" if z3.is_true(value) else "false"
        else:
            value = model.eval(z3.Int(name), model_completion=True)
            integer = value.as_long()
            values[name] = str(integer)
    return values


def main() -> int:
    global _RUNTIME_IDENTITY
    raw = sys.stdin.buffer.read(MAX_REQUEST_BYTES + 1)
    if len(raw) > MAX_REQUEST_BYTES:
        raise ValueError("request exceeds the local input limit")
    request = json.loads(raw.decode("utf-8"), object_pairs_hook=_object_without_duplicate_keys)
    if not isinstance(request, dict) or set(request) != {"schema_version", "timeout_ms", "smtlib", "binders"}:
        raise ValueError("request fields do not match the supported schema")
    if request["schema_version"] != REQUEST_SCHEMA:
        raise ValueError("request schema is unsupported")
    timeout_ms = request["timeout_ms"]
    query = request["smtlib"]
    binders = request["binders"]
    if not isinstance(timeout_ms, int) or isinstance(timeout_ms, bool) or not 1 <= timeout_ms <= MAX_TIMEOUT_MS:
        raise ValueError("timeout is outside the local bound")
    if not isinstance(query, str) or not query or len(query.encode("utf-8")) > MAX_QUERY_BYTES:
        raise ValueError("SMT-LIB query is empty or outside the local bound")
    if not isinstance(binders, list) or len(binders) > MAX_BINDERS:
        raise ValueError("binder list is outside the local bound")
    seen: set[str] = set()
    for binder in binders:
        if not isinstance(binder, dict) or set(binder) != {"name", "lean_type"}:
            raise ValueError("binder fields do not match the supported schema")
        name = binder["name"]
        lean_type = binder["lean_type"]
        if not isinstance(name, str) or not IDENTIFIER.fullmatch(name) or name in seen:
            raise ValueError("binder name is unsupported or repeated")
        if lean_type not in {"Nat", "Int", "Bool"}:
            raise ValueError("binder type is unsupported")
        seen.add(name)
    query_digest = hashlib.sha256(query.encode("utf-8")).hexdigest()
    if not query.startswith("(set-logic ALL)\n") or "(check-sat)" in query or "(exit)" in query:
        raise ValueError("query is outside the generated SMT-LIB profile")

    repository_root = Path(__file__).resolve().parents[1]
    _RUNTIME_IDENTITY = build_runtime_identity(
        "z3-smt",
        module_names=("z3",),
        extra_files=(("z3_requirements", repository_root / "requirements-smt.txt", True),),
    )

    try:
        import z3
    except Exception:
        result = _response("UNAVAILABLE", query_digest, summary="Install the pinned local z3-solver dependency to enable SMT search.")
        print(json.dumps(result, separators=(",", ":")))
        return 0

    try:
        solver = z3.Solver()
        solver.set(timeout=timeout_ms)
        solver.add(*z3.parse_smt2_string(query))
        outcome = solver.check()
        version = z3.get_version_string()
        if outcome == z3.sat:
            values = _model_values(z3, solver.model(), binders)
            result = _response("SAT", query_digest, version=version, values=values, summary="Z3 found a model for the candidate negation; Lean must verify its witness.")
        elif outcome == z3.unsat:
            result = _response("UNSAT", query_digest, version=version, summary="Z3 found no model for the translated candidate negation.")
        else:
            reason = solver.reason_unknown()
            result = _response("UNKNOWN", query_digest, version=version, summary="Z3 returned unknown: " + reason)
    except Exception as error:
        result = _response("ERROR", query_digest, version=z3.get_version_string(), summary="Z3 rejected the generated query: " + str(error))
    print(json.dumps(result, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(2)
