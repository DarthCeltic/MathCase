"""Small exact checks for fully specified arithmetic word problems.

Each operation names its mathematical model. Results are finite calculations,
not a general natural-language theorem prover or an empirical observation.
"""

from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import math
import re
from typing import Any

from mathcase.connect import projection


CASE_ID = "bounded-concrete-math"
SCHEMA = "mathcase-bounded-concrete-math-v1"
SOURCE = "mathcase/connect/concrete_math.py"
_NUM = r"[-+]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)"


def _fraction(value: Any, name: str) -> Fraction:
    if type(value) is int:
        return Fraction(value)
    if isinstance(value, str) and re.fullmatch(_NUM, value):
        return Fraction(value)
    if isinstance(value, str) and re.fullmatch(r"[-+]?[0-9]+/[1-9][0-9]*", value):
        return Fraction(value)
    if isinstance(value, dict) and set(value) == {"numerator", "denominator"}:
        n, d = value["numerator"], value["denominator"]
        if type(n) is int and type(d) is int and d != 0:
            return Fraction(n, d)
    raise projection.ConnectRefusal("CONCRETE_MATH_INPUT_INVALID", f"{name} must be an exact integer, decimal, or rational pair.")


def _fraction_json(value: Fraction) -> dict[str, int]:
    return {"numerator": value.numerator, "denominator": value.denominator}


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def _same_json(left: Any, right: Any) -> bool:
    try:
        return _canonical(left) == _canonical(right)
    except (TypeError, ValueError):
        return False


