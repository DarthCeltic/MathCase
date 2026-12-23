"""Conservative claim/check labels shared by registry and live projections.

The historical ``evidence_class`` field is intentionally retained as a search
tag list.  These two fields answer a different question: what kind of claim is
being shown, and how the retained result was checked.  The classifier is
fail-closed: a mention of Lean is not enough to call a result kernel-checked.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any


CLAIM_CLASSES = ("lean_kernel_checked", "bounded_computation")
# recorded_not_checked: data carried from outside, with no receipt and nothing replayed.
CHECK_CLASSES = ("independently_recomputed", "historical_saved_receipt", "recorded_not_checked")


def _blob(text: str, bridge: Mapping[str, Any] | None) -> str:
    parts = [text]
    if bridge:
        parts.extend(
            str(bridge.get(key, ""))
            for key in ("claim_boundary", "toolchain", "command")
        )
    return " ".join(parts).casefold()


def classify(
    *,
    text: str,
    receipts: Iterable[str] = (),
    evidence: Iterable[str] = (),
    bridge: Mapping[str, Any] | None = None,
    runner_wired: bool = False,
) -> dict[str, str]:
    """Return the two public labels without upgrading historical evidence.

    A claim is ``lean_kernel_checked`` only when the explicit bridge record
    requires a pinned Lean executable, or the package text says that a fresh
    Lean compilation occurred without a negating ``no fresh``/``saved``
    qualifier.  A live command is independently recomputed only when it is
    not a saved-native/package-replay record.  Everything else remains an
    honest historical receipt label.
    """

    bridge = bridge or {}
    blob = _blob(text, bridge)
    negative_lean = bool(
        re.search(r"no\s+(?:fresh\s+)?(?:lean|mathlib|kernel|compile|build)", blob)
        or re.search(r"(?:does\s+not|doesn't|not)\s+(?:compile|build|run)\s+(?:the\s+)?(?:lean|mathlib|kernel)", blob)
        or re.search(r"saved\s+(?:lean|mathlib|kernel|compile|build|replay)", blob)
        or "recorded lean" in blob
    )
    explicit_pinned_run = bool(bridge.get("requires_pinned_lean"))
    # For a bridge record, ``requires_pinned_lean`` is the only accepted
    # positive signal.  Package prose often quotes a Lean command or a saved
    # toolchain and must not upgrade itself by wording alone.
    explicit_fresh_compile = bool(not bridge and (
        re.search(r"fresh\s+(?:lean|mathlib|kernel)\s+(?:compile|build|run)", blob)
        or re.search(r"(?:compiled|compile|build)\s+(?:the\s+)?(?:exact\s+)?(?:lean|mathlib|kernel)", blob)
    ))
    claim_class = (
        "lean_kernel_checked"
        if (explicit_pinned_run or explicit_fresh_compile) and not negative_lean
        else "bounded_computation"
    )

    # Bridge records have a precise claim boundary.  Do not let incidental
    # words in their toolchain/dependency metadata (for example "recorded
    # Lean 4.33.1") downgrade an actually rerun checker.
    provenance = str(bridge.get("claim_boundary", "")).casefold() if bridge else blob
    historical = bool(
        bridge.get("saved_native_receipt")
        or bridge.get("package_replay_only")
        or re.search(r"\b(?:saved|historical|recorded)\b", provenance)
        or "source replay" in provenance
        or "archive" in provenance
    )
    # An explicit replay command which is not a saved-native/package-only
    # record is a fresh bounded check, even when its claim is not Lean.
    independently = bool(runner_wired or bridge) and not historical
    if independently:
        check_class = "independently_recomputed"
    elif receipts or evidence or historical:
        check_class = "historical_saved_receipt"
    else:
        # A record with no receipt is still not allowed to look like a fresh
        # result until a checker is explicitly wired.
        check_class = "historical_saved_receipt"
    return {"claim_class": claim_class, "check_class": check_class}


def connector_labels(case_id: str) -> dict[str, str]:
    """Labels for provider-free connectors outside the reproduction registry."""
    # These connectors execute their bounded typed checker on supplied input;
    # none is a Lean proof or a general theorem.
    return {"claim_class": "bounded_computation", "check_class": "independently_recomputed"}

