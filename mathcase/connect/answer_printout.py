"""MCP chat printouts and the safe answer card shared by MathCase tools."""

from __future__ import annotations

import json
import base64
from collections.abc import Callable
from functools import wraps
from pathlib import Path
import re
from typing import Any

from mcp.types import CallToolResult, TextContent


ANSWER_APP_URI = "ui://mathcase/answer-printout-v1.html"
ANSWER_APP_HTML_PATH = Path(__file__).with_name("answer_app.html")
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/"
ANSWER_TOOL_NAMES = {"mathcase_plain_question", "mathcase_check_math", "mathcase_check_case", "mathcase_check_fraction"}


def _smallest_factorization(n: int) -> str:
    """Return a compact exact factorization for a bounded positive integer."""
    if n < 2:
        return str(n)
    factors: list[str] = []
    remainder = n
    divisor = 2
    while divisor * divisor <= remainder:
        while remainder % divisor == 0:
            factors.append(str(divisor))
            remainder //= divisor
        divisor += 1 if divisor == 2 else 2
    if remainder > 1:
        factors.append(str(remainder))
    return " × ".join(factors)


def _data(result: dict[str, Any]) -> dict[str, Any]:
    value = result.get("data")
    return value if isinstance(value, dict) else result


def _receipt(data: dict[str, Any]) -> dict[str, Any] | None:
    value = data.get("receipt")
    return value if isinstance(value, dict) else None


def answer_board_url(data: dict[str, Any]) -> str:
    """Create a compact board link carrying the exact answer projection."""
    existing = data.get("board_url")
    if isinstance(existing, str) and existing:
        return existing
    answer_sentence = data.get("answer_sentence")
    if not isinstance(answer_sentence, str) or not answer_sentence:
        answer_sentence, _, _ = _answer_and_working(data)
    payload = {
        "question": data.get("question") or data.get("claim") or data.get("statement") or (_receipt(data) or {}).get("problem", ""),
        "answer_sentence": answer_sentence,
        "how_worked": data.get("how_worked", []),
        "not_checked": data.get("not_checked", ""),
        "receipt_sha256": data.get("receipt_sha256") or (_receipt(data) or {}).get("receipt_sha256"),
    }
    token = base64.urlsafe_b64encode(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).rstrip(b"=").decode("ascii")
    return f"{BOARD_URL}#answer-receipt={token}"


def attach_answer_board_url(result: dict[str, Any]) -> dict[str, Any]:
    """Return a result with a portable exact-answer board link."""
    data = result.get("data")
    if isinstance(data, dict):
        data["board_url"] = answer_board_url(data)
    return result


def _pretty_expression(value: str) -> str:
    return (
        value.replace(" * ", " × ")
        .replace("*", " × ")
        .replace(" / ", " / ")
    ).replace("  ", " ").strip()


def _power_rule_working(problem: str, computed: str) -> list[str]:
    """Explain each polynomial power term without relying on a special case."""
    import re

    compact = problem.replace(" ", "").replace("*", "")
    terms = re.findall(r"[+-]?\d*\.?\d*x(?:\^\d+)?|[+-]?\d+", compact)
    lines: list[str] = []
    for term in terms:
        if "x" not in term:
            lines.append(f"d/dx ({term}) = 0.")
            continue
        sign = "-" if term.startswith("-") else ""
        unsigned = term.lstrip("+-")
        if "x^" in unsigned:
            coefficient, _, exponent = unsigned.partition("x^")
        else:
            coefficient, exponent = unsigned[:-1], "1"
        coefficient = coefficient or "1"
        power = int(exponent or "1")
        if power == 0:
            lines.append(f"d/dx ({term}) = 0.")
            continue
        coefficient_value = int(coefficient) if coefficient.isdigit() else 1
        if sign:
            coefficient_value *= -1
        coefficient_display = str(coefficient_value)
        display_term = f"-{unsigned}" if sign else unsigned
        if power == 1:
            lines.append(f"d/dx ({display_term}) = {coefficient_display}.")
            continue
        next_power = power - 1
        derivative_value = coefficient_value * power
        derivative = f"{derivative_value}x^{next_power}"
        if derivative_value == 1:
            derivative = f"x^{next_power}"
        lines.append(f"Power rule: d/dx ({display_term}) = {derivative_value}·x^({power}−1) = {derivative}.")
    if not lines:
        lines.append(f"The exact derivative is {computed}.")
    return lines