def _evaluate(inputs: Any) -> dict[str, Any]:
    if not isinstance(inputs, dict) or not isinstance(inputs.get("operation"), str):
        raise projection.ConnectRefusal("CONCRETE_MATH_INPUT_INVALID", "Supply an operation and its exact typed inputs.")
    op = inputs["operation"]
    if op == "arithmetic_mean" and inputs.keys() == {"operation", "values"}:
        values = inputs["values"]
        if not isinstance(values, list) or not 1 <= len(values) <= 100:
            raise projection.ConnectRefusal("CONCRETE_MATH_INPUT_INVALID", "Mean needs 1 to 100 exact values.")
        xs = [_fraction(v, f"values[{i}]") for i, v in enumerate(values)]
        result = sum(xs, Fraction()) / len(xs)
        detail = {"count": len(xs), "sum": _fraction_json(sum(xs, Fraction()))}
    elif op == "linear_interpolation" and inputs.keys() == {"operation", "x0", "x1", "y0", "y1", "x"}:
        x0, x1, y0, y1, x = (_fraction(inputs[k], k) for k in ("x0", "x1", "y0", "y1", "x"))
        if x0 == x1 or not min(x0, x1) <= x <= max(x0, x1):
            raise projection.ConnectRefusal("CONCRETE_MATH_INPUT_INVALID", "Interpolation requires distinct endpoints and x within their interval.")
        result = y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        detail = {"method": "linear_interpolation", "warning": "This is a linear estimate; it need not equal the underlying function between sample points."}
    elif op == "bisection_step" and inputs.keys() == {"operation", "coefficients", "left", "right"}:
        coeff = inputs["coefficients"]
        if not isinstance(coeff, list) or not 1 <= len(coeff) <= 9 or any(type(c) is not int or abs(c) > 10**9 for c in coeff):
            raise projection.ConnectRefusal("CONCRETE_MATH_INPUT_INVALID", "Use 1 to 9 integer coefficients in ascending powers.")
        left, right = _fraction(inputs["left"], "left"), _fraction(inputs["right"], "right")
        if left >= right:
            raise projection.ConnectRefusal("CONCRETE_MATH_INPUT_INVALID", "The bisection interval must be increasing.")
        def poly(x: Fraction) -> Fraction:
            value = Fraction()
            for c in reversed(coeff):
                value = value * x + c
            return value
        fl, fr = poly(left), poly(right)
        if fl == 0 or fr == 0 or (fl > 0) == (fr > 0):
            raise projection.ConnectRefusal("CONCRETE_MATH_BRACKET_INVALID", "The supplied endpoints do not give a strict sign-changing bracket.")
        mid = (left + right) / 2
        fm = poly(mid)
        if fm == 0:
            new_left = new_right = mid
        elif (fl > 0) != (fm > 0):
            new_left, new_right = left, mid
        else:
            new_left, new_right = mid, right
        result = mid
        detail = {"midpoint": _fraction_json(mid), "left": _fraction_json(new_left), "right": _fraction_json(new_right),
                  "function_at_midpoint": _fraction_json(fm), "scope": "One bisection step preserves a sign-changing bracket; it does not claim an exact root."}
    elif op == "lorentz_factor" and inputs.keys() == {"operation", "speed_over_c"}:
        beta = _fraction(inputs["speed_over_c"], "speed_over_c")
        if not 0 <= beta < 1:
            raise projection.ConnectRefusal("CONCRETE_MATH_INPUT_INVALID", "The speed ratio must satisfy 0 <= v/c < 1.")
        radicand = 1 - beta * beta
        numerator_root, denominator_root = math.isqrt(radicand.numerator), math.isqrt(radicand.denominator)
        if numerator_root**2 != radicand.numerator or denominator_root**2 != radicand.denominator:
            raise projection.ConnectRefusal("CONCRETE_MATH_EXACT_RESULT_UNSUPPORTED", "The factor is irrational for this speed ratio; this exact-rational case abstains.")
        result = Fraction(denominator_root, numerator_root)
        detail = {"model": "special-relativistic gamma = 1/sqrt(1-(v/c)^2)", "scope": "Exact model calculation, not a measurement."}
    elif op == "bayes_positive_test" and inputs.keys() == {"operation", "prevalence", "sensitivity", "false_positive_rate"}:
        prevalence, sensitivity, fpr = (_fraction(inputs[k], k) for k in ("prevalence", "sensitivity", "false_positive_rate"))
        if any(not 0 <= v <= 1 for v in (prevalence, sensitivity, fpr)):
            raise projection.ConnectRefusal("CONCRETE_MATH_INPUT_INVALID", "Probabilities must be between 0 and 1 inclusive.")
        denominator = sensitivity * prevalence + fpr * (1 - prevalence)
        if denominator == 0:
            raise projection.ConnectRefusal("CONCRETE_MATH_INPUT_INVALID", "The positive-result event has probability zero under these inputs.")
        result = sensitivity * prevalence / denominator
        detail = {"assumption": "The supplied prevalence, sensitivity, and false-positive rate describe the same population and test."}
    elif op == "fair_coin_entropy" and inputs.keys() == {"operation", "heads_probability"}:
        p = _fraction(inputs["heads_probability"], "heads_probability")
        if p != Fraction(1, 2):
            raise projection.ConnectRefusal("CONCRETE_MATH_OPERATION_UNSUPPORTED", "This operation supports only one fair coin flip, whose entropy is exactly one bit.")
        result = Fraction(1)
        detail = {"unit": "bits", "scope": "One fair binary variable; no entropy estimator or dependent source is modeled."}
    elif op == "polynomial_derivative_identity" and inputs.keys() == {"operation", "coefficients", "expected_coefficients"}:
        coeffs, expected = inputs["coefficients"], inputs["expected_coefficients"]
        if (not isinstance(coeffs, list) or not isinstance(expected, list) or not 1 <= len(coeffs) <= 17
                or not 1 <= len(expected) <= 17 or any(type(v) is not int or abs(v) > 10**9 for v in coeffs + expected)):
            raise projection.ConnectRefusal("CONCRETE_MATH_INPUT_INVALID", "Derivative identity needs up to 17 integer coefficients in ascending powers.")
        derived = [i * coeffs[i] for i in range(1, len(coeffs))] or [0]
        derived = derived + [0] * max(0, len(expected) - len(derived))
        expected_full = expected + [0] * max(0, len(derived) - len(expected))
        result = Fraction(int(derived == expected_full))
        detail = {"computed_derivative_coefficients_ascending": derived, "expected_coefficients_ascending": expected,
                  "scope": "Exact identity between two finite polynomials over Q; no Lean kernel was run."}
    elif op == "polynomial_local_value" and inputs.keys() == {"operation", "coefficients", "x"}:
        coeffs = inputs["coefficients"]
        if not isinstance(coeffs, list) or not 1 <= len(coeffs) <= 17 or any(type(v) is not int or abs(v) > 10**9 for v in coeffs):
            raise projection.ConnectRefusal("CONCRETE_MATH_INPUT_INVALID", "Use up to 17 integer coefficients in ascending powers.")
        x = _fraction(inputs["x"], "x")
        value = derivative = Fraction()
        for i in range(len(coeffs) - 1, -1, -1):
            derivative = derivative * x + value
            value = value * x + coeffs[i]
        result = value
        detail = {"polynomial_value": _fraction_json(value), "derivative_value": _fraction_json(derivative),
                  "scope": "The supplied polynomial and point are evaluated exactly over Q; this does not establish dynamical stability."}
    elif op == "constant_acceleration_displacement" and inputs.keys() == {"operation", "acceleration", "time"}:
        acceleration, time = (_fraction(inputs[k], k) for k in ("acceleration", "time"))
        if time < 0:
            raise projection.ConnectRefusal("CONCRETE_MATH_INPUT_INVALID", "Elapsed time must be nonnegative.")
        result = acceleration * time * time / 2
        detail = {"model": "initial velocity zero and constant acceleration", "scope": "Exact kinematics under the stated model."}
    elif op == "hooke_force" and inputs.keys() == {"operation", "spring_constant", "extension"}:
        k, x = (_fraction(inputs[key], key) for key in ("spring_constant", "extension"))
        if k < 0 or x < 0:
            raise projection.ConnectRefusal("CONCRETE_MATH_INPUT_INVALID", "Spring constant and extension magnitude must be nonnegative.")
        result = k * x
        detail = {"model": "Hooke's law force magnitude F=kx", "scope": "Ideal linear spring model only."}
    elif op == "constant_speed_time" and inputs.keys() == {"operation", "distance", "speed"}:
        distance, speed = (_fraction(inputs[key], key) for key in ("distance", "speed"))
        if distance < 0 or speed <= 0:
            raise projection.ConnectRefusal("CONCRETE_MATH_INPUT_INVALID", "Distance must be nonnegative and speed positive.")
        result = distance / speed
        detail = {"model": "constant speed time=distance/speed", "scope": "Exact calculation in consistent units."}
    elif op == "gas_pressure" and inputs.keys() == {"operation", "nrt", "volume"}:
        nrt, volume = (_fraction(inputs[key], key) for key in ("nrt", "volume"))
        if volume <= 0:
            raise projection.ConnectRefusal("CONCRETE_MATH_INPUT_INVALID", "Volume must be positive.")
        result = nrt / volume
        detail = {"model": "Ideal gas law P=nRT/V", "scope": "Exact calculation in consistent units under the ideal-gas model."}
    elif op == "snell_refraction" and inputs.keys() == {"operation", "n1", "n2", "incident_sine"}:
        n1, n2, sine = (_fraction(inputs[key], key) for key in ("n1", "n2", "incident_sine"))
        if n1 <= 0 or n2 <= 0 or not 0 <= sine <= 1:
            raise projection.ConnectRefusal("CONCRETE_MATH_INPUT_INVALID", "Indices must be positive and the incident sine must be in [0,1].")
        result = n1 * sine / n2
        if result > 1:
            raise projection.ConnectRefusal("CONCRETE_MATH_TOTAL_INTERNAL_REFLECTION", "The stated transmitted sine exceeds 1; no real refracted angle is available under this model.")
        detail = {"model": "Snell's law n1*sin(theta1)=n2*sin(theta2)", "scope": "Checks the sine value, not an angle or a measured optical path."}
    else:
        raise projection.ConnectRefusal("CONCRETE_MATH_OPERATION_UNSUPPORTED", "Operation or input shape is outside the exact concrete-math catalog.")
    verdict = "EXACT_MODEL_RESULT"
    if op == "polynomial_derivative_identity":
        verdict = "EXACT_IDENTITY_TRUE" if result == 1 else "EXACT_IDENTITY_FALSE"
    return {"schema": SCHEMA, "case_id": CASE_ID, "input": inputs, "verdict": verdict, "result": _fraction_json(result), "detail": detail}


