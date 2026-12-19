"""Bounded exact rational matrix checks for the structured mathematics door.

The matrix door accepts a small JSON notation carried as a string.  Entries
are integers or exact ``n/d`` strings; JSON floating-point values and implicit
English interpretation are deliberately refused.  Every accepted result is
recomputed by the catalog replay path.
"""

from __future__ import annotations

import hashlib
import json
import re
from fractions import Fraction
from typing import Any

from mathcase.connect import projection


CASE_ID = "structured-matrices"
SCHEMA = "mathcase-matrices-v1"
SOURCE = "mathcase/connect/matrices.py"
KINDS = {"matrix_sum", "matrix_product", "determinant", "matrix_inverse", "linear_solve", "matrix_rank", "eigenpair"}
SCOPE = (
    "Exact rational matrices up to 8 by 8: sums and products, determinants, "
    "inverses, linear solves, rank, and one rational eigenpair."
)
MAX_DIM = 8
MAX_COMPONENT = 10**12
MAX_CHARS = 4000
_FRACTION = re.compile(r"[+-]?\d+(?:/\d+)?\Z")


def _refusal(code: str, message: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, message)


def _fraction(value: Any, name: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise _refusal("MATRIX_NOTATION_INVALID", f"{name} must be an exact integer or n/d string.")
    text = str(value).strip()
    if not _FRACTION.fullmatch(text):
        raise _refusal("MATRIX_NOTATION_INVALID", f"{name} must be an exact integer or n/d string.")
    try:
        result = Fraction(text)
    except (ValueError, ZeroDivisionError) as exc:
        raise _refusal("MATRIX_NOTATION_INVALID", f"{name} is not an exact fraction.") from exc
    if abs(result.numerator) > MAX_COMPONENT or result.denominator > MAX_COMPONENT:
        raise _refusal("MATRIX_LIMIT_EXCEEDED", f"{name} exceeds the exact coefficient limit {MAX_COMPONENT}.")
    return result


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _json_text(text: Any, name: str) -> Any:
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_CHARS:
        raise _refusal("MATRIX_INPUT_INVALID", f"{name} must be a JSON notation string of at most {MAX_CHARS} characters.")
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise _refusal("MATRIX_NOTATION_INVALID", f"{name} must be valid JSON notation.") from exc

    def reject_float(item: Any) -> Any:
        if isinstance(item, float) or isinstance(item, bool):
            raise _refusal("MATRIX_NOTATION_INVALID", "Matrix entries must be integers or exact n/d strings; JSON floats and booleans are not supported.")
        if isinstance(item, list):
            return [reject_float(child) for child in item]
        if isinstance(item, dict):
            return {key: reject_float(child) for key, child in item.items()}
        return item

    return reject_float(value)


def _matrix(value: Any, name: str) -> list[list[Fraction]]:
    if not isinstance(value, list) or not value or len(value) > MAX_DIM:
        raise _refusal("MATRIX_DIMENSION_INVALID", f"{name} must be a non-empty matrix of at most {MAX_DIM} rows.")
    if any(not isinstance(row, list) or not row or len(row) > MAX_DIM for row in value):
        raise _refusal("MATRIX_DIMENSION_INVALID", f"{name} must be a rectangular matrix of at most {MAX_DIM} columns.")
    width = len(value[0])
    if any(len(row) != width for row in value):
        raise _refusal("MATRIX_DIMENSION_INVALID", f"{name} must be rectangular.")
    if width > MAX_DIM:
        raise _refusal("MATRIX_DIMENSION_INVALID", f"{name} must have at most {MAX_DIM} columns.")
    return [[_fraction(entry, f"{name}[{row}][{column}]") for column, entry in enumerate(line)] for row, line in enumerate(value)]


def _square(value: Any, name: str) -> list[list[Fraction]]:
    matrix = _matrix(value, name)
    if len(matrix) != len(matrix[0]):
        raise _refusal("MATRIX_DIMENSION_INVALID", f"{name} must be square.")
    return matrix


def _vector(value: Any, size: int, name: str) -> list[Fraction]:
    if not isinstance(value, list) or len(value) != size:
        raise _refusal("MATRIX_DIMENSION_INVALID", f"{name} must have exactly {size} entries.")
    return [_fraction(entry, f"{name}[{index}]") for index, entry in enumerate(value)]


def _encode_fraction(value: Fraction) -> int | str:
    return value.numerator if value.denominator == 1 else _fraction_text(value)


def _encode_matrix(matrix: list[list[Fraction]]) -> list[list[int | str]]:
    return [[_encode_fraction(value) for value in row] for row in matrix]


def _encode_vector(vector: list[Fraction]) -> list[int | str]:
    return [_encode_fraction(value) for value in vector]


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def _add(left: list[list[Fraction]], right: list[list[Fraction]]) -> list[list[Fraction]]:
    if len(left) != len(right) or len(left[0]) != len(right[0]):
        raise _refusal("MATRIX_DIMENSION_INVALID", "Matrix sum requires equal dimensions.")
    return [[a + b for a, b in zip(row_a, row_b)] for row_a, row_b in zip(left, right)]


def _multiply(left: list[list[Fraction]], right: list[list[Fraction]]) -> list[list[Fraction]]:
    if len(left[0]) != len(right):
        raise _refusal("MATRIX_DIMENSION_INVALID", "Matrix product requires matching inner dimensions.")
    return [[sum(left[row][k] * right[k][column] for k in range(len(right))) for column in range(len(right[0]))] for row in range(len(left))]


def _det_laplace(matrix: list[list[Fraction]]) -> Fraction:
    size = len(matrix)
    if size == 1:
        return matrix[0][0]
    if size == 2:
        return matrix[0][0] * matrix[1][1] - matrix[0][1] * matrix[1][0]
    total = Fraction(0)
    for column, value in enumerate(matrix[0]):
        minor = [[matrix[row][inner] for inner in range(size) if inner != column] for row in range(1, size)]
        total += (-1 if column % 2 else 1) * value * _det_laplace(minor)
    return total


def _det_gaussian(matrix: list[list[Fraction]]) -> Fraction:
    work = [row[:] for row in matrix]
    size = len(work)
    determinant = Fraction(1)
    sign = 1
    for column in range(size):
        pivot = next((row for row in range(column, size) if work[row][column]), None)
        if pivot is None:
            return Fraction(0)
        if pivot != column:
            work[column], work[pivot] = work[pivot], work[column]
            sign *= -1
        pivot_value = work[column][column]
        determinant *= pivot_value
        for row in range(column + 1, size):
            factor = work[row][column] / pivot_value
            for inner in range(column + 1, size):
                work[row][inner] -= factor * work[column][inner]
    return determinant * sign


def _inverse(matrix: list[list[Fraction]]) -> list[list[Fraction]]:
    size = len(matrix)
    work = [row[:] + [Fraction(1 if row_index == column else 0) for column in range(size)] for row_index, row in enumerate(matrix)]
    for column in range(size):
        pivot = next((row for row in range(column, size) if work[row][column]), None)
        if pivot is None:
            raise _refusal("MATRIX_SINGULAR", "Exact row reduction over the rationals finds a column with no pivot, so the matrix is singular and has no exact inverse.")
        if pivot != column:
            work[column], work[pivot] = work[pivot], work[column]
        pivot_value = work[column][column]
        work[column] = [value / pivot_value for value in work[column]]
        for row in range(size):
            if row == column:
                continue
            factor = work[row][column]
            if factor:
                work[row] = [left - factor * right for left, right in zip(work[row], work[column])]
    return [row[size:] for row in work]


def _rref(matrix: list[list[Fraction]]) -> tuple[list[list[Fraction]], int]:
    work = [row[:] for row in matrix]
    rows = len(work)
    cols = len(work[0]) if rows else 0
    pivot_row = 0
    rank = 0
    for column in range(cols):
        pivot = next((row for row in range(pivot_row, rows) if work[row][column]), None)
        if pivot is None:
            continue
        work[pivot_row], work[pivot] = work[pivot], work[pivot_row]
        pivot_value = work[pivot_row][column]
        work[pivot_row] = [value / pivot_value for value in work[pivot_row]]
        for row in range(rows):
            if row == pivot_row:
                continue
            factor = work[row][column]
            if factor:
                work[row] = [left - factor * right for left, right in zip(work[row], work[pivot_row])]
        pivot_row += 1
        rank += 1
        if pivot_row == rows:
            break
    return work, rank


def _solve(matrix: list[list[Fraction]], vector: list[Fraction]) -> list[Fraction]:
    size = len(matrix)
    augmented = [row[:] + [vector[index]] for index, row in enumerate(matrix)]
    rref, rank = _rref(augmented)
    for row in rref:
        if all(value == 0 for value in row[:size]) and row[size] != 0:
            raise _refusal("MATRIX_NO_SOLUTION", "Exact row reduction over the rationals reaches a row that reads 0 = a non-zero number, so the exact system has no solution.")
    if rank < size:
        raise _refusal("MATRIX_NON_UNIQUE", "The exact system does not have a unique solution.")
    return [rref[index][size] for index in range(size)]


def _result(kind: str, problem: str, answer: str, verdict: str, result: dict[str, Any], worked: list[str], sentence: str) -> dict[str, Any]:
    core = {
        "schema": SCHEMA,
        "case_id": CASE_ID,
        "kind": kind,
        "problem": problem,
        "answer": answer,
        "verdict": verdict,
        "result": result,
        "scope": SCOPE,
        "limits": {"maximum_dimension": MAX_DIM, "coefficient_absolute_value": MAX_COMPONENT},
    }
    receipt = {**core, "receipt_sha256": hashlib.sha256(_canonical(core).encode("utf-8")).hexdigest()}
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "kind": kind,
            "verdict": verdict,
            "answer_sentence": sentence,
            "how_worked": worked,
            "not_checked": "Only this exact rational matrix statement was checked; no floating-point approximation, numerical eigenvalue search or larger matrix theorem was inferred.",
            "scope": SCOPE,
            "limits": core["limits"],
            "receipt": receipt,
            "board_url": "https://darthceltic.github.io/mathcase/visitor/",
        },
        sources=[SOURCE],
        untrusted=["problem", "answer", "answer_sentence", "how_worked", "not_checked"],
    )


