"""Bounded exact calculus for the structured mathematics door.

The caller supplies formal expressions; this module never guesses what an
English question means.  Derivatives use a small symbolic AST, while
antiderivatives, definite integrals and limits stay on an exact rational
polynomial/rational-function boundary.  Unsupported transcendental cases
decline rather than returning a numerical approximation.
"""

from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
import re
from typing import Any

from mathcase.connect import projection


CASE_ID = "structured-calculus"
SCHEMA = "mathcase-calculus-v1"
SOURCE = "mathcase/connect/calculus_structured.py"
KINDS = {"derivative", "antiderivative", "definite_integral", "limit", "tangent_line"}
SCOPE = (
    "Exact symbolic differentiation and rational polynomial calculus. "
    "exp, ln, sin, cos, tan, sqrt, pi and e are parsed for derivative rules; "
    "integrals, limits and tangent lines use an exact rational polynomial boundary."
)
MAX_CHARS = 500
MAX_DEGREE = 12
MAX_COMPONENT = 10**18


@dataclass(frozen=True)
class _Tok:
    kind: str
    value: str
    start: int = 0
    end: int = 0


Expr = tuple[Any, ...]


def _refusal(code: str, message: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, message)


def _fraction(value: Fraction | int) -> Fraction:
    value = Fraction(value)
    if abs(value.numerator) > MAX_COMPONENT or value.denominator > MAX_COMPONENT:
        raise _refusal("CALCULUS_LIMIT_EXCEEDED", "Exact coefficients must stay within the declared size limit.")
    return value


def _c(value: Fraction | int) -> Expr:
    value = _fraction(value)
    return ("const", value.numerator, value.denominator)


def _value(expr: Expr) -> Fraction:
    return Fraction(expr[1], expr[2])


def _is_const(expr: Expr) -> bool:
    return expr[0] == "const"


def _is_zero(expr: Expr) -> bool:
    return _is_const(expr) and _value(expr) == 0


def _is_one(expr: Expr) -> bool:
    return _is_const(expr) and _value(expr) == 1


def _key(expr: Expr) -> str:
    return json.dumps(_json_expr(expr), sort_keys=True, separators=(",", ":"))


def _json_expr(expr: Expr) -> Any:
    if expr[0] == "const":
        return ["const", expr[1], expr[2]]
    if expr[0] in {"var", "symbol"}:
        return [expr[0], expr[1]]
    if expr[0] == "func":
        return ["func", expr[1], _json_expr(expr[2])]
    if expr[0] == "pow":
        return ["pow", _json_expr(expr[1]), expr[2]]
    return [expr[0], *(_json_expr(item) for item in expr[1:])]


def _neg(expr: Expr) -> Expr:
    return _mul(_c(-1), expr)


def _add(*items: Expr) -> Expr:
    terms: list[Expr] = []
    constant = Fraction(0)
    for item in items:
        if item[0] == "add":
            terms.extend(item[1])
        elif _is_const(item):
            constant += _value(item)
        else:
            terms.append(item)
    if constant:
        terms.append(_c(constant))
    terms = [item for item in terms if not _is_zero(item)]
    if not terms:
        return _c(0)
    terms.sort(key=_key)
    return terms[0] if len(terms) == 1 else ("add", tuple(terms))


def _mul(*items: Expr) -> Expr:
    factors: list[Expr] = []
    constant = Fraction(1)
    for item in items:
        if item[0] == "mul":
            factors.extend(item[1])
        else:
            factors.append(item)
    nonconstant: list[Expr] = []
    for item in factors:
        if _is_const(item):
            constant *= _value(item)
        else:
            nonconstant.append(item)
    factors = nonconstant
    if constant == 0:
        return _c(0)
    if constant != 1 or not factors:
        factors.append(_c(constant))
    factors = [item for item in factors if not _is_one(item)]
    if not factors:
        return _c(1)
    factors.sort(key=_key)
    return factors[0] if len(factors) == 1 else ("mul", tuple(factors))


# The domain of a typed expression is what the caller wrote, not what the parser
# leaves after simplifying: 0/x is the constant 0, yet it has no value at x = 0.
# While a problem is parsed, every divisor and every ln or sqrt argument that
# contains x is recorded as (condition, expression, spelling) before anything is
# cancelled; the checks below read them back.
_ATOMS: ContextVar[list[tuple[str, Expr, str]] | None] = ContextVar("mathcase_calculus_domain_atoms", default=None)


def _note_domain(condition: str, expr: Expr, shown: str | None) -> None:
    atoms = _ATOMS.get()
    if atoms is not None and _contains_variable(expr):
        atoms.append((condition, expr, shown or _format(expr)))


def _div(left: Expr, right: Expr, *, display: str | None = None) -> Expr:
    if _is_zero(right):
        raise _refusal("CALCULUS_DIVISION_BY_ZERO", "Division by zero is undefined in the calculus expression.")
    _guard_denominator_domain(right, display=display)
    _note_domain("ne0", right, display)
    if _is_zero(left):
        return _c(0)
    if _is_const(right):
        divisor = _value(right)
        if _is_const(left):
            return _c(_value(left) / divisor)
        if divisor == 1:
            return left
        # Keep rational coefficients canonical.  This also turns the common
        # student spelling x^3/3 into a polynomial expression rather than a
        # quotient-shaped AST that formats as an unsimplified derivative.
        return _mul(left, _c(Fraction(1, 1) / divisor))
    return ("div", left, right)


def _pow(base: Expr, exponent: int) -> Expr:
    if exponent < -MAX_DEGREE or exponent > MAX_DEGREE:
        raise _refusal("CALCULUS_LIMIT_EXCEEDED", "Integer exponents must be between -12 and 12.")
    if exponent == 0:
        return _c(1)
    if exponent < 0:
        return _div(_c(1), _pow(base, -exponent))
    if _is_const(base):
        return _c(_value(base) ** exponent)
    if exponent == 1:
        return base
    return ("pow", base, exponent)


def _func(name: str, arg: Expr) -> Expr:
    if name not in {"exp", "ln", "sin", "cos", "tan", "sqrt"}:
        raise _refusal("CALCULUS_NOTATION_INVALID", f"Function {name} is not in the supported notation.")
    # A constant square root is an exact constant, so simplify the one
    # boundary value that is useful in otherwise polynomial expressions.
    # Domain checks for ln/sqrt happen in the parser before simplification;
    # this keeps an invalid term from disappearing inside ``0 * ...``.
    if name == "sqrt" and _is_const(arg) and _value(arg) == 0:
        return _c(0)
    return ("func", name, arg)


_TOKENS = re.compile(r"\s*(?:(?P<number>(?:\d+(?:\.\d*)?|\.\d+))|(?P<name>[A-Za-z][A-Za-z0-9_]*)|(?P<op>[+\-*/^(),]))")


def _display_operand(text: str) -> str:
    """Keep the user's operand spelling for a domain refusal."""
    shown = text.strip()
    if len(shown) >= 2 and shown[0] == "(" and shown[-1] == ")":
        depth = 0
        closes_at_end = True
        for index, char in enumerate(shown):
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth == 0 and index != len(shown) - 1:
                    closes_at_end = False
                    break
        if closes_at_end and depth == 0:
            shown = shown[1:-1].strip()
    return shown