def _receipt(inputs: Any) -> dict[str, Any]:
    core = _evaluate(inputs)
    return {**core, "receipt_sha256": hashlib.sha256(_canonical(core)).hexdigest()}


def parse_question(question: Any) -> dict[str, Any] | None:
    if not isinstance(question, str) or len(question) > 500:
        return None
    q = " ".join(question.casefold().replace("−", "-").replace("×", "x").replace("π", "pi").replace("²", "^2").replace("³", "^3").split())
    n = _NUM
    match = re.search(rf"arithmetic mean of ({n}), ({n}), and ({n})", q)
    if match:
        return {"operation": "arithmetic_mean", "values": list(match.groups())}
    match = re.search(rf"linear interpolation of f\(x\)=x\^2 from x=({n}) to x=({n}), estimate f\(({n})\)", q)
    if match:
        x0, x1, x = match.groups()
        return {"operation": "linear_interpolation", "x0": x0, "x1": x1, "y0": _fraction_json(Fraction(x0)**2), "y1": _fraction_json(Fraction(x1)**2), "x": x}
    match = re.search(rf"one bisection step for x\^2-2 on \[({n}),({n})\]", q)
    if match:
        return {"operation": "bisection_step", "coefficients": [-2, 0, 1], "left": match.group(1), "right": match.group(2)}
    match = re.search(rf"lorentz factor at speed ({n})c", q)
    if match:
        return {"operation": "lorentz_factor", "speed_over_c": match.group(1)}
    match = re.search(rf"prevalence ({n})%,? a test has ({n})% sensitivity and ({n})% false positives", q)
    if match:
        a, b, c = match.groups()
        return {"operation": "bayes_positive_test", "prevalence": _fraction_json(Fraction(a)/100), "sensitivity": _fraction_json(Fraction(b)/100), "false_positive_rate": _fraction_json(Fraction(c)/100)}
    if "shannon entropy" in q and "fair coin" in q:
        return {"operation": "fair_coin_entropy", "heads_probability": "0.5"}
    match = re.search(r"d/dx\(([^()]*)\)\s*=\s*(.+?)(?:\s+for all real x)?[.!?]*$", q)
    if match and ("prove" in q or "derivative identity" in q):
        lhs, rhs = match.groups()
        left_coeffs, right_coeffs = _parse_polynomial(lhs), _parse_polynomial(rhs)
        if left_coeffs is not None and right_coeffs is not None:
            return {"operation": "polynomial_derivative_identity", "coefficients": left_coeffs, "expected_coefficients": right_coeffs}
    match = re.search(r"fixed point of x\s*↦\s*([0-9]+)x\s*\(1\s*-\s*x\).*derivative there", q)
    if match:
        return {"operation": "polynomial_local_value", "coefficients": [0, int(match.group(1)), -int(match.group(1))], "x": 0}
    match = re.search(rf"constant acceleration ({n}).*?displacement after ({n}) seconds", q)
    if match:
        return {"operation": "constant_acceleration_displacement", "acceleration": match.group(1), "time": match.group(2)}
    match = re.search(rf"spring constant ({n}).*?extension ({n})", q)
    if match:
        return {"operation": "hooke_force", "spring_constant": match.group(1), "extension": match.group(2)}
    match = re.search(rf"travels ({n}) km at constant speed ({n}) km/s", q)
    if match:
        return {"operation": "constant_speed_time", "distance": match.group(1), "speed": match.group(2)}
    match = re.search(rf"nrt=({n}) and volume ({n})", q)
    if match:
        return {"operation": "gas_pressure", "nrt": match.group(1), "volume": match.group(2)}
    match = re.search(r"refractive indices ([0-9.]+) and ([0-9.]+).*incident sine ([0-9./]+).*snell", q)
    if match:
        return {"operation": "snell_refraction", "n1": match.group(1), "n2": match.group(2), "incident_sine": match.group(3)}
    return None