def _answer_and_working(data: dict[str, Any]) -> tuple[str, list[str], list[str]]:
    """Project a human answer and mathematical steps from receipt-backed data."""
    receipt = _receipt(data)
    verdict = str(data.get("verdict") or (receipt or {}).get("verdict", ""))
    answer = data.get("answer_sentence")
    answer = answer if isinstance(answer, str) else "MathCase did not certify an answer."
    working: list[str] = []
    process: list[str] = []

    if receipt and receipt.get("schema") in {
        "mathcase-decimal-rational-equality-v1",
        "mathcase-decimal-rational-equality-v2",
        "mathcase-rational-equality-v1",
    }:
        claim = str(receipt.get("claim", ""))
        left, _, right = claim.partition("=")
        left = _pretty_expression(left.strip())
        right = right.strip()
        computed = str(receipt.get("left", ""))
        claimed = str(receipt.get("right", right))
        if verdict == "ARITHMETIC_TRUE":
            answer = f"True — {left} = {computed}"
            working = [f"{left} = {computed}", f"Both sides equal {computed}."]
        elif verdict == "ARITHMETIC_FALSE":
            answer = f"False — {left} = {computed}, not {claimed}"
            working = [f"{left} = {computed}", f"{computed} ≠ {claimed}"]
        process = ["Parsed the typed inputs as exact rational arithmetic.", "Ran the bounded arithmetic checker."]
    elif receipt and receipt.get("schema") == "mathcase-polynomial-symbolic-derivative-v1":
        question = str(data.get("question", ""))
        problem = question
        marker = "derivative of "
        if marker in question.lower():
            problem = question[question.lower().index(marker) + len(marker):].rstrip(" ?")
        computed = str(receipt.get("computed_polynomial", data.get("computed", "the exact derivative")))
        answer = f"The derivative of {problem} is {computed}."
        working = _power_rule_working(problem, computed)
        process = ["Read the expression as typed.", "Applied the power rule term by term.", "Ran the exact symbolic derivative checker."]
    elif data.get("case_id") == "structured-calculus" and data.get("kind") == "derivative":
        problem = str(receipt.get("problem", data.get("problem", "the expression"))) if receipt else str(data.get("problem", "the expression"))
        computed = str(receipt.get("computed", data.get("computed", "the exact derivative"))) if receipt else str(data.get("computed", "the exact derivative"))
        computed_display = computed.replace(" * ", "").replace("*", "")
        claimed = str((receipt or {}).get("answer", data.get("answer", "")))
        if verdict == "CALCULUS_TRUE":
            answer = f"True — the derivative of {problem} is {computed_display}."
        elif verdict == "CALCULUS_FALSE":
            answer = f"False — the derivative of {problem} is {computed_display}, not {claimed}."
        working = _power_rule_working(problem, computed)
        process = ["Read the expression as typed.", "Applied the power rule term by term.", "Ran the exact symbolic derivative checker."]
    elif data.get("case_id") == "structured-number-theory" and data.get("kind") == "primality":
        receipt_result = (receipt or {}).get("result", {})
        problem = str((receipt or {}).get("problem", data.get("problem", "the integer")))
        claimed = str((receipt or {}).get("answer", data.get("answer", "prime")))
        result_kind = str(receipt_result.get("expected", "prime")) if isinstance(receipt_result, dict) else "prime"
        factors = str(receipt_result.get("factors", "")) if isinstance(receipt_result, dict) else ""
        factor_display = re.sub(r"\s*\*\s*", " × ", factors)
        answer = data.get("answer_sentence") if isinstance(data.get("answer_sentence"), str) else answer
        if verdict == "NUMBER_TRUE":
            answer = f"True — {problem} is {result_kind}."
        elif verdict == "NUMBER_FALSE":
            answer = f"False — {problem} is {result_kind}, not {claimed}."
        working = [f"Is {problem} prime? (claimed answer: {claimed})", f"{problem} = {factor_display}." if factors else f"{problem} has no factor up to its square root."]
        process = ["Factored the integer by exact trial division.", "Ran the bounded primality checker."]
    elif receipt and receipt.get("schema") in {
        "mathcase-bounded-concrete-math-v1",
        "mathcase-bounded-concrete-math-v2",
    }:
        operation = str(receipt.get("operation", data.get("operation", "the operation")))
        arguments = receipt.get("arguments", data.get("arguments", {}))
        result = receipt.get("result", data.get("result", ""))
        expected = receipt.get("expected", data.get("expected"))
        if operation in {"gcd", "lcm"} and isinstance(arguments, dict):
            statement = f"{operation}({arguments.get('a')}, {arguments.get('b')})"
        elif operation == "choose" and isinstance(arguments, dict):
            statement = f"{arguments.get('n')} choose {arguments.get('k')}"
        else:
            statement = operation
        if verdict == "CONCRETE_TRUE":
            answer = f"True — {statement} = {result}"
        elif verdict == "CONCRETE_FALSE":
            answer = f"False — {statement} = {result}, not {expected}"
        else:
            answer = data.get("answer_sentence") or answer
        if operation == "choose" and verdict == "CONCRETE_COMPUTED":
            answer = f"{statement} = {result}."
            working = [f"{statement} = {result}."]
            process = ["Parsed the counting inputs exactly.", "Ran the bounded exact arithmetic checker."]
        elif operation == "is_prime" and result is False and isinstance(arguments, dict) and isinstance(arguments.get("n"), int):
            n = int(arguments["n"])
            answer = f"False — {n} is not prime"
            working = [f"{n} = {_smallest_factorization(n)}, so {n} is not prime."]
            process = ["Parsed the integer input exactly.", "Ran the bounded primality checker."]
        else:
            working = [f"Computed {statement} exactly as {result}."]
        if expected is not None and verdict == "CONCRETE_FALSE":
            working.append(f"The claimed value was {expected}.")
        process = ["Parsed the typed operation and arguments.", "Ran the bounded exact arithmetic checker."]
    elif data.get("verdict") in {"IDENTITY_VERIFIED", "IDENTITY_FALSE"} and isinstance(data.get("cross_products"), dict):
        statement = str(data.get("statement", "the supplied identity"))
        cross = data["cross_products"]
        left, _, right = statement.partition("=")
        if verdict == "IDENTITY_FALSE":
            answer = f"False — {left.strip()} ≠ {right.strip()}"
            working = [f"{left.strip()} ≠ {right.strip()}", f"Cross products differ: {cross.get('left', '')} ≠ {cross.get('right', '')}."]
        else:
            answer = f"True — {statement}"
            working = [statement, f"Both cross products equal {cross.get('left', '')}."]
        process = ["Parsed the denominators as exact integers.", "Ran the exact cross-product checker."]
    elif isinstance(data.get("how_worked"), list):
        working = [str(step) for step in data["how_worked"] if isinstance(step, str)]
        process = [step for step in working if step.startswith(("Parsed ", "Ran ", "Attached ", "Read the question"))]
        working = [step for step in working if step not in process]

    question_text = str(data.get("question", "")).lower()
    if not receipt and ("goldbach" in question_text or ("every even" in question_text and "prime" in question_text)):
        working = ["No checker ran: this is an open problem."]
        process = ["Read the question as Goldbach's conjecture."]

    if not working and receipt is None:
        working = ["No checker ran for this question."]
    if not process:
        process = ["The result is tied to the receipt shown above."] if receipt else ["No checker ran."]
    return answer, working, process


