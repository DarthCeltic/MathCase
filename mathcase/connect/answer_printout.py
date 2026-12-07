"""MCP chat printouts and the safe answer card shared by MathCase tools."""

from __future__ import annotations

import json
import base64
from collections.abc import Callable
from functools import wraps
from pathlib import Path
import re
from fractions import Fraction
from math import gcd, isqrt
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

    # The learner-facing formatter uses a real minus sign.  Normalize only
    # for tokenization, then put the sign back into every displayed term.
    parse_problem = problem.replace("−", "-").replace("–", "-")
    compact = parse_problem.replace(" ", "").replace("*", "")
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
        display_term = f"−{unsigned}" if sign else unsigned
        if power == 1:
            lines.append(f"d/dx ({display_term}) = {coefficient_display.replace('-', '−')}.")
            continue
        next_power = power - 1
        derivative_value = coefficient_value * power
        derivative = f"{derivative_value}x^{next_power}".replace("-", "−")
        if derivative_value == 1:
            derivative = f"x^{next_power}"
        derivative_value_display = str(derivative_value).replace("-", "−")
        lines.append(f"Power rule: d/dx ({display_term}) = {derivative_value_display}·x^({power}−1) = {derivative}.")
    if not lines:
        lines.append(f"The exact derivative is {computed}.")
    return lines


def _is_what_is_question(question: str) -> bool:
    return bool(re.match(r"^\s*(?:what|how\s+much|calculate|compute|find)\b", question, re.IGNORECASE))


def _fraction_text(value: Any) -> str:
    if isinstance(value, dict) and {"numerator", "denominator"} <= set(value):
        numerator = str(value["numerator"])
        denominator = str(value["denominator"])
        return numerator if denominator == "1" else f"{numerator}/{denominator}"
    return str(value)


def _display_polynomial(expression: str) -> str:
    """Canonical, learner-facing order for a small polynomial expression."""
    compact = str(expression).replace(" ", "").replace("*", "")
    if not compact:
        return compact
    terms = re.findall(r"[+-]?[^+-]+", compact)
    parsed: list[tuple[int, int, str]] = []
    for raw in terms:
        sign = -1 if raw.startswith("-") else 1
        unsigned = raw.lstrip("+-")
        if "x" in unsigned:
            coefficient, _, exponent_text = unsigned.partition("x")
            coefficient = coefficient or "1"
            exponent = int(exponent_text[1:] or "1") if exponent_text.startswith("^") else 1
            value = sign * int(coefficient)
        else:
            exponent = 0
            value = sign * int(unsigned)
        if value:
            parsed.append((exponent, value, raw))
    parsed.sort(key=lambda item: item[0], reverse=True)
    rendered: list[str] = []
    for index, (exponent, coefficient, _raw) in enumerate(parsed):
        negative = coefficient < 0
        magnitude = abs(coefficient)
        if exponent == 0:
            term = str(magnitude)
        elif exponent == 1:
            term = "x" if magnitude == 1 else f"{magnitude}x"
        else:
            term = f"x^{exponent}" if magnitude == 1 else f"{magnitude}x^{exponent}"
        if index == 0:
            rendered.append(("−" if negative else "") + term)
        else:
            rendered.append((" − " if negative else " + ") + term)
    return "".join(rendered) or "0"


def _integer_factorization_sentence(n: int) -> str:
    if n <= 1:
        return "Primes are whole numbers greater than 1."
    factors = _smallest_factorization(n)
    if factors != str(n):
        return f"{n} = {factors}."
    limit = isqrt(n)
    if limit < 2:
        return f"{n} has no divisor other than 1 and itself, so {n} is prime."
    return f"{n} has no divisor from 2 to {limit}, and {limit + 1} × {limit + 1} is more than {n}, so {n} is prime."