class _Parser:
    def __init__(self, text: str):
        if not isinstance(text, str) or not text.strip():
            raise _refusal("CALCULUS_NOTATION_INVALID", "Give one non-empty formal calculus expression.")
        if len(text) > MAX_CHARS:
            raise _refusal("CALCULUS_LIMIT_EXCEEDED", "A calculus expression is limited to 500 characters.")
        self.text = text
        self.tokens: list[_Tok] = []
        position = 0
        while position < len(text):
            if not text[position:].strip():
                break
            match = _TOKENS.match(text, position)
            if not match:
                raise _refusal("CALCULUS_NOTATION_INVALID", "Use exact numbers, x, pi, e, functions and + - * / ^.")
            self.tokens.append(_Tok(
                "number" if match.group("number") else "name" if match.group("name") else "op",
                match.group(0).strip(), match.start(), match.end(),
            ))
            position = match.end()
        self.tokens.append(_Tok("end", "", len(text), len(text)))
        self.index = 0

    def peek(self, value: str | None = None) -> _Tok:
        token = self.tokens[self.index]
        if value is not None and token.value != value:
            raise _refusal("CALCULUS_NOTATION_INVALID", f"Expected '{value}' in the formal expression.")
        return token

    def take(self, value: str | None = None) -> _Tok:
        token = self.peek(value)
        self.index += 1
        return token

    def parse(self) -> Expr:
        result = self.expression()
        if self.peek().kind != "end":
            raise _refusal("CALCULUS_NOTATION_INVALID", "Implicit multiplication is not supported; write '*'.")
        return result

    def expression(self) -> Expr:
        result = self.term()
        while self.peek().value in {"+", "-"}:
            operator = self.take().value
            right = self.term()
            result = _add(result, right if operator == "+" else _neg(right))
        return result

    def term(self) -> Expr:
        result = self.unary()
        while self.peek().value in {"*", "/"}:
            operator = self.take().value
            right_start = self.index
            right = self.unary()
            if operator == "*":
                result = _mul(result, right)
            else:
                start = self.tokens[right_start].start
                end = self.tokens[self.index - 1].end
                result = _div(result, right, display=_display_operand(self.text[start:end]))
        return result

    def unary(self) -> Expr:
        if self.peek().value in {"+", "-"}:
            negative = self.take().value == "-"
            result = self.unary()
            return _neg(result) if negative else result
        return self.power()

    def power(self) -> Expr:
        result = self.primary()
        if self.peek().value == "^":
            self.take("^")
            if self.peek().value == "(":
                raise _refusal(
                    "CALCULUS_NOTATION_INVALID",
                    "Use an unparenthesized negative integer exponent, for example x^-3.",
                )
            sign = -1 if self.peek().value == "-" else 1
            if self.peek().value in {"+", "-"}:
                self.take()
            token = self.take()
            if token.kind != "number" or not re.fullmatch(r"\d+", token.value):
                raise _refusal("CALCULUS_NOTATION_INVALID", "Exponents must be integer literals.")
            result = _pow(result, sign * int(token.value))
        return result

    def primary(self) -> Expr:
        token = self.take()
        if token.kind == "number":
            try:
                return _c(Fraction(token.value))
            except (ValueError, ZeroDivisionError) as exc:
                raise _refusal("CALCULUS_NOTATION_INVALID", "The numeric literal is not exact.") from exc
        if token.kind == "name":
            if token.value in {"x", "C"}:
                return ("var", token.value)
            if token.value in {"pi", "e"}:
                return ("symbol", token.value)
            if self.peek().value == "(":
                opening = self.take("(")
                argument = self.expression()
                closing = self.take(")")
                argument_text = self.text[opening.end:closing.start].strip()
                _guard_function_domain(token.value, argument, argument_text)
                if token.value == "ln":
                    _note_domain("pos", argument, argument_text)
                elif token.value == "sqrt":
                    _note_domain("nonneg", argument, argument_text)
                return _func(token.value, argument)
            raise _refusal("CALCULUS_NOTATION_INVALID", "Only x, pi, e and supported named functions are allowed.")
        if token.value == "(":
            result = self.expression()
            self.take(")")
            return result
        raise _refusal("CALCULUS_NOTATION_INVALID", "Expected a number, x, function or parenthesized expression.")


def _parse(text: str) -> Expr:
    return _Parser(text).parse()


def _parse_domain(text: str) -> tuple[Expr, list[tuple[str, Expr, str]]]:
    """Parse a problem and return it with the domain conditions of the typed form."""
    atoms: list[tuple[str, Expr, str]] = []
    token = _ATOMS.set(atoms)
    try:
        return _Parser(text).parse(), atoms
    finally:
        _ATOMS.reset(token)


def _contains_variable(expr: Expr) -> bool:
    """Whether an expression still depends on a symbolic variable."""
    kind = expr[0]
    if kind == "var":
        return True
    if kind == "func":
        return _contains_variable(expr[2])
    if kind == "pow":
        return _contains_variable(expr[1])
    if kind in {"add", "mul"}:
        return any(_contains_variable(item) for item in expr[1])
    if kind == "div":
        return _contains_variable(expr[1]) or _contains_variable(expr[2])
    return False


def _constant_from_rational_parts(
    numerator: dict[int, Fraction], denominator: dict[int, Fraction]
) -> Fraction | None:
    """Return a constant ratio, including after common polynomial factors cancel."""
    if not denominator:
        return None
    if not numerator:
        return Fraction(0)
    if set(numerator) != set(denominator):
        return None
    degrees = sorted(numerator)
    ratio = numerator[degrees[0]] / denominator[degrees[0]]
    if all(numerator[degree] == ratio * denominator[degree] for degree in degrees):
        return ratio
    return None


def _e_power_exponent(expr: Expr) -> int | None:
    if expr[0] == "symbol" and expr[1] == "e":
        return 1
    if expr[0] == "pow":
        base_exponent = _e_power_exponent(expr[1])
        return None if base_exponent is None else base_exponent * expr[2]
    if expr[0] == "div" and _is_one(expr[1]):
        denominator_exponent = _e_power_exponent(expr[2])
        return None if denominator_exponent is None else -denominator_exponent
    return None


def _ln_e_power_value(expr: Expr) -> Fraction | None:
    """Known values for the explicitly supported ln(e^n) exception."""
    exponent = _e_power_exponent(expr)
    if exponent is not None:
        return Fraction(exponent)
    return None


def _exact_domain_value(expr: Expr) -> Fraction | None:
    """Evaluate the small exact constant boundary without assigning e or pi."""
    value = _constant_exact(expr)
    if value is not None:
        return value
    if _contains_variable(expr):
        return None
    try:
        return _eval_exact(expr, Fraction(0))
    except (ArithmeticError, TypeError, ValueError):
        return None


def _domain_label(name: str) -> str:
    return "ln" if name == "ln" else "sqrt" if name == "sqrt" else "division"


def _pi_linear(expr: Expr) -> tuple[Fraction, Fraction] | None:
    """Return (pi coefficient, rational offset) for a small linear angle."""
    kind = expr[0]
    if kind == "symbol":
        return (Fraction(1), Fraction(0)) if expr[1] == "pi" else None
    if kind == "const":
        return Fraction(0), _value(expr)
    if kind == "add":
        parts = [_pi_linear(item) for item in expr[1]]
        if any(part is None for part in parts):
            return None
        return (
            sum((part[0] for part in parts), Fraction(0)),
            sum((part[1] for part in parts), Fraction(0)),
        )
    if kind == "mul":
        result = (Fraction(0), Fraction(1))
        for item in expr[1]:
            part = _pi_linear(item)
            if part is None:
                return None
            if part[0] and result[0]:
                return None
            if part[0]:
                result = (part[0] * result[1], part[1] * result[1])
            else:
                result = (result[0] * part[1], result[1] * part[1])
        return result
    if kind == "div":
        numerator, denominator = _pi_linear(expr[1]), _pi_linear(expr[2])
        if numerator is None or denominator is None or denominator[0] != 0 or denominator[1] == 0:
            return None
        return numerator[0] / denominator[1], numerator[1] / denominator[1]
    if kind == "pow" and expr[2] == 0:
        return Fraction(0), Fraction(1)
    return None


