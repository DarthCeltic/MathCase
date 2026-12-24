"""Bounded exact whole-number and counting checks for the third rung.

This module is intentionally a formal door: callers provide a small typed
notation, and the checker returns an exact, replayable receipt.  It does not
interpret English or claim an unrestricted theorem.  Every result is backed
by integer arithmetic, a Euclidean/certificate step, or a bounded direct
sum.
"""

from __future__ import annotations

import contextlib
import contextvars
import functools
import hashlib
import json
import math
import re
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN, Context, Decimal, localcontext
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
    "choose", "permutations", "sequence_sum", "sequence_term", "robin", "idoneal", "prime_count",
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
# witness.  A prime base that divides n is not a unit and is itself a witness.  That hypothesis is
# not checked here; package riemann-source-audit-v1 records no proof of it.  A composite is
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

# What an answer rests on: exactly one of these, written into the receipt's
# evidence and into the answer sentence.
REST_EXACT = "exact computation"
REST_THEOREM = "proved theorem"
REST_RIEMANN = "Riemann hypothesis, proof reported by others"
REST_GRH = "generalized Riemann hypothesis, proof reported by others"
REST_ASSUMPTION = "stated assumption"
RESTS_ON = (REST_EXACT, REST_THEOREM, REST_RIEMANN, REST_GRH, REST_ASSUMPTION)
# Receipts saved before the field existed must still replay byte for byte, so a
# replay of one recomputes its evidence in the old form (no "rests_on").
_LEGACY_EVIDENCE: contextvars.ContextVar[bool] = contextvars.ContextVar("mathcase_legacy_evidence", default=False)


@contextlib.contextmanager
def legacy_evidence(active: bool = True):
    token = _LEGACY_EVIDENCE.set(bool(active))
    try:
        yield
    finally:
        _LEGACY_EVIDENCE.reset(token)


# Receipts saved before the three stored texts below named who reports the proof
# must also replay byte for byte.  A replay regenerates the earlier text only when
# the saved text equals it exactly; every new receipt gets the attributed text.
EARLIER_REST_RIEMANN = "certified Riemann proof"
# The values that mean "a result someone else reports or proved"; a value in neither
# these, REST_EXACT nor REST_ASSUMPTION gets the cautious wording.
_CITED_RESTS = (REST_THEOREM, REST_RIEMANN, REST_GRH, EARLIER_REST_RIEMANN)
_CAVEATS = {
    "exact": "",
    "cited": ", resting on a cited result named in the answer. MathCase did not check that result itself",
    "assumed": ", resting on the assumption stated in the answer. MathCase did not check that assumption itself",
    "unknown": ", resting on something this version does not recognise. MathCase did not check that",
}
# The generalized hypothesis is not a result anyone here can cite: the source audit reports no proof of it.
_GENERALIZED_CAVEAT = (
    ", resting on the generalized Riemann hypothesis for Dirichlet L-functions. MathCase did not check that hypothesis"
)
# An idoneal verdict rests on this equivalence; its receipt has no rests_on field.
_IDONEAL_CAVEAT = (
    ", resting on a cited result (Kani 2011, Remark 35(b): n is idoneal exactly when it is not ab + bc + ca "
    "with 0 < a < b < c). MathCase did not check that result itself"
)


def _rests_record(receipt: object) -> tuple[object, dict | None]:
    """The stored "rests_on" value, or the part of an older receipt that shows its answer was not unconditional."""
    for key in ("evidence", "result"):
        part = receipt.get(key) if isinstance(receipt, dict) else None
        if not isinstance(part, dict):
            continue
        rests = part.get("rests_on")
        # Saved before the field existed: a named hypothesis or a range is not unconditional.
        if rests is not None or part.get("hypothesis") not in (None, "none") or part.get("exact") is False:
            return rests, part
    return None, None


def stored_rests_on(receipt: object) -> object:
    return _rests_record(receipt)[0]


def _recorded_basis(part: dict) -> str | None:
    """The basis an older receipt records about itself, when its own fields name one."""
    ledger = part.get("ledger")
    if isinstance(ledger, dict) and str(ledger.get("needs")).startswith("the Riemann hypothesis"):
        return "the receipt records that its bound needs the Riemann hypothesis"
    if str(part.get("hypothesis")).startswith(_PRIMALITY_HYPOTHESIS_HEAD):
        return "the receipt records its hypothesis as the generalized Riemann hypothesis for Dirichlet L-functions"
    return None


def current_reading(receipt: object) -> str | None:
    """Today's "rests_on" value for a receipt that records the earlier label, or none at all."""
    rests, part = _rests_record(receipt)
    if part is None or rests not in (None, EARLIER_REST_RIEMANN) or (rests is None and _recorded_basis(part) is None):
        return None
    if "prime_count" in (receipt.get("operation"), receipt.get("kind")):
        return REST_RIEMANN
    return REST_GRH if part.get("method") == "miller-strong-probable-prime-test" else None


