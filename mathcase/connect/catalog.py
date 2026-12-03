"""Discover and run supported checks without exposing new MCP tools for each case."""

from __future__ import annotations

import json
import re
from typing import Any

from mathcase import case
from mathcase.connect import (
    calculus,
    decimal_arithmetic,
    fractions,
    ising_recount,
    integer_factors,
    integer_parity,
    kit_order,
    midpoint,
    modular_descent,
    orbital,
    probability,
    projection,
    quadratic_roots,
    recorded_lean,
    receipt_adapter,
    receipt_tools,
    unbounded_linear,
)


ARITHMETIC = "rational-arithmetic"
LINEAR = "linear-integer-implication"
PRIME_SQRT2_EVIDENCE = "prime-sqrt2-source-replay-v1"
PRIME_SQRT2_README = "https://github.com/DarthCeltic/MathCase/blob/47288da6d3c536bbaec8f8d2f2a680a23fee1f24/reproduction/prime-sqrt2-source-replay-v1/README.md"
TITLES = {
    ising_recount.CASE_ID: "Recount the finite half-filled 8x8 Ising torus",
    modular_descent.CASE_ID: "Check one diagonal quadratic by modular descent",
    fractions.CASE_ID: "Check a unit-fraction identity",
    midpoint.CASE_ID: "Check a right triangle's midpoint",
    ARITHMETIC: "Check an exact rational equality",
    LINEAR: "Prove an integer linear implication or find a counterexample",
    kit_order.CASE_ID: "Find the minimum whole-pack order for usable kits",
    probability.CASE_ID: "Check an exact fair-trial probability",
    calculus.CASE_ID: "Check an exact derivative of a polynomial",
    orbital.CASE_ID: "Check a units-aware orbital model relation",
    integer_factors.CASE_ID: "Factor an integer and check primality up to 10^12",
    quadratic_roots.CASE_ID: "Solve a linear or quadratic equation with rational roots",
    integer_parity.CASE_ID: "Check the exact parity identity for two odd integers",
}


def _closed_numeric_equality(query: str) -> bool:
    candidate = decimal_arithmetic.normalize_claim(query)
    if candidate.count("=") != 1:
        return False
    left, right = (part.strip().strip("?.,! ") for part in candidate.split("="))
    allowed = re.compile(r"[0-9.()+*/^ \t-]+")
    return bool(left and right and allowed.fullmatch(left) and allowed.fullmatch(right))


def _requires_extended_arithmetic(claim: Any) -> bool:
    if not isinstance(claim, str):
        return False
    normalized = decimal_arithmetic.normalize_claim(claim)
    return normalized != claim.strip() or decimal_arithmetic.DECIMAL_LITERAL.search(normalized) is not None


def _symbolic_or_theorem_intent(query: str) -> bool:
    return bool(re.search(
        r"[√²³]|\b(polynomial|irrational|prime|theorem|prove|proof|goldbach|sqrt|rationality)\b"
        r"|\b[xy]\s*(?:\^\s*[0-9]+|[²³])|\b[0-9]+\s*[xy]|\b[xy]\s*[0-9]+",
        query,
    ))


def _plain_integer_question(query: str) -> bool:
    match = re.fullmatch(r"what\s+is\s+(.+?)[?!. ]*", query.strip())
    return bool(match and re.fullmatch(r"[0-9()+*^ \t]+", match.group(1).strip()))