def _cos_zero_status(expr: Expr) -> bool | None:
    """Return True/False when cos(expr) is exactly zero/nonzero, else unknown."""
    constant = _constant_exact(expr)
    if constant is not None:
        return False if constant == 0 else None
    linear = _pi_linear(expr)
    if linear is None or linear[1] != 0:
        return None
    coefficient = linear[0]
    # Among rational multiples of pi, cosine vanishes exactly at odd half-turns.
    if coefficient.denominator == 2 and coefficient.numerator % 2:
        return True
    # Keep the boundary conservative: only integer multiples are certified
    # nonzero here; values such as pi/4 remain undecided by design.
    if coefficient.denominator == 1:
        return False
    return None


def _guard_function_domain(name: str, argument: Expr, display: str | None = None) -> None:
    """Check every function argument before simplification can hide it."""
    shown = display or _format(argument)
    if name == "ln" and _ln_e_power_value(argument) is not None:
        return
    if name == "tan":
        if _contains_variable(argument):
            return
        zero_status = _cos_zero_status(argument)
        if zero_status is True:
            raise _refusal(
                "CALCULUS_DOMAIN_UNDEFINED",
                f"tan needs cos of its argument to be nonzero. Here cos({shown}) is 0.",
            )
        if zero_status is None:
            raise _refusal(
                "CALCULUS_DOMAIN_UNDECIDED",
                f"This checker cannot tell whether cos({shown}) is nonzero for tan.",
            )
        return
    value = _exact_domain_value(argument)
    if name == "ln" and value is not None and value <= 0:
        raise _refusal(
            "CALCULUS_DOMAIN_UNDEFINED",
            f"ln needs a positive number. Here its argument is {_fraction_text(value)}.",
        )
    if name == "sqrt" and value is not None and value < 0:
        raise _refusal(
            "CALCULUS_DOMAIN_UNDEFINED",
            f"sqrt needs a number that is zero or more. Here its argument is {_fraction_text(value)}.",
        )
    if name in {"ln", "sqrt"} and value is None and not _contains_variable(argument):
        raise _refusal(
            "CALCULUS_DOMAIN_UNDECIDED",
            f"This checker cannot tell whether {shown} is in the domain of {_domain_label(name)}.",
        )


def _guard_denominator_domain(denominator: Expr, *, display: str | None = None) -> None:
    """Require a constant denominator to be exactly known and nonzero."""
    shown = display or _format(denominator)
    constant = _constant_exact(denominator)
    if constant is not None:
        if constant == 0:
            raise _refusal("CALCULUS_DIVISION_BY_ZERO", "Division by zero is undefined in the calculus expression.")
        return
    if _contains_variable(denominator):
        return
    if _ln_e_power_value(denominator) is not None:
        return
    value = _exact_domain_value(denominator)
    if value == 0:
        raise _refusal("CALCULUS_DIVISION_BY_ZERO", "Division by zero is undefined in the calculus expression.")
    if value is None:
        raise _refusal(
            "CALCULUS_DOMAIN_UNDECIDED",
            f"This checker cannot tell whether {shown} is in the domain of division.",
        )


def _format(expr: Expr, parent: int = 0) -> str:
    kind = expr[0]
    if kind == "const":
        return str(_value(expr).numerator) if _value(expr).denominator == 1 else f"{_value(expr).numerator}/{_value(expr).denominator}"
    if kind in {"var", "symbol"}:
        return expr[1]
    if kind == "func":
        return f"{expr[1]}({_format(expr[2])})"
    if kind == "pow":
        body = _format(expr[1], 3)
        text = f"{body}^{expr[2]}"
        return f"({text})" if parent > 2 else text
    if kind == "div":
        text = f"{_format(expr[1], 2)} / {_format(expr[2], 2)}"
        return f"({text})" if parent > 1 else text
    if kind == "mul":
        text = " * ".join(_format(item, 2) for item in expr[1])
        return f"({text})" if parent > 1 else text
    if kind == "add":
        text = " + ".join(_format(item, 1) for item in expr[1])
        return f"({text})" if parent > 0 else text
    raise AssertionError(kind)


def _derivative(expr: Expr) -> Expr:
    kind = expr[0]
    if kind == "const" or kind == "symbol":
        return _c(0)
    if kind == "var":
        return _c(1 if expr[1] == "x" else 0)
    if kind == "add":
        return _add(*(_derivative(item) for item in expr[1]))
    if kind == "mul":
        factors = expr[1]
        return _add(*(_mul(_derivative(item), *factors[:index], *factors[index + 1:]) for index, item in enumerate(factors)))
    if kind == "div":
        left, right = expr[1], expr[2]
        return _div(_add(_mul(_derivative(left), right), _neg(_mul(left, _derivative(right)))), _pow(right, 2))
    if kind == "pow":
        base, exponent = expr[1], expr[2]
        return _mul(_c(exponent), _pow(base, exponent - 1), _derivative(base))
    if kind == "func":
        name, arg = expr[1], expr[2]
        inner = _derivative(arg)
        # A constant function has zero derivative. The input function's
        # domain was checked while parsing; do not manufacture a new
        # denominator for its zero derivative.
        if _is_zero(inner):
            return _c(0)
        if name == "exp":
            return _mul(_func("exp", arg), inner)
        if name == "ln":
            return _div(inner, arg)
        if name == "sin":
            return _mul(_func("cos", arg), inner)
        if name == "cos":
            return _mul(_neg(_func("sin", arg)), inner)
        if name == "tan":
            return _div(inner, _pow(_func("cos", arg), 2))
        if name == "sqrt":
            return _div(inner, _mul(_c(2), _func("sqrt", arg)))
    raise _refusal("CALCULUS_NOTATION_INVALID", "The expression cannot be differentiated on this exact boundary.")


def _poly(expr: Expr) -> dict[int, Fraction]:
    kind = expr[0]
    if kind == "const":
        return {0: _value(expr)} if _value(expr) else {}
    if kind == "var" and expr[1] == "x":
        return {1: Fraction(1)}
    if kind == "var" and expr[1] == "C":
        return {}
    if kind == "add":
        result: dict[int, Fraction] = {}
        for item in expr[1]:
            for degree, coefficient in _poly(item).items():
                result[degree] = result.get(degree, Fraction(0)) + coefficient
        return {degree: coefficient for degree, coefficient in result.items() if coefficient}
    if kind == "mul":
        result = {0: Fraction(1)}
        for item in expr[1]:
            piece = _poly(item)
            combined: dict[int, Fraction] = {}
            for left_degree, left_value in result.items():
                for right_degree, right_value in piece.items():
                    degree = left_degree + right_degree
                    if degree > MAX_DEGREE:
                        raise _refusal("CALCULUS_LIMIT_EXCEEDED", "Polynomial degree must be at most 12.")
                    combined[degree] = combined.get(degree, Fraction(0)) + left_value * right_value
            result = combined
        return {degree: coefficient for degree, coefficient in result.items() if coefficient}
    if kind == "pow":
        if expr[2] < 0:
            raise _refusal("CALCULUS_NOT_SUPPORTED", "This polynomial operation does not support negative powers.")
        result = {0: Fraction(1)}
        for _ in range(expr[2]):
            result = _multiply_poly(result, _poly(expr[1]))
        return result
    raise _refusal("CALCULUS_NOT_SUPPORTED", "This exact operation is limited to rational polynomials.")


