"""Exact geometry, coordinate geometry and unit-conversion checks.

Inputs are deliberately typed JSON, not English.  All numeric work uses
``Fraction`` and symbolic ``sqrt``/``pi`` values; no floating-point estimate
or diagram interpretation is performed.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from fractions import Fraction
from typing import Any

from mathcase.connect import projection


CASE_ID = "structured-geometry-units"
SCHEMA = "mathcase-geometry-units-v1"
SOURCE = "mathcase/connect/geometry_units.py"
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/"
SCOPE = (
    "Exact finite geometry, coordinate geometry and conversions under the supplied dimensions and unit table; "
    "no diagram inference, measured-world uncertainty or floating-point approximation."
)
KINDS = {
    "circle_area", "circle_circumference", "rectangle_area", "rectangle_perimeter",
    "triangle_area", "cube_volume", "pythagoras", "distance", "slope", "midpoint",
    "line_through_points", "unit_conversion",
}
MAX_ABS = 10**30
MAX_SIDE = 10**6


def _refusal(code: str, message: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, message)


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _parse_fraction(value: Any, field: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise _refusal("GEOMETRY_INPUT_INVALID", f"{field} must be an exact integer, decimal or fraction string.")
    text = str(value).strip()
    if not text or len(text) > 80:
        raise _refusal("GEOMETRY_INPUT_INVALID", f"{field} must be a short exact number.")
    try:
        parsed = Fraction(text)
    except (ValueError, ZeroDivisionError) as exc:
        raise _refusal("GEOMETRY_INPUT_INVALID", f"{field} is not an exact rational number.") from exc
    if abs(parsed.numerator) > MAX_ABS or parsed.denominator > MAX_ABS:
        raise _refusal("GEOMETRY_LIMIT_EXCEEDED", "Exact values exceed the declared rational size limit.")
    return parsed


def _parse_json(problem: str) -> Any:
    if not isinstance(problem, str) or not problem.strip() or len(problem) > 4000:
        raise _refusal("GEOMETRY_INPUT_INVALID", "problem must be a non-empty JSON object.")
    try:
        return json.loads(problem)
    except json.JSONDecodeError as exc:
        raise _refusal("GEOMETRY_INPUT_INVALID", "Use a JSON object with exact numeric fields.") from exc


def _bounded(value: Fraction, field: str, *, nonnegative: bool = False, positive: bool = False) -> Fraction:
    if nonnegative and value < 0:
        raise _refusal("GEOMETRY_DOMAIN_INVALID", f"{field} must be non-negative.")
    if positive and value <= 0:
        raise _refusal("GEOMETRY_DOMAIN_INVALID", f"{field} must be positive.")
    if abs(value) > MAX_SIDE:
        raise _refusal("GEOMETRY_LIMIT_EXCEEDED", f"{field} must be at most {MAX_SIDE} in absolute value.")
    return value


def _fields(raw: Any, required: tuple[str, ...]) -> dict[str, Fraction]:
    if not isinstance(raw, dict) or any(key not in raw for key in required):
        raise _refusal("GEOMETRY_INPUT_INVALID", f"Supply JSON fields: {', '.join(required)}.")
    return {key: _parse_fraction(raw[key], key) for key in required}


def _sqrt_fraction(value: Fraction) -> str:
    if value < 0:
        raise _refusal("GEOMETRY_DOMAIN_INVALID", "A square root requires a non-negative radicand.")
    numerator_root = math.isqrt(value.numerator)
    denominator_root = math.isqrt(value.denominator)
    if numerator_root * numerator_root == value.numerator and denominator_root * denominator_root == value.denominator:
        return _fraction_text(Fraction(numerator_root, denominator_root))
    numerator, denominator = value.numerator, value.denominator
    outside_n = outside_d = 1
    factor = 2
    while factor * factor <= numerator:
        while numerator % (factor * factor) == 0:
            numerator //= factor * factor
            outside_n *= factor
        factor += 1
    factor = 2
    while factor * factor <= denominator:
        while denominator % (factor * factor) == 0:
            denominator //= factor * factor
            outside_d *= factor
        factor += 1
    outside = Fraction(outside_n, outside_d)
    inner = Fraction(numerator, denominator)
    radical = f"sqrt({_fraction_text(inner)})"
    return radical if outside == 1 else f"{_fraction_text(outside)}*{radical}"


def _parse_sqrt_answer(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _refusal("GEOMETRY_INPUT_INVALID", "answer must be an exact square-root value.")
    text = value.strip().lower().replace("√", "sqrt")
    match = re.fullmatch(r"sqrt\(\s*([+-]?(?:\d+(?:/\d+)?|\d+\.\d+))\s*\)", text)
    if match:
        return _sqrt_fraction(_parse_fraction(match.group(1), "answer"))
    product = re.fullmatch(r"([+-]?(?:\d+(?:/\d+)?|\d+\.\d+))\s*\*\s*sqrt\(\s*([+-]?(?:\d+(?:/\d+)?|\d+\.\d+))\s*\)", text)
    if product:
        coefficient = _parse_fraction(product.group(1), "answer coefficient")
        radicand = _parse_fraction(product.group(2), "answer radicand")
        if radicand < 0:
            raise _refusal("GEOMETRY_DOMAIN_INVALID", "A real square root requires a non-negative radicand.")
        if coefficient == 0 or radicand == 0:
            return "0"
        # Compare the number represented by c*sqrt(r), rather than its
        # spelling.  The square is c^2*r and the sign is the sign of c, so
        # sqrt(1/2), (1/2)*sqrt(2), and sqrt(8)/4 share one canonical form.
        canonical = _sqrt_fraction(coefficient * coefficient * radicand)
        return canonical if coefficient > 0 else f"-{canonical}"
    return _fraction_text(_parse_fraction(text, "answer"))


def _parse_pi_answer(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _refusal("GEOMETRY_INPUT_INVALID", "answer must be an exact coefficient of pi.")
    text = value.strip().lower().replace("π", "pi").replace(" ", "")
    if text == "pi":
        return "1*pi"
    if text.startswith("pi/"):
        denominator = _parse_fraction(text[3:], "answer denominator")
        if denominator == 0:
            raise _refusal("GEOMETRY_INPUT_INVALID", "The pi denominator cannot be zero.")
        return f"{_fraction_text(Fraction(1, 1) / denominator)}*pi"
    match = re.fullmatch(r"([+-]?(?:\d+(?:/\d+)?|\d+\.\d+))\*?pi", text)
    if not match:
        raise _refusal("GEOMETRY_INPUT_INVALID", "Use an exact coefficient such as 9*pi or pi.")
    return f"{_fraction_text(_parse_fraction(match.group(1), 'answer'))}*pi"


def _parse_vector(value: str, fields: int) -> list[str]:
    raw = _parse_json(value)
    if not isinstance(raw, list) or len(raw) != fields:
        raise _refusal("GEOMETRY_INPUT_INVALID", f"answer must be a JSON vector with {fields} entries.")
    return [_fraction_text(_parse_fraction(item, f"answer[{idx}]")) for idx, item in enumerate(raw)]


def _canonical_problem(raw: dict[str, Any], required: tuple[str, ...]) -> str:
    return json.dumps({key: _fraction_text(_parse_fraction(raw[key], key)) for key in required}, sort_keys=True, separators=(",", ":"))


def _unit_table() -> dict[str, tuple[str, Fraction, str]]:
    return {
        "meter": ("length", Fraction(1), "meter"), "meters": ("length", Fraction(1), "meter"), "m": ("length", Fraction(1), "meter"),
        "kilometer": ("length", Fraction(1000), "kilometer"), "kilometers": ("length", Fraction(1000), "kilometer"), "km": ("length", Fraction(1000), "kilometer"),
        "mile": ("length", Fraction(201168, 125), "mile"), "miles": ("length", Fraction(201168, 125), "mile"),
        # 1 foot = 0.3048 m = 381/1250 m.
        "foot": ("length", Fraction(381, 1250), "foot"), "feet": ("length", Fraction(381, 1250), "foot"), "ft": ("length", Fraction(381, 1250), "foot"),
        "inch": ("length", Fraction(127, 5000), "inch"), "inches": ("length", Fraction(127, 5000), "inch"),
        "second": ("time", Fraction(1), "second"), "seconds": ("time", Fraction(1), "second"), "s": ("time", Fraction(1), "second"),
        "minute": ("time", Fraction(60), "minute"), "minutes": ("time", Fraction(60), "minute"),
        "hour": ("time", Fraction(3600), "hour"), "hours": ("time", Fraction(3600), "hour"),
        "gram": ("mass", Fraction(1), "gram"), "grams": ("mass", Fraction(1), "gram"),
        "kilogram": ("mass", Fraction(1000), "kilogram"), "kilograms": ("mass", Fraction(1000), "kilogram"),
    }


def _compute(kind: str, raw: Any) -> tuple[str, str, list[str], str]:
    labels = {
        "circle_area": "circle area", "circle_circumference": "circle circumference", "rectangle_area": "rectangle area",
        "rectangle_perimeter": "rectangle perimeter", "triangle_area": "triangle area", "cube_volume": "cube volume",
        "pythagoras": "hypotenuse", "distance": "distance", "slope": "slope", "midpoint": "midpoint",
        "line_through_points": "line through the points", "unit_conversion": "unit conversion",
    }
    if kind in {"circle_area", "circle_circumference"}:
        fields = _fields(raw, ("radius",))
        radius = _bounded(fields["radius"], "radius", nonnegative=True)
        coefficient = radius * radius if kind == "circle_area" else 2 * radius
        computed = f"{_fraction_text(coefficient)}*pi"
        worked = [f"Read radius {_fraction_text(radius)}.", f"Used {'πr²' if kind == 'circle_area' else '2πr'} to get {computed}."]
        return computed, labels[kind], worked, _canonical_problem(raw, ("radius",))
    if kind in {"rectangle_area", "rectangle_perimeter"}:
        fields = _fields(raw, ("width", "height"))
        width = _bounded(fields["width"], "width", nonnegative=True); height = _bounded(fields["height"], "height", nonnegative=True)
        result = width * height if kind == "rectangle_area" else 2 * (width + height)
        worked = [f"Read width {_fraction_text(width)} and height {_fraction_text(height)}.", f"Applied the rectangle {'area w·h' if kind == 'rectangle_area' else 'perimeter 2(w+h)'} formula."]
        return _fraction_text(result), labels[kind], worked, _canonical_problem(raw, ("width", "height"))
    if kind == "triangle_area":
        fields = _fields(raw, ("base", "height")); base = _bounded(fields["base"], "base", nonnegative=True); height = _bounded(fields["height"], "height", nonnegative=True)
        result = base * height / 2
        return _fraction_text(result), labels[kind], [f"Read base {_fraction_text(base)} and height {_fraction_text(height)}.", "Multiplied base by height and divided by 2."], _canonical_problem(raw, ("base", "height"))
    if kind == "cube_volume":
        fields = _fields(raw, ("side",)); side = _bounded(fields["side"], "side", nonnegative=True); result = side ** 3
        return _fraction_text(result), labels[kind], [f"Read side {_fraction_text(side)}.", "Cubed the side length."], _canonical_problem(raw, ("side",))
    if kind == "pythagoras":
        fields = _fields(raw, ("a", "b")); a = _bounded(fields["a"], "a", nonnegative=True); b = _bounded(fields["b"], "b", nonnegative=True); radicand = a * a + b * b; computed = _sqrt_fraction(radicand)
        return computed, labels[kind], [f"Read legs {_fraction_text(a)} and {_fraction_text(b)}.", f"Computed a²+b²={_fraction_text(radicand)} and took the exact square root."], _canonical_problem(raw, ("a", "b"))
    if kind == "distance":
        fields = _fields(raw, ("x1", "y1", "x2", "y2")); dx = fields["x2"] - fields["x1"]; dy = fields["y2"] - fields["y1"]; radicand = dx * dx + dy * dy; computed = _sqrt_fraction(radicand)
        return computed, labels[kind], [f"Computed Δx={_fraction_text(dx)} and Δy={_fraction_text(dy)}.", f"Applied √(Δx²+Δy²) with radicand {_fraction_text(radicand)}."], _canonical_problem(raw, ("x1", "y1", "x2", "y2"))
    if kind == "slope":
        fields = _fields(raw, ("x1", "y1", "x2", "y2")); dx = fields["x2"] - fields["x1"]
        if dx == 0: raise _refusal("GEOMETRY_VERTICAL_LINE", "A vertical line has undefined slope; supply two distinct x-coordinates.")
        dy = fields["y2"] - fields["y1"]; result = dy / dx
        return _fraction_text(result), labels[kind], [f"Computed Δy={_fraction_text(dy)} and Δx={_fraction_text(dx)}.", "Divided Δy by Δx exactly."], _canonical_problem(raw, ("x1", "y1", "x2", "y2"))
    if kind == "midpoint":
        fields = _fields(raw, ("x1", "y1", "x2", "y2")); result = [_fraction_text((fields["x1"] + fields["x2"]) / 2), _fraction_text((fields["y1"] + fields["y2"]) / 2)]
        return json.dumps(result, separators=(",", ":")), labels[kind], ["Averaged the two x-coordinates and the two y-coordinates."], _canonical_problem(raw, ("x1", "y1", "x2", "y2"))
    if kind == "line_through_points":
        fields = _fields(raw, ("x1", "y1", "x2", "y2")); dx = fields["x2"] - fields["x1"]
        if dx == 0: raise _refusal("GEOMETRY_VERTICAL_LINE", "A vertical line cannot be written as y=mx+b; supply distinct x-coordinates.")
        slope = (fields["y2"] - fields["y1"]) / dx; intercept = fields["y1"] - slope * fields["x1"]
        result = json.dumps({"slope": _fraction_text(slope), "intercept": _fraction_text(intercept)}, sort_keys=True, separators=(",", ":"))
        return result, labels[kind], [f"Computed slope {_fraction_text(slope)}.", f"Substituted a point to obtain intercept {_fraction_text(intercept)}."], _canonical_problem(raw, ("x1", "y1", "x2", "y2"))
    if kind == "unit_conversion":
        if not isinstance(raw, dict) or any(key not in raw for key in ("value", "from", "to")):
            raise _refusal("UNIT_INPUT_INVALID", "Supply value, from and to units from the supported exact table.")
        value = _parse_fraction(raw["value"], "value"); table = _unit_table(); source = str(raw["from"]).strip().lower(); target = str(raw["to"]).strip().lower()
        if source not in table or target not in table: raise _refusal("UNIT_UNSUPPORTED", "That unit is not in the pinned exact conversion table.")
        source_dim, source_factor, source_name = table[source]; target_dim, target_factor, target_name = table[target]
        if source_dim != target_dim: raise _refusal("UNIT_DIMENSION_MISMATCH", "Convert only within one physical dimension.")
        result = value * source_factor / target_factor
        canonical = {"value": _fraction_text(value), "from": source_name, "to": target_name}
        return _fraction_text(result), labels[kind], [f"Read {_fraction_text(value)} {source_name}.", f"Applied the exact {source_name}-to-{target_name} factor from the pinned table."], json.dumps(canonical, sort_keys=True, separators=(",", ":"))
    raise _refusal("GEOMETRY_KIND_UNSUPPORTED", "Use one of the documented geometry or unit kinds.")


def _parse_claim(kind: str, answer: str) -> str:
    if kind in {"circle_area", "circle_circumference"}: return _parse_pi_answer(answer)
    if kind in {"pythagoras", "distance"}: return _parse_sqrt_answer(answer)
    if kind == "midpoint": return json.dumps(_parse_vector(answer, 2), separators=(",", ":"))
    if kind == "line_through_points":
        raw = _parse_json(answer)
        if not isinstance(raw, dict) or set(raw) != {"slope", "intercept"}: raise _refusal("GEOMETRY_INPUT_INVALID", "Line answer must be JSON with slope and intercept.")
        return json.dumps({key: _fraction_text(_parse_fraction(raw[key], key)) for key in ("slope", "intercept")}, sort_keys=True, separators=(",", ":"))
    return _fraction_text(_parse_fraction(answer, "answer"))


def _display(value: str) -> str:
    text = value.replace("*pi", "π").replace("sqrt(", "√(")
    if text == "1π":
        return "π"
    match = re.fullmatch(r"(-?\d+/\d+)π", text)
    if match:
        return f"({match.group(1)})π"
    return text


def _vector_display(value: str) -> str:
    """Render a canonical two-entry JSON vector as learner-facing coordinates."""
    try:
        parsed = json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return value
    if isinstance(parsed, list):
        return "(" + ", ".join(str(item) for item in parsed) + ")"
    return value


def check_geometry(kind: str, problem: str, answer: str) -> dict[str, Any]:
    if kind not in KINDS: raise _refusal("GEOMETRY_KIND_UNSUPPORTED", "Use one of the documented geometry or unit kinds.")
    raw = _parse_json(problem)
    computed, label, worked, canonical_problem = _compute(kind, raw)
    claimed = _parse_claim(kind, answer)
    verdict = "GEOMETRY_TRUE" if computed == claimed else "GEOMETRY_FALSE"
    computed_display = _vector_display(computed) if kind == "midpoint" else _display(computed)
    claimed_display = _vector_display(claimed) if kind == "midpoint" else _display(claimed)
    sentence = f"True — {label} = {computed_display}" if verdict == "GEOMETRY_TRUE" else f"False — {label} = {computed_display}, not {claimed_display}"
    core = {"schema": SCHEMA, "case_id": CASE_ID, "kind": kind, "problem": canonical_problem, "answer": claimed, "computed": computed, "verdict": verdict, "scope": SCOPE, "limits": {"rational_absolute_value": MAX_ABS, "maximum_dimension": 8, "unit_table": sorted(_unit_table())}}
    digest = hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()
    receipt = {**core, "receipt_sha256": digest}
    return projection.envelope({"case_id": CASE_ID, "kind": kind, "verdict": verdict, "answer_sentence": sentence, "how_worked": worked, "not_checked": "Only the supplied exact dimensions, coordinates or pinned unit conversion were checked; no diagram, measured-world uncertainty or broader theorem was inferred.", "scope": SCOPE, "limits": core["limits"], "receipt": receipt, "board_url": BOARD_URL}, sources=[SOURCE], untrusted=["problem", "answer", "answer_sentence", "how_worked", "not_checked"])


def replay(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA: raise _refusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA}.")
    try:
        expected = check_geometry(packet["kind"], packet["problem"], packet["answer"])["data"]["receipt"]
    except KeyError as exc:
        raise _refusal("GEOMETRY_RECEIPT_INVALID", "The geometry receipt is missing a required field.") from exc
    if json.dumps(packet, sort_keys=True, separators=(",", ":"), ensure_ascii=True) != json.dumps(expected, sort_keys=True, separators=(",", ":"), ensure_ascii=True):
        raise _refusal("REPLAY_MISMATCH", "The saved geometry receipt differs from exact recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": BOARD_URL, "scope": SCOPE}, sources=[SOURCE])
