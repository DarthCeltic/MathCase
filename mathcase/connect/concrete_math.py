"""Small exact everyday operations with replayable receipts.

This connector is deliberately typed rather than an English interpreter.  The
plain-text pipeline may choose it only for one of the conservative sentence
patterns it understands; callers using the MCP/CLI contract must supply the
operation and its typed arguments explicitly.
"""

from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import math
import re
from typing import Any

from mathcase.connect import number_theory, projection


CASE_ID = "bounded-concrete-math"
SCHEMA = "mathcase-bounded-concrete-math-v1"
SCHEMA_V2 = "mathcase-bounded-concrete-math-v2"
SOURCE = "mathcase/connect/concrete_math.py"
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/"
SCOPE = (
    "Exact finite typed arithmetic, elementary geometry, ratios and rates, rational means, circle areas as a coefficient of pi, and allowlisted unit conversions using the declared inputs. "
    "This is not a symbolic algebra, numerical-analysis, or empirical-world model."
)

_MAX_INTEGER = 10**18
_MAX_PRIME = 10**12
_MAX_FACTORIAL = 100
_MAX_CHOOSE = 1000
_MAX_MEAN_VALUES = 100
_DECIMAL = re.compile(r"^[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)$")
_V2_OPERATIONS = {
    "rectangle_area", "rectangle_perimeter", "triangle_area", "ratio_simplify", "unit_rate", "is_mersenne_prime", "is_idoneal", "robin_inequality", "prime_count",
}

# Every unit is an exact multiple of one base unit of its dimension (metre,
# second or gram), so a conversion is one exact rational product.  Keep the
# aliases explicit: a request with an unknown or ambiguous unit declines
# instead of being guessed.  Month, year, ton, gallon, cup, fluid ounce and
# temperature are left out on purpose (not one fixed factor).
# alias -> (dimension, exact factor to the base unit, plural display name)
_UNITS = {}


def _register(dimension: str, factor: Fraction, plural: str, *aliases: str) -> None:
    for alias in aliases:
        _UNITS[alias] = (dimension, factor, plural)


_register("length", Fraction(1), "meters", "meter", "meters", "metre", "metres", "m")
_register("length", Fraction(1000), "kilometers", "kilometer", "kilometers", "kilometre", "kilometres", "km")
_register("length", Fraction(1, 100), "centimeters", "centimeter", "centimeters", "centimetre", "centimetres", "cm")
_register("length", Fraction(1, 1000), "millimeters", "millimeter", "millimeters", "millimetre", "millimetres", "mm")
_register("length", Fraction(201168, 125), "miles", "mile", "miles", "mi")
_register("length", Fraction(9144, 10000), "yards", "yard", "yards")
_register("length", Fraction(3048, 10000), "feet", "foot", "feet", "ft")
_register("length", Fraction(254, 10000), "inches", "inch", "inches", "in")
_register("time", Fraction(1), "seconds", "second", "seconds", "sec")
_register("time", Fraction(60), "minutes", "minute", "minutes", "min")
_register("time", Fraction(3600), "hours", "hour", "hours", "hr")
_register("time", Fraction(86400), "days", "day", "days")
_register("time", Fraction(604800), "weeks", "week", "weeks")
_register("mass", Fraction(1), "grams", "gram", "grams", "g")
_register("mass", Fraction(1000), "kilograms", "kilogram", "kilograms", "kg")
# The international pound is exactly 0.45359237 kg; an ounce is one sixteenth of it.
_register("mass", Fraction(45359237, 100000), "pounds", "pound", "pounds", "lb", "lbs")
_register("mass", Fraction(45359237, 1600000), "ounces", "ounce", "ounces", "oz")


def unit_dimension(word: str) -> tuple[str, str] | None:
    """Return (dimension, plural display name) of an allowlisted unit, else None."""
    entry = _UNITS.get(word.casefold()) if isinstance(word, str) else None
    return (entry[0], entry[2]) if entry else None


def _canonical(value: dict[str, Any]) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _integer(value: Any, name: str, *, minimum: int = -_MAX_INTEGER, maximum: int = _MAX_INTEGER) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", f"{name} must be an integer in [{minimum}, {maximum}].")
    return value