def find_case(question: str = "") -> dict:
    if not isinstance(question, str) or len(question) > 500:
        raise projection.ConnectRefusal("QUESTION_INVALID", "Use at most 500 characters.")
    query = question.strip().casefold()
    matches: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(case_id: str, **details: Any) -> None:
        if case_id in seen:
            return
        seen.add(case_id)
        matches.append({"case_id": case_id, "title": TITLES[case_id], "tool": "mathcase_check_case", **details})

    if query:
        if recorded_lean.matches(query):
            matches.append(recorded_lean.discovery_row())
            seen.add(recorded_lean.CASE_ID)
        unbounded_claim = unbounded_linear.parse_question(question)
        parity_claim = integer_parity.parse_question(question)
        descent_claim = modular_descent.parse_question(question)
        if descent_claim is not None:
            add(modular_descent.CASE_ID, availability="live-finite-computation",
                routing_note="Checks this exact homogeneous quadratic by a complete finite search modulo p^2; a surviving primitive residue is inconclusive.")
        if re.search(r"(?:√\s*2|sqrt\s*\(?\s*2\)?|square root of 2).{0,32}\b(rational|irrational)\b|\b(rational|irrational)\b.{0,32}(?:√\s*2|sqrt\s*\(?\s*2\)?|square root of 2)", query):
            matches.append({
                "case_id": PRIME_SQRT2_EVIDENCE,
                "title": "Saved source evidence for the square-root-of-two claim",
                "tool": "mathcase_get_evidence",
                "availability": "package-replay",
                "reason": "This is a pinned saved-source replay handoff, not a hosted checker or a fresh Lean/Mathlib compile.",
            })
            seen.add(PRIME_SQRT2_EVIDENCE)
        for module in (ising_recount, fractions, midpoint, probability, calculus, orbital, integer_factors, quadratic_roots):
            if module is fractions and not re.search(r"\b(fraction|fractions|egyptian|denominator)\b|unit fraction", query):
                continue
            if module is calculus and not re.search(r"\b(derivative|differentiate|differentiate)\b", query):
                continue
            for row in module.find_case(query)["data"]["matches"]:
                case_id = row["case_id"]
                add(case_id, **{key: value for key, value in row.items() if key not in {"case_id", "title", "tool"}})

        if parity_claim is not None:
            add(integer_parity.CASE_ID, conclusion_parity=parity_claim["conclusion_parity"],
                routing_note="This fixed symbolic identity uses odd-integer definitions; it is not a Lean proof or general theorem prover.")

        arithmetic_words = re.search(r"\b(arithmetic|rational equality|calculate)\b", query)
        if ARITHMETIC in query or _closed_numeric_equality(query) or (arithmetic_words and not _symbolic_or_theorem_intent(query)):
            add(ARITHMETIC, **({"routing_note": "Exact rational arithmetic candidate; decimal literals use the separate exact-decimal receipt schema."} if _closed_numeric_equality(query) else {}))

        explicit_integer_inequality = bool(
            re.search(r"\b(integer|integers)\b", query)
            and re.search(r"<=|>=|<|>|\b(inequality|inequalities|implies)\b", query)
        )
        if unbounded_claim is not None:
            add(LINEAR, routing_note="The supported form checks an affine implication over all integers with no bounds assumed; inspect the unbounded input schema in evidence.")
        elif LINEAR in query or re.search(r"\b(smt|z3|linear|implication|inequality|counterexample)\b", query) or explicit_integer_inequality:
            add(LINEAR, routing_note="The legacy typed input needs paired finite bounds. The versioned unbounded schema supports only typed affine integer constraints; discovery never invents bounds.")
        if kit_order.CASE_ID in query or re.search(r"\b(kit|kits|pack|packs)\b", query):
            add(kit_order.CASE_ID)
        if _plain_integer_question(query):
            matches.insert(0, {
                "case_id": "plain-text-pipeline", "title": "Evaluate a closed integer arithmetic question",
                "tool": "mathcase_start_pipeline", "availability": "candidate",
                "reason": "Start a pipeline for an exact deterministic pre-check; this is not a Lean receipt.",
            })
        data: dict[str, Any] = {"matches": matches}
        if not matches:
            broad = bool(re.search(r"\b(prove|proof|theorem|conjecture|every|always|goldbach)\b|\bfor all\b", query))
            data["question_routing"] = {
                "status": "NO_TYPED_CHECKER_MATCH",
                "reason_code": "BROAD_THEOREM_NOT_SUPPORTED" if broad else "NO_SUPPORTED_CHECKER_MATCH",
                "next_step": (
                    "No whole-theorem checker is routed here. Reduce this to a specific finite or bounded claim; no theorem was checked."
                    if broad else "Clarify the variables, domains, assumptions and exact requested conclusion; no checker ran."
                ),
            }
        return projection.envelope(data, sources=[])

    matches = [{"case_id": key, "title": title, "tool": "mathcase_check_case"}
               for key, title in TITLES.items()]
    matches[0].update({"availability": "live-finite-computation",
                       "reason": "Recomputes a fixed 8x8 Ising example; not a proof of the general theorem."})
    matches.append(recorded_lean.discovery_row())
    return projection.envelope({"matches": matches}, sources=[ising_recount.SOURCE_URL, ising_recount.README_URL, recorded_lean.PACKAGE_URL])