def rests_basis(receipt: object) -> str:
    """What a receipt's verdict rests on: "exact", "cited", "assumed" or "unknown"."""
    rests, part = _rests_record(receipt)
    if rests is None and part is not None:
        rests = EARLIER_REST_RIEMANN
    if rests is None or rests == REST_EXACT:
        return "exact"
    if rests in _CITED_RESTS:
        return "cited"
    return "assumed" if rests == REST_ASSUMPTION else "unknown"


def rests_caveat(receipt: object) -> str:
    """The words that follow "checked"; empty when the verdict rests on nothing else."""
    if isinstance(receipt, dict) and (receipt.get("operation") == "is_idoneal" or receipt.get("kind") == "idoneal"):
        return _IDONEAL_CAVEAT
    rests, part = _rests_record(receipt)
    if rests == REST_GRH or current_reading(receipt) == REST_GRH:
        return _GENERALIZED_CAVEAT
    if rests is None and part is not None:
        # No answer sentence names this one, so say what the receipt itself records.
        named = _recorded_basis(part)
        basis = f"a cited result ({named})" if named else "a cited basis that the receipt records without naming it"
        return f", resting on {basis}. MathCase did not check that result itself"
    return _CAVEATS[rests_basis(receipt)]


def checked_line(receipt: object, replayed: bool = False) -> str:
    """The unchecked-limit line for a checked answer. It says no more than MathCase checked."""
    words = rests_caveat(receipt)
    if replayed:
        # A replay line has no answer sentence that names the basis; the receipt holds it.
        words = words.replace("named in the answer", "recorded in the receipt").replace(
            "stated in the answer", "recorded in the receipt")
    return f"Checked with exact arithmetic{words}. Not yet proved in Lean."
_PRIMALITY_HYPOTHESIS_HEAD = "generalized Riemann hypothesis for Dirichlet L-functions only (not Dedekind or Hecke L-functions)"
# What riemann-source-audit-v1 records about the announcement and the release, in one
# place so that every answer says the same.  For the generalized hypothesis it records
# only that the release treats it and that the joint statement does not name it.
_ANNOUNCED = (
    "Reported by others, not checked by MathCase: Levent Alpöge announced a Claude-assisted proof of the Riemann "
    "hypothesis on November 20, 2026"
)
_NO_PEER_REVIEW = (
    "; the announcement, the joint statement and the verification page do not mention peer review "
    "(see riemann-source-audit-v1)."
)
RH_RELEASE = (
    f"{_ANNOUNCED}, and the Lean FRO and the Mathlib Initiative published a joint statement on November 21, 2026 that "
    f"the formal statement and the Lean proof are correct{_NO_PEER_REVIEW}"
)
# The generalized hypothesis has no reported proof here: the record's own order, so that "the release" follows
# the sentences that introduce it.
_TREATED = (
    "the release also treats the generalized Riemann hypothesis for Dirichlet L-functions, which the joint statement "
    "does not name"
)
GRH_RELEASE = RH_RELEASE.replace(" (see riemann-source-audit-v1).", f"; {_TREATED} (see riemann-source-audit-v1).")
GRH_UNCHECKED = (
    "MathCase has not checked that hypothesis; riemann-source-audit-v1 records only that the release treats it and the "
    "joint statement does not name it."
)
_STORED_HYPOTHESIS = (
    _PRIMALITY_HYPOTHESIS_HEAD + "; a Lean proof is reported by others and was not checked by MathCase "
    "(Bach 1990, Math. Comp. 55, 355-380, Theorem 2, is the published step from it to this test, not replayed by MathCase)"
)
_EARLIER_HYPOTHESIS = (
    _PRIMALITY_HYPOTHESIS_HEAD + ", proved (Bach 1990, Math. Comp. 55, 355-380, Theorem 2, is the published step from it to this test)"
)
_STORED_NEEDS = (
    "the Riemann hypothesis (a Lean proof is reported by others and was not checked by MathCase; "
    "see riemann-source-audit-v1)"
)
_EARLIER_NEEDS = (
    "the Riemann hypothesis, proved (certified November 21, 2026; comparator "
    "leanprover-community/riemann-hypothesis@0df13c60, pinned in riemann-source-audit-v1)"
)
_EARLIER_WORDING: contextvars.ContextVar[bool] = contextvars.ContextVar("mathcase_earlier_wording", default=False)