def _decimal(value: Any, name: str) -> Fraction:
    if isinstance(value, int) and not isinstance(value, bool):
        return Fraction(value)
    if not isinstance(value, str) or not _DECIMAL.fullmatch(value.strip()):
        raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", f"{name} must be an exact decimal string or integer.")
    try:
        return Fraction(value.strip())
    except ValueError as exc:
        raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", f"{name} is not a valid exact decimal.") from exc


def _fraction_result(value: Fraction) -> dict[str, str]:
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def _prime(value: int) -> bool:
    if value < 2:
        return False
    if value % 2 == 0:
        return value == 2
    divisor = 3
    while divisor * divisor <= value:
        if value % divisor == 0:
            return False
        divisor += 2
    return True


def _prime_number(value: Any) -> int:
    """Read n for is_prime / is_composite: an integer, or its digits as text."""
    if isinstance(value, str) and re.fullmatch(r"[+-]?[0-9]{1,%d}" % (number_theory.MAX_PRIMALITY_DIGITS + 1), value.strip()):
        value = int(value.strip())
    limit = 10 ** number_theory.MAX_PRIMALITY_DIGITS
    if isinstance(value, bool) or not isinstance(value, int) or not -limit < value < limit:
        raise projection.ConnectRefusal(
            "CONCRETE_INPUT_INVALID", f"n must be a whole number of at most {number_theory.MAX_PRIMALITY_DIGITS} decimal digits."
        )
    return value


def _prime_count_limit(value: Any) -> int:
    """Read the number to count primes up to: digits, as text or a whole number."""
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,%d}" % (number_theory.MAX_PRIME_COUNT_DIGITS + 1), value.strip()):
        value = int(value.strip())
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise projection.ConnectRefusal(
            "CONCRETE_INPUT_INVALID", f"limit must be a whole number of at most {number_theory.MAX_PRIME_COUNT_DIGITS + 1} digits."
        )
    return value


def _prime_decision(n: int, *, legacy: bool = False) -> tuple[bool, dict[str, Any] | None]:
    """Trial division up to 10^12; above that, Miller's test with its certificate."""
    if n < 2:
        return False, None
    if n <= _MAX_PRIME:
        return _prime(n), None
    with number_theory.legacy_evidence(legacy):
        evidence = number_theory.primality_evidence(n)
    return bool(evidence["prime"]), evidence


def _primality_schema(n: int, schema: str | None, operation: str) -> tuple[str, bool]:
    """The receipt schema for is_prime / is_composite, and whether to recompute the old evidence form.

    Up to 10^12 the receipt is a v1 receipt with no evidence, as it always was.
    Above it a new receipt is v2 and says what it rests on; a v1 receipt saved
    before that replays in its old form.
    """
    large = n > _MAX_PRIME
    if schema is None:
        schema = SCHEMA_V2 if large else SCHEMA
    if schema not in {SCHEMA, SCHEMA_V2} or (schema == SCHEMA_V2 and not large):
        raise projection.ConnectRefusal(
            "CONCRETE_INPUT_INVALID", f"Operation {operation} for this number requires receipt schema {SCHEMA_V2 if large else SCHEMA}."
        )
    return schema, schema == SCHEMA