def _unsupported() -> projection.ConnectRefusal:
    return projection.ConnectRefusal("CASE_UNSUPPORTED", "Use mathcase_find_case to list supported case IDs.")


def get_evidence(case_id: str) -> dict:
    if case_id == recorded_lean.CASE_ID:
        return recorded_lean.get_evidence()
    if case_id == PRIME_SQRT2_EVIDENCE:
        return projection.envelope({
            "case_id": PRIME_SQRT2_EVIDENCE,
            "availability": "package-replay",
            "scope": "Pinned saved Lean source replay for the prime-divisibility parent and square-root-of-two child, including a negative control.",
            "source_revision": "6a02240b7c04a603a0d7c830fa84856ed8057f7a",
            "replay_readme": PRIME_SQRT2_README,
            "replay_command": "python -B reproduction/prime-sqrt2-source-replay-v1/verify_prime_sqrt2.py --mathlib PATH_TO_PINNED_MATHLIB --output PATH_TO_RECEIPT --stage-timeout 600",
            "boundary": "Saved evidence only. This hosted service does not run Lean/Mathlib for this item; the cited command requires the pinned local Mathlib checkout and is not an advertised mathcase_check_case action.",
        }, sources=[PRIME_SQRT2_README])
    if case_id == fractions.CASE_ID:
        return fractions.get_evidence(case_id)
    if case_id == midpoint.CASE_ID:
        result = midpoint.get_evidence(case_id)
        coordinate = {"type": "array", "minItems": 2, "maxItems": 2, "items": {"type": "integer"}}
        result["data"]["input_schema"] = {
            "type": "object", "properties": {key: coordinate for key in ("A", "B", "C")},
            "required": ["A", "B", "C"], "additionalProperties": False,
        }
        return result
    if case_id == LINEAR:
        from mathcase.connect import linear_smt
        result = linear_smt.evidence()
        result["data"]["unbounded_schema"] = unbounded_linear.SCHEMA
        result["data"]["unbounded_example_input"] = unbounded_linear.example_input()
        result["data"]["unbounded_claim_kind"] = unbounded_linear.CLAIM_KIND
        result["data"]["unbounded_scope"] = "Variables without bounds range over all integers. Checks use only typed quantifier-free affine inequalities; unsupported expressions are refused."
        result["data"]["unbounded_timeout_ms_max"] = unbounded_linear.MAX_TIMEOUT_MS
        result["sources"].append(unbounded_linear.SOURCE)
        return result
    if case_id == integer_parity.CASE_ID:
        return integer_parity.evidence()
    if case_id == modular_descent.CASE_ID:
        return modular_descent.evidence()
    if case_id == ising_recount.CASE_ID:
        return ising_recount.get_evidence(case_id)
    if case_id in (probability.CASE_ID, calculus.CASE_ID, orbital.CASE_ID,
                   integer_factors.CASE_ID, quadratic_roots.CASE_ID):
        module = {
            probability.CASE_ID: probability, calculus.CASE_ID: calculus, orbital.CASE_ID: orbital,
            integer_factors.CASE_ID: integer_factors, quadratic_roots.CASE_ID: quadratic_roots,
        }[case_id]
        return module.get_evidence(case_id)
    if case_id == kit_order.CASE_ID:
        return kit_order.evidence()
    if case_id != ARITHMETIC:
        raise _unsupported()
    return projection.envelope({
        "case_id": ARITHMETIC, "scope": "Closed equalities of exact rational expressions.",
        "example_input": {"claim": "(7/12 + 5/18) * 36 = 31"},
        "citation": receipt_tools.SOURCE,
        "decimal_schema": decimal_arithmetic.SCHEMA,
        "decimal_source": decimal_arithmetic.SOURCE,
    }, sources=[receipt_tools.SOURCE, decimal_arithmetic.SOURCE])