def _multiply_poly(left: dict[int, Fraction], right: dict[int, Fraction]) -> dict[int, Fraction]:
    result: dict[int, Fraction] = {}
    for left_degree, left_value in left.items():
        for right_degree, right_value in right.items():
            degree = left_degree + right_degree
            if degree > MAX_DEGREE:
                raise _refusal("CALCULUS_LIMIT_EXCEEDED", "Polynomial degree must be at most 12.")
            result[degree] = result.get(degree, Fraction(0)) + left_value * right_value
    return {degree: coefficient for degree, coefficient in result.items() if coefficient}


def _poly_add(left: dict[int, Fraction], right: dict[int, Fraction]) -> dict[int, Fraction]:
    result = dict(left)
    for degree, coefficient in right.items():
        result[degree] = result.get(degree, Fraction(0)) + coefficient
    return {degree: coefficient for degree, coefficient in result.items() if coefficient}


def _poly_scale(poly: dict[int, Fraction], scalar: Fraction) -> dict[int, Fraction]:
    return {degree: coefficient * scalar for degree, coefficient in poly.items() if coefficient * scalar}


def _poly_rational(expr: Expr) -> tuple[dict[int, Fraction], dict[int, Fraction]]:
    if expr[0] == "div":
        left_num, left_den = _poly_rational(expr[1])
        right_num, right_den = _poly_rational(expr[2])
        if not right_num:
            raise _refusal("CALCULUS_DIVISION_BY_ZERO", "The rational-function denominator is zero.")
        return _multiply_poly(left_num, right_den), _multiply_poly(left_den, right_num)
    if expr[0] == "add":
        first = _poly_rational(expr[1][0])
        result_num, result_den = first
        for item in expr[1][1:]:
            next_num, next_den = _poly_rational(item)
            result_num = _poly_add(_multiply_poly(result_num, next_den), _multiply_poly(next_num, result_den))
            result_den = _multiply_poly(result_den, next_den)
        return result_num, result_den
    if expr[0] == "mul":
        num, den = {0: Fraction(1)}, {0: Fraction(1)}
        for item in expr[1]:
            next_num, next_den = _poly_rational(item)
            num, den = _multiply_poly(num, next_num), _multiply_poly(den, next_den)
        return num, den
    if expr[0] == "pow" and expr[2] < 0:
        num, den = _poly_rational(expr[1])
        return den, num
    if expr[0] == "pow":
        num, den = _poly_rational(expr[1])
        out_num, out_den = {0: Fraction(1)}, {0: Fraction(1)}
        for _ in range(expr[2]):
            out_num, out_den = _multiply_poly(out_num, num), _multiply_poly(out_den, den)
        return out_num, out_den
    return _poly(expr), {0: Fraction(1)}


def _poly_exact(expr: Expr) -> dict[int, Fraction]:
    """Return an exact polynomial, including a constant rational denominator."""
    numerator, denominator = _poly_rational(expr)
    if not denominator or set(denominator) != {0} or denominator[0] == 0:
        raise _refusal(
            "CALCULUS_NOT_SUPPORTED",
            "This operation needs an exact rational polynomial with a constant denominator.",
        )
    return _poly_scale(numerator, Fraction(1, 1) / denominator[0])


def _poly_eval(poly: dict[int, Fraction], point: Fraction) -> Fraction:
    return sum(coefficient * point ** degree for degree, coefficient in poly.items())


def _divide_by_linear(poly: dict[int, Fraction], point: Fraction) -> dict[int, Fraction]:
    """Divide a univariate polynomial by (x - point), assuming exact divisibility."""
    if not poly:
        return {}
    degree = max(poly)
    coefficients = [poly.get(index, Fraction(0)) for index in range(degree, -1, -1)]
    quotient: list[Fraction] = [coefficients[0]]
    for coefficient in coefficients[1:-1]:
        quotient.append(coefficient + quotient[-1] * point)
    remainder = coefficients[-1] + quotient[-1] * point
    if remainder != 0:
        raise _refusal("CALCULUS_LIMIT_UNDEFINED", "The requested cancellation was not exact.")
    # ``quotient`` is in descending-power order.  The polynomial maps used by
    # this module are ascending-power maps, so the first synthetic-division
    # coefficient belongs to x^0 after reversing the list.
    return {index: value for index, value in enumerate(reversed(quotient)) if value}


def _cancel_at_point(numerator: dict[int, Fraction], denominator: dict[int, Fraction], point: Fraction) -> tuple[dict[int, Fraction], dict[int, Fraction]]:
    while _poly_eval(numerator, point) == 0 and _poly_eval(denominator, point) == 0 and numerator and denominator:
        numerator = _divide_by_linear(numerator, point)
        denominator = _divide_by_linear(denominator, point)
    return numerator, denominator


def _expand_small_powers(expr: Expr) -> Expr:
    kind = expr[0]
    if kind in {"const", "var", "symbol"}:
        return expr
    if kind == "func":
        return ("func", expr[1], _expand_small_powers(expr[2]))
    if kind == "add":
        return _add(*(_expand_small_powers(item) for item in expr[1]))
    if kind == "mul":
        return _mul(*(_expand_small_powers(item) for item in expr[1]))
    if kind == "div":
        return ("div", _expand_small_powers(expr[1]), _expand_small_powers(expr[2]))
    if kind == "pow":
        base = _expand_small_powers(expr[1])
        if 0 < expr[2] <= 12:
            return _mul(*([base] * expr[2]))
        return ("pow", base, expr[2])
    return expr


def _rational_equal(left: Expr, right: Expr) -> bool:
    left, right = _expand_small_powers(left), _expand_small_powers(right)
    try:
        left_num, left_den = _poly_rational(left)
        right_num, right_den = _poly_rational(right)
    except projection.ConnectRefusal:
        return False
    return _poly_add(_multiply_poly(left_num, right_den), _poly_scale(_multiply_poly(right_num, left_den), Fraction(-1))) == {}


def _eval_exact(expr: Expr, point: Fraction) -> Fraction | None:
    kind = expr[0]
    if kind == "const":
        return _value(expr)
    if kind == "var":
        return point if expr[1] == "x" else None
    if kind == "symbol":
        # Named constants such as e and pi are not exact rational values.
        # Never turn them into a rational witness (e is not 1 at x=0).
        return None
    if kind == "add":
        values = [_eval_exact(item, point) for item in expr[1]]
        return sum(values, Fraction(0)) if all(value is not None for value in values) else None
    if kind == "mul":
        result = Fraction(1)
        for item in expr[1]:
            value = _eval_exact(item, point)
            if value is None:
                return None
            result *= value
        return result
    if kind == "div":
        left, right = _eval_exact(expr[1], point), _eval_exact(expr[2], point)
        if left is None or right in (None, 0):
            return None
        return left / right
    if kind == "pow":
        value = _eval_exact(expr[1], point)
        return None if value is None else value ** expr[2]
    if kind == "func":
        name, arg = expr[1], _eval_exact(expr[2], point)
        if name == "sin" and arg == 0:
            return Fraction(0)
        if name == "cos" and arg == 0:
            return Fraction(1)
        if name == "tan" and arg == 0:
            return Fraction(0)
        if name == "exp" and arg == 0:
            return Fraction(1)
        if name == "ln" and arg == 1:
            return Fraction(0)
        if name == "sqrt" and arg is not None and arg >= 0:
            root = int(arg.numerator ** 0.5)
            if root * root == arg.numerator and arg.denominator == 1:
                return Fraction(root)
        return None
    return None