def _evaluate(inputs: Any, *, schema: str | None = None, legacy: bool = False) -> dict[str, Any]:
    if not isinstance(inputs, dict) or set(inputs) != {"operation", "arguments", "expected"}:
        raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "Supply operation, arguments, and expected (use null when computing a result).")
    operation = inputs["operation"]
    arguments = inputs["arguments"]
    expected = inputs["expected"]
    evidence: dict[str, Any] | None = None
    allowed_operations = {"is_prime", "is_composite", "is_divisible", "integer_sqrt", "gcd", "lcm", "factorial", "choose", "percent", "unit_convert", "mean", "circle_area", *_V2_OPERATIONS}
    if not isinstance(operation, str) or operation not in allowed_operations:
        raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "Use one of is_prime, is_composite, is_divisible, integer_sqrt, gcd, lcm, factorial, choose, percent, unit_convert, mean, circle_area, or prime_count.")
    if not isinstance(arguments, dict):
        raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "arguments must be an object for the selected operation.")

    if operation in {"is_prime", "is_composite"}:
        pass  # the receipt schema depends on the size of n and is chosen below
    else:
        required_schema = SCHEMA_V2 if operation in _V2_OPERATIONS else SCHEMA
        if schema is None:
            schema = required_schema
        if schema not in {SCHEMA, SCHEMA_V2} or schema != required_schema:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", f"Operation {operation} requires receipt schema {required_schema}.")

    if operation == "is_prime":
        if set(arguments) != {"n"}:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "is_prime arguments require n.")
        # Trial division up to 10^12 is unchanged. Above it, Miller's test
        # decides exactly (see number_theory.primality_evidence), within a
        # fixed digit and work bound, and the receipt carries its certificate.
        n = _prime_number(arguments["n"])
        schema, old_form = _primality_schema(n, schema, operation)
        result: Any
        result, evidence = _prime_decision(n, legacy=old_form)
        normalized_arguments = {"n": n if abs(n) <= _MAX_PRIME else str(n)}
    elif operation == "is_composite":
        if set(arguments) != {"n"}:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "is_composite arguments require n.")
        n = _prime_number(arguments["n"])
        schema, old_form = _primality_schema(n, schema, operation)
        prime, evidence = _prime_decision(n, legacy=old_form)
        result = n >= 2 and not prime
        normalized_arguments = {"n": n if abs(n) <= _MAX_PRIME else str(n)}
    elif operation == "is_divisible":
        if set(arguments) != {"a", "b"}:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "is_divisible arguments require a and b.")
        a = _integer(arguments["a"], "a")
        b = _integer(arguments["b"], "b")
        if b == 0:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "b must be nonzero for divisibility.")
        result = a % b == 0
        normalized_arguments = {"a": a, "b": b}
    elif operation == "integer_sqrt":
        if set(arguments) != {"n"}:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "integer_sqrt arguments require n.")
        n = _integer(arguments["n"], "n", minimum=0)
        result = math.isqrt(n)
        normalized_arguments = {"n": n}
    elif operation in {"gcd", "lcm"}:
        if set(arguments) != {"a", "b"}:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", f"{operation} arguments require a and b.")
        a = _integer(arguments["a"], "a")
        b = _integer(arguments["b"], "b")
        result = math.gcd(a, b) if operation == "gcd" else math.lcm(a, b)
        normalized_arguments = {"a": a, "b": b}
    elif operation == "factorial":
        if set(arguments) != {"n"}:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "factorial arguments require n.")
        n = _integer(arguments["n"], "n", minimum=0, maximum=_MAX_FACTORIAL)
        result = math.factorial(n)
        normalized_arguments = {"n": n}
    elif operation == "choose":
        if set(arguments) != {"n", "k"}:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "choose arguments require n and k.")
        n = _integer(arguments["n"], "n", minimum=0, maximum=_MAX_CHOOSE)
        k = _integer(arguments["k"], "k", minimum=0, maximum=n)
        result = math.comb(n, k)
        normalized_arguments = {"n": n, "k": k}
    elif operation == "percent":
        if set(arguments) != {"percent", "amount"}:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "percent arguments require percent and amount.")
        rate = _decimal(arguments["percent"], "percent")
        amount = _decimal(arguments["amount"], "amount")
        result = _fraction_result(rate * amount / 100)
        normalized_arguments = {"percent": str(rate), "amount": str(amount)}
    elif operation == "mean":
        if set(arguments) != {"values"} or not isinstance(arguments["values"], list) or not 1 <= len(arguments["values"]) <= _MAX_MEAN_VALUES:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "mean arguments require a non-empty values list of at most 100 exact numbers.")
        values = [_decimal(value, f"values[{index}]") for index, value in enumerate(arguments["values"])]
        result = _fraction_result(sum(values, Fraction(0)) / len(values))
        normalized_arguments = {"values": [str(value) for value in values]}
    elif operation == "circle_area":
        if set(arguments) != {"radius"}:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "circle_area arguments require radius.")
        radius = _decimal(arguments["radius"], "radius")
        if radius < 0 or abs(radius.numerator) > _MAX_INTEGER or radius.denominator > _MAX_INTEGER:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "radius must be a nonnegative bounded exact number.")
        result = {"coefficient": _fraction_result(radius * radius), "symbol": "pi"}
        normalized_arguments = {"radius": str(radius)}
    elif operation in {"rectangle_area", "rectangle_perimeter", "triangle_area"}:
        required = {"width", "height"} if operation.startswith("rectangle") else {"base", "height"}
        if set(arguments) != required:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", f"{operation} arguments require {', '.join(sorted(required))}.")
        values = {name: _decimal(arguments[name], name) for name in required}
        if any(value < 0 for value in values.values()):
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", f"{operation} dimensions must be nonnegative exact numbers.")
        if operation == "rectangle_area":
            result = _fraction_result(values["width"] * values["height"])
        elif operation == "rectangle_perimeter":
            result = _fraction_result(2 * (values["width"] + values["height"]))
        else:
            result = _fraction_result(values["base"] * values["height"] / 2)
        normalized_arguments = {name: str(values[name]) for name in sorted(values)}
    elif operation == "ratio_simplify":
        if set(arguments) != {"a", "b"}:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "ratio_simplify arguments require a and b.")
        a = _integer(arguments["a"], "a", minimum=1)
        b = _integer(arguments["b"], "b", minimum=1)
        divisor = math.gcd(a, b)
        result = {"a": a // divisor, "b": b // divisor}
        normalized_arguments = {"a": a, "b": b}
    elif operation == "unit_rate":
        if set(arguments) != {"amount", "count"}:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "unit_rate arguments require amount and count.")
        amount = _decimal(arguments["amount"], "amount")
        count = _decimal(arguments["count"], "count")
        if count <= 0:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "count must be positive for a unit rate.")
        result = _fraction_result(amount / count)
        normalized_arguments = {"amount": str(amount), "count": str(count)}
    elif operation == "robin_inequality":
        if set(arguments) != {"n"} or isinstance(arguments["n"], bool) or not isinstance(arguments["n"], int):
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "robin_inequality arguments require n as a whole number.")
        evidence = number_theory.robin_evidence(arguments["n"])
        result = evidence["holds"]
        normalized_arguments = {"n": arguments["n"]}
    elif operation == "is_idoneal":
        if set(arguments) != {"n"} or isinstance(arguments["n"], bool) or not isinstance(arguments["n"], int):
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "is_idoneal arguments require n as a whole number.")
        evidence = number_theory.idoneal_evidence(arguments["n"])
        result = evidence["idoneal"]
        normalized_arguments = {"n": arguments["n"]}
    elif operation == "is_mersenne_prime":
        if set(arguments) != {"p"} or isinstance(arguments["p"], bool) or not isinstance(arguments["p"], int):
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "is_mersenne_prime arguments require p as a whole number.")
        with number_theory.legacy_evidence(legacy):
            evidence = number_theory.mersenne_evidence(arguments["p"])
        result = evidence["prime"]
        normalized_arguments = {"p": arguments["p"]}
    elif operation == "prime_count":
        if set(arguments) != {"limit", "inclusive"} or not isinstance(arguments["inclusive"], bool):
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "prime_count arguments require limit and inclusive (true or false).")
        limit = _prime_count_limit(arguments["limit"])
        if limit < 2:
            raise projection.ConnectRefusal(
                "CONCRETE_INPUT_INVALID", "Primes are whole numbers greater than 1, so count up to a number of at least 2."
            )
        # "up to N" counts N too; "below N" stops at N - 1.  Up to 10^7 the
        # count is exact; above it the answer is a guaranteed range.
        with number_theory.legacy_evidence(legacy):
            evidence = number_theory.prime_count_evidence(limit if arguments["inclusive"] else limit - 1)
        if evidence["exact"]:
            result = evidence["count"]
        else:
            if expected is not None:
                raise projection.ConnectRefusal(
                    "CONCRETE_INPUT_INVALID", f"Above {number_theory.PRIME_COUNT_EXACT_LIMIT} the answer is a range, so expected must be null."
                )
            result = {"lower": evidence["lower"], "upper": evidence["upper"]}
        normalized_arguments = {"limit": str(limit), "inclusive": arguments["inclusive"]}
    else:
        if set(arguments) != {"value", "from_unit", "to_unit"}:
            raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "unit_convert arguments require value, from_unit, and to_unit.")
        value = _decimal(arguments["value"], "value")
        from_unit = arguments["from_unit"]
        to_unit = arguments["to_unit"]
        if not isinstance(from_unit, str) or from_unit.casefold() not in _UNITS:
            raise projection.ConnectRefusal("CONCRETE_UNIT_UNKNOWN", "from_unit is not an allowlisted exact unit.")
        if not isinstance(to_unit, str) or to_unit.casefold() not in _UNITS:
            raise projection.ConnectRefusal("CONCRETE_UNIT_UNKNOWN", "to_unit is not an allowlisted exact unit.")
        from_unit = from_unit.casefold()
        to_unit = to_unit.casefold()
        from_dimension, from_factor, _ = _UNITS[from_unit]
        to_dimension, to_factor, _ = _UNITS[to_unit]
        if from_dimension != to_dimension:
            raise projection.ConnectRefusal(
                "CONCRETE_UNIT_MISMATCH", f"from_unit measures {from_dimension} and to_unit measures {to_dimension}; they cannot be converted."
            )
        result = _fraction_result(value * from_factor / to_factor)
        normalized_arguments = {"value": str(value), "from_unit": from_unit, "to_unit": to_unit}

    if expected is not None and type(expected) not in (bool, int, str, dict):
        raise projection.ConnectRefusal("CONCRETE_INPUT_INVALID", "expected must be null, a scalar, or a fraction result object.")
    # Do not let Python's bool/int equivalence turn an ill-typed expected value
    # into a false positive (True == 1, for example).
    exact_match = expected is not None and type(expected) is type(result) and expected == result
    verdict = "CONCRETE_COMPUTED" if expected is None else ("CONCRETE_TRUE" if exact_match else "CONCRETE_FALSE")
    core = {
        "schema": schema,
        "case_id": CASE_ID,
        "operation": operation,
        "arguments": normalized_arguments,
        "expected": expected,
        "result": result,
        "verdict": verdict,
        "scope": SCOPE,
    }
    if evidence is not None:
        # Only a primality answer above 10^12, a Mersenne-number answer and a prime-count answer, an idoneal answer and a robin answer carry one; no other receipt changes.
        core["evidence"] = evidence
    return {**core, "receipt_sha256": hashlib.sha256(_canonical(core)).hexdigest()}


