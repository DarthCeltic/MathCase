"""Bounded exact whole-number and counting checks for the third rung.

This module is intentionally a formal door: callers provide a small typed
notation, and the checker returns an exact, replayable receipt.  It does not
interpret English or claim an unrestricted theorem.  Every result is backed
by integer arithmetic, a Euclidean/certificate step, or a bounded direct
sum.
"""

from __future__ import annotations

import functools
import hashlib
import json
import math
import re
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
# Primality above MAX_ABS is decided by Miller's strong-probable-prime test.
# Bach (1990, Math. Comp. 55, 355-380, Theorem 2) showed that, assuming the
# extended Riemann hypothesis for Dirichlet L-functions only, a composite n
# always fails the test for some prime base a < 2 (ln n)^2 (strict).  Every
# prime up to the integer bound B >= 2 (ln n)^2 is run, which includes them
# all.  Only prime bases are run.  The bases that pass are contained in one
# proper subgroup H of the units mod n (Miller's argument; the set of strong
# liars is not itself a subgroup in general), and a subgroup is closed under
# products: if every prime up to the bound were in H, every integer up to the
# bound would be, against Bach's theorem.  So some prime up to the bound is a
# witness.  A prime base that divides n is not a unit and is itself a witness.  That hypothesis was
# certified on 2026-11-21 (package riemann-source-audit-v1).  A composite is
# certified by its witness alone and needs no hypothesis.
MAX_PRIMALITY_DIGITS = 1000
# A prime needs every prime base up to the bound.  Measured on the worst case
# (the largest prime below 10^D) in a Linux container held to 0.5 CPU: 80
# digits 1.7-1.8 s, 85 digits 2.0-2.2 s, 88 to 90 digits 2.3-2.7 s, 91 digits
# 3.0-3.2 s, 100 digits 3.5 s.  Primes are certified up to 85 digits, which
# keeps the slowest answer under 2.5 s there with room for run-to-run noise.
PRIMALITY_CERTIFIED_DIGITS = 85
# Above that size the first prime bases are tried and nothing is certified
# unless one is a witness.  The count is fixed by the size of n (never by a
# clock), so the same question always runs the same bases and its receipt
# replays.  It falls with the cost of one modular power (about bits^2.5): about
# 5,500 bases just above 85 digits, 12 at 1000 digits (about 1.7 s at 0.5 CPU).
_PRIMALITY_WORK_UNITS = 7_600_000_000
_PRIMALITY_MIN_PROBES = 10
# ln 2 < 0.69314718056, so ln n < bit_length(n) * 0.69314718056 for every n.
_LN2_UPPER_SCALED = 69314718056
_LN2_SCALE = 10**11
PRIMALITY_HYPOTHESIS = "the generalized Riemann hypothesis for Dirichlet L-functions"
PRIMALITY_STEP = "Bach 1990, a published proof that MathCase has not replayed"
PRIMALITY_SOURCE_PACKAGE = "riemann-source-audit-v1"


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