def _parse(kind: str, problem: str) -> tuple[Any, dict[str, Any]]:
    value = _json_text(problem, "problem")
    if kind in {"matrix_sum", "matrix_product"}:
        if not isinstance(value, dict) or set(value) != {"A", "B"}:
            raise _refusal("MATRIX_INPUT_INVALID", "Supply JSON with exactly A and B matrices.")
        return (_matrix(value["A"], "A"), _matrix(value["B"], "B")), {"kind": "matrices"}
    if kind == "linear_solve":
        if not isinstance(value, dict) or set(value) != {"A", "b"}:
            raise _refusal("MATRIX_INPUT_INVALID", "Supply JSON with exactly A and b.")
        matrix = _square(value["A"], "A")
        return (matrix, _vector(value["b"], len(matrix), "b")), {"kind": "system"}
    return _square(value, "A"), {"kind": "matrix"}


def _answer_matrix(answer: str, shape: tuple[int, int]) -> list[list[Fraction]]:
    value = _json_text(answer, "answer")
    matrix = _matrix(value, "answer")
    if (len(matrix), len(matrix[0])) != shape:
        raise _refusal("MATRIX_DIMENSION_INVALID", "The claimed matrix has the wrong dimensions.")
    return matrix


def _answer_vector(answer: str, size: int) -> list[Fraction]:
    value = _json_text(answer, "answer")
    return _vector(value, size, "answer")


