"""Local, byte-bound adapters for two finite witness formats.

These adapters produce ordinary finite-claim receipts. They do not interpret
English, read files, contact services, or approve a changed artifact.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
from itertools import combinations
import json
import math
import re
from typing import Any

from mathcase.connect import catalog, finite_claims
from mathcase.connect.projection import ConnectRefusal
from ..contract import Candidate, Outcome, Proposal, Verdict, digest

MAX_BYTES = 8192
MAX_ROWS = 64
MAX_WIDTH = 64
MAX_MODULUS = finite_claims.MAX_DOMAIN_POINTS
_SIGN_LINE = re.compile(rb"(?:1|-1)(?: (?:1|-1))*")
_COVER_LINE = re.compile(rb"([1-9][0-9]{0,5}) (0|[1-9][0-9]{0,5})")
_SHA256 = re.compile(r"[0-9a-f]{64}")


class WitnessError(ValueError):
    """Malformed, incomplete, out-of-range, or unapproved witness."""


class WitnessCheckError(RuntimeError):
    """Independent computations or the receipt did not agree."""


def _integer(value: object, low: int, high: int, label: str) -> None:
    if type(value) is not int or not low <= value <= high:
        raise WitnessError(f"{label} must be an integer from {low} through {high}.")


@dataclass(frozen=True)
class SignRows:
    """Require exactly rows by width signs, with the given dot product per pair."""
    rows: int
    width: int
    dot: int = 0

    def __post_init__(self) -> None:
        _integer(self.rows, 0, MAX_ROWS, "Row count")
        _integer(self.width, 1, MAX_WIDTH, "Width")
        _integer(self.dot, -self.width, self.width, "Dot product")


@dataclass(frozen=True)
class PeriodicCover:
    """Require coverage of exactly one complete period, equal to the LCM."""
    period: int

    def __post_init__(self) -> None:
        _integer(self.period, 1, MAX_MODULUS, "Period")


Spec = SignRows | PeriodicCover


@dataclass(frozen=True)
class ArtifactApproval:
    """A caller's existing approval, bound to both exact bytes and the claim."""
    sha256: str
    spec: Spec


@dataclass(frozen=True)
class WitnessResult:
    kind: str
    artifact_sha256: str
    spec: Spec
    verdict: str
    domain_size: int
    points_checked: int
    verified_obligations: int
    scope: str
    counterexample_json: bytes | None
    receipt_json: bytes

    @property
    def counterexample(self) -> dict[str, Any] | None:
        return json.loads(self.counterexample_json) if self.counterexample_json is not None else None

    @property
    def receipt(self) -> dict[str, Any]:
        # Return a fresh object so callers cannot mutate the saved receipt.
        return json.loads(self.receipt_json)


def _lines(raw: bytes) -> list[bytes]:
    if type(raw) is not bytes or len(raw) > MAX_BYTES:
        raise WitnessError(f"Supply immutable source bytes, at most {MAX_BYTES} bytes.")
    if not raw:
        return []
    lines = raw.split(b"\n")
    if lines[-1] == b"":
        lines.pop()
    if len(lines) > MAX_ROWS:
        raise WitnessError(f"At most {MAX_ROWS} rows are allowed.")
    return lines


def _sign_rows(raw: bytes, spec: SignRows) -> tuple[tuple[int, ...], ...]:
    lines = _lines(raw)
    if len(lines) != spec.rows:
        raise WitnessError(f"Expected {spec.rows} sign rows, received {len(lines)}.")
    rows = []
    for line in lines:
        if _SIGN_LINE.fullmatch(line) is None:
            raise WitnessError("Each sign row must contain 1 or -1 separated by one ASCII space.")
        row = tuple(int(value) for value in line.split(b" "))
        if len(row) != spec.width:
            raise WitnessError(f"Each sign row must contain exactly {spec.width} signs.")
        rows.append(row)
    return tuple(rows)


def _cover_pairs(raw: bytes) -> tuple[tuple[int, int], ...]:
    lines = _lines(raw)
    if not lines:
        raise WitnessError("Supply at least one modulus and residue pair.")
    pairs = []
    for line in lines:
        match = _COVER_LINE.fullmatch(line)
        if match is None:
            raise WitnessError("Each cover row must contain canonical decimal m r separated by one ASCII space.")
        modulus, residue = map(int, match.groups())
        if modulus > MAX_MODULUS or residue >= modulus:
            raise WitnessError(f"Each pair must satisfy 1 <= m <= {MAX_MODULUS} and 0 <= r < m.")
        pairs.append((modulus, residue))
    return tuple(pairs)