def _concrete_working(operation: str, arguments: Any, result: Any, expected: Any) -> list[str]:
    args = arguments if isinstance(arguments, dict) else {}
    result_text = _fraction_text(result)
    if operation == "percent":
        percent, amount = args.get("percent"), args.get("amount")
        return [f"{percent}% of {amount} = {percent}/100 × {amount} = {result_text}."]
    if operation == "mean":
        values = [str(item) for item in args.get("values", [])]
        if values:
            total = sum((Fraction(value) for value in values), Fraction(0))
            total_text = _fraction_text({"numerator": str(total.numerator), "denominator": str(total.denominator)})
            return [f"({' + '.join(values)}) ÷ {len(values)} = {total_text} ÷ {len(values)} = {result_text}."]
    if operation == "circle_area":
        radius = str(args.get("radius"))
        coefficient = _fraction_text(result.get("coefficient", result) if isinstance(result, dict) else result)
        return [f"Area = π × r² = π × {radius}² = {coefficient}π."]
    if operation == "rectangle_area":
        return [f"Area = {args.get('width')} × {args.get('height')} = {result_text}."]
    if operation == "triangle_area":
        return [f"Area = ½ × {args.get('base')} × {args.get('height')} = {result_text}."]
    if operation == "ratio_simplify":
        a, b = int(args.get("a")), int(args.get("b"))
        divisor = gcd(abs(a), abs(b))
        return [f"{a} ÷ {divisor} = {a // divisor} and {b} ÷ {divisor} = {b // divisor}, so {a}:{b} = {result.get('a')}:{result.get('b')}."]
    if operation == "gcd":
        a, b = abs(int(args.get("a"))), abs(int(args.get("b")))
        left, right = max(a, b), min(a, b)
        steps: list[str] = []
        while right:
            quotient, remainder = divmod(left, right)
            steps.append(f"{left} = {quotient} × {right} + {remainder}")
            left, right = right, remainder
        return ["; ".join(steps) + f"; so the gcd is {result}."]
    if operation == "lcm":
        a, b = int(args.get("a")), int(args.get("b"))
        divisor = gcd(abs(a), abs(b))
        return [f"{a} × {b} ÷ gcd({a}, {b}) = {a * b} ÷ {divisor} = {result}."]
    if operation == "factorial":
        n = int(args.get("n"))
        product = " × ".join(str(item) for item in range(n, 0, -1)) or "1"
        return [f"{product} = {result_text}."]
    if operation == "integer_sqrt":
        n = int(args.get("n"))
        return [f"{result_text} × {result_text} = {n}."]
    if operation == "is_divisible":
        n, divisor = int(args.get("n", args.get("a"))), int(args.get("divisor", args.get("b")))
        if n % divisor == 0:
            return [f"{n} = {divisor} × {n // divisor}."]
        return [f"{n} ÷ {divisor} has remainder {n % divisor}."]
    if operation in {"is_prime", "is_composite"}:
        return [_integer_factorization_sentence(int(args.get("n")))]
    return [f"{operation} was evaluated exactly, giving {result_text}."]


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
        what_is = _is_what_is_question(str(data.get("question", "")))
        if what_is:
            answer = str(data.get("answer_sentence") or f"{left} = {computed}.")
            working = [f"{left} = {computed}."]
        elif verdict == "ARITHMETIC_TRUE":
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
        computed_display = _display_polynomial(computed)
        problem_display = _display_polynomial(problem)
        claimed = str((receipt or {}).get("answer", data.get("answer", "")))
        if verdict == "CALCULUS_TRUE":
            answer = f"True — the derivative of {problem_display} is {computed_display}."
        elif verdict == "CALCULUS_FALSE":
            answer = f"False — the derivative of {problem_display} is {computed_display}, not {_display_polynomial(claimed)}."
        working = _power_rule_working(problem_display, computed_display)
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
        working = [_integer_factorization_sentence(int(problem))]
        process = ["Factored the integer by exact trial division.", "Ran the bounded primality checker."]
    elif receipt and receipt.get("schema") == "mathcase-rational-polynomial-roots-v2":
        roots = receipt.get("roots", [])
        question = str(data.get("question", ""))
        equation = re.sub(r"^\s*solve\s+", "", question, flags=re.IGNORECASE).rstrip(" ?.!" )
        if len(roots) == 1 and re.search(r"x", equation, re.IGNORECASE):
            root = str(roots[0])
            match = re.search(r"(?P<a>[+-]?\d+)\s*x\s*([+-])\s*(?P<b>\d+)\s*=\s*(?P<c>[+-]?\d+)", equation, re.IGNORECASE)
            if match:
                a = int(match.group("a")); b = int(match.group("b")); c = int(match.group("c"))
                signed_b = b if match.group(2) == "+" else -b
                right = c - signed_b
                working = [f"{equation}; {a}x = {right}; x = {root}."]
            else:
                working = [f"{equation}; x = {root}."]
        else:
            working = [f"Solved {equation} exactly; roots are {', '.join(str(root) for root in roots)}."]
        answer = f"x = {', '.join(str(root) for root in roots)}."
        process = ["Parsed the polynomial equation exactly.", "Isolated the exact rational roots.", "Ran the bounded equation checker."]
    elif receipt and receipt.get("schema") == "mathcase-exponents-roots-v1":
        kind = str(receipt.get("kind", ""))
        if kind == "power":
            try:
                problem = json.loads(str(receipt.get("problem", "{}")))
            except json.JSONDecodeError:
                problem = {}
            base, exponent = str(problem.get("base", "?")), int(problem.get("exponent", 0))
            if 0 <= exponent <= 12:
                expression = " × ".join([base] * exponent) or "1"
                working = [f"{expression} = {receipt.get('computed', data.get('computed', 'the exact value'))}."]
            else:
                working = [f"{base}^{exponent} = {receipt.get('computed', data.get('computed', 'the exact value'))}."]
            answer = str(data.get("answer_sentence") or f"{base}^{exponent} = {receipt.get('computed', data.get('computed', 'the exact value'))}.")
            process = ["Parsed the exact integer power.", "Evaluated the bounded exponent checker."]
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
        what_is = _is_what_is_question(str(data.get("question", "")))
        if what_is:
            answer = str(data.get("answer_sentence") or f"{statement} = {result}.")
        elif verdict == "CONCRETE_TRUE":
            answer = f"True — {statement} = {result}"
        elif verdict == "CONCRETE_FALSE":
            answer = f"False — {statement} = {result}, not {expected}"
        else:
            answer = data.get("answer_sentence") or answer
        if operation == "choose" and verdict == "CONCRETE_COMPUTED":
            answer = f"{statement} = {result}."
            working = [f"{statement} = {result}."]
            process = ["Parsed the counting inputs exactly.", "Ran the bounded exact arithmetic checker."]
        elif operation == "is_prime" and isinstance(arguments, dict) and isinstance(arguments.get("n"), int):
            n = int(arguments["n"])
            if result is False:
                answer = f"False — {n} is not prime"
            working = [_integer_factorization_sentence(n)]
            process = ["Parsed the integer input exactly.", "Ran the bounded primality checker."]
        else:
            working = _concrete_working(operation, arguments, result, expected)
            if what_is and operation in {"gcd", "lcm", "is_prime", "is_composite", "is_divisible"}:
                answer = str(data.get("answer_sentence") or answer)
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

    open_problem_name = data.get("open_problem_name")
    if not open_problem_name:
        sentence = str(data.get("answer_sentence", ""))
        match = re.match(r"(?P<name>.+?) remains open;", sentence, re.IGNORECASE)
        open_problem_name = match.group("name") if match else None
    if not receipt and open_problem_name:
        working = ["No checker ran: this is an open problem."]
        process = ["Read the engine's open-problem classification."]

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
    open_problem_name = data.get("open_problem_name")
    if not open_problem_name:
        sentence = str(data.get("answer_sentence", ""))
        match = re.match(r"(?P<name>.+?) remains open;", sentence, re.IGNORECASE)
        open_problem_name = match.group("name") if match else None
    if not receipt and open_problem_name:
        not_checked = f"{open_problem_name} is open; no finite search proves it."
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


def as_call_tool_result(result: dict[str, Any]) -> CallToolResult:
    """Keep structuredContent while putting the human printout first."""
    structured = result
    return CallToolResult(
        content=[
            TextContent(type="text", text=render_printout(result)),
            TextContent(type="text", text=json.dumps(result, ensure_ascii=False, sort_keys=True)),
        ],
        structuredContent=structured,
    )


def wrap_answer_tool(function: Callable[..., Any]) -> Callable[..., Any]:
    """Adapt one public tool to the two-block chat contract."""
    @wraps(function)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        result = function(*args, **kwargs)
        if isinstance(result, dict):
            return as_call_tool_result(result)
        return result

    wrapped.__annotations__ = dict(getattr(function, "__annotations__", {}))
    wrapped.__annotations__["return"] = Any
    return wrapped
