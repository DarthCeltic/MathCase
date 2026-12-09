"""Bounded exact whole-number and counting checks for the third rung.

This module is intentionally a formal door: callers provide a small typed
notation, and the checker returns an exact, replayable receipt.  It does not
interpret English or claim an unrestricted theorem.  Every result is backed
by integer arithmetic, a Euclidean/certificate step, or a bounded direct
sum.
"""

from __future__ import annotations

import hashlib
import json
import functools
import math
import re
from decimal import Decimal, localcontext
from fractions import Fraction
from typing import Any

from mathcase.connect import projection


CASE_ID = "structured-number-theory"
SCHEMA = "mathcase-number-theory-v1"
INTERPRETATION_VERSION = "structured-number-theory-exact-v1"
SOURCE = "mathcase/connect/number_theory.py"
SCOPE = (
    "Exact whole-number arithmetic: gcd/lcm certificates, modular arithmetic, "
    "divisibility, bounded primality/factorization, base conversion, factorials, "
    "counting, and bounded arithmetic/geometric sequences."
)
KINDS = {
    "gcd", "lcm", "modular", "modular_inverse", "congruences", "divisibility",
    "primality", "integer_factorization", "base_conversion", "factorial",
    "choose", "permutations", "sequence_sum", "sequence_term",
}
MAX_ABS = 10**12
MAX_TERMS = 10000


def _refusal(code: str, message: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, message)


def _integer(text: str, *, name: str = "integer", maximum: int = MAX_ABS) -> int:
    if not isinstance(text, str) or not re.fullmatch(r"[+-]?\d+", text.strip()):
        raise _refusal("NUMBER_NOTATION_INVALID", f"Use one exact {name} literal.")
    value = int(text.strip())
    if abs(value) > maximum:
        raise _refusal("NUMBER_LIMIT_EXCEEDED", f"Each {name} must have absolute value at most {maximum}.")
    return value


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _parse_pair(problem: str) -> tuple[int, int]:
    match = re.fullmatch(r"\s*([+-]?\d+)\s*,\s*([+-]?\d+)\s*", problem)
    if not match:
        raise _refusal("NUMBER_NOTATION_INVALID", "Use the formal pair a,b.")
    return _integer(match.group(1)), _integer(match.group(2))


def _egcd(a: int, b: int) -> tuple[int, int, int]:
    """Return g,x,y with g >= 0 and a*x + b*y = g."""
    old_r, r = abs(a), abs(b)
    old_s, s = 1, 0
    old_t, t = 0, 1
    while r:
        quotient = old_r // r
        old_r, r = r, old_r - quotient * r
        old_s, s = s, old_s - quotient * s
        old_t, t = t, old_t - quotient * t
    return old_r, old_s * (-1 if a < 0 else 1), old_t * (-1 if b < 0 else 1)


def _factor(value: int) -> list[tuple[int, int]]:
    if value < 2:
        return []
    remaining = value
    result: list[tuple[int, int]] = []
    divisor = 2
    while divisor * divisor <= remaining:
        if remaining % divisor == 0:
            exponent = 0
            while remaining % divisor == 0:
                remaining //= divisor
                exponent += 1
            result.append((divisor, exponent))
        divisor = 3 if divisor == 2 else divisor + 2
    if remaining > 1:
        result.append((remaining, 1))
    return result


def _factor_text(factors: list[tuple[int, int]]) -> str:
    return " * ".join(str(p) if exponent == 1 else f"{p}^{exponent}" for p, exponent in factors) or "1"