def _parse_polynomial(expression: str) -> list[int] | None:
    text = expression.replace("−", "-").replace("²", "^2").replace("³", "^3").replace(" ", "")
    if not text:
        return None
    if text[0] not in "+-":
        text = "+" + text
    tokens = re.findall(r"([+-])([^+-]+)", text)
    if not tokens or "".join(sign + term for sign, term in tokens) != text:
        return None
    coeffs: dict[int, int] = {}
    for sign, term in tokens:
        variable = re.fullmatch(r"([0-9]*)x(?:\^([0-9]+))?", term)
        constant = re.fullmatch(r"[0-9]+", term)
        if variable:
            coefficient = int(variable.group(1)) if variable.group(1) else 1
            power = int(variable.group(2) or 1)
        elif constant:
            coefficient, power = int(term), 0
        else:
            return None
        coeffs[power] = coeffs.get(power, 0) + (coefficient if sign == "+" else -coefficient)
        if power > 16 or abs(coeffs[power]) > 10**9:
            return None
    return [coeffs.get(i, 0) for i in range(max(coeffs) + 1)]


def find_case(question: str) -> dict[str, Any]:
    inputs = parse_question(question)
    matches = []
    if CASE_ID in question.casefold() or inputs is not None:
        matches.append({"case_id": CASE_ID, "title": "Check a bounded exact arithmetic or model subtask",
                        "tool": "mathcase_check_case", "availability": "live-exact-calculation",
                        "reason": "Only the named finite operation and stated inputs are checked; estimates and idealized models are labeled."})
    return projection.envelope({"matches": matches}, sources=[SOURCE])


