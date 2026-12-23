"""Discover and run supported checks without exposing new MCP tools for each case."""

from __future__ import annotations

import json
import re
from fractions import Fraction
import copy
import importlib
from typing import Any

from mathcase import case
from mathcase.connect import (
    claim_labels,
    algebra,
    calculus,
    calculus_structured,
    matrices,
    decimal_arithmetic,
    decimal_arithmetic_v2,
    concrete_math,
    guided_loop,
    fractions,
    integer_parity,
    integer_factors,
    ising_recount,
    kit_order,
    modular_descent,
    number_theory,
    midpoint,
    orbital,
    probability,
    projection,
    prime_sqrt2,
    quadratic_roots,
    recorded_lean,
    receipt_adapter,
    receipt_tools,
    registered_replay,
    registry,
    research_evidence,
    structured_math,
    statistics_probability,
    geometry_units,
    ratios_rates,
    linear_systems,
    exponents_roots,
    sequences_series,
    trigonometry,
    complex_numbers,
    finite_claims,
)


ARITHMETIC = "rational-arithmetic"
LINEAR = "linear-integer-implication"
TITLES = {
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
    concrete_math.CASE_ID: "Check exact everyday integer and unit operations",
    integer_parity.CASE_ID: "Check the exact parity identity for two odd integers",
    modular_descent.CASE_ID: "Check one diagonal quadratic by modular descent",
    ising_recount.CASE_ID: "Recount the finite half-filled 8x8 Ising torus",
    recorded_lean.CASE_ID: recorded_lean.TITLE,
    "ramsey-r66-paley101-v1": "Read the saved R(6,6) >= 102 evidence record",
    "prime-sqrt2-source-replay-v1": "Read the saved prime and square-root-of-two replay",
    "ising-fixed-density-log-concavity-v1": "Read the saved fixed-density Ising replay",
}
_LEGACY_TITLES = {key: TITLES[key] for key in (
    fractions.CASE_ID, midpoint.CASE_ID, ARITHMETIC, LINEAR, kit_order.CASE_ID,
    probability.CASE_ID, calculus.CASE_ID, orbital.CASE_ID,
)}
_SAVED_EVIDENCE_IDS = {recorded_lean.CASE_ID, *research_evidence.ALLOWED_IDS}
_FINITE_NATIVE_IDS = {integer_parity.CASE_ID, modular_descent.CASE_ID, ising_recount.CASE_ID}
_STRUCTURED_DISCOVERY = {
    calculus_structured.CASE_ID: {
        "title": "Check exact polynomial calculus",
        "scope": calculus_structured.SCOPE,
    },
    matrices.CASE_ID: {
        "title": "Check exact rational matrices",
        "scope": matrices.SCOPE,
    },
    ratios_rates.CASE_ID: {
        "title": "Check exact ratios and rates",
        "scope": ratios_rates.SCOPE,
    },
    exponents_roots.CASE_ID: {
        "title": "Check exact powers, roots and logarithms",
        "scope": exponents_roots.SCOPE,
    },
}


def _structured_discovery_case(case_id: str) -> dict[str, Any]:
    """Project one formal checker as a searchable case without running it."""
    details = _STRUCTURED_DISCOVERY[case_id]
    return {
        "case_id": case_id,
        "title": details["title"],
        "tool": "mathcase_check_math",
        "availability": "live",
        "scope": details["scope"],
        "reason": "Send a kind, problem and answer in a structured form; plain English is not interpreted automatically.",
    }


def _short_query_preference(query: str) -> str | None:
    """Return a preferred first route for a one-to-three-word search."""
    if any(mark in query for mark in ("?", "=", "(", ")", ":", ";")):
        return None
    tokens = re.findall(r"[a-z0-9]+", query.casefold())
    if not tokens or len(tokens) > 3:
        return None
    words = set(tokens)
    if "egyptian" in words and words & {"fraction", "fractions"}:
        return fractions.CASE_ID
    if words & {"prime", "primes", "primality", "factor", "factors", "factorization", "factorisation"}:
        return integer_factors.CASE_ID
    if words & {"integral", "integrals", "antiderivative", "derivative", "derivatives", "calculus", "limit", "limits"}:
        return calculus_structured.CASE_ID if words & {"integral", "integrals", "antiderivative", "limit", "limits"} else calculus.CASE_ID
    if words & {"matrix", "matrices", "determinant", "determinants", "eigenvalue", "eigenvalues", "eigenvector", "eigenvectors"}:
        return matrices.CASE_ID
    if words & {"ratio", "ratios", "rate", "rates", "proportion", "proportions"}:
        return ratios_rates.CASE_ID
    if words & {"probability", "probabilities"}:
        return probability.CASE_ID
    if words & {"power", "powers", "exponent", "exponents", "squared", "cubed"}:
        return exponents_roots.CASE_ID
    if words & {"root", "roots"}:
        return quadratic_roots.CASE_ID
    if words & {"fraction", "fractions"}:
        return ARITHMETIC
    return None


def _catalog_match(case_id: str, **details: Any) -> dict[str, Any]:
    """Project one catalog row without making saved evidence look live."""
    package = registry.get(case_id)
    if case_id in research_evidence.ALLOWED_IDS and package is not None:
        return {**_registry_discovery_case(package), **details}
    if case_id in _SAVED_EVIDENCE_IDS:
        return {
            "case_id": case_id,
            "title": TITLES[case_id],
            "tool": "mathcase_get_evidence",
            "availability": "package-replay" if case_id in research_evidence.ALLOWED_IDS else "saved-lean-goal-trace",
            "reason": "Read the pinned record and its replay boundary; the hosted service does not claim a fresh compile.",
            **details,
        }
    if case_id in _FINITE_NATIVE_IDS:
        return {
            "case_id": case_id,
            "title": TITLES[case_id],
            "tool": "mathcase_check_case",
            "availability": "live-finite-computation",
            **details,
        }
    return {
        "case_id": case_id,
        "title": TITLES[case_id],
        "tool": "mathcase_check_case",
        "availability": "live",
        **claim_labels.connector_labels(case_id),
        **details,
    }


def _registry_pointer(case_id: str) -> dict[str, Any]:
    package = registry.package_for_connector(case_id)
    if package is None:
        labels = claim_labels.connector_labels(case_id)
        return {
            "kind": "connector-only",
            "note": "This live connector predates the reproduction registry; no package relationship is inferred.",
            **labels,
        }
    return {
        "kind": "reproduction-package",
        "package_id": package["id"],
        "path": package["path"],
        "status": package["status"],
        "capability": package["capability"],
        "evidence_class": package["evidence_class"],
        "claim_class": package["claim_class"],
        "check_class": package["check_class"],
        "package_contract": registry.package_contract_summary(package.get("package_contract")),
        "pointers": package["pointers"],
    }