def _parse_factor_text(text: str) -> list[tuple[int, int]]:
    pieces = [piece.strip() for piece in re.split(r"\s*\*\s*", text.strip()) if piece.strip()]
    if not pieces:
        raise _refusal("NUMBER_FACTOR_INVALID", "Give prime factors such as 2^3 * 3 * 5.")
    factors: list[tuple[int, int]] = []
    for piece in pieces:
        match = re.fullmatch(r"([+-]?\d+)(?:\s*\^\s*([0-9]+))?", piece)
        if not match:
            raise _refusal("NUMBER_FACTOR_INVALID", "Give prime factors such as 2^3 * 3 * 5.")
        prime = _integer(match.group(1), name="factor")
        exponent = int(match.group(2) or "1")
        if prime < 2 or exponent < 1 or exponent > 40:
            raise _refusal("NUMBER_FACTOR_INVALID", "Factors must be positive primes with positive exponents.")
        factors.append((prime, exponent))
    if factors != sorted(factors):
        raise _refusal("NUMBER_FACTOR_INVALID", "List factors in increasing prime order.")
    if any(factors[index][0] == factors[index - 1][0] for index in range(1, len(factors))):
        raise _refusal("NUMBER_FACTOR_INVALID", "Combine repeated factors with an exponent.")
    return factors


def _parse_nk(problem: str) -> tuple[int, int]:
    match = re.fullmatch(r"\s*n\s*=\s*([+-]?\d+)\s*[,;]\s*k\s*=\s*([+-]?\d+)\s*", problem, re.I)
    if not match:
        match = re.fullmatch(r"\s*([+-]?\d+)\s*,\s*([+-]?\d+)\s*", problem)
    if not match:
        raise _refusal("NUMBER_NOTATION_INVALID", "Use formal counting input n=8; k=3.")
    return _integer(match.group(1), name="n"), _integer(match.group(2), name="k")


def _parse_sequence(problem: str) -> tuple[str, dict[str, Fraction | int]]:
    fields: dict[str, str] = {}
    for part in re.split(r"\s*;\s*", problem.strip()):
        if "=" not in part:
            raise _refusal("NUMBER_SEQUENCE_INVALID", "Use fields such as type=arithmetic; first=1; difference=2; terms=5.")
        key, value = (piece.strip().lower() for piece in part.split("=", 1))
        fields[key] = value
    sequence_type = fields.get("type", "").lower()
    if sequence_type not in {"arithmetic", "geometric"}:
        raise _refusal("NUMBER_SEQUENCE_INVALID", "type must be arithmetic or geometric.")
    if "first" not in fields or "index" not in fields and "terms" not in fields:
        raise _refusal("NUMBER_SEQUENCE_INVALID", "Supply first and either index or terms.")
    parsed: dict[str, Fraction | int] = {"first": Fraction(fields["first"])}
    if sequence_type == "arithmetic":
        if "difference" not in fields:
            raise _refusal("NUMBER_SEQUENCE_INVALID", "Arithmetic sequences need difference.")
        parsed["difference"] = Fraction(fields["difference"])
    else:
        if "ratio" not in fields:
            raise _refusal("NUMBER_SEQUENCE_INVALID", "Geometric sequences need ratio.")
        parsed["ratio"] = Fraction(fields["ratio"])
    for key in ("index", "terms"):
        if key in fields:
            value = int(fields[key])
            if value < 0 or value > MAX_TERMS:
                raise _refusal("NUMBER_LIMIT_EXCEEDED", "Sequence index and term count must be between 0 and 10000.")
            parsed[key] = value
    return sequence_type, parsed


def _parse_base(problem: str) -> tuple[str, int, int]:
    match = re.fullmatch(r"\s*value\s*=\s*([+-]?[0-9A-Za-z]+)\s*;\s*from\s*=\s*(\d+)\s*;\s*to\s*=\s*(\d+)\s*", problem, re.I)
    if not match:
        raise _refusal("NUMBER_BASE_INVALID", "Use value=255; from=10; to=16.")
    value = match.group(1).upper()
    source_base, target_base = int(match.group(2)), int(match.group(3))
    if not 2 <= source_base <= 36 or not 2 <= target_base <= 36:
        raise _refusal("NUMBER_BASE_INVALID", "Bases must be between 2 and 36.")
    return value, source_base, target_base


def _parse_digits(text: str, base: int) -> int:
    """Interpret the written digits in their declared source base."""
    sign = -1 if text.startswith("-") else 1
    digits = text[1:] if text[:1] in "+-" else text
    alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    if not digits or any(character not in alphabet[:base] for character in digits):
        raise _refusal("NUMBER_BASE_INVALID", f"The value contains a digit not valid in base {base}.")
    value = 0
    for character in digits:
        value = value * base + alphabet.index(character)
        if value > MAX_ABS:
            raise _refusal("NUMBER_LIMIT_EXCEEDED", f"The converted integer must have absolute value at most {MAX_ABS}.")
    return sign * value