def _result(receipt: dict[str, Any]) -> dict[str, Any]:
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "verdict": receipt["verdict"],
            "operation": receipt["operation"],
            "result": receipt["result"],
            "scope": SCOPE,
            "receipt": receipt,
            "board_url": BOARD_URL,
        },
        sources=[SOURCE],
    )


def check(inputs: dict[str, Any]) -> dict[str, Any]:
    return _result(_evaluate(inputs))


def _decimalize_terminating_arguments(value: Any, *, path: str = "argument") -> Any:
    """Translate saved terminating fraction spellings back to checker input.

    Concrete receipts intentionally canonicalize exact decimal inputs as
    fractions.  Replaying must therefore normalize both schema generations
    without mutating the saved packet or accepting a non-terminating value
    that the typed connector could not have produced.
    """
    if isinstance(value, list):
        return [
            _decimalize_terminating_arguments(item, path=f"{path}[{index}]")
            for index, item in enumerate(value)
        ]
    if isinstance(value, dict):
        return {
            key: _decimalize_terminating_arguments(item, path=f"{path}.{key}")
            for key, item in value.items()
        }
    if not isinstance(value, str) or "/" not in value:
        return value
    try:
        fraction = Fraction(value.replace(" ", ""))
    except (TypeError, ValueError, ZeroDivisionError) as exc:
        raise projection.ConnectRefusal(
            "REPLAY_INVALID", f"The {path} is not an exact terminating fraction."
        ) from exc
    denominator = abs(fraction.denominator)
    twos = fives = 0
    while denominator % 2 == 0:
        denominator //= 2
        twos += 1
    while denominator % 5 == 0:
        denominator //= 5
        fives += 1
    if denominator != 1:
        raise projection.ConnectRefusal(
            "REPLAY_INVALID", f"The {path} is not an exact terminating fraction."
        )
    places = max(twos, fives)
    scaled = fraction * (10 ** places)
    digits = str(abs(scaled.numerator)).rjust(places + 1, "0")
    if places:
        digits = digits[:-places] + "." + digits[-places:]
        digits = digits.rstrip("0").rstrip(".")
    return ("-" if scaled.numerator < 0 else "") + (digits or "0")