def saved_in_earlier_wording(saved: object) -> bool:
    """Whether a saved receipt's evidence carries the earlier text exactly."""
    if not isinstance(saved, dict):
        return False
    ledger = saved.get("ledger")
    return saved.get("hypothesis") == _EARLIER_HYPOTHESIS or (isinstance(ledger, dict) and ledger.get("needs") == _EARLIER_NEEDS)


@contextlib.contextmanager
def earlier_wording(active: bool):
    token = _EARLIER_WORDING.set(bool(active))
    try:
        yield
    finally:
        _EARLIER_WORDING.reset(token)


def _use_earlier_wording() -> bool:
    # A receipt from before "rests_on" existed is older still, so it has the earlier text.
    return _EARLIER_WORDING.get() or _LEGACY_EVIDENCE.get()


# Sorenson and Webster, "Strong pseudoprimes to twelve prime bases", Math.
# Comp. 86 (2017), arXiv:1509.00864, Theorem 1.1: psi_13, the least composite
# that is a strong pseudoprime to each of the first 13 prime bases 2 through
# 41, is 3317044064679887385961981.  So an odd n below it that passes the
# strong test for those 13 bases is prime, with no hypothesis.
SORENSON_WEBSTER_BASES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41)
SORENSON_WEBSTER_PSI13 = 3317044064679887385961981
SORENSON_WEBSTER_CITATION = "Sorenson and Webster, Math. Comp. 86 (2017), Theorem 1.1"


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
    to miller_base_bound(n) passes; exact if the generalized Riemann
    hypothesis for Dirichlet L-functions holds (not checked here).  Raises a refusal when n has
    more than MAX_PRIMALITY_DIGITS digits or is too large to certify as prime.
    """
    if not isinstance(n, int) or isinstance(n, bool) or n <= MAX_ABS:
        raise _refusal("NUMBER_PRIMALITY_DOMAIN", f"Miller's test is used only above {MAX_ABS}.")
    if n >= 10**MAX_PRIMALITY_DIGITS:
        raise _refusal("NUMBER_LIMIT_EXCEEDED", f"Primality is checked for whole numbers of at most {MAX_PRIMALITY_DIGITS} decimal digits.")
    legacy = _LEGACY_EVIDENCE.get()
    if not legacy and n < SORENSON_WEBSTER_PSI13:
        return dict(_primality_evidence_proved(n))
    evidence = dict(_primality_evidence(n))
    earlier = _use_earlier_wording()
    if evidence["prime"] and earlier:
        evidence["hypothesis"] = _EARLIER_HYPOTHESIS
    if not legacy:
        evidence["rests_on"] = (EARLIER_REST_RIEMANN if earlier else REST_GRH) if evidence["prime"] else REST_EXACT
    return evidence


@functools.lru_cache(maxsize=32)
def _primality_evidence_proved(n: int) -> dict[str, Any]:
    """Below Sorenson and Webster's psi_13 the first 13 prime bases decide n, with no hypothesis."""
    odd_part, twos = n - 1, 0
    while odd_part % 2 == 0:
        odd_part //= 2
        twos += 1
    for tested, base in enumerate(SORENSON_WEBSTER_BASES, start=1):
        if _fails_strong_test(n, base, odd_part, twos):
            return {
                "prime": False,
                "method": "miller-strong-probable-prime-test",
                "hypothesis": "none",
                "witness": base,
                "bases_tested": tested,
                "rests_on": REST_EXACT,
            }
    return {
        "prime": True,
        "method": "miller-strong-probable-prime-test",
        "hypothesis": "none",
        "theorem": f"{SORENSON_WEBSTER_CITATION}: no composite below {SORENSON_WEBSTER_PSI13} is a strong pseudoprime to all of the first 13 prime bases",
        "bases_tested": len(SORENSON_WEBSTER_BASES),
        "last_base": SORENSON_WEBSTER_BASES[-1],
        "rests_on": REST_THEOREM,
    }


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
        "hypothesis": _STORED_HYPOTHESIS,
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
    if evidence["prime"] and evidence.get("rests_on") == REST_THEOREM:
        joiner = ". "
        detail = (
            f"MathCase ran Miller's test for the first {evidence['bases_tested']} prime bases, 2 through {evidence['last_base']}. "
            f"No composite number below {SORENSON_WEBSTER_PSI13} passes all of them ({SORENSON_WEBSTER_CITATION}), "
            "so this is proved with no hypothesis. Rests on: a proved theorem."
        )
    elif evidence["prime"]:
        joiner = ". "
        detail = (
            f"MathCase ran Miller's test for every prime base up to {evidence['base_bound']}; that test is exact if "
            f"GRH for Dirichlet L-functions holds. {GRH_RELEASE} "
            + ("Rests on: the generalized Riemann hypothesis for Dirichlet L-functions, which MathCase has not checked. " if evidence.get("rests_on") else "")
            + f"The step from GRH to this test is {PRIMALITY_STEP}."
        )
    else:
        joiner = "; "
        detail = f"base {evidence['witness']} is a witness (it fails Miller's test, which needs no hypothesis)."
        if evidence.get("rests_on"):
            detail += " Rests on: exact computation."
    if claimed is None:
        return f"{subject} is {word}{joiner}{detail}"
    if claimed == word:
        return f"True — {subject} is {word}{joiner}{detail}"
    return f"False — {subject} is {word}, not {claimed}{joiner}{detail}"