def registry_summary() -> dict[str, Any]:
    return registry.summary()


def _closed_numeric_equality(query: str) -> bool:
    """Recognize only closed numeric syntax for the rational arithmetic route."""
    candidate = decimal_arithmetic_v2.normalize_claim(query)
    if candidate.count("=") != 1:
        return False
    left, right = (part.strip().strip("?.,! ") for part in candidate.split("="))
    allowed = re.compile(r"[0-9.()+*/^ \t-]+")
    return bool(left and right and allowed.fullmatch(left) and allowed.fullmatch(right))


def _requires_extended_arithmetic(claim: Any) -> bool:
    if not isinstance(claim, str):
        return False
    normalized = decimal_arithmetic_v2.normalize_claim(claim)
    return normalized != claim.strip() or decimal_arithmetic_v2.DECIMAL_LITERAL.search(normalized) is not None


def _symbolic_or_theorem_intent(query: str) -> bool:
    return bool(
        re.search(r"[√²³]|\b(polynomial|irrational|primality|prime|theorem|prove|proof|goldbach|sqrt)\b", query)
        or re.search(r"\b[xy]\s*(?:\^\s*[0-9]+|[²³])|\b[0-9]+\s*[xy]|\b[xy]\s*[0-9]+", query)
    )


def _closed_numeric_question(query: str) -> bool:
    """Recognize "what is 3/4 + 1/8": a closed rational or decimal expression asked for."""
    match = re.fullmatch(r"what\s+is\s+(.+?)[?!. ]*", query.strip())
    if not match:
        return False
    expression = decimal_arithmetic_v2.normalize_claim(match.group(1).strip())
    return bool(
        re.fullmatch(r"[0-9.()+*/^ \t-]+", expression)
        and re.search(r"\d\s*[-+*/^]\s*[(\d.]", expression)
        and re.search(r"[/.]", expression)
        and not _plain_integer_question(query)
    )


def _plain_integer_question(query: str) -> bool:
    match = re.fullmatch(r"what\s+is\s+(.+?)[?!. ]*", query.strip())
    if not match:
        return False
    return bool(re.fullmatch(r"[0-9()+*^ \t]+", match.group(1).strip()))


def _sqrt2_rationality_intent(query: str) -> bool:
    root_two = re.search(r"√\s*2|sqrt\s*\(?\s*2|square root of two", query)
    rationality = re.search(r"\b(rational|irrational|rationality|irrationality)\b", query)
    return bool(root_two and rationality)


def _riemann_hypothesis_intent(query: str) -> bool:
    """Riemann hypothesis wording, the bare abbreviation RH, or the zeta zeros it is about."""
    return bool(
        re.search(
            r"\briemann\s+hypothesis\b|\bzeta(?:\s+function)?\s+zeros?\b|\bzeros?\s+of\s+(?:the\s+)?(?:riemann\s+)?zeta\b"
            r"|\bnon-?trivial\s+zeros?\b",
            query,
        )
        or re.fullmatch(r"\s*rh\s*[?!.]?\s*", query)
        or re.fullmatch(r"\s*(?:is|has|was)\s+rh\s+(?:been\s+)?(?:still\s+)?(?:open|solved|proved|proven|true)\s*[?!.]?\s*", query)
    )


def _find_case_legacy(question: str = "") -> dict:
    """Preserve the version-1 pipeline's original suggestion projection on replay."""
    if not isinstance(question, str) or len(question) > 500:
        raise projection.ConnectRefusal("QUESTION_INVALID", "Use at most 500 characters.")
    query = question.strip().casefold()
    registry_matches = []
    saved_matches = []
    if query:
        candidates = []
        saved_matches = []
        for saved in research_evidence.find_case(question, legacy=True)["data"]["matches"]:
            package = registry.get(saved["case_id"])
            saved_matches.append(_registry_discovery_case(package) if package is not None else saved)
        if recorded_lean.matches(query):
            saved_matches.append(recorded_lean.discovery_row())
        for module in (ising_recount, fractions, midpoint, probability, calculus, orbital):
            if module.find_case(query)["data"]["matches"]:
                candidates.append(module.CASE_ID)
        if integer_parity.parse_question(question) is not None:
            candidates.append(integer_parity.CASE_ID)
        if modular_descent.parse_question(question) is not None:
            candidates.append(modular_descent.CASE_ID)
        if ARITHMETIC in query or "=" in query or re.search(r"\b(arithmetic|rational|equality|calculate)\b", query):
            candidates.append(ARITHMETIC)
        if LINEAR in query or re.search(r"\b(smt|z3|linear|implication|inequality|counterexample)\b", query):
            candidates.append(LINEAR)
        if kit_order.CASE_ID in query or re.search(r"\b(kit|kits|pack|packs)\b", query):
            candidates.append(kit_order.CASE_ID)
        registry_matches = [_registry_discovery_case(row) for row in registry.search(query, legacy=True)]
    else:
        candidates = list(_LEGACY_TITLES)
    matches = [_catalog_match(key) for key in candidates]
    known = {row["case_id"] for row in matches}
    matches.extend(row for row in saved_matches if row["case_id"] not in known)
    known = {row["case_id"] for row in matches}
    matches.extend(row for row in registry_matches if row["case_id"] not in known)
    return projection.envelope({
        "matches": matches,
        "registry_matches": registry_matches,
        "registry": registry.summary(),
        "registry_cases": _registry_cases(),
        "flagship_replays": registered_replay.summary(),
    }, sources=["reproduction/CASE_REGISTRY.json"])


# A discovery reply names at most this many registry packages. A focused
# search (few packages) keeps every field; a broad one gets short rows. The
# full inventory is read a page at a time through mathcase_get_coverage.
REGISTRY_ROWS_PER_REPLY = 25
FULL_ROWS_UP_TO = 2
_DISCOVERY_ROW_FIELDS = ("case_id", "title", "availability", "tool", "live_checker")
INVENTORY_POINTER = {
    "tool": "mathcase_get_coverage",
    "sections": ["registry", "replays", "session"],
    "note": "Pass section to list every registry package or flagship replay, 10 rows per page (offset); read one with mathcase_get_evidence.",
}


_ERDOS_PROBLEM = re.compile(
    r"\berd[oő]s(?:\s+problems?)?[\s_#:]*(\d{1,5})(?![\d/^*+=.\-])|erdosproblems\.com/(\d{1,5})\b",
    re.IGNORECASE,
)
_NO_CASE_YET = "No MathCase case for that problem yet."