def _answer_scalar(answer: str) -> Fraction:
    try:
        value = json.loads(answer)
    except (TypeError, json.JSONDecodeError):
        value = answer
    return _fraction(value, "answer")


def check_matrices(kind: str, problem: str, answer: str) -> dict[str, Any]:
    if kind not in KINDS:
        raise _refusal("MATRIX_KIND_UNSUPPORTED", "Use one of matrix_sum, matrix_product, determinant, matrix_inverse, linear_solve, matrix_rank or eigenpair.")
    parsed, _meta = _parse(kind, problem)
    if kind == "matrix_sum":
        left, right = parsed
        expected = _add(left, right)
        claimed = _answer_matrix(answer, (len(expected), len(expected[0])))
        equal = claimed == expected
        sentence = f"{'True' if equal else 'False'} — A + B = {_canonical(_encode_matrix(expected))}" + ("" if equal else f", not {_canonical(_encode_matrix(claimed))}")
        return _result(kind, problem, answer, "MATRIX_TRUE" if equal else "MATRIX_FALSE", {"expected": _encode_matrix(expected), "claimed": _encode_matrix(claimed)}, ["Parsed both exact rational matrices.", "Added corresponding entries exactly.", f"The resulting matrix is {_canonical(_encode_matrix(expected))}."], sentence)
    if kind == "matrix_product":
        left, right = parsed
        expected = _multiply(left, right)
        claimed = _answer_matrix(answer, (len(expected), len(expected[0])))
        equal = claimed == expected
        sentence = f"{'True' if equal else 'False'} — A × B = {_canonical(_encode_matrix(expected))}" + ("" if equal else f", not {_canonical(_encode_matrix(claimed))}")
        return _result(kind, problem, answer, "MATRIX_TRUE" if equal else "MATRIX_FALSE", {"expected": _encode_matrix(expected), "claimed": _encode_matrix(claimed)}, ["Parsed the exact rational matrices.", "Multiplied rows by columns with Fraction arithmetic.", f"The resulting matrix is {_canonical(_encode_matrix(expected))}."], sentence)
    if kind == "determinant":
        matrix = parsed
        expected_laplace = _det_laplace(matrix)
        expected_gaussian = _det_gaussian(matrix)
        if expected_laplace != expected_gaussian:
            raise _refusal("MATRIX_INTERNAL_MISMATCH", "The independent determinant methods disagreed; no result was issued.")
        claimed = _answer_scalar(answer)
        equal = claimed == expected_laplace
        sentence = f"{'True' if equal else 'False'} — det(A) = {_fraction_text(expected_laplace)}" + ("" if equal else f", not {_fraction_text(claimed)}")
        return _result(kind, problem, answer, "MATRIX_TRUE" if equal else "MATRIX_FALSE", {"expected": _encode_fraction(expected_laplace), "claimed": _encode_fraction(claimed), "laplace": _encode_fraction(expected_laplace), "gaussian": _encode_fraction(expected_gaussian)}, ["Expanded the determinant by minors.", "Computed it again by exact Gaussian elimination.", f"Both methods give {_fraction_text(expected_laplace)}."], sentence)
    if kind == "matrix_inverse":
        matrix = parsed
        expected = _inverse(matrix)
        claimed = _answer_matrix(answer, (len(expected), len(expected[0])))
        equal = claimed == expected and _multiply(matrix, claimed) == [[Fraction(int(row == column)) for column in range(len(matrix))] for row in range(len(matrix))]
        sentence = f"{'True' if equal else 'False'} — A⁻¹ = {_canonical(_encode_matrix(expected))}" + ("" if equal else f", not {_canonical(_encode_matrix(claimed))}")
        return _result(kind, problem, answer, "MATRIX_TRUE" if equal else "MATRIX_FALSE", {"expected": _encode_matrix(expected), "claimed": _encode_matrix(claimed)}, ["Row-reduced the exact augmented matrix [A | I].", "Multiplied the claimed inverse back by A.", f"The identity check returned {_canonical(_encode_matrix(_multiply(matrix, claimed)))}."], sentence)
    if kind == "linear_solve":
        matrix, vector = parsed
        expected = _solve(matrix, vector)
        claimed = _answer_vector(answer, len(expected))
        equal = claimed == expected and [sum(matrix[row][column] * claimed[column] for column in range(len(matrix))) for row in range(len(matrix))] == vector
        sentence = f"{'True' if equal else 'False'} — Ax = b gives x = {_canonical(_encode_vector(expected))}" + ("" if equal else f", not {_canonical(_encode_vector(claimed))}")
        return _result(kind, problem, answer, "MATRIX_TRUE" if equal else "MATRIX_FALSE", {"expected": _encode_vector(expected), "claimed": _encode_vector(claimed)}, ["Row-reduced the exact augmented system [A | b].", "Substituted the claimed vector back into every row.", f"The exact solution is {_canonical(_encode_vector(expected))}."], sentence)
    if kind == "matrix_rank":
        matrix = parsed
        expected = _rref(matrix)[1]
        claimed = _answer_scalar(answer)
        equal = claimed == expected
        sentence = f"{'True' if equal else 'False'} — rank(A) = {expected}" + ("" if equal else f", not {_fraction_text(claimed)}")
        return _result(kind, problem, answer, "MATRIX_TRUE" if equal else "MATRIX_FALSE", {"expected": expected, "claimed": _encode_fraction(claimed)}, ["Row-reduced the exact rational matrix.", "Counted the non-zero pivot rows.", f"The exact rank is {expected}."], sentence)
    matrix = parsed
    value = _json_text(answer, "answer")
    if not isinstance(value, dict) or set(value) != {"value", "vector"}:
        raise _refusal("MATRIX_INPUT_INVALID", "An eigenpair answer must be JSON with value and vector.")
    eigenvalue = _fraction(value["value"], "answer.value")
    vector = _vector(value["vector"], len(matrix), "answer.vector")
    if not any(vector):
        raise _refusal("MATRIX_EIGENVECTOR_INVALID", "An eigenvector must be non-zero.")
    product = [sum(matrix[row][column] * vector[column] for column in range(len(matrix))) for row in range(len(matrix))]
    expected = [eigenvalue * item for item in vector]
    equal = product == expected
    if equal:
        sentence = f"True — A v = {_canonical(_encode_vector(product))}"
    else:
        sentence = (
            f"False — A v = {_canonical(_encode_vector(product))}; "
            f"{_fraction_text(eigenvalue)} × v = {_canonical(_encode_vector(expected))}"
        )
    return _result(kind, problem, answer, "MATRIX_TRUE" if equal else "MATRIX_FALSE", {"eigenvalue": _encode_fraction(eigenvalue), "vector": _encode_vector(vector), "Av": _encode_vector(product), "lambda_v": _encode_vector(expected)}, ["Parsed the rational matrix and non-zero vector.", "Multiplied A by v exactly.", f"Compared Av with λv for λ={_fraction_text(eigenvalue)}."], sentence)


def replay(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise _refusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA}.")
    try:
        expected = check_matrices(packet["kind"], packet["problem"], packet["answer"])["data"]["receipt"]
    except KeyError as exc:
        raise _refusal("MATRIX_RECEIPT_INVALID", "The matrix receipt is missing a required field.") from exc
    if _canonical(packet) != _canonical(expected):
        raise _refusal("MATRIX_RECEIPT_MISMATCH", "The saved matrix receipt differs from exact recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": "https://darthceltic.github.io/mathcase/visitor/", "scope": SCOPE}, sources=[SOURCE])
