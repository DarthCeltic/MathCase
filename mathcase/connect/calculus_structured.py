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
    if name not in {"exp", "ln", "sin", "cos", "tan", "sqrt", "abs"}:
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
        _check_abs(result)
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
                if token.value == "ln" and argument[0] == "func" and argument[1] == "abs":
                    _note_domain("ne0", argument[2], f"abs({_format(argument[2])})")
                elif token.value == "ln":
                    _note_domain("pos", argument, argument_text)
                elif token.value == "sqrt":
                    _note_domain("nonneg", argument, argument_text)
                elif token.value == "tan":
                    _note_domain("ne0", ("func", "cos", argument), f"cos({argument_text})")
                return _func(token.value, argument)
            raise _refusal("CALCULUS_NOTATION_INVALID", "Only x, pi, e and supported named functions are allowed.")
        if token.value == "(":
            result = self.expression()
            self.take(")")
            return result
        raise _refusal("CALCULUS_NOTATION_INVALID", "Expected a number, x, function or parenthesized expression.")


def _check_abs(expr: Expr, under_ln: bool = False) -> None:
    """abs is read only as the argument of ln (ln(abs(x))), where its derivative is exact; anywhere else it is declined."""
    kind = expr[0]
    if kind == "func":
        if expr[1] == "abs" and not under_ln:
            raise _refusal("CALCULUS_NOTATION_INVALID", "abs is supported only inside ln, as ln(abs(x)).")
        _check_abs(expr[2], expr[1] == "ln")
    elif kind in {"add", "mul"}:
        for item in expr[1]:
            _check_abs(item)
    elif kind == "div":
        _check_abs(expr[1])
        _check_abs(expr[2])
    elif kind == "pow":
        _check_abs(expr[1])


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
        if name == "ln" and arg[0] == "func" and arg[1] == "abs":
            # d/dx ln|u| = u'/u wherever u is not 0
            slope = _derivative(arg[2])
            return _c(0) if _is_zero(slope) else _div(slope, arg[2])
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
        if name == "abs" and arg is not None:
            return abs(arg)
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
            top, bottom = math.isqrt(arg.numerator), math.isqrt(arg.denominator)
            if top * top == arg.numerator and bottom * bottom == arg.denominator:
                return Fraction(top, bottom)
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
        for candidate in range(1, math.isqrt(number) + 1):
            if number % candidate == 0:
                found.update((candidate, number // candidate))
        return sorted(found)

    tops, bottoms = divisors(constant), divisors(leading)
    if len(tops) * len(bottoms) > 20000:
        return None
    for top in tops:
        for bottom in bottoms:
            for candidate in (Fraction(top, bottom), Fraction(-top, bottom)):
                if low < candidate < high and sum(Fraction(c) * candidate ** d for d, c in integers.items()) == 0:
                    return candidate
    return None


def _marker_ends(marker: tuple) -> tuple[Fraction, Fraction]:
    return (marker[1], marker[1]) if marker[0] == "at" else (marker[1], marker[2])


# --- Rigorous bounds on a typed expression -------------------------------------
# A domain condition is settled only by exact arithmetic or by bounds that cannot
# be wrong: every number below is a pair of fractions that is sure to contain the
# true value.  When neither settles it, the condition is undecided, and an
# undecided condition never gives a verdict (it never falls back to "assume it holds").

_HOLDS, _FAILS, _UNKNOWN = "holds", "fails", "unknown"
_E_BOUNDS = (Fraction(2718281828459045235360287, 10**24), Fraction(2718281828459045235360288, 10**24))
_PI_BOUNDS = (Fraction(3141592653589793238462643, 10**24), Fraction(3141592653589793238462644, 10**24))
_GRID = 10**45
_TINY = Fraction(1, 10**40)
Bounds = tuple[Fraction, Fraction]


def _out(low: Fraction, high: Fraction) -> Bounds:
    """Round a pair outward onto a fixed grid when it grows large; it still contains what it contained."""
    if max(low.denominator, high.denominator) <= _GRID:
        return low, high
    return Fraction(math.floor(low * _GRID), _GRID), Fraction(math.ceil(high * _GRID), _GRID)


def _sqrt_bounds(low: Fraction, high: Fraction) -> Bounds:
    def root(value: Fraction) -> Bounds:
        scaled = (value.numerator * 10**60) // value.denominator
        floor = math.isqrt(scaled)
        exact = floor * floor == scaled and (value.numerator * 10**60) % value.denominator == 0
        return Fraction(floor, 10**30), Fraction(floor if exact else floor + 1, 10**30)

    return root(max(low, Fraction(0)))[0], root(high)[1]


def _exp_point(value: Fraction) -> Bounds | None:
    if abs(value) > 40:
        return None
    parts = max(1, math.ceil(abs(value)))
    step = value / parts
    term = total = Fraction(1)
    for k in range(1, 41):
        term = term * step / k
        total += term
    remainder = Fraction(2, math.factorial(41))
    low, high = _out(total - remainder, total + remainder)
    return _out(low**parts, high**parts)


def _atanh_series(z: Fraction, terms: int) -> Bounds:
    total, power, square = Fraction(0), z, z * z
    for j in range(terms):
        total += power / (2 * j + 1)
        power *= square
    return _out(2 * total - _TINY, 2 * total + _TINY)


_LN2_BOUNDS: Bounds = _atanh_series(Fraction(1, 3), 60)


def _ln_point(value: Fraction) -> Bounds | None:
    if value <= 0:
        return None
    k = value.numerator.bit_length() - value.denominator.bit_length()
    scaled = value / Fraction(2) ** k
    if scaled >= Fraction(3, 2):
        scaled, k = scaled / 2, k + 1
    elif scaled < Fraction(3, 4):
        scaled, k = scaled * 2, k - 1
    low, high = _atanh_series((scaled - 1) / (scaled + 1), 30)
    two_low, two_high = _LN2_BOUNDS
    shifts = (k * two_low, k * two_high) if k >= 0 else (k * two_high, k * two_low)
    return _out(low + shifts[0], high + shifts[1])


def _sin_point(value: Fraction) -> Bounds:
    if abs(value) > 10**4:
        return Fraction(-1), Fraction(1)
    pi_low, pi_high = _PI_BOUNDS
    quarters = round(value / ((pi_low + pi_high) / 4))
    first, second = value - quarters * pi_high / 2, value - quarters * pi_low / 2
    middle, radius = (first + second) / 2, abs(second - first) / 2
    sine = cosine = Fraction(0)
    term_sin, term_cos = middle, Fraction(1)
    for j in range(16):
        sine += term_sin
        cosine += term_cos
        term_sin = -term_sin * middle * middle / ((2 * j + 2) * (2 * j + 3))
        term_cos = -term_cos * middle * middle / ((2 * j + 1) * (2 * j + 2))
    slack = radius + Fraction(1, 10**30)
    pick = quarters % 4
    center = (sine, cosine, -sine, -cosine)[pick]
    return _out(center - slack, center + slack)


def _sin_interval(low: Fraction, high: Fraction) -> Bounds:
    if high - low >= 7 or max(abs(low), abs(high)) > 10**4:
        return Fraction(-1), Fraction(1)
    at_low, at_high = _sin_point(low), _sin_point(high)
    lowest, highest = min(at_low[0], at_high[0]), max(at_low[1], at_high[1])
    pi_low, pi_high = _PI_BOUNDS
    for k in range(math.floor(low / pi_high) - 1, math.ceil(high / pi_low) + 2):
        edges = ((k + Fraction(1, 2)) * pi_low, (k + Fraction(1, 2)) * pi_high)
        if max(edges) >= low and min(edges) <= high:
            if k % 2 == 0:
                highest = Fraction(1)
            else:
                lowest = Fraction(-1)
    return lowest, highest


def _divide_bounds(top: Bounds, bottom: Bounds) -> Bounds | None:
    if bottom[0] <= 0 <= bottom[1]:
        return None
    return _times_bounds(top, (1 / bottom[1], 1 / bottom[0]))


def _times_bounds(left: Bounds, right: Bounds) -> Bounds:
    products = [left[0] * right[0], left[0] * right[1], left[1] * right[0], left[1] * right[1]]
    return _out(min(products), max(products))


def _bounds(expr: Expr, low: Fraction, high: Fraction) -> Bounds | None:
    """Bounds on expr for every x in [low, high], or None when no safe bounds are known."""
    kind = expr[0]
    if kind == "const":
        value = _value(expr)
        return value, value
    if kind == "var":
        return (low, high) if expr[1] == "x" else None
    if kind == "symbol":
        return _E_BOUNDS if expr[1] == "e" else _PI_BOUNDS if expr[1] == "pi" else None
    if kind in {"add", "mul"}:
        total: Bounds = (Fraction(0), Fraction(0)) if kind == "add" else (Fraction(1), Fraction(1))
        for item in expr[1]:
            part = _bounds(item, low, high)
            if part is None:
                return None
            total = _out(total[0] + part[0], total[1] + part[1]) if kind == "add" else _times_bounds(total, part)
        return total
    if kind == "div":
        top, bottom = _bounds(expr[1], low, high), _bounds(expr[2], low, high)
        return None if top is None or bottom is None else _divide_bounds(top, bottom)
    if kind == "pow":
        base = _bounds(expr[1], low, high)
        if base is None:
            return None
        n = abs(expr[2])
        if n % 2 == 0 and base[0] < 0 < base[1]:
            power: Bounds = (Fraction(0), max(base[0] ** n, base[1] ** n))
        elif n % 2 == 0 and base[1] <= 0:
            power = (base[1] ** n, base[0] ** n)
        else:
            power = (base[0] ** n, base[1] ** n)
        power = _out(*power)
        return power if expr[2] > 0 else _divide_bounds((Fraction(1), Fraction(1)), power)
    if kind != "func":
        return None
    name, inner = expr[1], _bounds(expr[2], low, high)
    if inner is None:
        return None
    if name == "abs":
        if inner[0] >= 0:
            return inner
        if inner[1] <= 0:
            return -inner[1], -inner[0]
        return Fraction(0), max(-inner[0], inner[1])
    if name == "sqrt":
        return None if inner[1] < 0 else _sqrt_bounds(*inner)
    if name in {"exp", "ln"}:
        point = _exp_point if name == "exp" else _ln_point
        first, last = point(inner[0]), point(inner[1])
        return None if first is None or last is None else _out(first[0], last[1])
    if name == "sin":
        return _sin_interval(*inner)
    pi_low, pi_high = _PI_BOUNDS
    cosine = _sin_interval(inner[0] + pi_low / 2, inner[1] + pi_high / 2)
    if name == "cos":
        return cosine
    return _divide_bounds(_sin_interval(*inner), cosine) if name == "tan" else None


def _judge(condition: str, low: Fraction, high: Fraction, *, strict: bool = False) -> str:
    """What bounds settle about one condition: holds, fails, or unknown.  ``strict`` also excludes the boundary."""
    if condition == "ne0":
        if low > 0 or high < 0:
            return _HOLDS
        return _FAILS if low == high == 0 else _UNKNOWN
    if condition == "pos":
        if low > 0:
            return _HOLDS
        return _FAILS if high <= 0 else _UNKNOWN
    if low > 0 or (low >= 0 and not strict):
        return _HOLDS
    return _FAILS if high < 0 else _UNKNOWN


# --- Exact values with square roots ---------------------------------------------
# A value such as sqrt(3) - sqrt(2) is kept as {squarefree m: rational coefficient}
# meaning the sum of coefficient * sqrt(m).  The square roots of different squarefree
# integers are linearly independent over the rationals, so such a sum is zero exactly
# when every coefficient is zero: sqrt(2) - sqrt(2) is 0, sqrt(3) - sqrt(2) is not.

_Surd = dict[int, Fraction]
_SURD_ROOT_LIMIT = 10**12


def _surd_clean(value: _Surd) -> _Surd:
    return {m: c for m, c in value.items() if c}


def _surd_times(left: _Surd, right: _Surd) -> _Surd:
    result: _Surd = {}
    for m1, c1 in left.items():
        for m2, c2 in right.items():
            g = math.gcd(m1, m2)
            key = (m1 // g) * (m2 // g)
            result[key] = result.get(key, Fraction(0)) + c1 * c2 * g
    return _surd_clean(result)


def _surd_sqrt_of_rational(value: Fraction) -> _Surd | None:
    from mathcase.connect import exponents_roots

    if value < 0:
        return None
    if value == 0:
        return {}
    product = value.numerator * value.denominator
    if product > _SURD_ROOT_LIMIT:
        return None
    outside, inside = exponents_roots._split_square(product)
    return {inside: Fraction(outside, value.denominator)}


def _eval_surd(expr: Expr, point: Fraction) -> _Surd | None:
    kind = expr[0]
    if kind == "const":
        return _surd_clean({1: _value(expr)})
    if kind == "var":
        return _surd_clean({1: point}) if expr[1] == "x" else None
    if kind == "add":
        total: _Surd = {}
        for item in expr[1]:
            part = _eval_surd(item, point)
            if part is None:
                return None
            for m, c in part.items():
                total[m] = total.get(m, Fraction(0)) + c
        return _surd_clean(total)
    if kind == "mul":
        product: _Surd = {1: Fraction(1)}
        for item in expr[1]:
            part = _eval_surd(item, point)
            if part is None:
                return None
            product = _surd_times(product, part)
        return product
    if kind in {"div", "pow"}:
        base = _eval_surd(expr[1], point)
        if base is None:
            return None
        exponent = 1 if kind == "div" else expr[2]
        if kind == "div":
            divisor = _eval_surd(expr[2], point)
            if divisor is None or len(divisor) != 1:
                return None
            ((m, c),) = divisor.items()
            return _surd_times(base, {m: Fraction(1) / (c * m)})
        if exponent >= 0:
            result: _Surd = {1: Fraction(1)}
            for _ in range(min(exponent, 64)):
                result = _surd_times(result, base)
            return result if exponent <= 64 else None
        if len(base) != 1:
            return None
        ((m, c),) = base.items()
        inverse: _Surd = {m: Fraction(1) / (c * m)}
        result = {1: Fraction(1)}
        for _ in range(min(-exponent, 64)):
            result = _surd_times(result, inverse)
        return result if -exponent <= 64 else None
    if kind == "func" and expr[1] == "sqrt":
        inner = _eval_surd(expr[2], point)
        if inner is None or any(m != 1 for m in inner):
            return None
        return _surd_sqrt_of_rational(inner.get(1, Fraction(0)))
    return None


def _surd_bounds(value: _Surd) -> Bounds | None:
    """Bounds on a surd sum; the sign is settled when it is zero or the bounds exclude zero."""
    if not value:
        return Fraction(0), Fraction(0)
    low = high = Fraction(0)
    for m, c in value.items():
        root = (Fraction(1), Fraction(1)) if m == 1 else _sqrt_bounds(Fraction(m), Fraction(m))
        part = _times_bounds((c, c), root)
        low, high = low + part[0], high + part[1]
    return (low, high) if low > 0 or high < 0 else None


def _atom_at(atom: tuple[str, Expr, str], point: Fraction, *, strict: bool = False) -> str:
    condition, expr, _shown = atom
    value = _eval_exact(expr, point)
    if value is not None:
        return _judge(condition, value, value, strict=strict)
    surd = _eval_surd(expr, point)
    if surd is not None:
        enclosed = _surd_bounds(surd)
        if enclosed is not None:
            return _judge(condition, *enclosed, strict=strict)
    found = _bounds(expr, point, point)
    return _UNKNOWN if found is None else _judge(condition, *found, strict=strict)


def _combine(statuses: list[tuple[str, tuple[str, Expr, str]]]) -> tuple[str, tuple[str, Expr, str] | None]:
    """Fails beats unknown beats holds; with the atom that decided it."""
    for wanted in (_FAILS, _UNKNOWN):
        for status, atom in statuses:
            if status == wanted:
                return wanted, atom
    return _HOLDS, None


def _decide_at(atoms: list[tuple[str, Expr, str]], point: Fraction) -> tuple[str, tuple[str, Expr, str] | None]:
    return _combine([(_atom_at(atom, point), atom) for atom in atoms])


def _shifted(poly: dict[int, Fraction], point: Fraction) -> dict[int, Fraction]:
    """Coefficients of poly(point + h) in h, ascending."""
    result: dict[int, Fraction] = {}
    for degree, coefficient in poly.items():
        binomial = Fraction(1)
        for k in range(degree + 1):
            result[k] = result.get(k, Fraction(0)) + coefficient * binomial * point ** (degree - k)
            binomial = binomial * (degree - k) / (k + 1)
    return _p_trim(result)


def _rational_side(condition: str, parts: tuple[dict[int, Fraction], dict[int, Fraction]], point: Fraction, side: int) -> str:
    """Does a condition on a rational function hold on a whole one-sided neighbourhood of a point (not the point itself)?"""
    numerator, denominator = _shifted(parts[0], point), _shifted(parts[1], point)
    if not numerator:
        return _FAILS if condition in {"ne0", "pos"} else _HOLDS
    if not denominator:
        return _UNKNOWN
    if condition == "ne0":
        return _HOLDS
    low_n, low_d = min(numerator), min(denominator)
    right = _sign(numerator[low_n]) * _sign(denominator[low_d])
    left = right * (-1 if (low_n - low_d) % 2 else 1)
    return _HOLDS if (right if side > 0 else left) > 0 else _FAILS


def _strictly_outside(atom: tuple[str, Expr, str], point: Fraction) -> bool:
    condition, expr, _shown = atom
    if condition == "ne0":
        return False
    value = _eval_exact(expr, point)
    found = (value, value) if value is not None else _bounds(expr, point, point)
    return found is not None and found[1] < 0


def _is_zero_at(expr: Expr, point: Fraction) -> bool:
    value = _eval_exact(expr, point)
    if value is not None:
        return value == 0
    surd = _eval_surd(expr, point)
    return surd is not None and not surd


def _nonrational_side(atom: tuple[str, Expr, str], point: Fraction, side: int) -> str:
    """One side of a point for a condition on a non-rational expression.

    By continuity, what holds strictly at the point holds next to it and what is strictly violated there is
    violated next to it.  If the value is exactly 0 at the point, the sign of the derivative near the point
    decides: where the derivative is bounded away from 0 the expression is strictly monotone, so it is 0 only
    at the point and has one sign on each side.  Otherwise the side is undecided.
    """
    condition, expr, _shown = atom
    if _atom_at(atom, point, strict=True) == _HOLDS:
        return _HOLDS
    if _strictly_outside(atom, point):
        return _FAILS
    if not _is_zero_at(expr, point):
        return _UNKNOWN
    try:
        slope = _derivative(expr)
    except projection.ConnectRefusal:
        return _UNKNOWN
    for delta in (Fraction(1, 2), Fraction(1, 10), Fraction(1, 100), Fraction(1, 1000)):
        found = _bounds(slope, point - delta, point + delta)
        if found is not None and (found[0] > 0 or found[1] < 0):
            if condition == "ne0":
                return _HOLDS
            rising = found[0] > 0
            return _HOLDS if (rising and side > 0) or (not rising and side < 0) else _FAILS
    return _UNKNOWN


def _decide_side(atoms: list[tuple[str, Expr, str]], point: Fraction, side: int) -> tuple[str, tuple[str, Expr, str] | None]:
    statuses = []
    for atom in atoms:
        condition, expr, _shown = atom
        parts = _rational_parts(expr)
        if parts is not None:
            statuses.append((_rational_side(condition, parts, point, side), atom))
            continue
        statuses.append((_nonrational_side(atom, point, side), atom))
    return _combine(statuses)


def _decide_at_infinity(atoms: list[tuple[str, Expr, str]]) -> tuple[str, tuple[str, Expr, str] | None]:
    statuses = []
    for atom in atoms:
        condition, expr, _shown = atom
        parts = _rational_parts(expr)
        if parts is None:
            statuses.append((_UNKNOWN, atom))
            continue
        numerator, denominator = parts
        if not numerator:
            statuses.append((_FAILS if condition in {"ne0", "pos"} else _HOLDS, atom))
        elif condition == "ne0":
            statuses.append((_HOLDS, atom))
        else:
            sign = _sign(numerator[max(numerator)]) * _sign(denominator[max(denominator)])
            statuses.append((_HOLDS if sign > 0 else _FAILS, atom))
    return _combine(statuses)


def _exact_on(condition: str, parts: tuple[dict[int, Fraction], dict[int, Fraction]], low: Fraction, high: Fraction) -> tuple[str, Fraction | None]:
    """A condition on a rational function over [low, high], by root isolation: fails (with a point if one is known), holds, or unknown."""
    numerator, denominator = parts
    if not numerator:
        return (_FAILS, low) if condition in {"ne0", "pos"} else (_HOLDS, None)
    common = _p_gcd(numerator, denominator)
    numerator, denominator = _p_divmod(numerator, common)[0], _p_divmod(denominator, common)[0]
    markers = _root_markers(numerator, low, high)
    if markers is None:
        return _UNKNOWN, None
    if condition in {"ne0", "pos"} and markers:
        first = markers[0]
        return _FAILS, first[1] if first[0] == "at" else _rational_root_between(numerator, first[1], first[2])
    if condition == "ne0":
        return _HOLDS, None
    samples = [low, high]
    previous = low
    for left_end, right_end in (_marker_ends(marker) for marker in markers):
        samples.append((previous + left_end) / 2)
        previous = right_end
    samples.append((previous + high) / 2)
    for sample in samples:
        level = _poly_eval(denominator, sample)
        if level == 0 or _poly_eval(numerator, sample) == 0:
            continue
        value = _poly_eval(numerator, sample) / level
        if (condition == "pos" and value <= 0) or (condition == "nonneg" and value < 0):
            return _FAILS, sample
    return _HOLDS, None


def _bounded_on(atom: tuple[str, Expr, str], low: Fraction, high: Fraction) -> str:
    """A condition on a non-rational expression over [low, high], by bounds on ever smaller pieces."""
    condition, expr, _shown = atom
    if _FAILS in (_atom_at(atom, low), _atom_at(atom, high)):
        return _FAILS
    if low == high:
        return _atom_at(atom, low)
    if high - low <= 50:
        # Whole numbers are where exact roots usually are (sqrt(x) - sqrt(2) at x = 2); try each exactly.
        for whole in range(math.ceil(low), math.floor(high) + 1):
            if _atom_at(atom, Fraction(whole)) == _FAILS:
                return _FAILS
    budget = [600]

    def piece(first: Fraction, last: Fraction, depth: int) -> str:
        budget[0] -= 1
        found = _bounds(expr, first, last)
        if found is not None:
            verdict = _judge(condition, *found)
            if verdict != _UNKNOWN:
                return verdict
        if depth == 0 or budget[0] <= 0:
            return _UNKNOWN
        middle = (first + last) / 2
        if _atom_at(atom, middle) == _FAILS:
            return _FAILS
        results = {piece(first, middle, depth - 1), piece(middle, last, depth - 1)}
        return _FAILS if _FAILS in results else _UNKNOWN if _UNKNOWN in results else _HOLDS

    return piece(low, high, 8)


def _decide_on(atoms: list[tuple[str, Expr, str]], low: Fraction, high: Fraction) -> tuple[str, tuple[str, Expr, str] | None, Fraction | None]:
    """Every condition over the whole closed interval: fails (with the atom and a point if known), unknown, or holds."""
    statuses: list[tuple[str, tuple[str, Expr, str]]] = []
    where: dict[int, Fraction | None] = {}
    for index, atom in enumerate(atoms):
        parts = _rational_parts(atom[1])
        if parts is not None:
            status, point = _exact_on(atom[0], parts, low, high)
            where[index] = point
        else:
            status = _bounded_on(atom, low, high)
        statuses.append((status, atom))
    status, atom = _combine(statuses)
    return status, atom, (where.get(atoms.index(atom)) if atom is not None else None)


_PHRASES = {
    "ne0": "is 0",
    "pos": "is positive",
    "nonneg": "is zero or more",
}


def _why_undefined(condition: str, shown: str) -> str:
    if condition == "ne0" and shown.startswith("abs("):
        return f"ln needs a positive number, and {shown} is 0 there"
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


def _undecided_refusal(expression: str, where: str, what: str, condition: str, shown: str) -> projection.ConnectRefusal:
    return _refusal(
        "CALCULUS_DOMAIN_UNDECIDED",
        f"This checker cannot tell whether f(x) = {expression} is defined {where}: it could not settle whether {shown} {_PHRASES[condition]}. So it gives no verdict on {what}.",
    )


def _require_defined_at(atoms: list[tuple[str, Expr, str]], expression: str, point: Fraction, consequence: str, what: str) -> None:
    status, atom = _decide_at(atoms, point)
    if atom is None:
        return
    where = f"at x = {_fraction_text(point)}"
    if status == _FAILS:
        raise _domain_refusal(expression, f"has no value at x = {_fraction_text(point)}", consequence, atom[0], atom[2])
    raise _undecided_refusal(expression, where, what, atom[0], atom[2])


def _require_defined_near(atoms: list[tuple[str, Expr, str]], expression: str, point: Fraction, what: str, consequence: str, at_point: str) -> None:
    """Some side of the point lies wholly in the domain, so there are nearby points; otherwise say why not."""
    sides = {side: _decide_side(atoms, point, side) for side in (1, -1)}
    if any(status == _HOLDS for status, _atom in sides.values()):
        return
    place = f"x = {_fraction_text(point)}"
    if all(status == _FAILS for status, _atom in sides.values()):
        if at_point == _HOLDS:
            raise _refusal("CALCULUS_DOMAIN_UNDEFINED", f"f(x) = {expression} is defined only at {place}, so {consequence}.")
        atom = sides[1][1]
        raise _domain_refusal(expression, f"has no real values near {place}", consequence, atom[0], atom[2])
    status, atom = next((item for item in sides.values() if item[0] == _UNKNOWN), sides[1])
    raise _undecided_refusal(expression, f"on either side of {place}", what, atom[0], atom[2])


def _require_defined_at_and_near(atoms: list[tuple[str, Expr, str]], expression: str, point: Fraction, consequence: str, what: str) -> None:
    _require_defined_at(atoms, expression, point, consequence, what)
    _require_defined_near(atoms, expression, point, what, consequence, _HOLDS)


def _require_both_sides(atoms: list[tuple[str, Expr, str]], expression: str, point: Fraction, what: str) -> None:
    """A tangent line needs the function defined on a whole interval on each side of the point."""
    sides = {side: _decide_side(atoms, point, side) for side in (1, -1)}
    place = f"x = {_fraction_text(point)}"
    for status, atom in sides.values():
        if status == _UNKNOWN:
            raise _undecided_refusal(expression, f"on both sides of {place}", what, atom[0], atom[2])
    for status, atom in sides.values():
        if status == _FAILS:
            raise _refusal(
                "CALCULUS_DOMAIN_UNDEFINED",
                f"{place} is an endpoint of the domain; a tangent line needs the function defined on both sides. "
                f"f(x) = {expression} is not defined on a whole interval on one side of it ({_why_undefined(atom[0], atom[2])}).",
            )


def _require_limit_domain(atoms: list[tuple[str, Expr, str]], expression: str, point: Fraction) -> str | None:
    """None for a two-sided limit; "right" or "left" when the function lives on that side only (proved on both sides)."""
    here, _atom = _decide_at(atoms, point)
    _require_defined_near(atoms, expression, point, "the limit", "it has no limit there", here)
    sides = {side: _decide_side(atoms, point, side) for side in (1, -1)}
    if all(status == _HOLDS for status, _atom in sides.values()):
        return None
    place = f"x = {_fraction_text(point)}"
    for status, atom in sides.values():
        if status == _UNKNOWN:
            raise _undecided_refusal(expression, f"on both sides of {place}", "the limit", atom[0], atom[2])
    return "right" if sides[1][0] == _HOLDS else "left"


def _require_defined_at_infinity(atoms: list[tuple[str, Expr, str]], expression: str) -> None:
    status, atom = _decide_at_infinity(atoms)
    if status == _FAILS:
        raise _domain_refusal(expression, "has no real values for large x", "it has no limit there", atom[0], atom[2])
    if status == _UNKNOWN:
        raise _undecided_refusal(expression, "for large x", "the limit", atom[0], atom[2])


def _require_defined_on(atoms: list[tuple[str, Expr, str]], expression: str, first: Fraction, second: Fraction) -> None:
    low, high = min(first, second), max(first, second)
    status, atom, where = _decide_on(atoms, low, high)
    if status == _HOLDS:
        return
    span = f"[{_fraction_text(low)}, {_fraction_text(high)}]"
    if status == _UNKNOWN:
        raise _undecided_refusal(expression, f"on {span}", "the integral", atom[0], atom[2])
    place = f"has no value at x = {_fraction_text(where)}, which lies in {span}" if where is not None else f"has no value at some points of {span}"
    raise _domain_refusal(expression, place, "its integral over that interval is not defined", atom[0], atom[2])


# --- Comparing the domain of a claim with the domain of its answer ---------------
# A derivative or antiderivative says two functions agree.  The answer's typed
# domain must contain the claim's.  Where it does not, the claim is true only on
# a smaller domain, and the verdict says exactly where; if the engine cannot
# state that set, it declines.

def _walk_atoms(expr: Expr) -> list[tuple[str, Expr, str]]:
    """The domain conditions of a built expression (the derivative the checker computed)."""
    found: list[tuple[str, Expr, str]] = []

    def add(condition: str, inner: Expr, shown: str | None = None) -> None:
        if _contains_variable(inner):
            found.append((condition, inner, shown or _format(inner)))

    def walk(node: Expr) -> None:
        kind = node[0]
        if kind == "div":
            add("ne0", node[2])
            walk(node[1])
            walk(node[2])
        elif kind in {"add", "mul"}:
            for item in node[1]:
                walk(item)
        elif kind == "pow":
            walk(node[1])
        elif kind == "func":
            if node[1] == "ln" and node[2][0] == "func" and node[2][1] == "abs":
                add("ne0", node[2][2], f"abs({_format(node[2][2])})")
            elif node[1] == "ln":
                add("pos", node[2])
            elif node[1] == "sqrt":
                add("nonneg", node[2])
            elif node[1] == "tan":
                add("ne0", ("func", "cos", node[2]))
            walk(node[2])

    walk(expr)
    return found


def _is_constant(poly: dict[int, Fraction]) -> bool:
    return set(poly) <= {0}


def _non_zero_parts(expr: Expr) -> list[tuple[str, dict[int, Fraction]]] | None:
    """Conditions on x polynomials that make expr non-zero, or None when expr is not built from the supported shapes."""
    parts = _rational_parts(expr)
    if parts is not None:
        numerator, denominator = parts
        if not numerator:
            return None
        reduced = _p_divmod(numerator, _p_gcd(numerator, denominator))[0]
        return [] if _is_constant(reduced) else [("ne", reduced)]
    kind = expr[0]
    if kind == "mul":
        found: list[tuple[str, dict[int, Fraction]]] = []
        for item in expr[1]:
            inner = _non_zero_parts(item)
            if inner is None:
                return None
            found.extend(inner)
        return found
    if kind == "div":
        top, bottom = _non_zero_parts(expr[1]), _non_zero_parts(expr[2])
        return None if top is None or bottom is None else top + bottom
    if kind == "pow":
        return _non_zero_parts(expr[1])
    if kind == "func" and expr[1] == "sqrt":
        return _non_zero_parts(expr[2])
    return None


def _constraints(atom: tuple[str, Expr, str]) -> list[tuple[str, dict[int, Fraction]]] | None:
    condition, expr, _shown = atom
    if condition == "ne0":
        return _non_zero_parts(expr)
    parts = _rational_parts(expr)
    if parts is None or not _is_constant(parts[1]):
        return None
    return [("pos" if condition == "pos" else "nonneg", _poly_scale(parts[0], Fraction(1) / parts[1][0]))]


def _no_real_roots(poly: dict[int, Fraction]) -> bool:
    if not poly:
        return False
    if _is_constant(poly):
        return True
    bound = 1 + max(abs(value / poly[max(poly)]) for value in poly.values())
    return _root_markers(poly, -bound, bound) == []


def _positive_multiple(first: dict[int, Fraction], second: dict[int, Fraction]) -> bool:
    if set(first) != set(second) or not first:
        return False
    degree = max(first)
    ratio = first[degree] / second[degree]
    return ratio > 0 and all(first[key] == ratio * second[key] for key in first)


def _sign_pattern(poly: dict[int, Fraction]) -> int | None:
    """1 if the polynomial is >= 0 for every real x, -1 if it is <= 0 for every real x, 0 if it changes sign, None if unsettled."""
    if not poly:
        return None
    if _is_constant(poly):
        return 1 if poly[0] > 0 else -1
    bound = 1 + max(abs(value / poly[max(poly)]) for value in poly.values())
    markers = _root_markers(poly, -bound, bound)
    if markers is None:
        return None
    samples = [-bound, bound]
    previous = -bound
    for left_end, right_end in sorted(_marker_ends(marker) for marker in markers):
        samples.append((previous + left_end) / 2)
        previous = right_end
    samples.append((previous + bound) / 2)
    signs = {_sign(_poly_eval(poly, sample)) for sample in samples} - {0}
    if signs == {1}:
        return 1
    if signs == {-1}:
        return -1
    return 0 if signs == {1, -1} else None


def _roots_excluded_by(poly: dict[int, Fraction], claim: list[tuple[str, dict[int, Fraction]]]) -> bool:
    """Whether every real root of poly is a value the claim already leaves out."""
    rest = _p_squarefree(poly)
    for other_kind, other in claim:
        if other_kind in {"ne", "pos"} and not _is_constant(rest):
            rest = _p_divmod(rest, _p_gcd(rest, other))[0]
    return _is_constant(rest) or _no_real_roots(rest)


def _implied(constraint: tuple[str, dict[int, Fraction]], claim: list[tuple[str, dict[int, Fraction]]]) -> bool:
    """Whether every x the claim allows satisfies this constraint (proved), by cancelling shared roots, matching signs or constant sign."""
    kind, poly = constraint
    if kind == "ne":
        return _roots_excluded_by(poly, claim)
    for other_kind, other in claim:
        if (other_kind == "pos" or (other_kind == "nonneg" and kind == "nonneg")) and _positive_multiple(poly, other):
            return True
    pattern = _sign_pattern(poly)
    if kind == "nonneg":
        return pattern == 1
    return pattern == 1 and _roots_excluded_by(poly, claim)


def _restriction_for(constraint: tuple[str, dict[int, Fraction]]) -> list[str] | None:
    """The values a constraint leaves out, in the simplest exact form, or None when the engine cannot say them."""
    from mathcase.connect import structured_math

    kind, poly = constraint
    if kind == "ne":
        return structured_math.excluded_values_for_x([_p_squarefree(poly)])
    if kind == "pos" and _sign_pattern(poly) == 1:
        # p > 0 where p is never negative is exactly "p is not 0"
        return structured_math.excluded_values_for_x([_p_squarefree(poly)])
    if max(poly, default=0) != 1:
        if max(poly, default=0) < 2:
            return None
        # A higher-degree sign condition is stated as the inequality itself, which is exact.
        return [f"{_poly_text(poly)} {'>' if kind == 'pos' else '≥'} 0"]
    root = -poly.get(0, Fraction(0)) / poly[1]
    rising = poly[1] > 0
    symbol = (">" if rising else "<") if kind == "pos" else ("≥" if rising else "≤")
    return [f"x {symbol} {_fraction_text(root)}"]


def _witness_candidates(poly: dict[int, Fraction]) -> list[Fraction]:
    found: list[Fraction] = []
    root = _rational_root_between(poly, Fraction(-10**6), Fraction(10**6))
    if root is not None:
        found.append(root)
    found.extend(sorted((Fraction(k, 2) for k in range(-24, 25)), key=lambda value: (abs(value), value)))
    return found


def _fails_at(constraint: tuple[str, dict[int, Fraction]], x0: Fraction) -> bool:
    kind, poly = constraint
    value = _poly_eval(poly, x0)
    return value == 0 if kind == "ne" else value <= 0 if kind == "pos" else value < 0


def _witness_for(constraint: tuple[str, dict[int, Fraction]], claim_atoms: list[tuple[str, Expr, str]]) -> Fraction | None:
    """A rational point where the claim is defined and this constraint fails, or None."""
    for x0 in _witness_candidates(constraint[1]):
        if _fails_at(constraint, x0) and all(_atom_at(atom, x0) == _HOLDS for atom in claim_atoms):
            return x0
    return None


def _compare_domains(
    claim_atoms: list[tuple[str, Expr, str]], answer_atoms: list[tuple[str, Expr, str]]
) -> tuple[str, list[str] | str, list[str]]:
    """What the answer's domain is next to the claim's, proved either way or declined.

    ('same', [], []): the answer is defined wherever the claim is (proved).
    ('restricted', where, witnesses): there is a point of the claim's domain where the answer is undefined
        (each witness is such a point), and ``where`` is the excluded set in its simplest exact form.
    ('undecided', shown, []): neither could be proved.
    """
    claim: list[tuple[str, dict[int, Fraction]]] = []
    for atom in claim_atoms:
        constraints = _constraints(atom)
        if constraints is not None:
            claim.extend(constraints)
    claim_keys = {(atom[0], _key(atom[1])) for atom in claim_atoms}
    restriction: list[str] = []
    witnesses: list[str] = []
    for atom in answer_atoms:
        if (atom[0], _key(atom[1])) in claim_keys:
            continue
        constraints = _constraints(atom)
        if constraints is None:
            return "undecided", atom[2], []
        for constraint in constraints:
            if _implied(constraint, claim):
                continue
            point = _witness_for(constraint, claim_atoms)
            statements = _restriction_for(constraint)
            if point is None or statements is None:
                return "undecided", atom[2], []
            restriction.extend(item for item in statements if item not in restriction)
            if _fraction_text(point) not in witnesses:
                witnesses.append(_fraction_text(point))
    return ("restricted", restriction, witnesses) if restriction else ("same", [], [])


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


def _same_zero_set(first: dict[int, Fraction], second: dict[int, Fraction]) -> bool:
    return _positive_multiple(first, second) or _positive_multiple(first, _poly_scale(second, Fraction(-1)))


def _combined_constraints(atoms: list[tuple[str, Expr, str]]) -> tuple[list[tuple[str, dict[int, Fraction]]], bool]:
    """All the atoms' constraints in one list, where 'p >= 0' together with 'p != 0' is 'p > 0'.

    The second value is True when some atom's constraint could not be written as polynomials.
    """
    found: list[tuple[str, dict[int, Fraction]]] = []
    unstated = False
    for atom in atoms:
        constraints = _constraints(atom)
        if constraints is None:
            unstated = True
        else:
            found.extend(constraints)
    merged: list[tuple[str, dict[int, Fraction]]] = []
    for kind, poly in found:
        if kind == "nonneg" and any(other == "ne" and _same_zero_set(poly, q) for other, q in found):
            kind = "pos"
        merged.append((kind, poly))
    result: list[tuple[str, dict[int, Fraction]]] = []
    for kind, poly in merged:
        if kind == "ne" and any(other in {"pos", "nonneg"} and _same_zero_set(poly, q) for other, q in merged):
            continue  # p > 0 already says p != 0
        if kind == "nonneg" and any(other == "pos" and _same_zero_set(poly, q) for other, q in merged):
            continue
        if not any(kind == other and _positive_multiple(poly, q) for other, q in result):
            result.append((kind, poly))
    return result, unstated


def _defined_where(atoms: list[tuple[str, Expr, str]]) -> tuple[list[str], bool]:
    """The values a function with these conditions leaves out, said exactly, and whether some could not be said."""
    constraints, unstated = _combined_constraints(atoms)
    statements: list[str] = []
    for constraint in constraints:
        if _implied(constraint, []):
            continue
        found = _restriction_for(constraint)
        if found is None:
            unstated = True
            continue
        statements.extend(item for item in found if item not in statements)
    return statements, unstated


def _where_defined(atoms: list[tuple[str, Expr, str]]) -> str:
    """What to add to a sentence about a function whose typed form restricts x: ', wherever it is defined (x ≠ 0)'."""
    statements, unstated = _defined_where(atoms)
    if statements:
        return f", wherever it is defined ({', '.join(statements)})"
    return ", wherever it is defined" if unstated else ""


def _antiderivative_sentence(problem_atoms: list[tuple[str, Expr, str]], expected: Expr, expected_text: str, problem: str, answer: str) -> str:
    """The sentence for a wrong antiderivative: the exact result is named only with the values it holds for."""
    outcome, where, _witnesses = _compare_domains(problem_atoms, _walk_atoms(expected))
    if outcome == "same":
        return f"False — exact result is {expected_text}, not {answer}"
    if outcome == "restricted":
        return f"False — exact result is {expected_text} for {', '.join(where)} only, not {answer}"
    return f"False — {answer} is not an antiderivative of {problem}"


def _cancel_common(expr: Expr) -> Expr:
    """Cancel a factor that appears on top and bottom (g/g, f*g/g).

    Only called after the conditions of the typed expression were decided, so g is known to be non-zero
    wherever the result is used; there the cancelled expression and the typed one have the same value.
    """
    kind = expr[0]
    if kind == "add":
        return _add(*(_cancel_common(item) for item in expr[1]))
    if kind == "mul":
        return _mul(*(_cancel_common(item) for item in expr[1]))
    if kind == "pow":
        return ("pow", _cancel_common(expr[1]), expr[2])
    if kind == "func":
        return ("func", expr[1], _cancel_common(expr[2]))
    if kind == "div":
        top, bottom = _cancel_common(expr[1]), _cancel_common(expr[2])
        if _same(top, bottom):
            return _c(1)
        if top[0] == "mul":
            rest = list(top[1])
            for index, factor in enumerate(rest):
                if _same(factor, bottom):
                    del rest[index]
                    return _mul(*rest) if rest else _c(1)
        return ("div", top, bottom)
    return expr


def _decline_unproved(claim_atoms: list[tuple[str, Expr, str]], answer_atoms: list[tuple[str, Expr, str]], why: str) -> projection.ConnectRefusal:
    """No true or false could be shown: say so, naming an answer-side condition the checker could not state when that is the reason."""
    outcome, found, _witnesses = _compare_domains(claim_atoms, answer_atoms)
    if outcome == "undecided":
        return _refusal(
            "CALCULUS_DOMAIN_UNDECIDED",
            f"This checker could not prove whether the answer is defined everywhere the claim is, or where it is not: it could not settle exactly where {found} equals 0, so the answer's domain is not decided. So it gives no verdict.",
        )
    return _refusal("CALCULUS_NOT_PROVABLY_EQUAL", why)


def _agreement(
    kind: str,
    problem: str,
    answer: str,
    claim_atoms: list[tuple[str, Expr, str]],
    problem_atoms: list[tuple[str, Expr, str]],
    answer_atoms: list[tuple[str, Expr, str]],
    computed: str,
    worked: list[str],
    details: dict[str, Any],
    lead: str,
    parsed_problem: Expr | None = None,
) -> dict[str, Any]:
    """The verdict for 'these two functions agree': true, true only on a smaller domain, or declined."""
    outcome, found, witnesses = _compare_domains(claim_atoms, answer_atoms)
    if outcome == "undecided":
        raise _refusal(
            "CALCULUS_DOMAIN_UNDECIDED",
            f"This checker could not prove whether the answer {answer} is defined everywhere the claim is, or where it is not: it could not settle exactly where {found} equals 0, so the answer's domain is not decided. So it gives no verdict.",
        )
    if outcome == "restricted":
        where = ", ".join(found)
        example = witnesses[0]
        sentence = (
            f"True for {where} only — the answer {answer} agrees with the claim wherever it is defined; "
            f"it has no value at x = {example}, where the claim does."
        )
        return _result(
            kind, problem, answer, "CALCULUS_TRUE_ON_SMALLER_DOMAIN", computed,
            worked + [f"The answer is defined only where {where}; at x = {example} the claim is defined and the answer is not."],
            {**details, "restriction": found, "witness": witnesses}, parsed_problem=parsed_problem, true_sentence=sentence,
        )
    return _result(kind, problem, answer, "CALCULUS_TRUE", computed, worked, details, parsed_problem=parsed_problem, true_sentence=lead + _where_defined(claim_atoms) if claim_atoms else None)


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
    """An exact number: digits with an optional decimal point or fraction bar.  No spaces, underscores or exponents."""
    try:
        if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:/\d+)?", text.strip()):
            raise ValueError(text)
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
    candidates = ("exp(x)", "ln(abs(x))", "ln(x)", "sin(x)", "-cos(x)", "sin(x^2)", "-1/x")
    for candidate_text in candidates:
        candidate = _parse(candidate_text)
        if _expression_equal(_derivative(candidate), integrand):
            return candidate
    return None


# Whole numbers tried, in this order, as exact points where a wrong derivative differs from the right one.
_WITNESS_POINTS = tuple(Fraction(v) for v in (0, 1, -1, 2, -2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, -3, -4, -5, -6, -7, -8))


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
    false_sentence: str | None = None,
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
        "limits": {"expression_characters": MAX_CHARS, "polynomial_degree": MAX_DEGREE, "coefficient_absolute_value": str(MAX_COMPONENT)},
    }
    receipt = {**core, "receipt_sha256": hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()}
    if verdict == "CALCULUS_TRUE":
        sentence = true_sentence or f"True — {computed}"
    elif verdict == "CALCULUS_TRUE_ON_SMALLER_DOMAIN":
        sentence = true_sentence or f"True on a smaller domain — {computed}"
    else:
        sentence = false_sentence or f"False — exact result is {computed}, not {answer}"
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
        right, answer_atoms = _parse_domain(answer)
        _validate_constant_domains(left)
        _validate_constant_domains(right)
        computed = _derivative(left)
        if _expression_equal(computed, right):
            return _agreement(
                kind, problem, answer, atoms + _walk_atoms(computed), atoms, answer_atoms, _format(computed),
                ["Parsed the expression as an exact symbolic AST.", "Applied sum, product, quotient, chain and supported function rules.", f"Canonical derivative: {_format(computed)}."],
                {"derivative": _json_expr(computed)}, f"True — {_simplified_text(computed)}", parsed_problem=left,
            )
        witness = None
        for point in _WITNESS_POINTS:
            if not _domain_valid_at(left, point) or not _domain_valid_at(right, point):
                continue
            left_value, right_value = _eval_exact(computed, point), _eval_exact(right, point)
            if left_value is not None and right_value is not None and left_value != right_value:
                witness = (int(point), left_value)
                break
        if witness is None:
            witness = _false_witness(computed, right, (left, right))
        if witness is None:
            raise _decline_unproved(atoms + _walk_atoms(computed), answer_atoms, "This checker could not show the claimed derivative equal to, or different from, the exact derivative.")
        return _result(kind, problem, answer, "CALCULUS_FALSE", _format(computed), ["Differentiated the exact expression.", f"At x={witness[0]}, the computed derivative is {witness[1]}, so the claim differs."], {"derivative": _json_expr(computed), "witness": {"x": witness[0], "computed": _fraction_text(witness[1])}}, parsed_problem=left, false_sentence=f"False — exact result is {_format(computed)}{_where_defined(atoms + _walk_atoms(computed)).lstrip(',')}, not {answer}")
    if kind == "antiderivative":
        integrand, atoms = _parse_domain(problem)
        claimed, answer_atoms = _parse_domain(answer)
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
            return _agreement(
                kind, problem, answer, atoms, atoms, answer_atoms, _format(claimed),
                [parse_note, "Differentiated the claimed antiderivative.", "The derivative equals the integrand; an additive constant is ignored."],
                {"integrand": _json_expr(integrand), "derivative": _json_expr(derivative), "canonical_antiderivative": _json_expr(expected)},
                f"True — {_format(claimed)}",
            )
        witness = _false_witness(derivative, integrand, (integrand, claimed))
        if witness is None:
            raise _decline_unproved(atoms, answer_atoms, "This checker could not show the claimed antiderivative equal to, or different from, the exact antiderivative.")
        return _result(kind, problem, answer, "CALCULUS_FALSE", _format(expected), ["Differentiated the claimed antiderivative.", f"At x={witness[0]}, its derivative is {witness[1]}, not the integrand."], {"witness": {"x": witness[0], "computed": _fraction_text(witness[1])}}, false_sentence=_antiderivative_sentence(atoms, expected, _format(expected), problem, answer))
    if kind == "definite_integral":
        expression, fields = _field_problem(problem)
        if "a" not in fields or "b" not in fields:
            raise _refusal("CALCULUS_INPUT_INVALID", "Use expression; a=0; b=1 for an exact definite integral.")
        a, b = _parse_fraction(fields["a"]), _parse_fraction(fields["b"])
        parsed, atoms = _parse_domain(expression)
        _validate_constant_domains(parsed)
        _require_defined_on(atoms, expression.strip(), a, b)
        polynomial = _poly_exact(_cancel_common(parsed))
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
        numerator, denominator = _poly_rational(_cancel_common(parsed))
        only_side = None
        if location.casefold() in {"inf", "+inf", "infinity", "+infinity"}:
            _require_defined_at_infinity(atoms, expression.strip())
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
            only_side = _require_limit_domain(atoms, expression.strip(), point)
            numerator, denominator = _cancel_at_point(numerator, denominator, point)
            den = _poly_eval(denominator, point)
            if den == 0:
                raise _refusal("CALCULUS_LIMIT_UNDEFINED", "The denominator is zero at the requested point; this boundary does not infer a one-sided limit.")
            expected = _poly_eval(numerator, point) / den
        claimed = _parse_fraction(answer)
        verdict = "CALCULUS_TRUE" if expected == claimed else "CALCULUS_FALSE"
        limit_details = {"expected": _fraction_text(expected), "claimed": _fraction_text(claimed), "location": location}
        true_sentence = false_sentence = None
        worked = ["Parsed the expression as an exact rational function.", f"Evaluated the rational limit at {location} without floating point.", f"The exact limit is {_fraction_text(expected)}."]
        if only_side is not None:
            limit_details["side"] = only_side
            below = only_side == "right"
            gap = f"f(x) = {expression.strip()} is undefined just {'below' if below else 'above'} x = {_fraction_text(point)}"
            true_sentence = f"True — {_fraction_text(expected)}, as a limit from the {only_side} only; {gap}."
            false_sentence = f"False — the limit from the {only_side} is {_fraction_text(expected)}, not {answer}; it exists from that side only, because {gap}."
            worked.append(f"Only the limit from the {only_side} exists: {gap}.")
        return _result(kind, problem, answer, verdict, _fraction_text(expected), worked, limit_details, true_sentence=true_sentence, false_sentence=false_sentence)
    expression, fields = _field_problem(problem)
    if "at" not in fields and "x" not in fields:
        raise _refusal("CALCULUS_INPUT_INVALID", "Use expression; at=2 for a tangent line.")
    point = _parse_fraction(fields.get("at", fields.get("x", "")))
    parsed, atoms = _parse_domain(expression)
    _validate_constant_domains(parsed)
    _require_defined_at_and_near(atoms, expression.strip(), point, "it has no tangent line there", "the tangent line")
    _require_both_sides(atoms, expression.strip(), point, "the tangent line")
    parsed = _cancel_common(parsed)
    polynomial = _poly_exact(parsed)
    value = _poly_eval(polynomial, point)
    slope = _poly_eval(_poly(_derivative(parsed)), point)
    expected = _add(_c(value), _mul(_c(slope), _add(("var", "x"), _c(-point))))
    claimed, answer_atoms = _parse_domain(answer)
    _validate_constant_domains(claimed)
    if answer_atoms:
        raise _refusal(
            "CALCULUS_NOTATION_INVALID",
            f"A tangent line is a polynomial in x and has a value for every x, but {answer.strip()} does not: it is undefined wherever {answer_atoms[0][2]} fails its condition. Write the line as a polynomial such as 2*x - 1.",
        )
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