def check_case(case_id: str, inputs: dict[str, Any]) -> dict:
    if case_id == recorded_lean.CASE_ID:
        raise projection.ConnectRefusal("CASE_SAVED_EVIDENCE_ONLY", "Use mathcase_get_evidence to read the saved proof trace and its pinned local Lean replay command.")
    if not isinstance(inputs, dict):
        raise projection.ConnectRefusal("CASE_INPUT_INVALID", "Supply inputs as a JSON object.")
    if case_id in case.CASES:
        # Use the packet checker as the single input validator for these two cases.
        result, packet = case.check_and_capture(case_id, inputs)
        result["data"]["case_packet"] = packet
        return result
    if case_id == ARITHMETIC:
        if inputs.keys() != {"claim"}:
            raise projection.ConnectRefusal("ARITHMETIC_INPUT_INVALID", "Supply one field named claim.")
        if _requires_extended_arithmetic(inputs["claim"]):
            return decimal_arithmetic.check_arithmetic(inputs["claim"])
        return receipt_tools.check_arithmetic(inputs["claim"])
    if case_id == LINEAR:
        from mathcase.connect import linear_smt
        if isinstance(inputs, dict) and inputs.get("kind") == unbounded_linear.CLAIM_KIND:
            return unbounded_linear.check(inputs)
        return linear_smt.check(inputs)
    if case_id == integer_parity.CASE_ID:
        return integer_parity.check(inputs)
    if case_id == modular_descent.CASE_ID:
        return modular_descent.check(inputs)
    if case_id == ising_recount.CASE_ID:
        return ising_recount.check(inputs)
    if case_id == kit_order.CASE_ID:
        return kit_order.check(inputs)
    if case_id == probability.CASE_ID:
        return probability.check(inputs)
    if case_id == calculus.CASE_ID:
        return calculus.check(inputs)
    if case_id == orbital.CASE_ID:
        return orbital.check(inputs)
    if case_id == integer_factors.CASE_ID:
        return integer_factors.check(inputs)
    if case_id == quadratic_roots.CASE_ID:
        return quadratic_roots.check(inputs)
    raise _unsupported()


def replay(packet: dict[str, Any]) -> dict:
    if not isinstance(packet, dict):
        raise projection.ConnectRefusal("REPLAY_INVALID", "Supply the whole receipt or case packet.")
    schema = packet.get("schema", packet.get("schema_version"))
    if schema == kit_order.SCHEMA:
        return kit_order.replay(packet)
    if schema == receipt_adapter.SCHEMA:
        return receipt_adapter.verify_packet(packet, replay)
    if schema == case.SCHEMA:
        return case.verify_case(packet)
    if schema == receipt_tools.SCHEMA:
        return receipt_tools.verify_arithmetic_receipt(packet)
    if schema == decimal_arithmetic.SCHEMA:
        return decimal_arithmetic.verify_arithmetic_receipt(packet)
    if schema == unbounded_linear.SCHEMA:
        return unbounded_linear.replay(packet)
    if schema == integer_parity.SCHEMA:
        return integer_parity.replay(packet)
    if schema == modular_descent.SCHEMA:
        return modular_descent.replay(packet)
    if schema == ising_recount.SCHEMA:
        return ising_recount.replay(packet)
    if schema in quadratic_roots.RECEIPT_SCHEMAS:
        return quadratic_roots.replay(packet)
    for module in (probability, calculus, orbital, integer_factors):
        if schema == module.SCHEMA:
            return module.replay(packet)
    if schema == fractions.SCHEMA:
        inputs = {key: packet.get(key) for key in ("n", "denominators")}
        result = check_case(fractions.CASE_ID, inputs)
    elif schema == midpoint.SCHEMA:
        result = check_case(midpoint.CASE_ID, packet.get("input"))
    elif schema == "mathcase-formal-affine-int-v1":
        from mathcase.connect import linear_smt
        return linear_smt.replay(packet)
    else:
        raise projection.ConnectRefusal("REPLAY_UNSUPPORTED", "This receipt schema has no registered verifier.")
    fresh = result["data"]["receipt"]
    if json.dumps(packet, sort_keys=True) != json.dumps(fresh, sort_keys=True):
        raise projection.ConnectRefusal("REPLAY_MISMATCH", "The saved receipt differs from exact recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "receipt": fresh,
                                "board_url": result["data"]["board_url"]}, sources=result["sources"])