def _question_for_printout(data: dict[str, Any]) -> str:
    receipt = _receipt(data)
    if data.get("case_id") == "structured-calculus" and data.get("kind") == "derivative":
        problem = str((receipt or {}).get("problem", data.get("problem", "the expression")))
        claimed = str((receipt or {}).get("answer", data.get("answer", "the claimed derivative")))
        return f"Derivative of {problem} (claimed answer: {claimed})"
    if data.get("case_id") == "structured-number-theory" and data.get("kind") == "primality":
        problem = str((receipt or {}).get("problem", data.get("problem", "the integer")))
        claimed = str((receipt or {}).get("answer", data.get("answer", "prime")))
        return f"Is {problem} prime? (claimed answer: {claimed})"
    return str(data.get("question") or data.get("claim") or data.get("statement") or (receipt or {}).get("problem") or "")


def render_printout(result: dict[str, Any]) -> str:
    """Render the first MCP content block without executing or trusting HTML."""
    if result.get("refused"):
        reason = str(result.get("why") or result.get("reason") or result.get("code") or "The checker declined this input.")
        return "\n".join(("# MathCase", "", "**Answer:** MathCase did not certify an answer.", f"**Why:** {reason}"))
    data = _data(result)
    answer, working, process = _answer_and_working(data)
    receipt = _receipt(data)
    question = _question_for_printout(data)
    not_checked = str(data.get("not_checked") or data.get("scope") or "The broader question was not checked.")
    if receipt and receipt.get("schema") == "mathcase-polynomial-symbolic-derivative-v1":
        not_checked = "Checked with exact symbolic algebra."
    if not receipt and ("goldbach" in question.lower() or ("every even" in question.lower() and "prime" in question.lower())):
        not_checked = "Goldbach's conjecture is open; no finite search proves it."
    digest = str(data.get("receipt_sha256") or (receipt or {}).get("receipt_sha256") or "")
    board_url = str(data.get("board_url") or BOARD_URL)
    lines = ["# MathCase", "", f"**Question:** {question}", f"**Answer:** {answer}", "**Working:**"]
    lines.extend(f"- {step}" for step in working)
    lines.extend([
        f"**Not checked:** {not_checked}",
        f"**Receipt:** `{digest[:12]}` — replay with `mathcase_replay`" if digest else "**Receipt:** No receipt was produced.",
        f"**Board:** [Open the MathCase board]({board_url})",
        f"**How MathCase checked it:** {' '.join(process)}",
    ])
    return "\n".join(lines)


def as_call_tool_result(result: dict[str, Any], *, include_working: bool = False) -> CallToolResult:
    """Keep structuredContent while putting the human printout first."""
    structured = result
    data = result.get("data")
    if include_working and isinstance(data, dict):
        answer, working, process = _answer_and_working(data)
        projected_data = dict(data)
        projected_data["answer_sentence"] = answer
        projected_data["working"] = working
        projected_data["process"] = process
        structured = dict(result)
        structured["data"] = projected_data
    return CallToolResult(
        content=[
            TextContent(type="text", text=render_printout(result)),
            TextContent(type="text", text=json.dumps(result, ensure_ascii=False, sort_keys=True)),
        ],
        structuredContent=structured,
    )


def wrap_answer_tool(function: Callable[..., Any], *, include_working: bool = False) -> Callable[..., Any]:
    """Adapt one public tool to the two-block chat contract."""
    @wraps(function)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        result = function(*args, **kwargs)
        if isinstance(result, dict):
            return as_call_tool_result(result, include_working=include_working)
        return result

    wrapped.__annotations__ = dict(getattr(function, "__annotations__", {}))
    wrapped.__annotations__["return"] = Any
    return wrapped
