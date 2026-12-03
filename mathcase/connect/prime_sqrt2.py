"""Strict replay of the saved prime/square-root-of-two source receipt.

This is deliberately a package-replay verifier, not a live Lean checker.  It
binds the saved native receipt to the public source bytes, pinned dependency
revisions, target axioms, and recorded negative control.  A fresh Mathlib
compile still belongs to ``verify_prime_sqrt2.py`` and its package-local
environment.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
from typing import Any

from mathcase.connect import projection


SCHEMA = "mathcase-public-prime-sqrt2-source-replay-v1"
ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "reproduction" / "prime-sqrt2-source-replay-v1"
CLAIM_BOUNDARY = (
    "Saved public Lean source replay for the prime-divisibility parent and "
    "square-root-of-two child; no fresh Lean/Mathlib compile in this adapter."
)
SOURCES = {
    "MathCaseCandidate": (
        ROOT / "proofs" / "first-rung" / "evidence" / "prime-sqrt2-model-reuse-r2" / "MathCaseCandidate.lean",
        "34b5edc1d9b5bbd5b750e23184edcfaa481de195ed504a28f379b059497caaa9",
    ),
    "MathCaseSqrtTwoInfiniteDescent": (
        ROOT / "proofs" / "first-rung" / "evidence" / "prime-sqrt2-model-reuse-r2" / "MathCaseSqrtTwoInfiniteDescent.lean",
        "7e21fcfc7fe30109ceb79a75dc6d40d6de2860fdaa74588351ab6d08b43a01bd",
    ),
}
LEAN = "Lean (version 4.33.1, x86_64-w64-windows-gnu, commit 819816b2e0a3bf405af45ae5c7af2491d8f5bee6, Release)"
REVISIONS = {
    "mathlib": "0df444a360eaa60ab8c11dca51a86af692955474",
    "plausible": "b7eb3304aeae834b12dda98993a37f6a41f6f0bb",
    "LeanSearchClient": "5f4d51b81cbd3f6b32b156bfad9056621a040404",
    "importGraph": "16f02aa7642864af59f1ff0e384a015994db9118",
    "proofwidgets": "4be2e3d5087eeb272cf5a8853b8f9dd025ef5957",
    "aesop": "3448c0bcc5ce01b2d1546e483ec3620e32df3d0e",
    "Qq": "92c15be17b7caf78c2ad767ec40f89052d908d81",
    "batteries": "4488d40d070b9700d4d5a6aa342f0d40c31b2a2d",
    "Cli": "6130a47896ce867c6a4a55373441e59e565bad0f",
}
COMPILE_ORDER = ["MathCaseCandidate", "MathCaseSqrtTwoInfiniteDescent"]
AXIOMS = ["Classical.choice", "Quot.sound", "propext"]
AXIOM_KEYS = {"exactParent": "MathCaseCandidate", "exactChild": "MathCaseSqrtTwoInfiniteDescent"}
MODULE_COMPILED = {
    "MathCaseCandidate": "4d48d06e1ffcfdd74d704e7f7aef0a3532b69e3c20da2772879d57c9ab6ff09f",
    "MathCaseSqrtTwoInfiniteDescent": "d023a6b776e74e308d5aa1dc21fc1fb965ad791e9aba28253da03c7ce6986a8e",
}
CHALLENGE_SHA256 = "8c2a81e9dbfb4c37a3ecff64cb48aa36dd20a5b0d30ae4c7f3188771568d55e5"
TOP_KEYS = {
    "schema", "status", "lean", "git_revisions", "dependencies", "compile_order",
    "modules", "exact_target_axioms", "challenge_sha256", "dropped_primality_control",
}


def _refuse(message: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal("REPLAY_MISMATCH", message)


def _digest_source(path: Path) -> str:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise _refuse(f"Pinned source is unavailable: {path.name}") from exc
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


def _exact_keys(value: Any, expected: set[str], label: str) -> None:
    if not isinstance(value, dict) or set(value) != expected:
        raise _refuse(f"{label} has unexpected fields.")


def _validate_module(name: str, value: Any) -> None:
    _exact_keys(value, {"source_sha256", "compiled_sha256", "exit", "elapsed_s"}, f"module {name}")
    source_path, source_hash = SOURCES[name]
    if value["source_sha256"] != source_hash or _digest_source(source_path) != source_hash:
        raise _refuse(f"module {name} is not bound to the pinned source bytes.")
    if value["compiled_sha256"] != MODULE_COMPILED[name] or value["exit"] != 0:
        raise _refuse(f"module {name} compiled output differs from the saved replay.")
    if isinstance(value["elapsed_s"], bool) or not isinstance(value["elapsed_s"], (int, float)):
        raise _refuse(f"module {name} has an invalid elapsed time.")
    if not math.isfinite(value["elapsed_s"]) or value["elapsed_s"] < 0:
        raise _refuse(f"module {name} has an invalid elapsed time.")


def replay(receipt: object) -> dict[str, Any]:
    """Validate a saved native receipt without running Lean."""
    if not isinstance(receipt, dict):
        raise _refuse("Supply the complete prime/square-root-of-two receipt.")
    _exact_keys(receipt, TOP_KEYS, "prime/square-root-of-two receipt")
    if receipt["schema"] != SCHEMA or receipt["status"] != "PASS":
        raise _refuse("The saved receipt has the wrong schema or status.")
    if receipt["lean"] != LEAN or receipt["git_revisions"] != REVISIONS:
        raise _refuse("The saved receipt is not bound to the pinned Lean/Mathlib revisions.")
    if receipt["dependencies"] != "precompiled Mathlib dependency cache":
        raise _refuse("The saved receipt has the wrong dependency boundary.")
    if receipt["compile_order"] != COMPILE_ORDER:
        raise _refuse("The saved receipt has the wrong compile order.")
    _exact_keys(receipt["modules"], set(COMPILE_ORDER), "modules")
    for name in COMPILE_ORDER:
        _validate_module(name, receipt["modules"][name])
    _exact_keys(receipt["exact_target_axioms"], set(AXIOM_KEYS), "exact_target_axioms")
    if any(receipt["exact_target_axioms"][key] != AXIOMS for key in AXIOM_KEYS):
        raise _refuse("The saved target axioms differ from the pinned replay.")
    if receipt["challenge_sha256"] != CHALLENGE_SHA256 or receipt["dropped_primality_control"] != "rejected":
        raise _refuse("The saved negative control differs from the pinned replay.")
    return projection.envelope(
        {
            "verdict": "RECEIPT_VERIFIED",
            "receipt": receipt,
            "claim_boundary": CLAIM_BOUNDARY,
            "replay_mode": "saved-native-receipt",
            "board_url": None,
        },
        sources=[
            "reproduction/prime-sqrt2-source-replay-v1/README.md",
            "reproduction/prime-sqrt2-source-replay-v1/verify_prime_sqrt2.py",
            "proofs/first-rung/evidence/prime-sqrt2-model-reuse-r2/MathCaseCandidate.lean",
            "proofs/first-rung/evidence/prime-sqrt2-model-reuse-r2/MathCaseSqrtTwoInfiniteDescent.lean",
        ],
    )
