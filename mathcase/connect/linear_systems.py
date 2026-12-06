"""Exact rational 2x2 and 3x3 linear-system checks.

The caller supplies a JSON matrix, right-hand side and claimed solution.  The
checker performs exact Gaussian elimination, substitutes the result back into
every row, and refuses singular or non-square systems rather than guessing.
"""

from __future__ import annotations

import hashlib
import json
from fractions import Fraction
from typing import Any

from mathcase.connect import projection


CASE_ID = "structured-linear-systems"
SCHEMA = "mathcase-linear-systems-v1"
SOURCE = "mathcase/connect/linear_systems.py"
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/"
SCOPE = "Exact rational 2x2 and 3x3 systems solved by Gaussian elimination and checked by substitution."
MAX_DIMENSION = 3
MAX_ABS = 10**18


def _refusal(code: str, message: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, message)


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _fraction(value: Any, field: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise _refusal("LINEAR_SYSTEM_INPUT_INVALID", f"{field} must be an exact integer, decimal or fraction string.")
    text = str(value).strip()
    try:
        result = Fraction(text)
    except (ValueError, ZeroDivisionError) as exc:
        raise _refusal("LINEAR_SYSTEM_INPUT_INVALID", f"{field} is not an exact rational number.") from exc
    if abs(result.numerator) > MAX_ABS or result.denominator > MAX_ABS:
        raise _refusal("LINEAR_SYSTEM_LIMIT_EXCEEDED", "Exact coefficients exceed the declared rational size limit.")
    return result


def _json(text: str, field: str) -> Any:
    if not isinstance(text, str) or not text.strip() or len(text) > 6000:
        raise _refusal("LINEAR_SYSTEM_INPUT_INVALID", f"{field} must be a short JSON value.")
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise _refusal("LINEAR_SYSTEM_INPUT_INVALID", f"{field} must be valid JSON.") from exc


def _canonical_matrix(raw: Any) -> tuple[list[list[Fraction]], list[Fraction], list[str]]:
    if not isinstance(raw, dict) or set(raw) - {"matrix", "rhs", "variables"}:
        raise _refusal("LINEAR_SYSTEM_INPUT_INVALID", "Use JSON with matrix, rhs and optional variables fields.")
    matrix = raw.get("matrix")
    rhs = raw.get("rhs")
    if not isinstance(matrix, list) or len(matrix) not in {2, 3} or any(not isinstance(row, list) for row in matrix):
        raise _refusal("LINEAR_SYSTEM_DIMENSION_UNSUPPORTED", "Supply a square 2x2 or 3x3 matrix.")
    dimension = len(matrix)
    if any(len(row) != dimension for row in matrix) or not isinstance(rhs, list) or len(rhs) != dimension:
        raise _refusal("LINEAR_SYSTEM_DIMENSION_MISMATCH", "The matrix must be square and match the rhs length.")
    parsed = [[_fraction(value, f"matrix[{i}][{j}]") for j, value in enumerate(row)] for i, row in enumerate(matrix)]
    parsed_rhs = [_fraction(value, f"rhs[{i}]") for i, value in enumerate(rhs)]
    variables = raw.get("variables", [f"x{i + 1}" for i in range(dimension)])
    if not isinstance(variables, list) or len(variables) != dimension or any(not isinstance(item, str) or not item.strip() for item in variables):
        raise _refusal("LINEAR_SYSTEM_INPUT_INVALID", "variables must name each unknown exactly once.")
    variables = [item.strip() for item in variables]
    if len(set(variables)) != dimension:
        raise _refusal("LINEAR_SYSTEM_INPUT_INVALID", "variables must be distinct.")
    return parsed, parsed_rhs, variables


def _canonical_problem(matrix: list[list[Fraction]], rhs: list[Fraction], variables: list[str]) -> str:
    return json.dumps(
        {"matrix": [[_fraction_text(value) for value in row] for row in matrix], "rhs": [_fraction_text(value) for value in rhs], "variables": variables},
        sort_keys=True,
        separators=(",", ":"),
    )


def _solve(matrix: list[list[Fraction]], rhs: list[Fraction]) -> tuple[list[Fraction], list[str]]:
    dimension = len(matrix)
    augmented = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]
    pivot_row = 0
    worked: list[str] = []
    for column in range(dimension):
        pivot = next((index for index in range(pivot_row, dimension) if augmented[index][column] != 0), None)
        if pivot is None:
            continue
        if pivot != pivot_row:
            augmented[pivot_row], augmented[pivot] = augmented[pivot], augmented[pivot_row]
            worked.append(f"Swapped rows {pivot_row + 1} and {pivot + 1}.")
        scale = augmented[pivot_row][column]
        augmented[pivot_row] = [value / scale for value in augmented[pivot_row]]
        worked.append(f"Scaled row {pivot_row + 1} to make the pivot 1.")
        for row in range(dimension):
            if row == pivot_row:
                continue
            factor = augmented[row][column]
            if factor:
                augmented[row] = [left - factor * right for left, right in zip(augmented[row], augmented[pivot_row])]
                worked.append(f"Eliminated column {column + 1} from row {row + 1}.")
        pivot_row += 1
    for row in augmented:
        if all(value == 0 for value in row[:-1]) and row[-1] != 0:
            raise _refusal("LINEAR_SYSTEM_INCONSISTENT", "The exact system has no solution.")
    if pivot_row != dimension:
        raise _refusal("LINEAR_SYSTEM_NON_UNIQUE", "The exact system does not have one unique solution.")
    solution = [augmented[index][-1] for index in range(dimension)]
    return solution, worked