def _constant_exact(expr: Expr) -> Fraction | None:
    """Reduce a rational AST and detect constants hidden by common factors."""
    try:
        numerator, denominator = _poly_rational(expr)
    except projection.ConnectRefusal:
        return None
    return _constant_from_rational_parts(numerator, denominator)


def _validate_constant_domains(expr: Expr) -> None:
    """Recheck function and denominator domains after parsing the full claim."""
    kind = expr[0]
    if kind == "func":
        name, argument = expr[1], expr[2]
        # The parser already checked each function with the caller's spelling.
        # Re-running the guard here would replace e.g. ``pi - 4`` with the
        # canonical ``-4 + pi`` in the refusal shown to the caller.
        _validate_constant_domains(argument)
        return
    if kind in {"add", "mul"}:
        for item in expr[1]:
            _validate_constant_domains(item)
        return
    if kind == "div":
        _guard_denominator_domain(expr[2])
        _validate_constant_domains(expr[1])
        _validate_constant_domains(expr[2])
        return
    if kind == "pow":
        _validate_constant_domains(expr[1])


def _domain_valid_at(expr: Expr, point: Fraction) -> bool:
    """Require every known domain condition to hold at a candidate witness."""
    kind = expr[0]
    if kind in {"const", "var", "symbol"}:
        return True
    if kind in {"add", "mul"}:
        return all(_domain_valid_at(item, point) for item in expr[1])
    if kind == "div":
        denominator = _eval_exact(expr[2], point)
        return (
            denominator is not None
            and denominator != 0
            and _domain_valid_at(expr[1], point)
            and _domain_valid_at(expr[2], point)
        )
    if kind == "pow":
        base = _eval_exact(expr[1], point)
        if expr[2] < 0 and (base is None or base == 0):
            return False
        return _domain_valid_at(expr[1], point)
    if kind == "func":
        name, argument = expr[1], expr[2]
        value = _eval_exact(argument, point)
        if name == "ln" and (value is None or value <= 0):
            return False
        if name == "sqrt" and (value is None or value < 0):
            return False
        return _domain_valid_at(argument, point)
    return False


# --- Where the typed expression has a value ------------------------------------
# Unknown never refuses: a condition the exact boundary cannot decide (a divisor
# with sin or exp in it, say) leaves the verdict as it was.

def _rational_parts(expr: Expr) -> tuple[dict[int, Fraction], dict[int, Fraction]] | None:
    try:
        numerator, denominator = _poly_rational(expr)
    except projection.ConnectRefusal:
        return None
    return (numerator, denominator) if denominator else None


def _p_trim(poly: dict[int, Fraction]) -> dict[int, Fraction]:
    return {degree: coefficient for degree, coefficient in poly.items() if coefficient}


def _p_divmod(dividend: dict[int, Fraction], divisor: dict[int, Fraction]) -> tuple[dict[int, Fraction], dict[int, Fraction]]:
    quotient: dict[int, Fraction] = {}
    remainder = dict(dividend)
    top = max(divisor)
    while remainder and max(remainder) >= top:
        degree = max(remainder)
        factor = remainder[degree] / divisor[top]
        quotient[degree - top] = factor
        for power, coefficient in divisor.items():
            remainder[power + degree - top] = remainder.get(power + degree - top, Fraction(0)) - factor * coefficient
        remainder = _p_trim(remainder)
    return quotient, remainder


def _p_gcd(left: dict[int, Fraction], right: dict[int, Fraction]) -> dict[int, Fraction]:
    while right:
        left, right = right, _p_divmod(left, right)[1]
    return left if left else {0: Fraction(1)}


def _p_derivative(poly: dict[int, Fraction]) -> dict[int, Fraction]:
    return _p_trim({degree - 1: coefficient * degree for degree, coefficient in poly.items() if degree})


def _p_squarefree(poly: dict[int, Fraction]) -> dict[int, Fraction]:
    divisor = _p_gcd(poly, _p_derivative(poly))
    return _p_divmod(poly, divisor)[0]


def _sign(value: Fraction) -> int:
    return (value > 0) - (value < 0)


def _variations(chain: list[dict[int, Fraction]], point: Fraction) -> int:
    signs = [_sign(_poly_eval(item, point)) for item in chain]
    signs = [sign for sign in signs if sign]
    return sum(1 for first, second in zip(signs, signs[1:]) if first != second)


def _root_markers(poly: dict[int, Fraction], low: Fraction, high: Fraction):
    """Distinct real roots of a polynomial on [low, high] as ('at', r) or ('between', l, h).

    Returns None when isolation does not finish within a fixed budget.
    """
    poly = _p_squarefree(poly)
    markers: list[tuple] = []
    for end in sorted({low, high}):
        if poly and _poly_eval(poly, end) == 0:
            markers.append(("at", end))
            poly = _p_divmod(poly, {1: Fraction(1), 0: -end})[0]
    if low == high or not poly or max(poly) == 0:
        return markers
    chain = [poly, _p_derivative(poly)]
    while chain[-1] and max(chain[-1]) > 0:
        chain.append({degree: -coefficient for degree, coefficient in _p_divmod(chain[-2], chain[-1])[1].items()})
    chain = [item for item in chain if item]
    pending = [(low, high)]
    budget = 400
    while pending:
        budget -= 1
        if budget < 0:
            return None
        left, right = pending.pop()
        count = _variations(chain, left) - _variations(chain, right)
        if count <= 0:
            continue
        if count == 1:
            markers.append(("between", left, right))
            continue
        for numerator in (1, 3, 2, 5, 4, 6):
            middle = left + (right - left) * Fraction(numerator, 7)
            if _poly_eval(poly, middle) != 0:
                break
        else:
            return None
        pending.extend([(left, middle), (middle, right)])
    return sorted(markers, key=lambda item: item[1])