def get_evidence(case_id: str) -> dict[str, Any]:
    if case_id != CASE_ID:
        raise projection.ConnectRefusal("CASE_NOT_FOUND", f"Use the public case ID {CASE_ID}.")
    return projection.envelope({"case_id": CASE_ID, "receipt_schema": SCHEMA,
        "example_input": {"operation": "arithmetic_mean", "values": [2, 4, 6]},
        "supported_operations": ["arithmetic_mean", "linear_interpolation", "bisection_step", "lorentz_factor", "bayes_positive_test", "fair_coin_entropy", "constant_acceleration_displacement", "hooke_force", "constant_speed_time", "gas_pressure", "snell_refraction", "polynomial_derivative_identity", "polynomial_local_value"],
        "scope": "Exact finite arithmetic for these explicit typed model inputs. Does not infer units, distributions, boundary conditions or a general theorem.",
        "source": SOURCE}, sources=[SOURCE])


def check(inputs: Any) -> dict[str, Any]:
    receipt = _receipt(inputs)
    return projection.envelope({"case_id": CASE_ID, "verdict": receipt["verdict"], "result": receipt["result"], "receipt": receipt}, sources=[SOURCE])


def replay(packet: Any) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise projection.ConnectRefusal("CONCRETE_MATH_REPLAY_MISMATCH", "Supply the complete exact concrete-math receipt.")
    try:
        fresh = _receipt(packet.get("input"))
    except projection.ConnectRefusal as error:
        raise projection.ConnectRefusal("CONCRETE_MATH_REPLAY_MISMATCH", "Receipt input is outside the supported exact operation set.") from error
    if not _same_json(packet, fresh):
        raise projection.ConnectRefusal("CONCRETE_MATH_REPLAY_MISMATCH", "Receipt differs from exact recomputation.")
    return projection.envelope({"case_id": CASE_ID, "verdict": "RECEIPT_VERIFIED", "receipt": fresh}, sources=[SOURCE])
