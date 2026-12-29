"""A receipt changes search scope, never mathematical truth or a theorem status."""

from .records import digest

RULES = {
    "LINEAR_FARKAS_BLOCKED": (
        ("linear_scalar", "envelope", "bounded_additive"),
        ("nonadditive", "spectral_l2", "spectral_l4", "matrix_semigroup", "order"),
    ),
    "SINGLE_BIT_PARITY_COLLAPSE": (
        ("single_bit_xor",),
        ("real_norm", "complex_norm", "relative_entropy", "multibit_dimension"),
    ),
    "LOCAL_WINDOW_SATURATED": (
        ("bounded_window",),
        ("global_boundary", "half_plane", "dyadic_recurrence"),
    ),
    "RATE_ONLY_MIXING_BLOCKED": (
        ("transition_rate", "marginal_distribution"),
        ("ancestry", "initial_condition", "mixture_separator"),
    ),
}
PIVOTS = {
    "direct": "induction",
    "induction": "extensionality",
    "composition": "cases",
    "extensionality": "contradiction",
    "rewrite": "induction",
    "cases": "composition",
    "contradiction": "direct",
}


def validate(receipt):
    # Caller supplies a trusted local review record. A hash binds bytes, not authority.
    payload = receipt["data"]
    if (
        digest(payload) != receipt["sha256"]
        or payload.get("decision") != "verified-obstruction"
    ):
        raise ValueError("unverified obstruction")
    if (
        payload.get("tag") not in RULES
        or not payload.get("scope")
        or not payload.get("state_slice")
    ):
        raise ValueError("missing obstruction scope")
    if not payload.get("evidence") or digest(payload["evidence"]) != payload.get(
        "evidence_sha256"
    ):
        raise ValueError("incorrect evidence binding")
    labels([payload])  # Validate the mechanism vocabulary even for inactive scopes.
    return payload


def policy(scope, evidence, seen=(), state_slice="root"):
    banned = set(seen)
    boost = {PIVOTS[f] for f in seen if f in PIVOTS}
    tags = []
    active = [
        row
        for row in evidence
        if row["scope"] == scope and row["state_slice"] == state_slice
    ]
    for row in active:
        b, h = RULES[row["tag"]]
        banned.update(b)
        boost.update(h)
        tags.append(row["tag"])
    return dict(
        scope=scope,
        state_slice=state_slice,
        active=sorted(set(tags)),
        mechanisms={key: sorted(tags) for key, tags in labels(active).items()},
        ban=sorted(banned),
        boost=sorted(boost - banned),
    )


def features(statement):
    # Conservative structural cues only. Callers may add reviewed mechanism labels.
    symbols = {
        "≤": "order",
        "≥": "order",
        "<": "order",
        "‖": "real_norm",
        "→": "implication",
        "↔": "equivalence",
        "0 =": "base_case",
    }
    return {tag for mark, tag in symbols.items() if mark in statement}


def labels(receipts):
    """Evidence may label indexed mechanisms by exact declaration id."""
    mapped = {}
    allowed = {t for sides in RULES.values() for side in sides for t in side}
    for row in receipts:
        if not isinstance(row["evidence"], dict):
            continue
        for node, tags in row["evidence"].get("mechanisms", {}).items():
            if not isinstance(tags, list) or set(tags) - allowed:
                raise ValueError("unknown mechanism")
            mapped.setdefault(node, set()).update(tags)
    return mapped