def _rational_root_between(poly: dict[int, Fraction], low: Fraction, high: Fraction) -> Fraction | None:
    """A rational root of poly strictly inside (low, high), by the rational root theorem, if one is easy to find."""
    if not poly:
        return None
    if low < 0 < high and 0 not in poly:
        return Fraction(0)
    shifted = {degree - min(poly): coefficient for degree, coefficient in poly.items()}
    scale = 1
    for coefficient in shifted.values():
        scale = scale * coefficient.denominator // math.gcd(scale, coefficient.denominator)
    integers = {degree: int(coefficient * scale) for degree, coefficient in shifted.items()}
    constant, leading = abs(integers.get(0, 0)), abs(integers[max(integers)])
    if not constant or constant > 10**9 or leading > 10**9:
        return None

    def divisors(number: int) -> list[int]:
        found: set[int] = set()
        for candidate in range(1, int(number ** 0.5) + 1):
            if number % candidate == 0:
                found.update((candidate, number // candidate))
        return sorted(found)

    for top in divisors(constant):
        for bottom in divisors(leading):
            for candidate in (Fraction(top, bottom), Fraction(-top, bottom)):
                if low < candidate < high and sum(Fraction(c) * candidate ** d for d, c in integers.items()) == 0:
                    return candidate
    return None


def _marker_ends(marker: tuple) -> tuple[Fraction, Fraction]:
    return (marker[1], marker[1]) if marker[0] == "at" else (marker[1], marker[2])


def _violated_at(atoms: list[tuple[str, Expr, str]], point: Fraction) -> tuple[str, str] | None:
    """The first typed condition that fails at a point, as (condition, spelling)."""
    for condition, expr, shown in atoms:
        value = _eval_exact(expr, point)
        if value is None:
            continue
        if (condition == "ne0" and value == 0) or (condition == "pos" and value <= 0) or (condition == "nonneg" and value < 0):
            return condition, shown
    return None


def _shifted(poly: dict[int, Fraction], point: Fraction) -> dict[int, Fraction]:
    """Coefficients of poly(point + h) in h, ascending."""
    result: dict[int, Fraction] = {}
    for degree, coefficient in poly.items():
        binomial = Fraction(1)
        for k in range(degree + 1):
            result[k] = result.get(k, Fraction(0)) + coefficient * binomial * point ** (degree - k)
            binomial = binomial * (degree - k) / (k + 1)
    return _p_trim(result)


def _violated_near(atoms: list[tuple[str, Expr, str]], point: Fraction) -> tuple[str, str] | None:
    """A condition that fails on the whole punctured neighbourhood of a point (both sides)."""
    for condition, expr, shown in atoms:
        if condition == "ne0":
            continue
        parts = _rational_parts(expr)
        if parts is None:
            continue
        numerator, denominator = _shifted(parts[0], point), _shifted(parts[1], point)
        if not numerator:
            if condition == "pos":
                return condition, shown
            continue
        if not denominator:
            continue
        low_n, low_d = min(numerator), min(denominator)
        sign_right = _sign(numerator[low_n]) * _sign(denominator[low_d])
        sign_left = sign_right * (-1 if (low_n - low_d) % 2 else 1)
        if sign_right < 0 and sign_left < 0:
            return condition, shown
    return None


def _violated_at_infinity(atoms: list[tuple[str, Expr, str]]) -> tuple[str, str] | None:
    """A condition that fails for every large x."""
    for condition, expr, shown in atoms:
        if condition == "ne0":
            continue
        parts = _rational_parts(expr)
        if parts is None:
            continue
        numerator, denominator = parts
        if not numerator:
            if condition == "pos":
                return condition, shown
            continue
        if _sign(numerator[max(numerator)]) * _sign(denominator[max(denominator)]) < 0:
            return condition, shown
    return None


def _violated_on(atoms: list[tuple[str, Expr, str]], low: Fraction, high: Fraction) -> tuple[str, str, Fraction | None] | None:
    """A condition that fails somewhere on [low, high], with a rational point where it fails if one is known."""
    for condition, expr, shown in atoms:
        parts = _rational_parts(expr)
        if parts is None:
            continue
        numerator, denominator = parts
        if not numerator:
            if condition == "pos":
                return condition, shown, low
            continue
        common = _p_gcd(numerator, denominator)
        numerator, denominator = _p_divmod(numerator, common)[0], _p_divmod(denominator, common)[0]
        markers = _root_markers(numerator, low, high)
        if markers is None:
            continue
        if condition in {"ne0", "pos"} and markers:
            first = markers[0]
            where = first[1] if first[0] == "at" else _rational_root_between(numerator, first[1], first[2])
            return condition, shown, where
        if condition == "ne0":
            continue
        ends = [_marker_ends(marker) for marker in markers]
        samples = [low, high]
        previous = low
        for left_end, right_end in ends:
            samples.append((previous + left_end) / 2)
            previous = right_end
        samples.append((previous + high) / 2)
        for sample in samples:
            level = _poly_eval(denominator, sample)
            if level == 0 or _poly_eval(numerator, sample) == 0:
                continue
            value = _poly_eval(numerator, sample) / level
            if (condition == "pos" and value <= 0) or (condition == "nonneg" and value < 0):
                return condition, shown, sample
    return None


def _why_undefined(condition: str, shown: str) -> str:
    if condition == "ne0":
        return f"it divides by {shown}, which is 0 there"
    if condition == "pos":
        return f"ln needs a positive number, and {shown} is not positive there"
    return f"sqrt needs a number that is zero or more, and {shown} is negative there"


def _domain_refusal(expression: str, where: str, consequence: str, condition: str, shown: str) -> projection.ConnectRefusal:
    return _refusal(
        "CALCULUS_DOMAIN_UNDEFINED",
        f"f(x) = {expression} {where}, so {consequence} ({_why_undefined(condition, shown)}).",
    )


def _require_defined_at(atoms: list[tuple[str, Expr, str]], expression: str, point: Fraction, consequence: str) -> None:
    broken = _violated_at(atoms, point)
    if broken:
        raise _domain_refusal(expression, f"has no value at x = {_fraction_text(point)}", consequence, *broken)


def _require_defined_near(atoms: list[tuple[str, Expr, str]], expression: str, point: Fraction) -> None:
    broken = _violated_near(atoms, point)
    if broken:
        raise _domain_refusal(expression, f"has no real values near x = {_fraction_text(point)}", "it has no limit there", *broken)


def _require_defined_on(atoms: list[tuple[str, Expr, str]], expression: str, first: Fraction, second: Fraction) -> None:
    low, high = min(first, second), max(first, second)
    broken = _violated_on(atoms, low, high)
    if broken:
        condition, shown, where = broken
        span = f"[{_fraction_text(low)}, {_fraction_text(high)}]"
        place = f"has no value at x = {_fraction_text(where)}, which lies in {span}" if where is not None else f"has no value at some points of {span}"
        raise _domain_refusal(expression, place, "its integral over that interval is not defined", condition, shown)


def _simplified_text(expr: Expr) -> str:
    """A derivative in lowest terms when it is a rational function, else the checker's own form."""
    parts = _rational_parts(expr)
    if parts is None:
        return _format(expr)
    numerator, denominator = parts
    if not numerator:
        return "0"
    common = _p_gcd(numerator, denominator)
    numerator, denominator = _p_divmod(numerator, common)[0], _p_divmod(denominator, common)[0]
    if set(denominator) == {0}:
        return _poly_text(_poly_scale(numerator, Fraction(1) / denominator[0]))
    return f"({_poly_text(numerator)}) / ({_poly_text(denominator)})"


def _excluded_statements(atoms: list[tuple[str, Expr, str]]) -> list[str]:
    from mathcase.connect import structured_math

    divisors: list[dict[int, Fraction]] = []
    for condition, expr, _shown in atoms:
        if condition != "ne0":
            continue
        parts = _rational_parts(expr)
        if parts is None or not parts[0]:
            continue
        common = _p_gcd(parts[0], parts[1])
        divisors.append(_p_divmod(parts[0], common)[0])
    return structured_math.excluded_values_for_x(divisors)


def _poly_text(poly: dict[int, Fraction]) -> str:
    if not poly:
        return "0"
    terms = []
    for degree in sorted(poly, reverse=True):
        coefficient = poly[degree]
        if degree == 0:
            term = _fraction_text(coefficient)
        elif degree == 1:
            term = "x" if coefficient == 1 else f"{_fraction_text(coefficient)}*x"
        else:
            term = f"x^{degree}" if coefficient == 1 else f"{_fraction_text(coefficient)}*x^{degree}"
        terms.append(term)
    return " + ".join(terms).replace("+ -", "- ")


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _field_problem(problem: str) -> tuple[str, dict[str, str]]:
    if not isinstance(problem, str):
        raise _refusal("CALCULUS_INPUT_INVALID", "problem must be a formal string.")
    parts = [part.strip() for part in problem.split(";")]
    expression = parts[0]
    fields: dict[str, str] = {}
    for part in parts[1:]:
        if "=" not in part:
            raise _refusal("CALCULUS_INPUT_INVALID", "Use semicolon fields such as a=0; b=1.")
        key, value = part.split("=", 1)
        fields[key.strip().casefold()] = value.strip()
    return expression, fields


def _parse_fraction(text: str) -> Fraction:
    try:
        return _fraction(Fraction(text.strip()))
    except (ValueError, ZeroDivisionError) as exc:
        raise _refusal("CALCULUS_INPUT_INVALID", "Endpoints and points must be exact rational numbers.") from exc


def _same(left: Expr, right: Expr) -> bool:
    return _json_expr(left) == _json_expr(right)


def _expression_equal(left: Expr, right: Expr) -> bool:
    return (
        _same(left, right)
        or _same(_expand_small_powers(left), _expand_small_powers(right))
        or _rational_equal(left, right)
    )


def _polynomial_equal(left: Expr, right: Expr) -> bool:
    try:
        return _poly_exact(left) == _poly_exact(right)
    except projection.ConnectRefusal:
        return False


def _special_antiderivative(integrand: Expr) -> Expr | None:
    """Recognise a small exact table by differentiating the candidate."""
    candidates = ("exp(x)", "ln(x)", "sin(x)", "-cos(x)", "sin(x^2)", "-1/x")
    for candidate_text in candidates:
        candidate = _parse(candidate_text)
        if _expression_equal(_derivative(candidate), integrand):
            return candidate
    return None


def _false_witness(
    left: Expr,
    right: Expr,
    domain_expressions: tuple[Expr, ...] = (),
) -> tuple[int, Fraction] | None:
    for point in (Fraction(0), Fraction(1), Fraction(-1), Fraction(2), Fraction(-2)):
        if any(not _domain_valid_at(expression, point) for expression in domain_expressions):
            continue
        try:
            num_left, den_left = _poly_rational(left)
            num_right, den_right = _poly_rational(right)
            a = _poly_eval(num_left, point) / _poly_eval(den_left, point)
            b = _poly_eval(num_right, point) / _poly_eval(den_right, point)
        except (ZeroDivisionError, projection.ConnectRefusal):
            continue
        if a != b:
            return int(point), a
    return None


def _result(
    kind: str,
    problem: str,
    answer: str,
    verdict: str,
    computed: str,
    worked: list[str],
    details: dict[str, Any],
    *,
    parsed_problem: Expr | None = None,
    true_sentence: str | None = None,
) -> dict[str, Any]:
    core = {
        "schema": SCHEMA,
        "case_id": CASE_ID,
        "kind": kind,
        "problem": problem,
        "answer": answer,
        "verdict": verdict,
        "computed": computed,
        "details": details,
        "scope": SCOPE,
        "limits": {"expression_characters": MAX_CHARS, "polynomial_degree": MAX_DEGREE, "coefficient_absolute_value": MAX_COMPONENT},
    }
    receipt = {**core, "receipt_sha256": hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()}
    sentence = (true_sentence or f"True — {computed}") if verdict == "CALCULUS_TRUE" else f"False — exact result is {computed}, not {answer}"
    payload = {
        "case_id": CASE_ID, "kind": kind, "verdict": verdict, "answer_sentence": sentence,
        "how_worked": worked,
        "not_checked": "Only this exact formal calculus statement was checked; no numerical approximation or broader theorem was inferred.",
        "scope": SCOPE, "limits": core["limits"], "receipt": receipt,
        "board_url": "https://darthceltic.github.io/mathcase/visitor/",
    }
    # The printout layer may explain a result, but it must use the parser's
    # AST rather than interpreting the caller's text a second time.  Keep
    # this outside the receipt so historical receipt bytes remain unchanged.
    if parsed_problem is not None:
        payload["parsed_problem"] = _json_expr(parsed_problem)
    return projection.envelope(payload, sources=[SOURCE], untrusted=["problem", "answer", "answer_sentence", "how_worked", "not_checked"])


def derivative_text(problem: str) -> str:
    """The exact derivative of ``problem`` in the checker's own written form (the plain question has no answer to supply)."""
    if not isinstance(problem, str) or not problem.strip():
        raise _refusal("CALCULUS_INPUT_INVALID", "problem must be a non-empty formal string.")
    expression = _parse(problem)
    _validate_constant_domains(expression)
    return _format(_derivative(expression))


def check_calculus(kind: str, problem: str, answer: str) -> dict[str, Any]:
    if kind not in KINDS:
        raise _refusal("CALCULUS_KIND_UNSUPPORTED", "Use derivative, antiderivative, definite_integral, limit or tangent_line.")
    if not isinstance(problem, str) or not isinstance(answer, str) or not problem.strip() or not answer.strip():
        raise _refusal("CALCULUS_INPUT_INVALID", "problem and answer must be non-empty formal strings.")
    if kind == "derivative":
        left, atoms = _parse_domain(problem)
        right = _parse(answer)
        _validate_constant_domains(left)
        _validate_constant_domains(right)
        computed = _derivative(left)
        if _expression_equal(computed, right):
            excluded = _excluded_statements(atoms)
            sentence = f"True — {_simplified_text(computed)}, wherever it is defined ({', '.join(excluded)})" if excluded else None
            return _result(kind, problem, answer, "CALCULUS_TRUE", _format(computed), ["Parsed the expression as an exact symbolic AST.", "Applied sum, product, quotient, chain and supported function rules.", f"Canonical derivative: {_format(computed)}."], {"derivative": _json_expr(computed)}, parsed_problem=left, true_sentence=sentence)
        witness = None
        for point in (Fraction(0), Fraction(1), Fraction(-1), Fraction(2), Fraction(-2)):
            if not _domain_valid_at(left, point) or not _domain_valid_at(right, point):
                continue
            left_value, right_value = _eval_exact(computed, point), _eval_exact(right, point)
            if left_value is not None and right_value is not None and left_value != right_value:
                witness = (int(point), left_value)
                break
        if witness is None:
            witness = _false_witness(computed, right, (left, right))
        if witness is None:
            raise _refusal("CALCULUS_NOT_PROVABLY_EQUAL", "This checker could not show the claimed derivative equal to, or different from, the exact derivative.")
        return _result(kind, problem, answer, "CALCULUS_FALSE", _format(computed), ["Differentiated the exact expression.", f"At x={witness[0]}, the computed derivative is {witness[1]}, so the claim differs."], {"derivative": _json_expr(computed), "witness": {"x": witness[0], "computed": _fraction_text(witness[1])}}, parsed_problem=left)
    if kind == "antiderivative":
        integrand, claimed = _parse(problem), _parse(answer)
        _validate_constant_domains(integrand)
        _validate_constant_domains(claimed)
        special = False
        try:
            polynomial = _poly_exact(integrand)
            integrated = {degree + 1: coefficient / (degree + 1) for degree, coefficient in polynomial.items()}
            expected = _parse(_poly_text(integrated))
        except projection.ConnectRefusal:
            expected = _special_antiderivative(integrand)
            if expected is None:
                raise _refusal(
                    "CALCULUS_NOT_SUPPORTED",
                    "Only the exact polynomial and supported special antiderivative forms are checked.",
                )
            special = True
        derivative = _derivative(claimed)
        if _expression_equal(derivative, integrand):
            parse_note = "Parsed the integrand as one of the supported exact special forms." if special else "Parsed the integrand as an exact polynomial."
            return _result(kind, problem, answer, "CALCULUS_TRUE", _format(claimed), [parse_note, "Differentiated the claimed antiderivative.", "The derivative equals the integrand; an additive constant is ignored."], {"integrand": _json_expr(integrand), "derivative": _json_expr(derivative), "canonical_antiderivative": _json_expr(expected)})
        witness = _false_witness(derivative, integrand, (integrand, claimed))
        if witness is None:
            raise _refusal("CALCULUS_NOT_PROVABLY_EQUAL", "This checker could not show the claimed antiderivative equal to, or different from, the exact antiderivative.")
        return _result(kind, problem, answer, "CALCULUS_FALSE", _format(expected), ["Differentiated the claimed antiderivative.", f"At x={witness[0]}, its derivative is {witness[1]}, not the integrand."], {"witness": {"x": witness[0], "computed": _fraction_text(witness[1])}})
    if kind == "definite_integral":
        expression, fields = _field_problem(problem)
        if "a" not in fields or "b" not in fields:
            raise _refusal("CALCULUS_INPUT_INVALID", "Use expression; a=0; b=1 for an exact definite integral.")
        a, b = _parse_fraction(fields["a"]), _parse_fraction(fields["b"])
        parsed, atoms = _parse_domain(expression)
        _validate_constant_domains(parsed)
        _require_defined_on(atoms, expression.strip(), a, b)
        polynomial = _poly_exact(parsed)
        antiderivative = {degree + 1: coefficient / (degree + 1) for degree, coefficient in polynomial.items()}
        expected = sum(coefficient * (b ** degree - a ** degree) for degree, coefficient in antiderivative.items())
        claimed = _parse_fraction(answer)
        verdict = "CALCULUS_TRUE" if expected == claimed else "CALCULUS_FALSE"
        return _result(kind, problem, answer, verdict, _fraction_text(expected), [f"Integrated the exact polynomial from {_fraction_text(a)} to {_fraction_text(b)}.", f"Evaluated the verified antiderivative at both endpoints.", f"The exact integral is {_fraction_text(expected)}."], {"expected": _fraction_text(expected), "claimed": _fraction_text(claimed), "a": _fraction_text(a), "b": _fraction_text(b)})
    if kind == "limit":
        expression, fields = _field_problem(problem)
        location = fields.get("at", fields.get("x"))
        if location is None:
            raise _refusal("CALCULUS_INPUT_INVALID", "Use expression; at=1 or expression; at=inf for a limit.")
        parsed, atoms = _parse_domain(expression)
        _validate_constant_domains(parsed)
        numerator, denominator = _poly_rational(parsed)
        if location.casefold() in {"inf", "+inf", "infinity", "+infinity"}:
            broken = _violated_at_infinity(atoms)
            if broken:
                raise _domain_refusal(expression.strip(), "has no real values for large x", "it has no limit there", *broken)
            if not numerator:
                expected = Fraction(0)
            elif not denominator:
                raise _refusal("CALCULUS_LIMIT_UNDEFINED", "The limit at infinity is not finite on this boundary.")
            else:
                n_degree, d_degree = max(numerator), max(denominator)
                if n_degree < d_degree:
                    expected = Fraction(0)
                elif n_degree > d_degree:
                    raise _refusal("CALCULUS_LIMIT_UNDEFINED", "The rational limit at infinity is unbounded.")
                else:
                    expected = numerator[n_degree] / denominator[d_degree]
        else:
            point = _parse_fraction(location)
            _require_defined_near(atoms, expression.strip(), point)
            numerator, denominator = _cancel_at_point(numerator, denominator, point)
            den = _poly_eval(denominator, point)
            if den == 0:
                raise _refusal("CALCULUS_LIMIT_UNDEFINED", "The denominator is zero at the requested point; this boundary does not infer a one-sided limit.")
            expected = _poly_eval(numerator, point) / den
        claimed = _parse_fraction(answer)
        verdict = "CALCULUS_TRUE" if expected == claimed else "CALCULUS_FALSE"
        return _result(kind, problem, answer, verdict, _fraction_text(expected), ["Parsed the expression as an exact rational function.", f"Evaluated the rational limit at {location} without floating point.", f"The exact limit is {_fraction_text(expected)}."], {"expected": _fraction_text(expected), "claimed": _fraction_text(claimed), "location": location})
    expression, fields = _field_problem(problem)
    if "at" not in fields and "x" not in fields:
        raise _refusal("CALCULUS_INPUT_INVALID", "Use expression; at=2 for a tangent line.")
    point = _parse_fraction(fields.get("at", fields.get("x", "")))
    parsed, atoms = _parse_domain(expression)
    _validate_constant_domains(parsed)
    _require_defined_at(atoms, expression.strip(), point, "it has no tangent line there")
    polynomial = _poly_exact(parsed)
    value = _poly_eval(polynomial, point)
    slope = _poly_eval(_poly(_derivative(parsed)), point)
    expected = _add(_c(value), _mul(_c(slope), _add(("var", "x"), _c(-point))))
    claimed = _parse(answer)
    _validate_constant_domains(claimed)
    if not _polynomial_equal(expected, claimed):
        witness = _false_witness(expected, claimed, (parsed, claimed))
        if witness is None:
            raise _refusal("CALCULUS_NOT_PROVABLY_EQUAL", "The tangent-line claim could not be compared safely.")
        return _result(kind, problem, answer, "CALCULUS_FALSE", _format(expected), [f"Evaluated f({point}) exactly as {_fraction_text(value)}.", f"Differentiated and evaluated f'({point}) exactly as {_fraction_text(slope)}.", f"At x={witness[0]}, the claimed line differs."], {"point": _fraction_text(point), "value": _fraction_text(value), "slope": _fraction_text(slope), "witness": witness[0]})
    return _result(kind, problem, answer, "CALCULUS_TRUE", _format(expected), [f"Evaluated f({point}) exactly as {_fraction_text(value)}.", f"Differentiated and evaluated f'({point}) exactly as {_fraction_text(slope)}.", f"Built y = f({point}) + f'({point})(x - {point})."], {"point": _fraction_text(point), "value": _fraction_text(value), "slope": _fraction_text(slope)})


def replay(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise _refusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA}.")
    try:
        expected = projection.replay_receipt(
            packet,
            lambda: check_calculus(packet["kind"], packet["problem"], packet["answer"])["data"]["receipt"],
            "CALCULUS_RECEIPT_MISMATCH",
            "The saved calculus receipt differs from exact recomputation.",
        )
    except KeyError as exc:
        raise _refusal("CALCULUS_RECEIPT_INVALID", "The calculus receipt is missing a required field.") from exc
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": "https://darthceltic.github.io/mathcase/visitor/", "scope": SCOPE}, sources=[SOURCE])