def _external_id_lookup(question: str) -> dict[str, Any] | None:
    """Answer an Erdős problem number or a formal-conjectures declaration with the matching cases.

    Returns None when the question names neither. Otherwise the report lists
    the registry cases whose external_ids match, or says plainly that there is
    no case yet. It says which statement a case checks and nothing about
    whether the problem is open or solved.
    """
    erdos_numbers = {int(group) for match in _ERDOS_PROBLEM.finditer(question) for group in match.groups() if group}
    tokens = {token.casefold() for token in re.findall(r"[A-Za-z_][A-Za-z0-9_.]*", question)}
    arxiv_ids = set(re.findall(r"\b\d{4}\.\d{4,5}\b", question))
    oeis_ids = {token.upper() for token in re.findall(r"\bA\d{6}\b", question, re.IGNORECASE)}
    cases = []
    for row in registry.entries():
        ids = row.get("external_ids")
        if not ids:
            continue
        source = ids["formal_conjectures"]
        declaration = source["declaration"].casefold()
        reasons = []
        if ids["erdos_problem"] in erdos_numbers:
            reasons.append(f"Erdős problem {ids['erdos_problem']}")
        if declaration in tokens or declaration.rsplit(".", 1)[-1] in tokens:
            reasons.append(f"formal-conjectures declaration {source['declaration']}")
        reasons += [f"arXiv {value}" for value in ids["arxiv"] if value in arxiv_ids]
        reasons += [f"OEIS {value}" for value in ids["oeis"] if value.upper() in oeis_ids]
        if reasons:
            cases.append({
                "case_id": row["id"],
                "matched": reasons,
                "relation": ids["relation"],
                "erdos_problem": ids["erdos_problem"],
                "formal_conjectures": dict(source),
            })
    if not cases and not erdos_numbers:
        return None
    report: dict[str, Any] = {
        "status": "MATCH" if cases else "NO_MATHCASE_CASE_YET",
        "cases": cases,
        "note": (
            "The relation says which statement the case checks (same-statement, finite-instances or source-audit). "
            "It says nothing about whether the problem is open or solved."
        ),
    }
    if not cases:
        report["message"] = _NO_CASE_YET
        report["asked_erdos_problems"] = sorted(erdos_numbers)
    return report


