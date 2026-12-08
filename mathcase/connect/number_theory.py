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
# SCOPE is part of every receipt's hashed core, so its words never change: a
# receipt saved before a new kind existed must still replay byte for byte.
KINDS = {
    "gcd", "lcm", "modular", "modular_inverse", "congruences", "divisibility",
    "primality", "integer_factorization", "base_conversion", "factorial",
    "choose", "permutations", "sequence_sum", "sequence_term", "prime_count",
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


# --- How many primes are there up to x? -------------------------------------
#
# Up to PRIME_COUNT_EXACT_LIMIT the count is exact (a sieve).  Above it the
# answer is a range that is guaranteed, not a count:
#
#   Schoenfeld, Math. Comp. 30 (1976), 337-360, Corollary 1 (eq. 6.18): if the
#   Riemann hypothesis is true, |pi(x) - li(x)| < sqrt(x) * ln(x) / (8 * pi) for
#   every x above 2657 (the scan reads 2,657 < x; the bound is used only for
#   x > 2657, which holds whether the printed sign is < or <=), where li(x) is
#   the principal-value integral of dt / ln t from 0 to x, as in Rosser and
#   Schoenfeld (1962), not Li(x) = li(x) - li(2).
#
# The Riemann hypothesis is proved (certified November 21, 2026; see
# riemann-source-audit-v1), so the bound holds for every such x.  li(x) is
# computed from its convergent series
#
#   li(x) = gamma + ln(ln x) + sum over k >= 1 of (ln x)^k / (k * k!)
#
# in integer fixed-point arithmetic.  Every quantity is an interval with
# integer ends, rounded outward at each step; no floating-point number is used.
# The Euler constant and pi enter as 100-decimal enclosures from OEIS A001620
# and A000796 (the tests recompute both independently).

MAX_PRIME_COUNT_DIGITS = 1000
PRIME_COUNT_EXACT_LIMIT = 10**7
PRIME_COUNT_THEOREM_FROM = 2658  # the bound is stated for x above 2657
_PRIME_COUNT_GUARD_BITS = 96
_PRIME_COUNT_DECIMALS = 10
_CONSTANT_SCALE = 10**100
_PI_SCALED = 31415926535897932384626433832795028841971693993751058209749445923078164062862089986280348253421170679
_EULER_SCALED = 5772156649015328606065120900824024310421593359399235988057672348848677267776646709369470632917467495
_PRIME_COUNT_LEDGER = {
    "source": "L. Schoenfeld, Math. Comp. 30 (1976), 337-360, Corollary 1 (eq. 6.18)",
    "statement": "If the Riemann hypothesis is true, |pi(x) - li(x)| < sqrt(x) * ln(x) / (8 * pi) for every x > 2657, "
    "where li(x) is the principal-value integral of dt / ln t from 0 to x.",
    "needs": "the Riemann hypothesis, proved (certified November 21, 2026; comparator leanprover-community/riemann-hypothesis@0df13c60, pinned in riemann-source-audit-v1)",
    "constants": "pi and the Euler constant to 100 decimals, from OEIS A000796 and A001620, as enclosures",
}


def _ceil_div(numerator: int, denominator: int) -> int:
    return -((-numerator) // denominator)


def _atanh_interval(numerator: int, denominator: int, bits: int) -> tuple[int, int]:
    """Enclose atanh(numerator/denominator) * 2**bits, for 0 <= numerator/denominator <= 1/3."""
    one = 1 << bits
    z_low, z_high = (numerator << bits) // denominator, _ceil_div(numerator << bits, denominator)
    z2_low, z2_high = (z_low * z_low) >> bits, _ceil_div(z_high * z_high, one)
    power_low, power_high = z_low, z_high
    total_low = total_high = 0
    for j in range(bits // 3 + 8):  # z^2 <= 1/9, so each term is at least 3.1 bits smaller
        divisor = 2 * j + 1
        total_low += power_low // divisor
        total_high += _ceil_div(power_high, divisor)
        power_low = (power_low * z2_low) >> bits
        power_high = _ceil_div(power_high * z2_high, one)
    return total_low, total_high + 1


_LN2_CACHE: dict[int, tuple[int, int]] = {}


def _ln2_interval(bits: int) -> tuple[int, int]:
    """ln 2 = 2 atanh(1/3), enclosed and scaled by 2**bits."""
    if bits not in _LN2_CACHE:
        low, high = _atanh_interval(1, 3, bits)
        _LN2_CACHE[bits] = (2 * low, 2 * high)
    return _LN2_CACHE[bits]


def _ln_integer_interval(n: int, bits: int) -> tuple[int, int]:
    """Enclose ln(n) * 2**bits for a whole number n >= 1."""
    guard = 16
    work = bits + guard
    exponent = n.bit_length() - 1
    ln2_low, ln2_high = _ln2_interval(work)
    atanh_low, atanh_high = _atanh_interval(n - (1 << exponent), n + (1 << exponent), work)
    low = exponent * ln2_low + 2 * atanh_low
    high = exponent * ln2_high + 2 * atanh_high
    return low >> guard, _ceil_div(high, 1 << guard)


def _li_series_interval(t_low: int, t_high: int, bits: int) -> tuple[int, int]:
    """Enclose the sum of t^k / (k * k!) for k >= 1, with t scaled by 2**bits.

    Every term grows with t, so the lower end uses t_low rounded down and the
    upper end t_high rounded up.  Past k = 2t the terms at least halve, so
    what is left after the last term added is at most that last term.
    """
    one = 1 << bits
    target = one >> 24  # stop once a term is below 2^-24
    floor_k = 2 * _ceil_div(t_high, one) + 2
    term_low = t_low
    term_high = t_high
    total_low = total_high = 0
    k = 1
    while True:
        total_low += term_low // k
        last_high = _ceil_div(term_high, k)
        total_high += last_high
        if k >= floor_k and last_high <= target:
            return total_low, total_high + last_high
        k += 1
        term_low = ((term_low * t_low) >> bits) // k
        term_high = _ceil_div(_ceil_div(term_high * t_high, one), k)


def _fixed_text(scaled: int, bits: int, places: int, *, up: bool) -> str:
    """Write scaled / 2**bits as a decimal with `places` decimals, rounded up or down."""
    unit = 10**places
    value = scaled * unit
    number = _ceil_div(value, 1 << bits) if up else value >> bits
    return f"{number // unit}.{number % unit:0{places}d}"


def _decimal_to_integer_ratio(text: str) -> tuple[int, int]:
    whole, _, fraction = text.partition(".")
    return int(whole + fraction), 10 ** len(fraction)


def prime_count_exact(x: int) -> int:
    """Number of primes p <= x, by a sieve of the odd numbers."""
    if x < 2:
        return 0
    size = (x - 1) // 2  # the odd numbers 3, 5, ..., up to x
    sieve = bytearray(b"\x01") * size
    for index in range(size):
        prime = 2 * index + 3
        square_index = (prime * prime - 3) // 2
        if square_index >= size:
            break
        if sieve[index]:
            sieve[square_index::prime] = bytes(len(range(square_index, size, prime)))
    return 1 + sum(sieve)


def prime_count_enclosure(x: int) -> dict[str, Any]:
    """Lower and upper bounds for the number of primes up to x, from Schoenfeld's Corollary 1."""
    if x < PRIME_COUNT_THEOREM_FROM:
        raise _refusal("NUMBER_PRIME_COUNT_DOMAIN", f"The bound is stated for x of at least {PRIME_COUNT_THEOREM_FROM}.")
    bits = x.bit_length() + _PRIME_COUNT_GUARD_BITS
    one = 1 << bits
    t_low, t_high = _ln_integer_interval(x, bits)  # ln x
    ln_t_low = _ln_integer_interval(t_low, bits)[0] - bits * _ln2_interval(bits)[1]
    ln_t_high = _ln_integer_interval(t_high, bits)[1] - bits * _ln2_interval(bits)[0]
    series_low, series_high = _li_series_interval(t_low, t_high, bits)
    euler_low = (_EULER_SCALED << bits) // _CONSTANT_SCALE
    euler_high = _ceil_div((_EULER_SCALED + 1) << bits, _CONSTANT_SCALE)
    li_low = euler_low + ln_t_low + series_low
    li_high = euler_high + ln_t_high + series_high
    # E = sqrt(x) * ln(x) / (8 * pi), rounded up
    pi_low = (_PI_SCALED << bits) // _CONSTANT_SCALE
    root_high = math.isqrt(x << (2 * bits)) + 1
    error_high = _ceil_div(root_high * t_high, 8 * pi_low)
    places = _PRIME_COUNT_DECIMALS
    li_low_text = _fixed_text(li_low, bits, places, up=False)
    li_high_text = _fixed_text(li_high, bits, places, up=True)
    error_text = _fixed_text(error_high, bits, places, up=True)
    # The ledger row is applied to the printed decimals, so the receipt can be rechecked by hand.
    low_num, unit = _decimal_to_integer_ratio(li_low_text)
    high_num, _ = _decimal_to_integer_ratio(li_high_text)
    error_num, _ = _decimal_to_integer_ratio(error_text)
    lower = _ceil_div(low_num - error_num, unit)
    upper = (high_num + error_num) // unit
    lower_text, upper_text = str(lower), str(upper)
    shared = 0
    if len(lower_text) == len(upper_text):
        while shared < len(lower_text) and lower_text[shared] == upper_text[shared]:
            shared += 1
    return {
        "x": str(x),
        "exact": False,
        "lower": lower_text,
        "upper": upper_text,
        "certain_digits": shared,
        "certain_prefix": lower_text[:shared],
        "digits": len(lower_text) if len(lower_text) == len(upper_text) else None,
        "li_low": li_low_text,
        "li_high": li_high_text,
        "error_bound": error_text,
        "decimals": places,
        "working_bits": bits,
        "ledger": _PRIME_COUNT_LEDGER,
    }


def prime_count_evidence(x: int) -> dict[str, Any]:
    """The exact count up to the exact limit, and the guaranteed range above it."""
    if not isinstance(x, int) or isinstance(x, bool):
        raise _refusal("NUMBER_NOTATION_INVALID", "Use a whole number.")
    if x < 1:
        raise _refusal("NUMBER_PRIME_COUNT_DOMAIN", "Primes are whole numbers greater than 1, so count up to a number of at least 2.")
    if x > 10**MAX_PRIME_COUNT_DIGITS:
        raise _refusal("NUMBER_LIMIT_EXCEEDED", f"x must be at most 10^{MAX_PRIME_COUNT_DIGITS}.")
    if x <= PRIME_COUNT_EXACT_LIMIT:
        return {"x": str(x), "exact": True, "count": prime_count_exact(x), "method": "sieve of Eratosthenes over the odd numbers up to x"}
    return prime_count_enclosure(x)


def _parse_count_limit(text: str) -> int:
    """Read x as digits or as base^exponent, without computing a power that is too large."""
    compact = re.sub(r"\s+", "", text) if isinstance(text, str) else ""
    match = re.fullmatch(r"(\d{1,1100})(?:(?:\^|\*\*)(\d{1,12}))?", compact)
    if not match:
        raise _refusal("NUMBER_NOTATION_INVALID", "Use a whole number such as 1000000 or a power such as 10^100.")
    base = int(match.group(1))
    if match.group(2) is None:
        return base
    exponent = int(match.group(2))
    if base >= 2 and exponent * (base.bit_length() - 1) > 3400:
        raise _refusal("NUMBER_LIMIT_EXCEEDED", f"x must be at most 10^{MAX_PRIME_COUNT_DIGITS}.")
    return base**exponent


def _count_number_text(x: int) -> str:
    """10^k for an exact power of ten of at least a million, otherwise the digits."""
    text = str(x)
    if x >= 10**6 and text[0] == "1" and set(text[1:]) == {"0"}:
        return f"10^{len(text) - 1}"
    return text


def prime_count_sentence(evidence: dict[str, Any], *, shown: str | None = None, inclusive: bool = True) -> str:
    """The plain sentence for a prime-count result.

    `shown` is the number as the person wrote it, and `inclusive` says whether
    the question counted that number too (up to) or stopped before it (below).
    """
    x = int(evidence["x"])
    label = shown if shown is not None else _count_number_text(x)
    where = f"up to {label}" if inclusive else f"below {label}"
    if evidence["exact"]:
        count = evidence["count"]
        return f"There {'is' if count == 1 else 'are'} {count} {'prime' if count == 1 else 'primes'} {where}."
    prefix = evidence["certain_prefix"]
    digits = evidence["certain_digits"]
    sentence = f"The number of primes {where} is between {evidence['lower']} and {evidence['upper']}. "
    if digits:
        sentence += f"The first {digits} digits are certain: {prefix}. "
    else:
        sentence += "No leading digit is certain. "
    sentence += (
        "MathCase did not count them. It computed li(x) and used Schoenfeld's 1976 bound, which holds for every x "
        "above 2657 because the Riemann hypothesis is proved (certified November 21, 2026; see riemann-source-audit-v1). "
        "The step from the Riemann hypothesis to that bound is Schoenfeld's published proof, which MathCase has not replayed."
    )
    return sentence


def _abbreviated(text: str, keep: int = 24) -> str:
    return text if len(text) <= 60 else f"{text[:keep]}…{text[-keep:]} ({len(text)} characters)"


def prime_count_working(evidence: dict[str, Any], *, shown: str | None = None) -> list[str]:
    """The working lines for a prime-count result; long numbers are shortened here and kept whole in the receipt."""
    x = int(evidence["x"])
    label = shown if shown is not None else _count_number_text(x)
    if evidence["exact"]:
        return [f"Sieved the odd numbers up to {label} and counted the primes found, plus 2: {evidence['count']}."]
    return [
        "li(x) = γ + ln(ln x) + the sum of (ln x)^k / (k · k!) was computed with exact integer interval arithmetic, rounded outward at every step: "
        f"between {_abbreviated(evidence['li_low'])} and {_abbreviated(evidence['li_high'])}.",
        f"Schoenfeld's 1976 bound keeps the count within √x · ln x / (8π) of li(x), at most {_abbreviated(evidence['error_bound'])}.",
        f"So the count is at least {_abbreviated(evidence['lower'])} and at most {_abbreviated(evidence['upper'])}; "
        f"the first {evidence['certain_digits']} digits agree.",
    ]


def _result(kind: str, problem: str, answer: str, verdict: str, result: dict[str, Any], worked: list[str], sentence: str) -> dict[str, Any]:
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
        "limits": {"integer_absolute_value": MAX_ABS, "sequence_terms": MAX_TERMS},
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
    field_limit = 1100 if kind == "prime_count" else 500  # a count up to 10^1000 has 1,000 digits
    if len(problem) > field_limit or len(answer) > field_limit:
        raise _refusal("NUMBER_LIMIT_EXCEEDED", f"Formal whole-number fields are limited to {field_limit} characters.")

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
        value = _integer(problem, name="n")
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
    elif kind == "prime_count":
        x = _parse_count_limit(problem)
        if x < 2:
            raise _refusal("NUMBER_PRIME_COUNT_DOMAIN", "Primes are whole numbers greater than 1, so count up to a number of at least 2.")
        claimed_text = answer.strip()
        if not re.fullmatch(r"[0-9]{1,1100}", claimed_text):
            raise _refusal("NUMBER_NOTATION_INVALID", "Answer with the claimed number of primes, written in digits.")
        claimed = int(claimed_text)
        evidence = prime_count_evidence(x)
        label = _count_number_text(x)
        if evidence["exact"]:
            expected = evidence["count"]
            verdict = "NUMBER_TRUE" if claimed == expected else "NUMBER_FALSE"
            worked = prime_count_working(evidence, shown=label)
            sentence = f"True — there are {expected} primes up to {label}" if verdict == "NUMBER_TRUE" else f"False — there are {expected} primes up to {label}, not {claimed}"
        else:
            lower, upper = int(evidence["lower"]), int(evidence["upper"])
            if lower <= claimed <= upper:
                raise _refusal(
                    "NUMBER_PRIME_COUNT_UNDECIDED",
                    f"{claimed} lies inside the guaranteed range {lower} to {upper} for the primes up to {label}. "
                    f"Above {PRIME_COUNT_EXACT_LIMIT} MathCase can narrow the count to a range but cannot confirm one exact number.",
                )
            verdict = "NUMBER_FALSE"
            worked = prime_count_working(evidence, shown=label)
            sentence = f"False — the number of primes up to {label} is between {lower} and {upper}, and {claimed} is outside that range"
        result = {**evidence, "claimed": claimed_text}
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