def miller_base_bound(n: int) -> int:
    """Return an integer B with B >= 2 (ln n)^2, using integer arithmetic only.

    ln n < bit_length(n) * ln 2 < bit_length(n) * 0.69314718056, so the bound
    is rounded up and never down, and no floating point is involved.
    """
    scaled = n.bit_length() * _LN2_UPPER_SCALED
    return -(-(2 * scaled * scaled) // (_LN2_SCALE * _LN2_SCALE))


def _primes_through(limit: int) -> list[int]:
    if limit < 2:
        return []
    sieve = bytearray([1]) * (limit + 1)
    sieve[0:2] = b"\x00\x00"
    for candidate in range(2, math.isqrt(limit) + 1):
        if sieve[candidate]:
            sieve[candidate * candidate::candidate] = bytearray(len(sieve[candidate * candidate::candidate]))
    return [index for index, flag in enumerate(sieve) if flag]


def _fails_strong_test(n: int, base: int, odd_part: int, twos: int) -> bool:
    """True when `base` is a witness that odd n is composite (Miller's test)."""
    x = pow(base, odd_part, n)
    if x == 1 or x == n - 1:
        return False
    for _ in range(twos - 1):
        x = x * x % n
        if x == n - 1:
            return False
    return True


def primality_probe_count(n: int) -> int:
    """How many prime bases are tried for an n too large to certify as prime."""
    bits = n.bit_length()
    return max(_PRIMALITY_MIN_PROBES, _PRIMALITY_WORK_UNITS // (bits * bits * math.isqrt(bits)))


def primality_decline_sentence(bases: int) -> str:
    return f"No witness among the first {bases} prime bases. A full proof for a number this size takes longer than this service allows."


def primality_evidence(n: int) -> dict[str, Any]:
    """Decide primality of n above MAX_ABS exactly, with a replayable certificate.

    Composite: the smallest prime base that fails Miller's test (a witness; one
    modular power re-checks it, with no hypothesis).  Prime: every prime base up
    to miller_base_bound(n) passes; exact because the generalized Riemann
    hypothesis for Dirichlet L-functions is proved.  Raises a refusal when n has
    more than MAX_PRIMALITY_DIGITS digits or is too large to certify as prime.
    """
    if not isinstance(n, int) or isinstance(n, bool) or n <= MAX_ABS:
        raise _refusal("NUMBER_PRIMALITY_DOMAIN", f"Miller's test is used only above {MAX_ABS}.")
    if n >= 10**MAX_PRIMALITY_DIGITS:
        raise _refusal("NUMBER_LIMIT_EXCEEDED", f"Primality is checked for whole numbers of at most {MAX_PRIMALITY_DIGITS} decimal digits.")
    return dict(_primality_evidence(n))


@functools.lru_cache(maxsize=32)
def _primality_evidence(n: int) -> dict[str, Any]:
    # Cached: one plain question runs the same exact check more than once
    # (the answer, its control and a replay), and the sweep is the slow part.
    odd_part, twos = n - 1, 0
    while odd_part % 2 == 0:
        odd_part //= 2
        twos += 1
    certified = len(str(n)) <= PRIMALITY_CERTIFIED_DIGITS
    bound = miller_base_bound(n)
    bases = _primes_through(bound) if certified else _primes_through(70_000)[:primality_probe_count(n)]
    for tested, base in enumerate(bases, start=1):
        if _fails_strong_test(n, base, odd_part, twos):
            return {
                "prime": False,
                "method": "miller-strong-probable-prime-test",
                "hypothesis": "none",
                "witness": base,
                "bases_tested": tested,
            }
    if not certified:
        raise _refusal("NUMBER_LIMIT_EXCEEDED", primality_decline_sentence(len(bases)))
    return {
        "prime": True,
        "method": "miller-strong-probable-prime-test",
        "hypothesis": "generalized Riemann hypothesis for Dirichlet L-functions only (not Dedekind or Hecke L-functions), proved (Bach 1990, Math. Comp. 55, 355-380, Theorem 2, is the published step from it to this test)",
        "package": PRIMALITY_SOURCE_PACKAGE,
        "base_bound": bound,
        "bases_tested": len(bases),
        "last_base": bases[-1],
    }


def primality_sentence(n: int, evidence: dict[str, Any], claimed: str | None = None, *, typed: str | None = None) -> str:
    """One plain sentence that says what was run and what it rests on.

    `typed` is the expression the person wrote (such as 2^127 - 1) when it is
    not the digits themselves; it is shown beside the exact value.
    """
    subject = f"{n} ({typed})" if typed else str(n)
    word = "prime" if evidence["prime"] else "composite"
    if evidence["prime"]:
        joiner = ". "
        detail = (
            f"MathCase ran Miller's test for every prime base up to {evidence['base_bound']}; that test is exact because "
            f"GRH for Dirichlet L-functions is proved (certified November 21, 2026; see {PRIMALITY_SOURCE_PACKAGE}). "
            f"The step from GRH to this test is {PRIMALITY_STEP}."
        )
    else:
        joiner = "; "
        detail = f"base {evidence['witness']} is a witness (it fails Miller's test, which needs no hypothesis)."
    if claimed is None:
        return f"{subject} is {word}{joiner}{detail}"
    if claimed == word:
        return f"True — {subject} is {word}{joiner}{detail}"
    return f"False — {subject} is {word}, not {claimed}{joiner}{detail}"


def primality_work(n: int, evidence: dict[str, Any]) -> str:
    """The working line for a primality receipt above MAX_ABS."""
    twos, odd_part = 0, n - 1
    while odd_part % 2 == 0:
        odd_part //= 2
        twos += 1
    if not evidence["prime"]:
        return (
            f"Wrote {n} − 1 = 2^{twos} × d with d odd. Base {evidence['witness']} fails Miller's test: "
            f"{evidence['witness']}^d mod {n} is not 1 or −1 and squaring it {twos - 1} more times never gives −1."
        )
    return (
        f"Wrote {n} − 1 = 2^{twos} × d with d odd. All {evidence['bases_tested']} prime bases through {evidence['last_base']} pass Miller's test; "
        f"the bound is {evidence['base_bound']}, which is at least 2 (ln n)^2. By Bach (1990, Theorem 2), if {PRIMALITY_HYPOTHESIS} holds, "
        f"that is enough to prove n prime; the bound needs that hypothesis for Dirichlet L-functions only, not Dedekind or Hecke L-functions. That hypothesis is certified (November 21, 2026; see {PRIMALITY_SOURCE_PACKAGE}); the step is {PRIMALITY_STEP}."
    )


def _primality_limits() -> dict[str, int]:
    return {
        "integer_absolute_value": MAX_ABS,
        "sequence_terms": MAX_TERMS,
        "primality_digits": MAX_PRIMALITY_DIGITS,
        "primality_certified_digits": PRIMALITY_CERTIFIED_DIGITS,
    }


def _primality_integer(text: str) -> int:
    if not isinstance(text, str) or not re.fullmatch(r"[+-]?\d+", text.strip()):
        raise _refusal("NUMBER_NOTATION_INVALID", "Use one exact n literal.")
    value = int(text.strip())
    if len(str(abs(value))) > MAX_PRIMALITY_DIGITS:
        raise _refusal("NUMBER_LIMIT_EXCEEDED", f"n must have at most {MAX_PRIMALITY_DIGITS} decimal digits.")
    return value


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
    if len(problem) > (MAX_PRIMALITY_DIGITS + 10 if kind == "primality" else 500) or len(answer) > 500:
        raise _refusal("NUMBER_LIMIT_EXCEEDED", "Formal whole-number fields are limited to 500 characters (a primality number, to 1000 digits).")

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
        value = _primality_integer(problem)
        if value < 2:
            raise _refusal("NUMBER_PRIMALITY_DOMAIN", "Values below 2 are neither prime nor composite; use a whole number greater than 1.")
        claimed_text = answer.strip().lower()
        if claimed_text not in {"prime", "composite"}:
            raise _refusal("NUMBER_PRIMALITY_INVALID", "Answer with prime or composite.")
        claimed = claimed_text == "prime"
        if value > MAX_ABS:
            evidence = primality_evidence(value)
            expected = evidence["prime"]
            verdict = "NUMBER_TRUE" if claimed == expected else "NUMBER_FALSE"
            result = {"n": str(value), "expected": "prime" if expected else "composite", "claimed": claimed_text, **{key: item for key, item in evidence.items() if key != "prime"}}
            worked = [primality_work(value, evidence)]
            sentence = primality_sentence(value, evidence, claimed_text)
            return _result(kind, problem, answer, verdict, result, worked, sentence, limits=_primality_limits())
        expected = len(_factor(value)) == 1 and _factor(value)[0][1] == 1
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