def _factor_lcm(moduli: tuple[int, ...]) -> int:
    """Compute the period from maximum prime exponents, independently of math.lcm."""
    powers: dict[int, int] = {}
    for modulus in moduli:
        value, divisor = modulus, 2
        while divisor * divisor <= value:
            power = 1
            while value % divisor == 0:
                value //= divisor
                power *= divisor
            if power > 1:
                powers[divisor] = max(powers.get(divisor, 1), power)
            divisor += 1
        if value > 1:
            powers[value] = max(powers.get(value, 1), value)
    return math.prod(powers.values())


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def _checked(raw: bytes, spec: Spec, kind: str, domain: str, claim: str,
             size: int, first_failure: tuple[int, dict, dict] | None, scope: str) -> WitnessResult:
    """Compare the engine's full domain and first failure with the independent check."""
    data = finite_claims.check_finite("finite_claim", domain, claim)["data"]
    receipt = data["receipt"]
    expected_verdict = "FINITE_TRUE" if first_failure is None else "FINITE_FALSE"
    expected_checked = size if first_failure is None else first_failure[0] + 1
    expected_point = None if first_failure is None else first_failure[1]
    if (receipt["domain_points"] != size or receipt["points_checked"] != expected_checked
            or receipt["verdict"] != expected_verdict
            or receipt["result"]["counterexample"] != expected_point
            or data["verdict"] != expected_verdict):
        raise WitnessCheckError("The finite checker and the independent computation disagree.")
    replay = catalog.replay(receipt)["data"]
    if replay.get("verdict") != "RECEIPT_VERIFIED" or replay.get("receipt") != receipt:
        raise WitnessCheckError("The finite receipt did not replay unchanged.")
    details = None if first_failure is None else first_failure[2]
    return WitnessResult(
        kind, hashlib.sha256(raw).hexdigest(), spec, expected_verdict, size, expected_checked,
        size if first_failure is None else expected_checked - 1, scope,
        None if details is None else _canonical(details), _canonical(receipt),
    )


def _signed_dot(left: tuple[int, ...], right: tuple[int, ...]) -> int:
    return sum(a * b for a, b in zip(left, right))


def check_sign_rows(raw: bytes, spec: SignRows) -> WitnessResult:
    """Check every unordered pair by differing bits and by ordinary signed sums."""
    if type(spec) is not SignRows:
        raise WitnessError("A SignRows claim is required.")
    rows = _sign_rows(raw, spec)
    encoded = tuple(sum((sign == -1) << i for i, sign in enumerate(row)) for row in rows)
    first_failure = None
    count = 0
    for i, j in combinations(range(len(rows)), 2):
        different = (encoded[i] ^ encoded[j]).bit_count()
        bit_dot = spec.width - 2 * different
        signed_dot = _signed_dot(rows[i], rows[j])
        if bit_dot != signed_dot:
            raise WitnessCheckError("The differing-bit and signed-dot computations disagree.")
        if signed_dot != spec.dot and first_failure is None:
            first_failure = (count, {"p": [encoded[i], encoded[j]]}, {
                "row_indices": [i, j], "differing_bits": different,
                "signed_dot": signed_dot, "expected_dot": spec.dot,
            })
        count += 1
    expected = math.comb(spec.rows, 2)
    if count != expected:
        raise WitnessCheckError("The number of unordered pairs does not match the declared row count.")
    values = "(" + ", ".join(hex(value) for value in encoded) + ("," if len(encoded) == 1 else "") + ")"
    domain = f"p in combinations({values}, 2)"
    claim = (f"{spec.width} - 2*sum([((p[0] >> k) & 1) != ((p[1] >> k) & 1) "
             f"for k in range({spec.width})]) == {spec.dot}")
    return _checked(raw, spec, "sign_rows", domain, claim, expected, first_failure,
                    f"Claim: every one of the {expected} unordered pairs of {spec.rows} rows of width {spec.width} has dot product {spec.dot}.")