def _catalog_counts(typed_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """The numbers a reader meets for "the catalog", each named for what it counts."""
    summary = registry.summary()
    return {
        "typed_cases": len(typed_rows),
        "registry_packages": summary["packages"],
        "runnable_packages": summary["runnable"],
        "documented_packages": summary["documented"],
        "cataloged_packages": summary["cataloged"],
        "note": (
            "typed_cases are the checks mathcase_check_case runs from typed input. "
            "registry_packages are evidence packages in the repository; list them with mathcase_get_coverage. "
            "runnable_packages are named by a top-level public runner, documented_packages by the reference files "
            "(each keeps its own checker where it has one), and cataloged_packages are those listed in "
            "reproduction/CASE_CATALOG.md. These count different things and are not the same list."
        ),
    }


def _bound_registry_rows(
    matches: list[dict[str, Any]], registry_matches: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    """Keep discovery replies small without changing their order.

    Returns the matches, the registry matches (at most 25 each) and how many
    registry matches the question found before the cap.
    """
    shown = {row["case_id"] for row in registry_matches[:REGISTRY_ROWS_PER_REPLY]}
    package_rows = {row["case_id"] for row in matches if isinstance(row.get("package_id"), str)}
    short_rows = len(shown | package_rows) > FULL_ROWS_UP_TO

    def fit(row: dict[str, Any]) -> dict[str, Any]:
        return {key: row[key] for key in _DISCOVERY_ROW_FIELDS if key in row} if short_rows else row

    bounded: list[dict[str, Any]] = []
    for row in matches:
        if isinstance(row.get("package_id"), str):
            # A registry package: only the rows the reply names directly.
            if row["case_id"] not in shown and len(shown) >= REGISTRY_ROWS_PER_REPLY:
                continue
            shown.add(row["case_id"])
            row = fit(row)
        bounded.append(row)
    listed = {row["case_id"] for row in bounded}
    # A package is described once, in matches. registry_matches keeps the
    # ranking and names each package that matches already lists by id.
    ranked = [
        {"case_id": row["case_id"]} if short_rows and row["case_id"] in listed else fit(row)
        for row in registry_matches[:REGISTRY_ROWS_PER_REPLY]
    ]
    return bounded, ranked, len(registry_matches)


INVENTORY_PAGE_ROWS = 10


def inventory_page(section: str, offset: int = 0) -> dict:
    """Return one page of the full registry inventory or the flagship replays."""
    if section == "registry":
        rows = _registry_cases()
    elif section == "replays":
        rows = registered_replay.summary()
    else:
        raise projection.ConnectRefusal(
            "COVERAGE_SECTION_UNSUPPORTED", "Use section registry, replays or session, or leave it empty for the coverage map.",
        )
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise projection.ConnectRefusal("COVERAGE_OFFSET_INVALID", "Use a whole-number offset of 0 or more.")
    page = rows[offset:offset + INVENTORY_PAGE_ROWS]
    data: dict[str, Any] = {"section": section, "total": len(rows), "offset": offset, "rows": page}
    if offset + len(page) < len(rows):
        data["next_offset"] = offset + len(page)
    return projection.envelope(data, sources=["reproduction/CASE_REGISTRY.json"])


def _registry_cases() -> list[dict[str, Any]]:
    """Project the package inventory without making archives look live."""
    return [
        _registry_discovery_case(row)
        for row in registry.entries()
    ]


def _registry_discovery_case(row: dict[str, Any]) -> dict[str, Any]:
    """Keep the list response bounded; full pointers belong to get_evidence."""
    package_id = row["id"]
    live = registered_replay.is_live(package_id) and row["status"] == "runnable"
    if live:
        availability = "live"
        tool = "mathcase_check_case"
        checker_surface = "mathcase_check_case with inputs {action: run}"
    elif package_id in registered_replay.FLAGSHIPS or row["status"] == "runnable":
        availability = "package-replay"
        tool = "mathcase_get_evidence"
        checker_surface = "package-local replay; not a live catalog checker"
    else:
        availability = "explain-only"
        tool = "mathcase_get_evidence"
        checker_surface = "documentation and source pointers; no live checker"
    return {
        "case_id": package_id,
        "package_id": package_id,
        "title": row["title"],
        "purpose": row["purpose"],
        "status": row["status"],
        "capability": row["capability"],
        "evidence_class": row["evidence_class"],
        "claim_class": row["claim_class"],
        "check_class": row["check_class"],
        "runner_wired": row["runner_wired"],
        "availability": availability,
        "live_checker": live,
        "tool": tool,
        "path": row["path"],
        "replay_command": row["pointers"].get("replay_command", ""),
    }


def _registry_case(row: dict[str, Any]) -> dict[str, Any]:
    """Return one honest discovery row for a retained reproduction package."""
    package_id = row["id"]
    # A native adapter is not enough to make a documented/archive entry look
    # live.  The registry status is the release gate; documented packages may
    # still be replayed through the envelope, but remain package-replay in the
    # user-facing catalog until their runnable status is restored.
    live = registered_replay.is_live(package_id) and row["status"] == "runnable"
    if live:
        availability = "live"
        tool = "mathcase_check_case"
        checker_surface = "mathcase_check_case with inputs {action: run}"
    elif package_id in registered_replay.FLAGSHIPS or row["status"] == "runnable":
        availability = "package-replay"
        tool = "mathcase_get_evidence"
        checker_surface = "package-local replay; not a live catalog checker"
    else:
        availability = "explain-only"
        tool = "mathcase_get_evidence"
        checker_surface = "documentation and source pointers; no live checker"
    return {
        "case_id": package_id,
        "package_id": package_id,
        "title": row["title"],
        "purpose": row["purpose"],
        "status": row["status"],
        "capability": row["capability"],
        "evidence_class": row["evidence_class"],
        "claim_class": row["claim_class"],
        "check_class": row["check_class"],
        "runner_wired": row["runner_wired"],
        "availability": availability,
        "live_checker": live,
        "tool": tool,
        "checker_surface": checker_surface,
        "path": row["path"],
        "pointers": row["pointers"],
        "replay_command": row["pointers"].get("replay_command", ""),
        "package_contract": registry.package_contract_summary(row.get("package_contract")),
    }


def find_case(question: str = "") -> dict:
    if not isinstance(question, str) or len(question) > 500:
        raise projection.ConnectRefusal("QUESTION_INVALID", "Use at most 500 characters.")
    query = question.strip().casefold()
    ramsey_pairs = registry.ramsey_pairs(query)
    ramsey_record_match = False
    registry_matches = []
    saved_matches = []
    parity_claim = None
    if query:
        broad_theorem = bool(re.search(r"\b(prove|proof|theorem|conjecture|every|always|goldbach)\b|\bfor all\b", query))
        ratio_shape = bool(
            (
                re.search(r"\b(?:ratio|ratios|proportion|proportions)\b", query)
                and re.search(r"\d\s*:\s*\d", query)
            )
            or re.search(r"\breduce\s+\d+\s*:\s*\d+\b", query)
        )
        candidates = []
        saved_matches = []
        for saved in research_evidence.find_case(question)["data"]["matches"]:
            package = registry.get(saved["case_id"])
            saved_matches.append(_registry_discovery_case(package) if package is not None else saved)
        if recorded_lean.matches(query):
            saved_matches.append(recorded_lean.discovery_row())
        parity_claim = integer_parity.parse_question(question)
        descent_claim = modular_descent.parse_question(question)
        if parity_claim is not None:
            candidates.append(integer_parity.CASE_ID)
        if descent_claim is not None:
            candidates.append(modular_descent.CASE_ID)
        if not broad_theorem:
            for module in (ising_recount, fractions, midpoint, probability, calculus, orbital, integer_factors, quadratic_roots, concrete_math):
                if module is fractions and not re.search(
                    r"\b(fraction|fractions|egyptian|denominator)\b|4\s*/\s*n|unit fraction", query
                ):
                    continue
                if module is calculus and not (
                    calculus.CASE_ID in query or re.search(r"\b(derivative|differentiate|differentiat(?:e|ing))\b", query)
                ):
                    continue
                if module.find_case(query)["data"]["matches"]:
                    candidates.append(module.CASE_ID)
            if ratio_shape:
                candidates.append(ratios_rates.CASE_ID)
            if re.search(r"\b(?:squared|cubed|power|powers|exponent|exponents|raised\s+to)\b", query):
                candidates.append(exponents_roots.CASE_ID)
            if re.search(r"\b(?:log|logarithm|logarithms)\s+(?:base|of)\b", query) or re.search(r"\blog\s*\d+\s*\(", query):
                candidates.append(exponents_roots.CASE_ID)
            arithmetic_words = re.search(r"\b(arithmetic|rational equality|calculate)\b", query)
            if (
                ARITHMETIC in query or _closed_numeric_equality(query) or _closed_numeric_question(query)
                or (arithmetic_words and not _symbolic_or_theorem_intent(query))
            ):
                candidates.append(ARITHMETIC)
            explicit_integer_inequality = (
                re.search(r"\b(integer|integers)\b", query)
                and (re.search(r"<=|>=|<|>|\b(inequality|inequalities|implies)\b", query))
            )
            if LINEAR in query or re.search(r"\b(smt|z3|linear|implication|inequality|counterexample)\b", query) or explicit_integer_inequality:
                candidates.append(LINEAR)
            if kit_order.CASE_ID in query or re.search(r"\b(kit|kits|pack|packs)\b", query):
                candidates.append(kit_order.CASE_ID)
        preferred_short_case = _short_query_preference(query)
        if preferred_short_case and preferred_short_case not in candidates:
            candidates.insert(0, preferred_short_case)
        if _closed_numeric_equality(query) or _closed_numeric_question(query):
            registry_matches = []
        elif _sqrt2_rationality_intent(query):
            package = registry.get("prime-sqrt2-source-replay-v1")
            registry_matches = [_registry_discovery_case(package)] if package is not None else []
        elif _riemann_hypothesis_intent(query):
            # "Is the Riemann hypothesis true?" and "Prove the Riemann hypothesis"
            # name the one package that audits the upstream proof's sources.
            package = registry.get("riemann-source-audit-v1")
            registry_matches = [_registry_discovery_case(package)] if package is not None else []
        elif ratio_shape:
            # A typed ratio is already routed to the structured ratio checker;
            # broad registry token search would otherwise surface unrelated
            # package descriptions containing the word "ratio".
            registry_matches = []
        elif not broad_theorem or len(ramsey_pairs) == 1:
            registry_matches = [_registry_discovery_case(row) for row in registry.search(query)]
            if not registry_matches and "collatz" in query and not ramsey_pairs:
                # Keep a named Collatz record visible for concrete-instance
                # questions without pretending the instance was checked.
                registry_matches = [
                    _registry_discovery_case(row)
                    for row in registry.entries()
                    if "collatz" in str(row.get("id", "")).casefold()
                ][:5]
        plain_integer_question = _plain_integer_question(query)
    else:
        candidates = list(TITLES)
        plain_integer_question = False
    candidates = list(dict.fromkeys(candidates))
    if query and ratio_shape and ratios_rates.CASE_ID in candidates:
        candidates.insert(0, candidates.pop(candidates.index(ratios_rates.CASE_ID)))
    matches = [
        (_structured_discovery_case(key) if key in _STRUCTURED_DISCOVERY else _catalog_match(
            key,
            **({"routing_note": "Candidate only. Supply finite lower and upper bounds for every variable in the typed input; discovery does not infer them."} if key == LINEAR else {}),
            **({"routing_note": (
                "Closed arithmetic question. Start a pipeline with it for the exact value, or state an equality such as 3/4 + 1/8 = 7/8 and pass that as claim here; it does not claim a proof."
                if _closed_numeric_question(query) else
                "Closed numeric equality detected. Pass this exact question as claim for an exact true/false arithmetic receipt; it does not claim a proof."
            )} if key == ARITHMETIC else {}),
        ))
        for key in candidates
    ]
    if parity_claim is not None:
        for row in matches:
            if row["case_id"] == integer_parity.CASE_ID:
                row["conclusion_parity"] = parity_claim["conclusion_parity"]
    if query and plain_integer_question:
        matches.insert(0, {
            "case_id": "plain-text-pipeline",
            "title": "Evaluate a closed integer arithmetic question",
            "tool": "mathcase_start_pipeline",
            "availability": "candidate",
            "reason": "Start a pipeline for an exact interpretation; this is not a Lean receipt.",
        })
    known = {row["case_id"] for row in matches}
    matches.extend(row for row in saved_matches if row["case_id"] not in known)
    known = {row["case_id"] for row in matches}
    matches.extend(row for row in registry_matches if row["case_id"] not in known)
    matches, registry_matches, registry_total = _bound_registry_rows(matches, registry_matches)
    data = {
        "matches": matches,
        "registry_matches": registry_matches,
        "registry": registry.summary(),
        "inventory": {**INVENTORY_POINTER, "sections": list(INVENTORY_POINTER["sections"])},
    }
    data["registry_matches_total"] = registry_total
    lookup = _external_id_lookup(question) if query else None
    if lookup is not None:
        data["external_id_lookup"] = lookup
        # The question names an external problem, so the matches are exactly the
        # cases that carry that ID: a word in the question ("Erdős") must not
        # pull in unrelated cases that merely share it.
        wanted = [case["case_id"] for case in lookup["cases"]]
        data["matches"] = [_registry_discovery_case(registry.get(case_id)) for case_id in wanted]
        data["registry_matches"] = [_registry_discovery_case(registry.get(case_id)) for case_id in wanted]
        data["registry_matches_total"] = len(wanted)
        candidates = candidates or ["external-id-lookup"]
        if not lookup["cases"]:
            data["question_routing"] = {
                "status": "NO_MATHCASE_CASE_YET",
                "reason_code": "EXTERNAL_PROBLEM_NO_CASE",
                "next_step": _NO_CASE_YET + " No checker ran.",
            }
    if not query:
        data["counts"] = _catalog_counts([row for row in matches if not isinstance(row.get("package_id"), str)])
    if len(ramsey_pairs) == 1 and not _sqrt2_rationality_intent(query) and not _riemann_hypothesis_intent(query):
        # Saved-evidence and external-ID discovery can also return a Ramsey
        # record. Classify what was actually returned, not just token matches.
        for match in data["matches"]:
            package = registry.get(match["case_id"])
            if package is not None and ramsey_pairs.issubset(registry.ramsey_pairs(
                " ".join((package.get("title", ""), package.get("purpose", "")))
            )):
                ramsey_record_match = True
                break
    if ramsey_record_match:
        first, second = next(iter(ramsey_pairs))
        data["question_routing"] = {
            "status": "MATCHING_RECORDS_ONLY",
            "reason_code": "RAMSEY_LOWER_BOUND_RECORDS",
            "next_step": f"These records concern known lower bounds for R({first},{second}). They do not determine its exact value. No checker ran during this search.",
        }
    elif query and not candidates and not saved_matches and not plain_integer_question and not _sqrt2_rationality_intent(query) and not _riemann_hypothesis_intent(query):
        broad_theorem = bool(re.search(r"\b(prove|proof|theorem|conjecture|every|always|goldbach)\b|\bfor all\b", query))
        data["question_routing"] = {
            "status": "NO_TYPED_CHECKER_MATCH",
            "reason_code": "BROAD_THEOREM_NOT_SUPPORTED" if broad_theorem else "NO_SUPPORTED_CHECKER_MATCH",
            "next_step": (
                "No whole-theorem checker is routed here. Reduce the question to a specific finite or bounded claim; no general theorem was checked."
                if broad_theorem
                else "Clarify the variables, domains, assumptions, and exact requested conclusion; no checker ran."
            ),
        }
    result = projection.envelope(
        data,
        sources=["reproduction/CASE_REGISTRY.json"],
    )
    records = _intake_records()
    return records.attach(result, question) if records else result


def _unsupported() -> projection.ConnectRefusal:
    return projection.ConnectRefusal("CASE_UNSUPPORTED", "Use mathcase_find_case to list supported case IDs.")


def _intake_records():
    """The intake record reader, where it is shipped.

    The browser board carries neither this module nor the records, and the engine
    revision it loads does not hold them, so the import is optional.
    """
    try:
        return importlib.import_module("mathcase.connect.records")
    except ModuleNotFoundError as exc:
        if exc.name != "mathcase.connect.records":
            raise
        return None


def intake_state() -> dict:
    """Whether intake records are served here, for get_coverage."""
    records = _intake_records()
    return records.state() if records else {"reader": "absent"}


def get_evidence(case_id: str) -> dict:
    if isinstance(case_id, str) and case_id.startswith("intake:"):
        records = _intake_records()
        if records is None:
            raise projection.ConnectRefusal(
                "INTAKE_UNAVAILABLE",
                "This deployment does not carry the intake record reader, so it cannot say anything about this record.",
            )
        return records.get_evidence(case_id)
    if case_id == recorded_lean.CASE_ID:
        return recorded_lean.get_evidence()
    if case_id in research_evidence.ALLOWED_IDS and registry.get(case_id) is None:
        return research_evidence.get_evidence(case_id)
    if case_id == integer_parity.CASE_ID:
        return _label_result(integer_parity.evidence(), case_id)
    if case_id == modular_descent.CASE_ID:
        return _label_result(modular_descent.evidence(), case_id)
    if case_id == ising_recount.CASE_ID:
        return _label_result(ising_recount.get_evidence(case_id), case_id)
    if case_id == fractions.CASE_ID:
        result = fractions.get_evidence(case_id)
        result["data"]["registry"] = _registry_pointer(case_id)
        return _label_result(result, case_id)
    if case_id == midpoint.CASE_ID:
        result = midpoint.get_evidence(case_id)
        coordinate = {"type": "array", "minItems": 2, "maxItems": 2, "items": {"type": "integer"}}
        result["data"]["input_schema"] = {
            "type": "object", "properties": {key: coordinate for key in ("A", "B", "C")},
            "required": ["A", "B", "C"], "additionalProperties": False,
        }
        result["data"]["registry"] = _registry_pointer(case_id)
        return _label_result(result, case_id)
    if case_id in (probability.CASE_ID, calculus.CASE_ID, orbital.CASE_ID,
                   integer_factors.CASE_ID, quadratic_roots.CASE_ID):
        module = {
            probability.CASE_ID: probability,
            calculus.CASE_ID: calculus,
            orbital.CASE_ID: orbital,
            integer_factors.CASE_ID: integer_factors,
            quadratic_roots.CASE_ID: quadratic_roots,
        }[case_id]
        result = module.get_evidence(case_id)
        result["data"]["registry"] = _registry_pointer(case_id)
        return _label_result(result, case_id)
    if case_id == concrete_math.CASE_ID:
        result = concrete_math.get_evidence(case_id)
        result["data"]["registry"] = _registry_pointer(case_id)
        return _label_result(result, case_id)
    if case_id == LINEAR:
        from mathcase.connect import linear_smt
        result = linear_smt.evidence()
        result["data"]["interpretation"] = (
            "TRUE means the premises are feasible and Z3 reported the negated conclusion unsatisfiable within "
            "the time limit; that is the solver's report, and its proof was not checked. FALSE includes Z3's "
            "integer counterexample; replaying the receipt checks it by arithmetic. Infeasible premises and unknown outcomes have "
            "separate statuses.")
        result["data"]["registry"] = _registry_pointer(case_id)
        return _label_result(result, case_id)
    if case_id == kit_order.CASE_ID:
        result = kit_order.evidence()
        result["data"]["registry"] = _registry_pointer(case_id)
        return _label_result(result, case_id)
    if registry.get(case_id) is not None:
        return _package_evidence(case_id)
    if case_id != ARITHMETIC:
        raise _unsupported()
    result = projection.envelope({
        "case_id": ARITHMETIC, "scope": "Closed equalities of exact rational expressions.",
        "example_input": {"claim": "(7/12 + 5/18) * 36 = 31"},
        "citation": decimal_arithmetic_v2.SOURCE,
    }, sources=[decimal_arithmetic_v2.SOURCE, decimal_arithmetic.SOURCE, receipt_tools.SOURCE])
    result["data"]["registry"] = _registry_pointer(case_id)
    return _label_result(result, case_id)


_REGISTERED_RUN_SCHEMA = {
    "type": "object",
    "description": "Send exactly {\"action\": \"run\"}; an empty object is refused with REGISTERED_INPUT_INVALID.",
    "properties": {"action": {"type": "string", "enum": ["run"]}},
    "required": ["action"],
    "additionalProperties": False,
}


def _package_evidence(case_id: str) -> dict:
    package = registry.get(case_id)
    if package is None:
        raise _unsupported()
    row = _registry_case(package)
    live = row["live_checker"]
    bridge = registered_replay.describe(case_id) if case_id in registered_replay.BRIDGE_RECORDS else None
    bridge_contract = None
    if bridge is not None:
        bridge_contract = {
            "command": bridge["command"],
            # What check_case accepts for a registered package is exactly {"action": "run"}; the
            # package's own inputs (usually none) are kept apart, so the two never read as one.
            "input_schema": _REGISTERED_RUN_SCHEMA if live else bridge.get("input_schema"),
            "package_native_inputs": bridge.get("input_schema"),
            "receipt_format": bridge.get("receipt_format"),
            "evidence_class": bridge.get("evidence_class"),
            "claim_class": package["claim_class"],
            "check_class": package["check_class"],
            "source": bridge.get("source"),
            "toolchain": bridge.get("toolchain"),
            "claim_boundary": bridge.get("claim_boundary"),
        }
    readme = package["pointers"].get("readme", "")
    replay_command = bridge["command"] if bridge is not None else package["pointers"].get("replay_command", "")
    if live:
        changed_input = {
            "available": True,
            "mode": "live-checker",
            "instruction": (
                "Change one declared input in a disposable request, run the bounded checker again, "
                "and replay the new receipt. Keep the original receipt unchanged."
            ),
        }
    elif row["availability"] == "package-replay":
        changed_input = {
            "available": False,
            "mode": "package-local",
            "instruction": (
                "This catalog does not expose a changed-input action. If the package README permits it, "
                "use a disposable copy and its pinned command; do not present the archive as a live check."
            ),
        }
    else:
        changed_input = {
            "available": False,
            "mode": "explain-only",
            "instruction": "No checker action is exposed; inspect the source pointers and leave the claim open.",
        }
    return projection.envelope(
        {
            "case_id": case_id,
            "package_id": case_id,
            "title": package["title"],
            "purpose": package["purpose"],
            "status": package["status"],
            "capability": package["capability"],
            "evidence_class": package["evidence_class"],
            "claim_class": package["claim_class"],
            "check_class": package["check_class"],
            # Live package adapters participate in the same explanation audit
            # as native connectors.  Keep the scope and example input explicit
            # here; package metadata alone must not be inferred as a proof.
            "scope": (bridge_contract or {}).get("claim_boundary") or package["purpose"],
            "example_input": {"action": "run"} if live else None,
            "citation": (bridge_contract or {}).get("source", {}).get("readme")
            if bridge_contract
            else readme,
            "path": package["path"],
            "pointers": package["pointers"],
            "bridge": bridge_contract,
            "availability": row["availability"],
            "live_checker": row["live_checker"],
            "presentation": {
                "quick_answer": f"{package['title']} ({row['availability']}).",
                "why_it_matters": package["purpose"],
                "guided_path": [
                    "Read the package purpose and evidence class.",
                    "Open the pinned README and inputs before running anything.",
                    "Use the package replay command and keep its receipt unchanged.",
                    "Compare the result with the stated claim boundary.",
                ],
                "technical_detail": {
                    "status": package["status"],
                    "capability": package["capability"],
                    "evidence_class": package["evidence_class"],
                    "claim_class": package["claim_class"],
                    "check_class": package["check_class"],
                    "replay_command": replay_command,
                    "receipt_format": (bridge_contract or {}).get("receipt_format", package["pointers"].get("receipt_format", {
                        "kind": "package-native-undisclosed",
                        "extensions": [],
                        "verification": "Use the package README and its pinned checker.",
                    })),
                },
                "replay": {
                    "availability": row["availability"],
                    "readme_path": readme,
                    "command": replay_command,
                    "receipt_paths": list(package["pointers"].get("receipts", [])),
                    "receipt_format": (bridge_contract or {}).get("receipt_format", package["pointers"].get("receipt_format")),
                    "bridge": bridge_contract,
                },
                "changed_input": changed_input,
            },
            "action": (
                "Call mathcase_check_case with inputs {action: run}, then pass data.receipt to mathcase_replay."
                if live
                else "Read the package README and run its pinned replay command; this inventory entry is not a live check_case route."
            ),
        },
        sources=["reproduction/CASE_REGISTRY.json"],
    )


def _label_result(result: dict, case_id: str) -> dict:
    """Attach trust labels beside a result without changing its receipt bytes."""
    data = result.get("data") if isinstance(result, dict) else None
    if not isinstance(data, dict):
        return result
    package = registry.get(case_id)
    labels = (
        {key: package[key] for key in ("claim_class", "check_class")}
        if package is not None
        else claim_labels.connector_labels(case_id)
    )
    data.update(labels)
    return result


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


def check_case(case_id: str, inputs: dict[str, Any]) -> dict:
    if not isinstance(inputs, dict):
        raise projection.ConnectRefusal("CASE_INPUT_INVALID", "Supply inputs as a JSON object.")
    if case_id in case.CASES:
        # Use the packet checker as the single input validator for these two cases.
        result, packet = case.check_and_capture(case_id, inputs)
        result["data"]["case_packet"] = packet
        return _label_result(result, case_id)
    if case_id == ARITHMETIC:
        if inputs.keys() != {"claim"}:
            raise projection.ConnectRefusal("ARITHMETIC_INPUT_INVALID", "Supply one field named claim.")
        return _label_result(decimal_arithmetic_v2.check_arithmetic(inputs["claim"]), case_id)
    if case_id == LINEAR:
        from mathcase.connect import linear_smt
        return _label_result(linear_smt.check(inputs), case_id)
    if case_id == kit_order.CASE_ID:
        return _label_result(kit_order.check(inputs), case_id)
    if case_id == probability.CASE_ID:
        return _label_result(probability.check(inputs), case_id)
    if case_id == calculus.CASE_ID:
        return _label_result(calculus.check(inputs), case_id)
    if case_id == orbital.CASE_ID:
        return _label_result(orbital.check(inputs), case_id)
    if case_id == integer_factors.CASE_ID:
        return _label_result(integer_factors.check(inputs), case_id)
    if case_id == quadratic_roots.CASE_ID:
        return _label_result(quadratic_roots.check(inputs), case_id)
    if case_id == concrete_math.CASE_ID:
        return _label_result(concrete_math.check(inputs), case_id)
    if case_id == integer_parity.CASE_ID:
        return _label_result(integer_parity.check(inputs), case_id)
    if case_id == modular_descent.CASE_ID:
        return _label_result(modular_descent.check(inputs), case_id)
    if case_id == ising_recount.CASE_ID:
        return _label_result(ising_recount.check(inputs), case_id)
    if case_id == recorded_lean.CASE_ID:
        raise projection.ConnectRefusal(
            "CASE_SAVED_EVIDENCE_ONLY",
            "This case exposes a pinned saved record; use mathcase_get_evidence and its replay boundary instead of a hosted fresh check.",
        )
    package = registry.get(case_id)
    if package is not None:
        if registered_replay.is_live(case_id) and package["status"] == "runnable":
            if inputs != {"action": "run"}:
                raise projection.ConnectRefusal(
                    "REGISTERED_INPUT_INVALID",
                    "Registered package checks require exactly {\"action\": \"run\"}; package-native inputs are documented separately.",
                )
            receipt = registered_replay.run(case_id)
            return projection.envelope(
                {
                    "case_id": case_id,
                    "status": receipt["status"],
                    "verdict": "REGISTERED_REPLAY_PASS" if receipt["status"] == "PASS" else receipt["status"],
                    "receipt": receipt,
                    "board_url": None,
                    "claim_boundary": receipt["claim_boundary"],
                    "claim_class": package["claim_class"],
                    "check_class": package["check_class"],
                },
                sources=[f"reproduction/{case_id}/README.md"],
            )
        raise projection.ConnectRefusal(
            "PACKAGE_NOT_LIVE",
            f"{case_id} is {package['status']} ({package['capability']}); run its package-local replay command instead of check_case.",
        )
    raise _unsupported()


_SOLVER_METADATA_REFUSAL = "The saved solver metadata does not match this verifier."
_PLAIN_VERSION = re.compile(r"[0-9A-Za-z. +_-]{1,40}")


def _name_solver_versions(refusal: projection.ConnectRefusal, packet: dict[str, Any]) -> projection.ConnectRefusal | None:
    """Re-word the solver-metadata refusal so it names both versions.

    The linear-integer checker's bytes are registered for historical receipts, so the
    wording is added here and the checker stays as it was. Returns None for any other
    refusal, and when the saved version is not plain text (it is never echoed back)."""
    if refusal.code != "REPLAY_MISMATCH" or refusal.why != _SOLVER_METADATA_REFUSAL:
        return None
    from mathcase.connect import formal_verifier
    solver = packet.get("solver")
    saved = solver.get("version") if isinstance(solver, dict) else None
    current = formal_verifier._solver_metadata(1_000)["version"]
    if not isinstance(saved, str) or saved == current or not _PLAIN_VERSION.fullmatch(saved):
        return None
    return projection.ConnectRefusal(
        "REPLAY_MISMATCH",
        f"The receipt was made with Z3 {saved.removeprefix('Z3 ')} and this verifier runs Z3 {current}. "
        "Replay it with the version that made it.")


def replay(packet: dict[str, Any]) -> dict:
    if not isinstance(packet, dict):
        raise projection.ConnectRefusal("REPLAY_INVALID", "Supply the whole receipt or case packet.")
    schema = packet.get("schema", packet.get("schema_version"))
    def labeled(result: dict) -> dict:
        data = result.get("data") if isinstance(result, dict) else None
        if not isinstance(data, dict):
            return result
        case_id = packet.get("case_id")
        package_id = packet.get("package_id") if schema == registered_replay.SCHEMA else None
        if not isinstance(package_id, str) and isinstance(case_id, str) and registry.get(case_id) is not None:
            package_id = case_id
        if isinstance(package_id, str) and registry.get(package_id) is not None:
            labels = {key: registry.get(package_id)[key] for key in ("claim_class", "check_class")}
        else:
            labels = claim_labels.connector_labels(str(case_id or schema))
        # The catalog owns these labels.  A replayed envelope may carry stale
        # or caller-supplied metadata, but it must never override the
        # registry/connector classification derived from the checked case.
        data.update(labels)
        return result
    if schema == kit_order.SCHEMA:
        return labeled(kit_order.replay(packet))
    from mathcase.connect import pipeline
    if schema == pipeline.MOTION_RECEIPT_SCHEMA:
        return labeled(pipeline.replay_motion_receipt(packet))
    if schema == receipt_adapter.SCHEMA:
        return labeled(receipt_adapter.verify_packet(packet, replay))
    if schema == case.SCHEMA:
        return labeled(case.verify_case(packet))
    if schema == receipt_tools.SCHEMA:
        return labeled(receipt_tools.verify_arithmetic_receipt(packet))
    if schema in {decimal_arithmetic.SCHEMA, decimal_arithmetic_v2.SCHEMA}:
        return labeled(decimal_arithmetic_v2.verify_arithmetic_receipt(packet))
    if schema == registered_replay.SCHEMA:
        return labeled(registered_replay.verify(packet))
    if schema in {guided_loop.LEGACY_RECEIPT_SCHEMA, guided_loop.RECEIPT_SCHEMA}:
        replayed = guided_loop.replay_receipt(packet)
        return labeled(projection.envelope(
            {"verdict": "RECEIPT_VERIFIED", "status": replayed["status"], "receipt": replayed["receipt"],
             "receipt_sha256": replayed["receipt_sha256"], "board_url": None},
            sources=["mathcase/connect/guided_loop.py"],
        ))
    if schema == probability.SCHEMA:
        return labeled(probability.replay(packet))
    if schema in {calculus.SCHEMA, calculus.SYMBOLIC_SCHEMA}:
        return labeled(calculus.replay(packet))
    if schema == orbital.SCHEMA:
        return labeled(orbital.replay(packet))
    if schema == integer_factors.SCHEMA:
        return labeled(integer_factors.replay(packet))
    if schema in quadratic_roots.RECEIPT_SCHEMAS:
        return labeled(quadratic_roots.replay(packet))
    if schema in {concrete_math.SCHEMA, concrete_math.SCHEMA_V2}:
        # Both concrete schemas canonicalize exact decimal inputs as fraction
        # strings.  Recompute through the public checker after translating
        # only terminating fractions, including values nested in lists such
        # as mean(...), then compare the fresh receipt byte-for-byte.
        recompute = copy.deepcopy(packet)
        recompute["arguments"] = _decimalize_terminating_arguments(
            recompute.get("arguments"), path="arguments"
        )
        checked = concrete_math.check({key: recompute.get(key) for key in ("operation", "arguments", "expected")})
        fresh = checked["data"]["receipt"]
        if json.dumps(packet, sort_keys=True, separators=(",", ":")) != json.dumps(fresh, sort_keys=True, separators=(",", ":")):
            raise projection.ConnectRefusal("REPLAY_MISMATCH", "The saved concrete-math receipt differs from exact recomputation.")
        return labeled(projection.envelope({"verdict": "RECEIPT_VERIFIED", "case_id": concrete_math.CASE_ID,
                                            "receipt": fresh, "board_url": checked["data"]["board_url"],
                                            "scope": concrete_math.SCOPE}, sources=[concrete_math.SOURCE]))
    if schema == structured_math.SCHEMA:
        return labeled(structured_math.replay(packet))
    if schema == algebra.SCHEMA:
        return labeled(algebra.replay(packet))
    if schema == number_theory.SCHEMA:
        return labeled(number_theory.replay(packet))
    if schema == sequences_series.SCHEMA:
        return labeled(sequences_series.replay(packet))
    if schema == calculus_structured.SCHEMA:
        return labeled(calculus_structured.replay(packet))
    if schema == matrices.SCHEMA:
        return labeled(matrices.replay(packet))
    if schema == statistics_probability.SCHEMA:
        return labeled(statistics_probability.replay(packet))
    if schema == geometry_units.SCHEMA:
        return labeled(geometry_units.replay(packet))
    if schema == ratios_rates.SCHEMA:
        return labeled(ratios_rates.replay(packet))
    if schema == linear_systems.SCHEMA:
        return labeled(linear_systems.replay(packet))
    if schema == exponents_roots.SCHEMA:
        return labeled(exponents_roots.replay(packet))
    if schema == trigonometry.SCHEMA:
        return labeled(trigonometry.replay(packet))
    if schema == complex_numbers.SCHEMA:
        return labeled(complex_numbers.replay(packet))
    if schema == finite_claims.SCHEMA:
        return labeled(finite_claims.replay(packet))
    if schema == integer_parity.SCHEMA:
        return labeled(integer_parity.replay(packet))
    if schema == modular_descent.SCHEMA:
        return labeled(modular_descent.replay(packet))
    if schema == ising_recount.SCHEMA:
        return labeled(ising_recount.replay(packet))
    if schema == prime_sqrt2.SCHEMA:
        return labeled(prime_sqrt2.replay(packet))
    if schema == fractions.SCHEMA:
        inputs = {key: packet.get(key) for key in ("n", "denominators")}
        result = check_case(fractions.CASE_ID, inputs)
    elif schema == midpoint.SCHEMA:
        result = check_case(midpoint.CASE_ID, packet.get("input"))
    elif schema == "mathcase-formal-affine-int-v1":
        from mathcase.connect import linear_smt
        try:
            return labeled(linear_smt.replay(packet))
        except projection.ConnectRefusal as refusal:
            named = _name_solver_versions(refusal, packet)
            if named is None:
                raise
            raise named from None
    else:
        raise projection.ConnectRefusal("REPLAY_UNSUPPORTED", "This receipt schema has no registered verifier.")
    fresh = result["data"]["receipt"]
    if json.dumps(packet, sort_keys=True) != json.dumps(fresh, sort_keys=True):
        raise projection.ConnectRefusal("REPLAY_MISMATCH", "The saved receipt differs from exact recomputation.")
    return labeled(projection.envelope({"verdict": "RECEIPT_VERIFIED", "receipt": fresh,
                                        "board_url": result["data"]["board_url"]}, sources=result["sources"]))