def _claimed_solution(text: str, variables: list[str]) -> list[Fraction]:
    raw = _json(text, "answer")
    if not isinstance(raw, dict) or set(raw) != set(variables):
        raise _refusal("LINEAR_SYSTEM_INPUT_INVALID", "answer must be a JSON object naming every variable exactly once.")
    return [_fraction(raw[name], f"answer.{name}") for name in variables]


def check_linear_systems(kind: str, problem: str, answer: str) -> dict[str, Any]:
    if kind != "linear_systems":
        raise _refusal("LINEAR_SYSTEM_KIND_UNSUPPORTED", "Use kind=linear_systems.")
    raw = _json(problem, "problem")
    matrix, rhs, variables = _canonical_matrix(raw)
    expected, elimination = _solve(matrix, rhs)
    claimed = _claimed_solution(answer, variables)
    substitution = [sum(matrix[i][j] * claimed[j] for j in range(len(variables))) for i in range(len(variables))]
    verdict = "LINEAR_SYSTEM_TRUE" if claimed == expected and substitution == rhs else "LINEAR_SYSTEM_FALSE"
    expected_map = {name: _fraction_text(value) for name, value in zip(variables, expected)}
    claimed_map = {name: _fraction_text(value) for name, value in zip(variables, claimed)}
    expected_text = ", ".join(f"{name} = {value}" for name, value in expected_map.items())
    claimed_text = ", ".join(f"{name} = {value}" for name, value in claimed_map.items())
    sentence = (
        f"True — the exact solution is {expected_text}."
        if verdict == "LINEAR_SYSTEM_TRUE"
        else f"False — the exact solution is {expected_text}, not {claimed_text}."
    )
    canonical_problem = _canonical_problem(matrix, rhs, variables)
    core = {
        "schema": SCHEMA,
        "case_id": CASE_ID,
        "kind": kind,
        "problem": canonical_problem,
        "answer": json.dumps(claimed_map, sort_keys=True, separators=(",", ":")),
        "variables": variables,
        "expected": expected_map,
        "claimed": claimed_map,
        "substitution": [_fraction_text(value) for value in substitution],
        "verdict": verdict,
        "scope": SCOPE,
        "limits": {"maximum_dimension": MAX_DIMENSION, "coefficient_absolute_value": MAX_ABS},
    }
    digest = hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()
    receipt = {**core, "receipt_sha256": digest}
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "kind": kind,
            "verdict": verdict,
            "answer_sentence": sentence,
            "how_worked": ["Parsed the exact rational augmented matrix.", *elimination, "Substituted the claimed values back into every row."],
            "not_checked": "Only this supplied 2x2 or 3x3 rational system was checked; no numerical approximation or broader system was inferred.",
            "scope": SCOPE,
            "limits": core["limits"],
            "receipt": receipt,
            "board_url": BOARD_URL,
        },
        sources=[SOURCE],
        untrusted=["problem", "answer", "answer_sentence", "how_worked", "not_checked"],
    )


def replay(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise _refusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA}.")
    try:
        expected = check_linear_systems(packet["kind"], packet["problem"], packet["answer"])["data"]["receipt"]
    except KeyError as exc:
        raise _refusal("LINEAR_SYSTEM_RECEIPT_INVALID", "The receipt is missing a required field.") from exc
    if json.dumps(packet, sort_keys=True, separators=(",", ":"), ensure_ascii=True) != json.dumps(expected, sort_keys=True, separators=(",", ":"), ensure_ascii=True):
        raise _refusal("LINEAR_SYSTEM_REPLAY_MISMATCH", "The saved linear-system receipt differs from exact recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": BOARD_URL, "scope": SCOPE}, sources=[SOURCE])