def check_periodic_cover(raw: bytes, spec: PeriodicCover) -> WitnessResult:
    """Check the disjunction at every residue in the independently computed LCM."""
    if type(spec) is not PeriodicCover:
        raise WitnessError("A PeriodicCover claim is required.")
    pairs = _cover_pairs(raw)
    moduli = tuple(modulus for modulus, _ in pairs)
    period = math.lcm(*moduli)
    if period != _factor_lcm(moduli):
        raise WitnessCheckError("The two least-common-multiple computations disagree.")
    if period > MAX_MODULUS:
        raise WitnessError(f"The least common multiple exceeds {MAX_MODULUS}. Nothing was sampled.")
    if spec.period != period:
        raise WitnessError(f"The full range must have length {period}, the least common multiple.")
    first_failure = None
    for residue in range(period):
        if not any(residue % modulus == value for modulus, value in pairs) and first_failure is None:
            first_failure = (residue, {"r": residue}, {"uncovered_residue": residue})
    domain = f"r in range(0, {period})"
    claim = f"any([r % m == a for m, a in {pairs!r}])"
    scope = (f"Claim: every residue modulo {period} is covered. Each modulus divides {period}, "
             "so adding a multiple of the period preserves membership in every row.")
    return _checked(raw, spec, "periodic_cover", domain, claim, period, first_failure, scope)


def check_witness(raw: bytes, spec: Spec) -> WitnessResult:
    if type(spec) is SignRows:
        return check_sign_rows(raw, spec)
    if type(spec) is PeriodicCover:
        return check_periodic_cover(raw, spec)
    raise WitnessError("Use a SignRows or PeriodicCover claim.")


def check_approved_witness(raw: bytes, spec: Spec, approval: ArtifactApproval) -> WitnessResult:
    """Recheck only after matching an existing approval to the exact bytes and claim."""
    if (type(raw) is not bytes or type(approval) is not ArtifactApproval
            or not isinstance(approval.sha256, str) or _SHA256.fullmatch(approval.sha256) is None
            or approval.spec != spec
            or not hmac.compare_digest(hashlib.sha256(raw).hexdigest(), approval.sha256)):
        raise WitnessError("The artifact or claim changed. Obtain a new approval for these exact bytes and claim.")
    return check_witness(raw, spec)


class FiniteWitnessOracle:
    """Discovery consumer for a specified local finite witness. A pass remains a candidate."""
    def __init__(self, *, problem_id: str, spec: Spec, good: tuple[str, ...], bad: tuple[str, ...]) -> None:
        if type(spec) not in (SignRows, PeriodicCover) or not isinstance(problem_id, str) or not problem_id:
            raise WitnessError("A problem ID and a typed finite claim are required.")
        self.problem_id = problem_id
        self.oracle_id = "local-finite-witness"
        self.spec = spec
        self._good, self._bad = tuple(good), tuple(bad)

    def _decode(self, body: str) -> bytes:
        if not isinstance(body, str) or len(body) > MAX_BYTES:
            raise WitnessError(f"A witness must be ASCII text of at most {MAX_BYTES} bytes.")
        try:
            raw = body.encode("ascii")
        except UnicodeEncodeError as exc:
            raise WitnessError("A witness must be ASCII text.") from exc
        if type(self.spec) is SignRows:
            _sign_rows(raw, self.spec)
        else:
            _cover_pairs(raw)
        return raw

    def parse(self, proposal: Proposal) -> Candidate | None:
        try:
            self._decode(proposal.text)
        except WitnessError:
            return None
        return Candidate(self.problem_id, proposal.text, proposal.proposer_id, proposal.round)

    def evaluate(self, candidate: Candidate) -> Verdict:
        if candidate.problem_id != self.problem_id:
            return Verdict(Outcome.INVALID, self.oracle_id, failures=("The witness belongs to another problem.",))
        try:
            result = check_witness(self._decode(candidate.body), self.spec)
        except WitnessError as exc:
            return Verdict(Outcome.INVALID, self.oracle_id, failures=(str(exc),))
        except (ConnectRefusal, WitnessCheckError) as exc:
            return Verdict(Outcome.BLOCKED_ENVIRONMENT, self.oracle_id, failures=(str(exc),))
        evidence = {"artifact": result.artifact_sha256, "receipt": digest(result.receipt)}
        private = json.dumps({"scope": result.scope, "verdict": result.verdict,
                              "verified_obligations": result.verified_obligations,
                              "counterexample": result.counterexample}, sort_keys=True)
        if result.verdict == "FINITE_FALSE":
            # Discovery sends failures to proposers. Keep witness details local.
            return Verdict(Outcome.FAIL, self.oracle_id, failures=("The finite claim has a counterexample.",),
                           evidence=evidence, private=private)
        if result.verdict != "FINITE_TRUE" or result.verified_obligations == 0:
            return Verdict(Outcome.INVALID, self.oracle_id,
                           failures=("No positive finite obligations were verified.",), evidence=evidence, private=private)
        return Verdict(Outcome.PASS_CANDIDATE, self.oracle_id, 1.0, evidence=evidence, private=private)

    def known_good(self) -> tuple[str, ...]:
        return self._good

    def known_bad(self) -> tuple[str, ...]:
        return self._bad