def _digits(value: int, base: int) -> str:
    if value == 0:
        return "0"
    sign = "-" if value < 0 else ""
    value = abs(value)
    alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    chars: list[str] = []
    while value:
        value, remainder = divmod(value, base)
        chars.append(alphabet[remainder])
    return sign + "".join(reversed(chars))


def _parse_congruences(problem: str) -> list[tuple[int, int]]:
    matches = re.findall(r"x\s*≡\s*([+-]?\d+)\s*\(\s*mod\s*([+-]?\d+)\s*\)", problem, re.I)
    if not matches:
        matches = re.findall(r"x\s*=\s*([+-]?\d+)\s*\(\s*mod\s*([+-]?\d+)\s*\)", problem, re.I)
    if len(matches) != 2:
        raise _refusal("NUMBER_CONGRUENCE_INVALID", "Give exactly two congruences, such as x ≡ 2 (mod 3); x ≡ 3 (mod 5).")
    result = []
    for residue, modulus in matches:
        m = _integer(modulus, name="modulus")
        if m <= 0:
            raise _refusal("NUMBER_MODULUS_INVALID", "Moduli must be positive.")
        result.append((_integer(residue, name="residue") % m, m))
    return result


def _crt(pairs: list[tuple[int, int]]) -> tuple[int, int]:
    residue, modulus = pairs[0]
    for next_residue, next_modulus in pairs[1:]:
        gcd, inverse, _ = _egcd(modulus, next_modulus)
        difference = next_residue - residue
        if difference % gcd:
            raise _refusal("NUMBER_CONGRUENCE_INCOMPATIBLE", "These congruences have no common solution.")
        step = (difference // gcd * inverse) % (next_modulus // gcd)
        residue += modulus * step
        modulus = math.lcm(modulus, next_modulus)
        residue %= modulus
    return residue, modulus


# --- Mersenne numbers: the Lucas-Lehmer test ----------------------------------
#
# For an odd prime p, 2^p - 1 is prime exactly when s_(p-2) is divisible by
# 2^p - 1, where s_0 = 4 and s_(k+1) = s_k^2 - 2 (Lucas 1878, Lehmer 1930s).
# The test is exact: it needs no unproved hypothesis, and unlike the Miller
# test it does not depend on the generalized Riemann hypothesis. If p is
# composite, a | p gives 2^a - 1 | 2^p - 1, a proper factor, so 2^p - 1 is
# composite. 2^2 - 1 = 3 is prime.
#
# The largest exponent is measured, not chosen: the slowest case is a prime
# exponent just under the limit. At 0.5 CPU in the Linux container the bare
# test takes about 1.8 to 2.0 s at 14009, 2.2 to 2.3 s at 15013 and 2.5 s at
# 15511; the whole plain question for 2^13999 - 1 takes 1.9 to 2.0 s.
MERSENNE_MAX_EXPONENT = 14000
MERSENNE_METHOD = "Lucas-Lehmer test"
_MERSENNE_NOTATION = re.compile(r"\s*2\s*(?:\^|\*\*)\s*([0-9]+)\s*[-−–]\s*1\s*")
_MERSENNE_FIRST_BEYOND_TRIAL_DIVISION = MAX_ABS.bit_length()  # 2^40 - 1 is the first above 10^12


def mersenne_exponent(problem: str) -> int | None:
    """p when the text is 2^p - 1, or a long whole number written out that is 2^p - 1; else None."""
    if not isinstance(problem, str):
        return None
    match = _MERSENNE_NOTATION.fullmatch(problem)
    if match:
        return int(match.group(1))
    text = problem.strip()
    if re.fullmatch(r"[0-9]{13,500}", text):
        value = int(text)
        if value & (value + 1) == 0:
            return (value + 1).bit_length() - 1
    return None


def _smallest_prime_factor(n: int) -> int:
    for divisor in range(2, math.isqrt(n) + 1):
        if n % divisor == 0:
            return divisor
    return n


def _lucas_lehmer_residue(p: int) -> int:
    modulus = (1 << p) - 1
    residue = 4
    for _ in range(p - 2):
        square = residue * residue - 2
        residue = (square & modulus) + (square >> p)
        while residue >= modulus:
            residue -= modulus
    return residue


def mersenne_digits(p: int) -> int:
    with localcontext() as context:
        context.prec = 40
        return int((Decimal(p) * Decimal(2).log10()).to_integral_value(rounding="ROUND_FLOOR")) + 1


def mersenne_evidence(p: int) -> dict[str, Any]:
    """Whether 2^p - 1 is prime, by Lucas-Lehmer or by an exact factor, with what the receipt records."""
    # One question reaches this several times (compute, replay, answer); the test itself runs once per exponent.
    return dict(_mersenne_evidence_once(p))


@functools.lru_cache(maxsize=32)
def _mersenne_evidence_once(p: int) -> dict[str, Any]:
    if not isinstance(p, int) or isinstance(p, bool) or p < 2:
        raise _refusal("NUMBER_PRIMALITY_DOMAIN", "2^p - 1 is neither prime nor composite for p below 2; use a whole number p of at least 2.")
    if p > MERSENNE_MAX_EXPONENT:
        raise _refusal("NUMBER_LIMIT_EXCEEDED", f"The exponent must be at most {MERSENNE_MAX_EXPONENT}.")
    base = {"exponent": p, "digits": mersenne_digits(p), "hypothesis": "none"}
    if p == 2:
        return {**base, "prime": True, "method": "direct", "value": "3"}
    factor_exponent = _smallest_prime_factor(p)
    if factor_exponent != p:
        return {**base, "prime": False, "method": "algebraic factor", "factor_exponent": factor_exponent, "factor": str((1 << factor_exponent) - 1)}
    residue = _lucas_lehmer_residue(p)
    return {**base, "prime": residue == 0, "method": MERSENNE_METHOD, "iterations": p - 2, "final_residue_low_hex": f"{residue & ((1 << 64) - 1):016x}"}


def mersenne_sentence(p: int, evidence: dict[str, Any], claimed: str | None = None) -> str:
    name = f"2^{p} − 1"
    if evidence["method"] == "direct":
        fact = f"{name} = 3, which is prime."
    elif evidence["method"] == "algebraic factor":
        a = evidence["factor_exponent"]
        fact = f"{name} is composite: {p} = {a} × {p // a}, so 2^{a} − 1 = {evidence['factor']} divides it."
    elif evidence["prime"]:
        fact = f"{name} is prime. MathCase ran the Lucas–Lehmer test for exponent {p}; that test is exact and needs no unproved hypothesis."
    else:
        fact = (
            f"{name} is composite. MathCase ran the Lucas–Lehmer test for exponent {p}; the test does not reach 0. "
            "That test is exact and needs no unproved hypothesis, but it does not find a factor."
        )
    if claimed is None:
        return fact
    word = "prime" if evidence["prime"] else "composite"
    return f"True — {fact}" if claimed == word else f"False — {fact}"


def mersenne_working(p: int, evidence: dict[str, Any]) -> list[str]:
    if evidence["method"] == "direct":
        return ["2^2 − 1 = 3, and 3 has no divisor from 2 to 1, so it is prime."]
    if evidence["method"] == "algebraic factor":
        a = evidence["factor_exponent"]
        return [f"{a} divides {p}, so 2^{a} − 1 = {evidence['factor']} divides 2^{p} − 1; it is neither 1 nor 2^{p} − 1, so 2^{p} − 1 is composite."]
    last = "0" if evidence["prime"] else "not 0 (its last 16 hex digits are " + evidence["final_residue_low_hex"] + ")"
    return [
        f"Started with s = 4 and replaced s by s² − 2 (mod 2^{p} − 1), {evidence['iterations']} times.",
        f"The final s is {last}, so 2^{p} − 1 is {'prime' if evidence['prime'] else 'composite'} by the Lucas–Lehmer test, which needs no hypothesis.",
    ]


def _mersenne_limits() -> dict[str, int]:
    return {"integer_absolute_value": MAX_ABS, "sequence_terms": MAX_TERMS, "mersenne_max_exponent": MERSENNE_MAX_EXPONENT}


def _result(kind: str, problem: str, answer: str, verdict: str, result: dict[str, Any], worked: list[str], sentence: str, *, limits: dict[str, int] | None = None) -> dict[str, Any]:
    core = {
        "schema": SCHEMA,
        "interpretation_version": INTERPRETATION_VERSION,
        "case_id": CASE_ID,
        "kind": kind,
        "problem": problem,
        "answer": answer,
        "verdict": verdict,
        "result": result,
        "scope": SCOPE,
        "limits": limits or {"integer_absolute_value": MAX_ABS, "sequence_terms": MAX_TERMS},
    }
    raw = json.dumps(core, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")
    receipt = {**core, "receipt_sha256": hashlib.sha256(raw).hexdigest()}
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "kind": kind,
            "verdict": verdict,
            "answer_sentence": sentence,
            "how_worked": worked,
            "not_checked": "Only this exact formal whole-number statement was checked; no English meaning, floating-point approximation, or unrestricted theorem was inferred.",
            "scope": SCOPE,
            "limits": core["limits"],
            "receipt": receipt,
            "board_url": "https://darthceltic.github.io/mathcase/visitor/",
        },
        sources=[SOURCE],
        untrusted=["problem", "answer", "answer_sentence", "how_worked", "not_checked"],
    )