def primality_work(n: int, evidence: dict[str, Any]) -> str:
    """The working line for a primality receipt above MAX_ABS."""
    if not evidence["prime"] and n % 2 == 0:
        return f"{n} = 2 × {n // 2}. Both factors are greater than 1, so {n} is composite. No squaring steps are needed."
    twos, odd_part = 0, n - 1
    while odd_part % 2 == 0:
        odd_part //= 2
        twos += 1
    if not evidence["prime"]:
        squaring = "No further squaring steps are required." if twos == 1 else f"Squaring it {twos - 1} more times never gives −1."
        return (
            f"Wrote {n} − 1 = 2^{twos} × d with d odd. Base {evidence['witness']} fails Miller's test: "
            f"{evidence['witness']}^d mod {n} is not 1 or −1. {squaring}"
        )
    if evidence.get("rests_on") == REST_THEOREM:
        return (
            f"Wrote {n} − 1 = 2^{twos} × d with d odd. All {evidence['bases_tested']} prime bases through {evidence['last_base']} pass Miller's test. "
            f"{n} is below {SORENSON_WEBSTER_PSI13}, the least composite number that passes for all of them ({SORENSON_WEBSTER_CITATION}), so {n} is prime."
        )
    return (
        f"Wrote {n} − 1 = 2^{twos} × d with d odd. All {evidence['bases_tested']} prime bases through {evidence['last_base']} pass Miller's test; "
        f"the bound is {evidence['base_bound']}, which is at least 2 (ln n)^2. By Bach (1990, Theorem 2), if {PRIMALITY_HYPOTHESIS} holds, "
        f"that is enough to prove n prime; the bound needs that hypothesis for Dirichlet L-functions only, not Dedekind or Hecke L-functions. {GRH_UNCHECKED} The step is {PRIMALITY_STEP}."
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
            raise _refusal("NUMBER_CONGRUENCE_INCOMPATIBLE", "The gcd of the moduli does not divide the difference of the remainders (the exact compatibility test for congruences), so these congruences have no common solution.")
        step = (difference // gcd * inverse) % (next_modulus // gcd)
        residue += modulus * step
        modulus = math.lcm(modulus, next_modulus)
        residue %= modulus
    return residue, modulus


# --- Robin's inequality ---------------------------------------------------------
#
# Robin (1984): the Riemann hypothesis is equivalent to
#   sigma(n) < e^gamma * n * ln ln n   for every n > 5040,
# where sigma(n) is the sum of the divisors of n and gamma is Euler's constant.
# A Lean proof of the Riemann hypothesis is reported by others and not checked here
# (see riemann-source-audit-v1); if it holds, so does the inequality for every n above 5040.
# It fails for exactly 26 numbers from 3 to 5040 (the last is 5040 itself).
#
# MathCase computes sigma(n) exactly from the factorization of n and encloses
# the bound between two decimals.  Every step is rounded outward: ln and exp are
# correctly rounded by Python's decimal module, so one unit in the last place
# either way encloses the true value; products are taken under directed
# rounding; gamma enters as a 100-decimal enclosure.  The precision is raised
# until the comparison is decided and the bound's 3-decimal display is settled.
ROBIN_MAX = 10**12
ROBIN_THEOREM_FROM = 5040
_ROBIN_PRECISIONS = (30, 60, 120)
_ROBIN_GAMMA = Decimal("0.5772156649015328606065120900824024310421593359399235988057672348848677267776646709369470632917467495")
_ROBIN_GAMMA_ERROR = Decimal(10) ** -100


def _sigma(factors: list[tuple[int, int]]) -> int:
    total = 1
    for prime, exponent in factors:
        total *= (prime ** (exponent + 1) - 1) // (prime - 1)
    return total


def _robin_bound_enclosure(n: int, precision: int) -> tuple[Decimal, Decimal]:
    """Decimals low <= e^gamma * n * ln ln n <= high, at the given number of digits."""
    nearest = Context(prec=precision, rounding=ROUND_HALF_EVEN)
    down, up = Context(prec=precision, rounding=ROUND_FLOOR), Context(prec=precision, rounding=ROUND_CEILING)
    ln_n = Decimal(n).ln(nearest)
    ln_low, ln_high = ln_n.next_minus(nearest), ln_n.next_plus(nearest)  # ln 3 > 1, so both are above 1
    lnln_low = ln_low.ln(nearest).next_minus(nearest)
    lnln_high = ln_high.ln(nearest).next_plus(nearest)
    exp_low = _ROBIN_GAMMA.exp(nearest).next_minus(nearest)
    exp_high = up.add(_ROBIN_GAMMA, _ROBIN_GAMMA_ERROR).exp(nearest).next_plus(nearest)
    low = down.multiply(down.multiply(exp_low, Decimal(n)), lnln_low)
    high = up.multiply(up.multiply(exp_high, Decimal(n)), lnln_high)
    return low, high


def robin_evidence(n: int) -> dict[str, Any]:
    """sigma(n) against e^gamma n ln ln n, decided exactly, with the bound to 3 decimals."""
    if not isinstance(n, int) or isinstance(n, bool) or n < 3:
        raise _refusal(
            "NUMBER_ROBIN_DOMAIN",
            "Robin's inequality compares sigma(n) with e^gamma n ln ln n. ln ln n is not defined for n = 1 (ln 1 = 0) and is negative for n = 2, "
            "so the bound is not positive there and MathCase starts at n = 3.",
        )
    if n > ROBIN_MAX:
        raise _refusal("NUMBER_LIMIT_EXCEEDED", f"n must be at most {ROBIN_MAX}.")
    sigma = _sigma(_factor(n))
    for precision in _ROBIN_PRECISIONS:
        low, high = _robin_bound_enclosure(n, precision)
        shown_low = low.quantize(Decimal("0.001"), rounding=ROUND_HALF_EVEN, context=Context(prec=precision + 20))
        shown_high = high.quantize(Decimal("0.001"), rounding=ROUND_HALF_EVEN, context=Context(prec=precision + 20))
        if shown_low != shown_high or not (sigma < low or sigma > high):
            continue
        return {"sigma": sigma, "bound": format(shown_low, "f"), "holds": sigma < low, "precision_digits": precision}
    raise _refusal("NUMBER_LIMIT_EXCEEDED", f"The comparison for {n} is not decided at {_ROBIN_PRECISIONS[-1]} digits, so MathCase gives no answer.")


def robin_sentence(n: int, evidence: dict[str, Any], claimed: str | None = None) -> str:
    fact = (
        f"sigma({n}) = {evidence['sigma']}. The bound e^gamma {n} ln ln {n} is {evidence['bound']} (to 3 decimals). "
        f"The inequality {'holds' if evidence['holds'] else 'fails'}."
    )
    if n > ROBIN_THEOREM_FROM:
        fact += (
            f" It holds for every number above {ROBIN_THEOREM_FROM} if the Riemann hypothesis holds, and only then "
            f"(Robin 1984). {RH_RELEASE}"
        )
    if claimed is None:
        return fact
    word = "holds" if evidence["holds"] else "fails"
    return f"True — {fact}" if claimed == word else f"False — {fact}"


def robin_working(n: int, evidence: dict[str, Any]) -> list[str]:
    return [
        f"Factored {n} and summed its divisors exactly: sigma({n}) = {evidence['sigma']}.",
        f"Enclosed e^gamma × {n} × ln ln {n} between two decimals at {evidence['precision_digits']} digits, rounding every step outward; it is {evidence['bound']} to 3 decimals.",
        f"{evidence['sigma']} is {'below' if evidence['holds'] else 'above'} the whole enclosure, so sigma({n}) {'<' if evidence['holds'] else '>'} e^gamma {n} ln ln {n}.",
    ]


# --- Idoneal numbers -----------------------------------------------------------
#
# Euler's idoneal ("convenient") numbers.  A positive integer n is idoneal
# exactly when it cannot be written as ab + bc + ca with integers 0 < a < b < c
# (Kani, "Idoneal numbers and some generalizations", Ann. Sci. Math. Quebec 35
# (2011), 197-227: the definition as in Cox, p. 65, and Theorem 1, which lists
# the 65 idoneal numbers up to 10,000.  The triple form is Kani's Remark 35(b),
# p. 20: Rains 2007, "a restatement of Grube's Criterion (Proposition 17(a))").
# Nothing here claims that the 65 are all of them.
#
# The search is exact.  With d = a + b and m = n + a^2, a triple needs d to
# divide m with 2a < d and d * d < m; then b = d - a and c = m / d - a, and
# ab + bc + ca = n.  Trying every a with 3a^2 + 6a + 2 <= n (the least value
# ab + bc + ca can take) and every such d is a complete search.
IDONEAL_MAX = 10**12
_IDONEAL_SEARCH_LIMIT = 4_000_000


def idoneal_evidence(n: int) -> dict[str, Any]:
    """Decide whether n is idoneal, with a replayable certificate.

    Not idoneal: the first triple found (smallest a, then smallest b); one line
    of arithmetic re-checks it.  Idoneal: the search ran to the end and found
    none.  Refuses when the search is not finished within its limit, so a
    number is never called idoneal on a partial search.
    """
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        raise _refusal("NUMBER_IDONEAL_DOMAIN", "Idoneal numbers are positive whole numbers.")
    if n > IDONEAL_MAX:
        raise _refusal("NUMBER_LIMIT_EXCEEDED", f"n must be at most {IDONEAL_MAX}.")
    trials = 0
    a = 1
    while 3 * a * a + 6 * a + 2 <= n:
        m = n + a * a
        top = math.isqrt(m - 1)
        for d in range(2 * a + 1, top + 1):
            trials += 1
            if m % d == 0:
                return {"idoneal": False, "witness": [a, d - a, m // d - a]}
            if trials > _IDONEAL_SEARCH_LIMIT:
                raise _refusal(
                    "NUMBER_LIMIT_EXCEEDED",
                    f"No way to write {n} as ab + bc + ca was found within the search limit, and the search for a number this size is too long to finish here, so MathCase gives no answer.",
                )
        a += 1
    return {"idoneal": True, "search": "complete", "a_values_tried": a - 1}


def _idoneal_domain_sentence(n: int, a_max: int) -> str:
    """Idoneal, stated with the finite range the search covered (or the bound that makes it empty)."""
    if a_max < 1:
        return (f"{n} is idoneal: no whole numbers 0 < a < b < c have ab + bc + ca = {n}, "
                "because the least value of ab + bc + ca with 0 < a < b < c is 11 (a = 1, b = 2, c = 3)")
    tried = "a = 1" if a_max == 1 else f"every a from 1 to {a_max}"
    return (f"{n} is idoneal: no whole numbers 0 < a < b < c have ab + bc + ca = {n}, as {tried} "
            f"(the largest a for which ab + bc + ca can reach {n}) was tried with every divisor d of {n} + a² "
            f"having 2a < d and d² < {n} + a² (the only possible values of a + b)")


def idoneal_sentence(n: int, evidence: dict[str, Any], claimed: str | None = None) -> str:
    if evidence["idoneal"]:
        fact = _idoneal_domain_sentence(n, evidence["a_values_tried"])
    else:
        a, b, c = evidence["witness"]
        fact = f"{n} is not idoneal: {n} = {a}×{b} + {b}×{c} + {c}×{a} (= {a * b} + {b * c} + {c * a}), with 0 < {a} < {b} < {c}"
    if claimed is None:
        return fact + "."
    word = "idoneal" if evidence["idoneal"] else "not idoneal"
    return f"True — {fact}." if claimed == word else f"False — {fact}; the claim was: {claimed}."


def idoneal_working(n: int, evidence: dict[str, Any]) -> list[str]:
    if evidence["idoneal"]:
        return [
            f"Searched every a from 1 to {evidence['a_values_tried']} (the largest with a×b + b×c + c×a able to reach {n}), "
            "and for each every divisor d of n + a² between 2a and √(n + a²) that would give b = d − a and c = (n + a²) ÷ d − a.",
            f"No pair (a, d) gives a triple with ab + bc + ca = {n}, so {n} is idoneal (Kani 2011, Remark 35(b): idoneal exactly when no such a < b < c exist).",
        ]
    a, b, c = evidence["witness"]
    return [
        f"{a}×{b} + {b}×{c} + {c}×{a} = {a * b} + {b * c} + {c * a} = {n}, with 0 < {a} < {b} < {c}.",
        f"So {n} is written as ab + bc + ca with 0 < a < b < c, which means it is not idoneal (Kani 2011, Remark 35(b)).",
    ]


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
    """p when the text is written 2^p - 1; else None.

    A number written out in digits is not read this way: it keeps the Miller-test receipt it has always had.
    """
    if not isinstance(problem, str):
        return None
    match = _MERSENNE_NOTATION.fullmatch(problem)
    return int(match.group(1)) if match else None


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
    evidence = dict(_mersenne_evidence_once(p))
    if not _LEGACY_EVIDENCE.get():
        evidence["rests_on"] = REST_EXACT
    return evidence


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
    if evidence.get("rests_on"):
        fact += " Rests on: exact computation."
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
# A Lean proof of the Riemann hypothesis is reported by others and not checked here
# (see riemann-source-audit-v1); if it holds, so does the bound.  li(x) is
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
# Johnston (Ramanujan J., 2022; arXiv:2109.02249, after Buthe, Math. Comp. 85
# (2016), 2483-2498) proves the Schoenfeld bound with no hypothesis for 2657 <=
# x <= 1.101 * 10^26, using the computed verification of the Riemann hypothesis
# up to height 3 * 10^12.  The limit used here, 1.1 * 10^26, is just below it.
PRIME_COUNT_PROVED_LIMIT = 11 * 10**25
_PRIME_COUNT_GUARD_BITS = 96
_PRIME_COUNT_DECIMALS = 10
_CONSTANT_SCALE = 10**100
_PI_SCALED = 31415926535897932384626433832795028841971693993751058209749445923078164062862089986280348253421170679
_EULER_SCALED = 5772156649015328606065120900824024310421593359399235988057672348848677267776646709369470632917467495
_PRIME_COUNT_LEDGER = {
    "source": "L. Schoenfeld, Math. Comp. 30 (1976), 337-360, Corollary 1 (eq. 6.18)",
    "statement": "If the Riemann hypothesis is true, |pi(x) - li(x)| < sqrt(x) * ln(x) / (8 * pi) for every x > 2657, "
    "where li(x) is the principal-value integral of dt / ln t from 0 to x.",
    "needs": _STORED_NEEDS,
    "constants": "pi and the Euler constant to 100 decimals, from OEIS A000796 and A001620, as enclosures",
}


_PRIME_COUNT_LEDGER_PROVED = {
    "source": "D. R. Johnston, Improving bounds on prime counting functions by partial verification of the Riemann hypothesis, Ramanujan J. (2022), arXiv:2109.02249, after J. Buthe, Math. Comp. 85 (2016), 2483-2498",
    "statement": "|pi(x) - li(x)| < sqrt(x) * ln(x) / (8 * pi) for 2657 <= x <= 1.101 * 10^26, "
    "where li(x) is the principal-value integral of dt / ln t from 0 to x.",
    "needs": "no hypothesis: it uses Platt and Trudgian's 2021 computed verification of the Riemann hypothesis up to height 3 * 10^12",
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
    legacy = _LEGACY_EVIDENCE.get()
    if x <= PRIME_COUNT_EXACT_LIMIT:
        evidence = {"x": str(x), "exact": True, "count": prime_count_exact(x), "method": "sieve of Eratosthenes over the odd numbers up to x"}
        if not legacy:
            evidence["rests_on"] = REST_EXACT
        return evidence
    evidence = prime_count_enclosure(x)
    earlier = _use_earlier_wording()
    if earlier:
        evidence["ledger"] = {**evidence["ledger"], "needs": _EARLIER_NEEDS}
    if not legacy:
        if x <= PRIME_COUNT_PROVED_LIMIT:
            evidence["ledger"] = _PRIME_COUNT_LEDGER_PROVED
            evidence["rests_on"] = REST_THEOREM
        else:
            evidence["rests_on"] = EARLIER_REST_RIEMANN if earlier else REST_RIEMANN
    return evidence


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
        exact = f"There {'is' if count == 1 else 'are'} {count} {'prime' if count == 1 else 'primes'} {where}."
        return exact + (" Rests on: exact computation." if evidence.get("rests_on") else "")
    prefix = evidence["certain_prefix"]
    digits = evidence["certain_digits"]
    sentence = f"The number of primes {where} is between {evidence['lower']} and {evidence['upper']}. "
    if digits:
        sentence += f"The first {digits} digits are certain: {prefix}. "
    else:
        sentence += "No leading digit is certain. "
    return sentence + prime_count_basis(evidence)


def prime_count_basis(evidence: dict[str, Any]) -> str:
    """What a prime-count range rests on, in the words every answer about that range uses."""
    if evidence.get("rests_on") == REST_THEOREM:
        return (
            "MathCase did not count them. It computed li(x) and used the bound |π(x) − li(x)| < √x · ln x / (8π), which Johnston "
            "(Ramanujan J., 2022, after Büthe 2016) proved with no unproved hypothesis for every x from 2657 to 1.101 × 10^26, "
            "using Platt and Trudgian's 2021 verification of the Riemann hypothesis up to height 3 × 10^12. "
            "Rests on: a proved theorem."
        )
    sentence = (
        "MathCase did not count them. It computed li(x) and used Schoenfeld's 1976 bound, which holds for every x "
        f"above 2657 if the Riemann hypothesis holds. {RH_RELEASE} "
    )
    if evidence.get("rests_on"):
        sentence += "Rests on: the Riemann hypothesis, reported proved by others and not checked by MathCase. "
    sentence += "The step from the Riemann hypothesis to that bound is Schoenfeld's published proof, which MathCase has not replayed."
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
        (
            "Johnston's 2022 bound (after Büthe 2016) keeps the count within √x · ln x / (8π) of li(x) for 2657 ≤ x ≤ 1.101 × 10^26, "
            if evidence.get("rests_on") == REST_THEOREM
            else "Schoenfeld's 1976 bound keeps the count within √x · ln x / (8π) of li(x), "
        )
        + f"at most {_abbreviated(evidence['error_bound'])}.",
        f"So the count is at least {_abbreviated(evidence['lower'])} and at most {_abbreviated(evidence['upper'])}; "
        f"the first {evidence['certain_digits']} digits agree.",
    ]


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
    not_checked = "Only this exact formal whole-number statement was checked; no English meaning, floating-point approximation, or unrestricted theorem was inferred."
    if rests_caveat(receipt):
        not_checked += " " + checked_line(receipt)
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "kind": kind,
            "verdict": verdict,
            "answer_sentence": sentence,
            "how_worked": worked,
            "not_checked": not_checked,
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
    if kind == "prime_count":
        field_limit = 1100  # a count up to 10^1000 has 1,000 digits
        if len(problem) > field_limit or len(answer) > field_limit:
            raise _refusal("NUMBER_LIMIT_EXCEEDED", f"Formal whole-number fields are limited to {field_limit} characters.")
    elif len(problem) > (MAX_PRIMALITY_DIGITS + 10 if kind == "primality" else 500) or len(answer) > 500:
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
        value = _primality_integer(str((1 << exponent) - 1) if exponent is not None else problem)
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
    elif kind == "robin":
        value = _integer(problem, name="n")
        claimed_text = answer.strip().lower()
        if claimed_text not in {"holds", "fails"}:
            raise _refusal("NUMBER_ROBIN_INVALID", "Answer with holds or fails.")
        evidence = robin_evidence(value)
        expected_text = "holds" if evidence["holds"] else "fails"
        verdict = "NUMBER_TRUE" if claimed_text == expected_text else "NUMBER_FALSE"
        result = {"n": value, "expected": expected_text, "claimed": claimed_text, "sigma": evidence["sigma"], "bound": evidence["bound"], "precision_digits": evidence["precision_digits"]}
        worked = robin_working(value, evidence)
        sentence = robin_sentence(value, evidence, claimed_text)
    elif kind == "idoneal":
        value = _integer(problem, name="n")
        claimed_text = answer.strip().lower()
        if claimed_text not in {"idoneal", "not idoneal"}:
            raise _refusal("NUMBER_IDONEAL_INVALID", "Answer with idoneal or not idoneal.")
        evidence = idoneal_evidence(value)
        expected_text = "idoneal" if evidence["idoneal"] else "not idoneal"
        verdict = "NUMBER_TRUE" if claimed_text == expected_text else "NUMBER_FALSE"
        result = {"n": value, "expected": expected_text, "claimed": claimed_text, **{k: v for k, v in evidence.items() if k != "idoneal"}}
        worked = idoneal_working(value, evidence)
        sentence = idoneal_sentence(value, evidence, claimed_text)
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
                    f"{claimed} lies inside the range {lower} to {upper} for the primes up to {label}. "
                    f"Above {PRIME_COUNT_EXACT_LIMIT} MathCase can narrow the count to a range but cannot confirm one exact number. "
                    + prime_count_basis(evidence),
                )
            verdict = "NUMBER_FALSE"
            worked = prime_count_working(evidence, shown=label)
            sentence = f"False — the number of primes up to {label} is between {lower} and {upper}, and {claimed} is outside that range. " + prime_count_basis(evidence)
        result = {**evidence, "claimed": claimed_text}
    else:  # pragma: no cover - KINDS is exhaustive
        raise _refusal("NUMBER_KIND_UNSUPPORTED", "This whole-number kind is not enabled.")
    return _result(kind, problem, answer, verdict, result, worked, sentence)


def replay(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise _refusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA}.")
    result = packet.get("result")
    # A receipt saved before "rests_on" existed replays in its old form.
    legacy = isinstance(result, dict) and "rests_on" not in result and packet.get("kind") in {"primality", "prime_count"}
    try:
        with legacy_evidence(legacy), earlier_wording(saved_in_earlier_wording(result)):
            expected = check_number_theory(packet["kind"], packet["problem"], packet["answer"])["data"]["receipt"]
    except KeyError as exc:
        raise _refusal("NUMBER_RECEIPT_INVALID", "The number-theory receipt is missing a required field.") from exc
    if json.dumps(packet, ensure_ascii=True, sort_keys=True, separators=(",", ":")) != json.dumps(expected, ensure_ascii=True, sort_keys=True, separators=(",", ":")):
        raise _refusal("NUMBER_RECEIPT_MISMATCH", "The saved whole-number receipt differs from exact recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected, "board_url": "https://darthceltic.github.io/mathcase/visitor/", "scope": SCOPE}, sources=[SOURCE])