def replay(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") not in {SCHEMA, SCHEMA_V2}:
        raise projection.ConnectRefusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA} or {SCHEMA_V2}.")
    # A v2 receipt saved before "rests_on" existed (a Mersenne or prime-count one) replays in its old form.
    # This is the one replay path: the public catalog and the MCP tool come here too.
    saved = packet.get("evidence")
    legacy = isinstance(saved, dict) and "rests_on" not in saved
    # Receipts write exact decimal inputs as fractions; the checker takes decimals.
    inputs = {key: packet.get(key) for key in ("operation", "arguments", "expected")}
    inputs["arguments"] = _decimalize_terminating_arguments(inputs["arguments"], path="arguments")
    with number_theory.earlier_wording(number_theory.saved_in_earlier_wording(saved)):
        expected = _evaluate(inputs, schema=packet["schema"], legacy=legacy)
    if _canonical(packet) != _canonical(expected):
        raise projection.ConnectRefusal("REPLAY_MISMATCH", "The saved concrete-math receipt differs from exact recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": BOARD_URL, "scope": SCOPE}, sources=[SOURCE])


def find_case(question: str) -> dict[str, Any]:
    if not isinstance(question, str) or not question.strip() or len(question) > 500:
        raise projection.ConnectRefusal("QUESTION_INVALID", "Use a question of 1 to 500 characters.")
    lowered = question.casefold()
    words = ("prime", "composite", "divisible", "gcd", "greatest common divisor", "lcm", "least common multiple", "factorial", "choose", "combination", "%", "percent", "percentage", "average", "mean", "circle", "ratio", "rate", "speed", "convert", "miles", "kilometers", "kilometres", "unit")
    geometry_shape = bool(
        re.search(r"\b(?:rectangle|triangle)\b", lowered)
        and re.search(r"\b(?:area|perimeter)\b", lowered)
        and re.search(r"\d", lowered)
    )
    keyword_match = any(
        (word in lowered if word == "%" else re.search(rf"\b{re.escape(word)}\b", lowered) is not None)
        for word in words
    )
    matches = [{"case_id": CASE_ID, "title": "Exact everyday arithmetic, geometry, and unit operations", "tool": "mathcase_check_case"}] if keyword_match or geometry_shape else []
    return projection.envelope({"matches": matches}, sources=[SOURCE])