def check_number_theory(kind: str, problem: str, answer: str) -> dict[str, Any]:
    if kind not in KINDS:
        raise _refusal("NUMBER_KIND_UNSUPPORTED", "Use one of the documented exact whole-number kinds.")
    if not isinstance(problem, str) or not isinstance(answer, str) or not problem.strip() or not answer.strip():
        raise _refusal("NUMBER_INPUT_INVALID", "problem and answer must be non-empty formal strings.")
    if len(problem) > 500 or len(answer) > 500:
        raise _refusal("NUMBER_LIMIT_EXCEEDED", "Formal whole-number fields are limited to 500 characters.")

    verdict = "NUMBER_TRUE"
    result: dict[str, Any]
    worked: list[str]
    sentence: str
    if kind in {"gcd", "lcm"}:
        a, b = _parse_pair(problem)
        if a == 0 and b == 0:
            raise _refusal("NUMBER_GCD_UNDEFINED", "gcd(0,0) is undefined; provide a non-zero input.")
        claimed = _integer(answer, name="result")
        gcd, x, y = _egcd(a, b)
        expected = gcd if kind == "gcd" else abs(a // gcd * b)
        verdict = "NUMBER_TRUE" if claimed == expected else "NUMBER_FALSE"
        result = {"a": a, "b": b, "expected": expected, "claimed": claimed, "gcd": gcd, "bezout": {"x": x, "y": y, "value": a * x + b * y}}
        worked = [f"Applied the Euclidean algorithm to {a} and {b}.", f"Found gcd({a}, {b}) = {gcd} with {a}*({x}) + {b}*({y}) = {gcd}.", f"Computed the {kind} exactly."]
        label = "gcd" if kind == "gcd" else "lcm"
        sentence = f"True — {label}({a}, {b}) = {expected}" if verdict == "NUMBER_TRUE" else f"False — {label}({a}, {b}) = {expected}, not {claimed}"
    elif kind in {"modular", "modular_inverse"}:
        match = re.fullmatch(r"\s*([+-]?\d+)\s+mod\s+([+-]?\d+)\s*", problem, re.I)
        if not match:
            raise _refusal("NUMBER_NOTATION_INVALID", "Use formal input a mod m.")
        value, modulus = _integer(match.group(1)), _integer(match.group(2), name="modulus")
        if modulus <= 0:
            raise _refusal("NUMBER_MODULUS_INVALID", "The modulus must be positive.")
        claimed = _integer(answer, name="result")
        gcd, inverse, _ = _egcd(value, modulus)
        if kind == "modular":
            expected = value % modulus
            result = {"value": value, "modulus": modulus, "expected": expected, "claimed": claimed}
            worked = [f"Reduced {value} by the positive modulus {modulus}.", f"Computed the least non-negative remainder {expected}."]
            sentence = f"True — {value} mod {modulus} = {expected}" if claimed == expected else f"False — {value} mod {modulus} = {expected}, not {claimed}"
        else:
            if gcd != 1:
                raise _refusal("NUMBER_INVERSE_UNDEFINED", f"{value} has no modular inverse modulo {modulus} because the gcd is {gcd}.")
            expected = inverse % modulus
            result = {"value": value, "modulus": modulus, "expected": expected, "claimed": claimed, "check": (value * claimed) % modulus}
            worked = [f"Used the extended Euclidean algorithm: {value}*({inverse}) + {modulus}*({_egcd(value, modulus)[2]}) = 1.", f"Reduced the inverse to {expected} modulo {modulus}."]
            fact = f"the least non-negative inverse of {value} modulo {modulus} is {expected} ({value} × {expected} ≡ 1 mod {modulus})"
            sentence = f"True — {fact}" if claimed == expected else f"False — {fact}, not {claimed}"
        verdict = "NUMBER_TRUE" if claimed == expected else "NUMBER_FALSE"
    elif kind == "congruences":
        pairs = _parse_congruences(problem)
        claimed = _integer(answer, name="solution")
        expected, modulus = _crt(pairs)
        verdict = "NUMBER_TRUE" if claimed % modulus == expected else "NUMBER_FALSE"
        result = {"congruences": [{"residue": a, "modulus": m} for a, m in pairs], "expected": expected, "modulus": modulus, "claimed": claimed}
        worked = ["Combined the two congruences with the exact Chinese remainder calculation.", f"The least non-negative solution is {expected} modulo {modulus}."]
        sentence = f"True — x ≡ {expected} (mod {modulus})" if verdict == "NUMBER_TRUE" else f"False — the solution is x ≡ {expected} (mod {modulus}), not {claimed}"
    elif kind == "divisibility":
        match = re.fullmatch(r"\s*([+-]?\d+)\s*\|\s*([+-]?\d+)\s*", problem)
        if not match:
            match = re.fullmatch(r"\s*([+-]?\d+)\s+divides\s+([+-]?\d+)\s*", problem, re.I)
        if not match:
            raise _refusal("NUMBER_NOTATION_INVALID", "Use formal divisibility input a|b.")
        divisor, value = _integer(match.group(1), name="divisor"), _integer(match.group(2), name="value")
        if divisor == 0:
            raise _refusal("NUMBER_DIVISOR_ZERO", "Zero cannot be a divisor.")
        expected = value % divisor == 0
        claimed_text = answer.strip().lower()
        if claimed_text not in {"true", "false"}:
            raise _refusal("NUMBER_BOOLEAN_INVALID", "Answer divisibility with true or false.")
        claimed = claimed_text == "true"
        verdict = "NUMBER_TRUE" if claimed == expected else "NUMBER_FALSE"
        quotient, remainder = divmod(value, divisor)
        result = {"divisor": divisor, "value": value, "expected": expected, "claimed": claimed, "quotient": quotient, "remainder": remainder}
        worked = [f"Divided {value} by {divisor} exactly.", f"The quotient is {quotient} with remainder {remainder}."]
        fact = f"{divisor} divides {value}" if expected else f"{divisor} does not divide {value}"
        equation = f"{value} = {divisor} × {quotient}"
        if remainder:
            equation += f" + {remainder}"
        else:
            equation += "; remainder 0"
        claimed_fact = f"{divisor} {'divides' if claimed else 'does not divide'} {value}"
        sentence = (
            f"True — {fact} ({equation})"
            if verdict == "NUMBER_TRUE"
            else f"False — {fact} ({equation}), not the claim that {claimed_fact}"
        )
    elif kind == "primality":
        exponent = mersenne_exponent(problem)
        if exponent is not None and exponent >= _MERSENNE_FIRST_BEYOND_TRIAL_DIVISION:
            claimed_text = answer.strip().lower()
            if claimed_text not in {"prime", "composite"}:
                raise _refusal("NUMBER_PRIMALITY_INVALID", "Answer with prime or composite.")
            evidence = mersenne_evidence(exponent)
            expected = evidence["prime"]
            verdict = "NUMBER_TRUE" if (claimed_text == "prime") == expected else "NUMBER_FALSE"
            result = {"n": f"2^{exponent}-1", "expected": "prime" if expected else "composite", "claimed": claimed_text, **{key: item for key, item in evidence.items() if key != "prime"}}
            return _result(kind, problem, answer, verdict, result, mersenne_working(exponent, evidence), mersenne_sentence(exponent, evidence, claimed_text), limits=_mersenne_limits())
        value = _integer(str((1 << exponent) - 1) if exponent is not None else problem, name="n")
        if value < 2:
            raise _refusal("NUMBER_PRIMALITY_DOMAIN", "Values below 2 are neither prime nor composite; use a whole number greater than 1.")
        expected = len(_factor(value)) == 1 and _factor(value)[0][1] == 1
        claimed_text = answer.strip().lower()
        if claimed_text not in {"prime", "composite"}:
            raise _refusal("NUMBER_PRIMALITY_INVALID", "Answer with prime or composite.")
        claimed = claimed_text == "prime"
        verdict = "NUMBER_TRUE" if claimed == expected else "NUMBER_FALSE"
        factors = _factor(value)
        result = {"n": value, "expected": "prime" if expected else "composite", "claimed": claimed_text, "factors": _factor_text(factors)}
        worked = [f"Factored {value} by exact trial division up to its square root.", f"The factorization is {_factor_text(factors)}."]
        sentence = f"True — {value} is {'prime' if expected else 'composite'}" if verdict == "NUMBER_TRUE" else f"False — {value} is {'prime' if expected else 'composite'}, not {claimed_text}"
    elif kind == "integer_factorization":
        value = _integer(problem, name="n")
        if value < 1:
            raise _refusal("NUMBER_FACTOR_INVALID", "Factorization accepts positive integers.")
        expected_factors = _factor(value)
        expected = _factor_text(expected_factors)
        claimed_factors = _parse_factor_text(answer)
        claimed_product = math.prod(prime ** exponent for prime, exponent in claimed_factors)
        valid_primes = all(len(_factor(prime)) == 1 and _factor(prime)[0] == (prime, 1) for prime, _ in claimed_factors)
        verdict = "NUMBER_TRUE" if valid_primes and claimed_product == value and claimed_factors == expected_factors else "NUMBER_FALSE"
        result = {"n": value, "expected": expected, "claimed": _factor_text(claimed_factors), "product": claimed_product, "valid_primes": valid_primes}
        worked = [f"Divided {value} by exact prime factors.", f"Multiplied the claimed factors back to {claimed_product}.", f"Canonical prime factorization is {expected}."]
        sentence = f"True — {value} = {expected}" if verdict == "NUMBER_TRUE" else f"False — the prime factorization of {value} is {expected}, not {_factor_text(claimed_factors)}"
    elif kind == "base_conversion":
        written_value, source_base, target_base = _parse_base(problem)
        value = _parse_digits(written_value, source_base)
        expected = _digits(value, target_base)
        claimed = answer.strip().upper()
        verdict = "NUMBER_TRUE" if claimed == expected else "NUMBER_FALSE"
        result = {"written_value": written_value, "value": value, "from_base": source_base, "to_base": target_base, "expected": expected, "claimed": claimed}
        worked = [f"Read {written_value} as the exact base-{source_base} integer {value}.", f"Repeatedly divided by base {target_base} and read the remainders as {expected}."]
        sentence = f"True — {written_value} in base {source_base} is {expected} in base {target_base}" if verdict == "NUMBER_TRUE" else f"False — {written_value} in base {source_base} is {expected} in base {target_base}, not {claimed}"
    elif kind in {"factorial", "choose", "permutations"}:
        if kind == "factorial":
            n = _integer(problem, name="n")
            if n < 0 or n > 100:
                raise _refusal("NUMBER_LIMIT_EXCEEDED", "Factorial n must be between 0 and 100.")
            expected = math.factorial(n)
            label = f"{n}!"
        else:
            n, k = _parse_nk(problem)
            if n < 0 or k < 0 or k > n or n > 100:
                raise _refusal("NUMBER_COUNT_INVALID", "Use 0 <= k <= n <= 100.")
            expected = math.comb(n, k) if kind == "choose" else math.perm(n, k)
            label = f"C({n},{k})" if kind == "choose" else f"P({n},{k})"
        claimed = _integer(answer, name="result", maximum=10**200)
        verdict = "NUMBER_TRUE" if claimed == expected else "NUMBER_FALSE"
        result = {"expected": expected, "claimed": claimed, "n": n, **({"k": k} if kind != "factorial" else {})}
        worked = [f"Applied the exact {kind} recurrence to the bounded integer input.", f"Computed {label} = {expected}."]
        sentence = f"True — {label} = {expected}" if verdict == "NUMBER_TRUE" else f"False — {label} = {expected}, not {claimed}"
    elif kind == "sequence_sum":
        sequence_type, fields = _parse_sequence(problem)
        terms = int(fields.get("terms", -1))
        if terms < 0:
            raise _refusal("NUMBER_SEQUENCE_INVALID", "A finite sequence sum needs terms.")
        first = fields["first"]
        if sequence_type == "arithmetic":
            difference = fields["difference"]
            expected = terms * (2 * first + (terms - 1) * difference) / 2
        else:
            ratio = fields["ratio"]
            expected = first * ((ratio ** terms) - 1) / (ratio - 1) if ratio != 1 else first * terms
        claimed = Fraction(answer.strip())
        verdict = "NUMBER_TRUE" if claimed == expected else "NUMBER_FALSE"
        result = {"sequence_type": sequence_type, "expected": _fraction_text(expected), "claimed": _fraction_text(claimed), "terms": terms}
        worked = [f"Generated the first {terms} terms of the exact {sequence_type} sequence.", f"Summed them directly and obtained {_fraction_text(expected)}."]
        sentence = f"True — the first {terms} terms sum to {_fraction_text(expected)}" if verdict == "NUMBER_TRUE" else f"False — the first {terms} terms sum to {_fraction_text(expected)}, not {_fraction_text(claimed)}"
    elif kind == "sequence_term":
        sequence_type, fields = _parse_sequence(problem)
        if "index" not in fields:
            raise _refusal("NUMBER_SEQUENCE_INVALID", "A sequence term needs a zero-based index.")
        index = int(fields["index"])
        first = fields["first"]
        expected = first + index * fields["difference"] if sequence_type == "arithmetic" else first * fields["ratio"] ** index
        claimed = Fraction(answer.strip())
        verdict = "NUMBER_TRUE" if claimed == expected else "NUMBER_FALSE"
        result = {"sequence_type": sequence_type, "index": index, "expected": _fraction_text(expected), "claimed": _fraction_text(claimed)}
        worked = [f"Used the exact {sequence_type} nth-term rule at zero-based index {index}.", f"Computed the term as {_fraction_text(expected)}."]
        sentence = f"True — the term at index {index} (indexing starts at 0) is {_fraction_text(expected)}" if verdict == "NUMBER_TRUE" else f"False — the term at index {index} (indexing starts at 0) is {_fraction_text(expected)}, not {_fraction_text(claimed)}"
    else:  # pragma: no cover - KINDS is exhaustive
        raise _refusal("NUMBER_KIND_UNSUPPORTED", "This whole-number kind is not enabled.")
    return _result(kind, problem, answer, verdict, result, worked, sentence)


def replay(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise _refusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA}.")
    try:
        expected = check_number_theory(packet["kind"], packet["problem"], packet["answer"])["data"]["receipt"]
    except KeyError as exc:
        raise _refusal("NUMBER_RECEIPT_INVALID", "The number-theory receipt is missing a required field.") from exc
    if json.dumps(packet, ensure_ascii=True, sort_keys=True, separators=(",", ":")) != json.dumps(expected, ensure_ascii=True, sort_keys=True, separators=(",", ":")):
        raise _refusal("NUMBER_RECEIPT_MISMATCH", "The saved whole-number receipt differs from exact recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": "https://darthceltic.github.io/mathcase/visitor/", "scope": SCOPE}, sources=[SOURCE])