def get_evidence(case_id: str) -> dict[str, Any]:
    if case_id != CASE_ID:
        raise projection.ConnectRefusal("CASE_NOT_FOUND", f"Use the public case ID {CASE_ID}.")
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "scope": SCOPE,
            "operations": ["is_prime", "is_composite", "is_divisible", "integer_sqrt", "gcd", "lcm", "factorial", "choose", "percent", "unit_convert", "mean", "circle_area", "rectangle_area", "rectangle_perimeter", "triangle_area", "ratio_simplify", "unit_rate", "is_mersenne_prime", "is_idoneal", "robin_inequality", "prime_count"],
            "schemas": [SCHEMA, SCHEMA_V2],
            "input_schema": {
                "type": "object",
                "properties": {
                    "operation": {"type": "string", "enum": ["is_prime", "is_composite", "is_divisible", "integer_sqrt", "gcd", "lcm", "factorial", "choose", "percent", "unit_convert", "mean", "circle_area", "rectangle_area", "rectangle_perimeter", "triangle_area", "ratio_simplify", "unit_rate", "is_mersenne_prime", "is_idoneal", "robin_inequality", "prime_count"]},
                    "arguments": {"type": "object", "description": "Typed fields depend on operation; no arbitrary expressions or code."},
                    "expected": {"description": "Use null to compute; otherwise compare the exact typed result."},
                },
                "required": ["operation", "arguments", "expected"],
                "additionalProperties": False,
            },
            "example_input": {"operation": "is_prime", "arguments": {"n": 97}, "expected": None},
            "assumptions": ["Inputs are exact typed values.", "Unit factors are the allowlisted definitions above.", "A computed result is not a proof of a broader theorem."],
            "board_url": BOARD_URL,
        },
        sources=[SOURCE],
    )
