"""Run and replay a small, explicit bridge of existing package checkers.

This layer does not reinterpret native mathematical receipts.  It records the
package, exact command, process result and output digests in a versioned
envelope, so the CLI and MCP replay path can carry the same evidence while the
package's own checker remains authoritative.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from mathcase.connect import prime_sqrt2, projection, registry


SCHEMA = "mathcase-registered-replay-v1"
VERSION = "1.0.0"
ROOT = Path(__file__).resolve().parents[2]
_PATH_RE = re.compile(r"[A-Za-z]:\\[^\r\n ]+|/(?:[^\r\n ]+/)+[^\r\n ]+")


# These are deliberately small, read-only package-local commands.  They span
# arithmetic, geometry, discrete mathematics and research; none is a new
# checker.  A command with a required output file receives a fresh path at run
# time and the path is never placed in the portable packet.
FLAGSHIPS: dict[str, dict[str, Any]] = {
    "prime-sqrt2-source-replay-v1": {
        "title": "Saved prime-divisibility and square-root-of-two replay",
        "category": "number-theory",
        "command": [
            "saved-native-replay",
            "reproduction/prime-sqrt2-source-replay-v1/prime-sqrt2-replay-2026-11-23.json",
        ],
        "saved_native_receipt": "reproduction/prime-sqrt2-source-replay-v1/prime-sqrt2-replay-2026-11-23.json",
        "claim_boundary": prime_sqrt2.CLAIM_BOUNDARY,
    },
    "matrix-exponent-2x2-v1": {
        "title": "Ordinary versus Strassen 2x2 multiplication",
        "category": "arithmetic",
        "command": ["reproduction/matrix-exponent-2x2-v1/check_matrix_example.py"],
        "claim_boundary": "Finite 2x2 multiplication example; no matrix-exponent theorem replay.",
    },
    "coordinate-right-triangle-midpoint-v1": {
        "title": "Pinned coordinate midpoint package identity",
        "category": "geometry",
        "command": ["reproduction/coordinate-right-triangle-midpoint-v1/verify_package.py"],
        "claim_boundary": "Package-file and saved Lean replay identity; no fresh Lean compilation in this bridge.",
    },
    "ramsey-r55-lean-v1": {
        "title": "Finite R(5,5) witness graph check",
        "category": "discrete",
        "command": [
            "reproduction/ramsey-r55-lean-v1/graph6-interoperability/check_exoo42_graph6.py",
            "--lean-source",
            "reproduction/ramsey-r55-lean-v1/MathCase/Ramsey/R55/FoundationV4.lean",
        ],
        "claim_boundary": "Finite graph6 and recorded Lean rows for the 42-vertex witness; no fresh theorem build.",
    },
    "ising-fixed-density-log-concavity-v1": {
        "title": "Finite fixed-density Ising count replay",
        "category": "research-physics",
        "command": [
            "reproduction/ising-fixed-density-log-concavity-v1/verify.py",
            "--verify",
            "reproduction/ising-fixed-density-log-concavity-v1/receipt.json",
        ],
        "claim_boundary": "Pinned finite rectangles and controls; not a thermodynamic-limit theorem.",
    },
    "collatz-m20-twelve-of-twenty-bridge-v1": {
        "title": "M20 rows against the 12-of-20 bridge",
        "category": "number-theory",
        "command": [
            "reproduction/collatz-m20-twelve-of-twenty-bridge-v1/verify_bridge.py",
            "--output",
            "{output}/bridge.json",
        ],
        "claim_boundary": "Finite audit of the saved 2,652 rows against a separate checked rule; not convergence.",
    },
    "collatz-at-most-twelve-v1": {
        "title": "Lean and exhaustive census for at most twelve odd inputs",
        "category": "number-theory",
        "command": [
            "reproduction/collatz-at-most-twelve-v1/verify_at_most_twelve.py",
            "--output",
            "{output}/receipt.json",
        ],
        "output_normalization": {
            "receipt.json": ["census.elapsed_seconds", "census_sha256"],
        },
        "stdout_normalization": ["census.elapsed_seconds", "census_sha256"],
        "claim_boundary": "Pinned Lean theorem and exhaustive 2^20 residue census for a variable-time first-drop condition; not Collatz convergence.",
    },
    "collatz-at-most-seventeen-of-twenty-seven-v1": {
        "title": "Lean and arithmetic audit for at most seventeen odd inputs",
        "category": "number-theory",
        "command": [
            "reproduction/collatz-at-most-seventeen-of-twenty-seven-v1/verify_at_most_seventeen_27.py",
            "{output}/run",
        ],
        "requires_pinned_lean": True,
        "output_ignore": ["run/manifest.json"],
        "output_normalization": {
            "run/receipt.json": [
                "started_utc",
                "finished_utc",
                "module_results.*.elapsed_seconds",
            ],
        },
        "claim_boundary": "Pinned Lean replay and independent arithmetic audit for a parity-conditioned first drop at the stated threshold; not Collatz convergence.",
    },
    "collatz-at-most-thirteen-of-twenty-one-v1": {
        "title": "Lean and exhaustive census for at most thirteen odd inputs",
        "category": "number-theory",
        "command": [
            "reproduction/collatz-at-most-thirteen-of-twenty-one-v1/verify_at_most_thirteen.py",
            "--lean",
            "lean",
            "--output",
            "{output}/receipt.json",
            "--evidence-dir",
            "{output}/evidence",
        ],
        "requires_pinned_lean": True,
        "output_normalization": {
            "receipt.json": [
                "census.elapsed_seconds",
                "lean_stages.*.elapsed_seconds",
            ],
        },
        "stdout_normalization": [
            "census.elapsed_seconds",
            "lean_stages.*.elapsed_seconds",
        ],
        "claim_boundary": "Pinned Lean replay and exhaustive 2^21 residue census for a parity-conditioned first drop; not Collatz convergence.",
    },
    "collatz-at-most-thirteen-of-twenty-two-v2": {
        "title": "Lean and exhaustive census for at most thirteen odd inputs at 22 steps",
        "category": "number-theory",
        "command": [
            "reproduction/collatz-at-most-thirteen-of-twenty-two-v2/verify_at_most_thirteen_22.py",
            "--lean",
            "{lean}",
            "--output-dir",
            "{output}/run",
        ],
        "requires_pinned_lean": True,
        "output_ignore": [
            "run/manifest.json",
            "run/build/AtMostThirteen22.olean",
            "run/build/CountWords.olean",
            "run/build/WordBound.olean",
            "run/build/WordResidue.olean",
        ],
        "output_normalization": {
            "run/receipt.json": [
                "started_utc",
                "finished_utc",
                "module_results.*.elapsed_seconds",
                "module_results.*.command",
                "module_results.*.olean_sha256",
                "module_results.*.stdout_sha256",
            ],
        },
        "stdout_normalization": ["receipt"],
        "claim_boundary": "Pinned Lean replay and exhaustive 2^22 residue census for a parity-conditioned first drop at the stated threshold; not Collatz convergence.",
    },
    "collatz-six-of-ten-lean-v1": {
        "title": "Lean replay for the six-of-ten first descent",
        "category": "number-theory",
        "command": [
            "reproduction/collatz-six-of-ten-lean-v1/replay.py",
            "--lean",
            "{lean}",
            "--output-dir",
            "{output}/run",
        ],
        "requires_pinned_lean": True,
        "output_normalization": {
            "run/replay-receipt.json": [
                "modules.*.elapsed_seconds",
            ],
        },
        "claim_boundary": "Pinned Lean replay for the stated six-of-ten and six-of-twelve parity-conditioned first-drop theorem; not Collatz convergence.",
    },
    "collatz-parity-envelopes-2026-11-v1": {
        "title": "Pinned parity-envelope release verifier",
        "category": "number-theory",
        "command": [
            "reproduction/collatz-parity-envelopes-2026-11-v1/envelope-proof-refactor/verify_release.py",
        ],
        "claim_boundary": "Package release verification for the pinned 23/14 parity-envelope replay and its recorded exploratory companions; not a fresh compile and not Collatz convergence.",
    },
    "kissing-5d-d5-local-max-v1": {
        "title": "Fixed 5D 40-vector nonextendibility check",
        "category": "geometry-research",
        "command": ["reproduction/kissing-5d-d5-local-max-v1/verify.py"],
        "claim_boundary": "No extra vector extends this fixed configuration; not the unrestricted kissing number.",
    },
    "kissing-5d-antipodal-lp-v1": {
        "title": "Antipodal 5D LP certificate",
        "category": "geometry-research",
        "command": [
            "reproduction/kissing-5d-antipodal-lp-v1/verify.py",
            "reproduction/kissing-5d-antipodal-lp-v1/antipodal-lp-receipt.json",
        ],
        "claim_boundary": "Restricted antipodal LP bound and integrality obstruction; not the global bound.",
    },
    "hadamard-2396-legendre-gate-v1": {
        "title": "Hadamard order-2396 arithmetic gate",
        "category": "discrete-number-theory",
        "command": ["reproduction/hadamard-2396-legendre-gate-v1/verify.py"],
        "claim_boundary": "Finite arithmetic obstruction under the cited Legendre-pair hypotheses.",
    },
    "ising-first-cycle-cubic-archive-v1": {
        "title": "Cubic short-cycle induced-edge replay",
        "category": "discrete-research",
        "command": [
            "reproduction/ising-first-cycle-cubic-archive-v1/verify.py",
            "--expect",
            "reproduction/ising-first-cycle-cubic-archive-v1/receipt.json",
        ],
        "claim_boundary": "Pinned finite cubic archive and four-vertex slice; no unrestricted graph theorem.",
    },
    "anthropic-nc-eval-one-line-v1": {
        "title": "External Lean theorem record",
        "category": "formal-research",
        "command": ["reproduction/anthropic-nc-eval-one-line-v1/verify_record.py"],
        "claim_boundary": "Saved upstream module and changed-target record; no fresh upstream build in this bridge.",
    },
    "ising-width5-joint-density-v1": {
        "title": "Periodic width-five Ising finite check",
        "category": "research-physics",
        "command": [
            "reproduction/ising-width5-joint-density-v1/check_width5.py",
            "--max-seconds",
            "180",
            "--output",
            "{output}/receipt.json",
        ],
        "output_normalization": {
            "receipt.json": [
                "receipt",
                "runtime_seconds",
                "results.*.direct_seconds",
                "results.*.transfer_seconds",
            ],
        },
        "stdout_normalization": [
            "receipt",
            "runtime_seconds",
        ],
        "claim_boundary": "Two finite 5-by-L tori with direct/transfer agreement and a damaged transfer rejection; no thermodynamic-limit theorem.",
    },
    "ising-width10-transfer-v1": {
        "title": "Periodic three-row Ising transfer formula screen",
        "category": "research-physics",
        "command": [
            "reproduction/ising-width10-transfer-v1/check_three_up_formula.py",
            "--output",
            "{output}/receipt.json",
        ],
        "output_normalization": {"receipt.json": ["elapsed_seconds"]},
        "stdout_normalization": ["elapsed_seconds", "output"],
        "claim_boundary": "Finite width 7 through 40 transfer rows and an exact threshold formula; no unrestricted Ising theorem.",
    },
    "collatz-affine-family-replay-v1": {
        "title": "Collatz affine-family Lean replay",
        "category": "number-theory",
        "command": [
            "reproduction/collatz-affine-family-replay-v1/verify_parity.py",
            "--receipt",
            "{output}/receipt.json",
            "--timeout",
            "180",
        ],
        "output_normalization": {
            "receipt.json": [
                "started_utc",
                "ended_utc",
                "modules.*.wall_seconds",
            ],
        },
        "stdout_normalization": [
            "started_utc",
            "ended_utc",
            "modules.*.wall_seconds",
        ],
        "claim_boundary": "Pinned Lean replay of 2,652 listed families and a prespecified 456-row finite sample; not global Collatz convergence.",
    },
    "coordinate-right-triangle-midpoint-general-v1": {
        "title": "General coordinate right-triangle midpoint replay",
        "category": "geometry",
        "command": ["reproduction/coordinate-right-triangle-midpoint-general-v1/verify_package.py"],
        "claim_boundary": "Pinned package integrity, examples, and saved audit records; no fresh general Lean build in this bridge.",
    },
    "ising-width6-joint-density-v1": {
        "title": "Periodic width-six Ising finite check",
        "category": "research-physics",
        "command": [
            "reproduction/ising-width6-joint-density-v1/check_width6.py",
            "--max-seconds",
            "180",
            "--output",
            "{output}/receipt.json",
        ],
        "output_normalization": {"receipt.json": ["receipt", "timing_seconds.*"]},
        "stdout_normalization": ["receipt", "timing_seconds.*"],
        "claim_boundary": "One finite 6-by-3 Ising histogram and controls; no thermodynamic-limit or general log-concavity theorem.",
    },
    "ising-width7-joint-density-v1": {
        "title": "Periodic width-seven Ising finite check",
        "category": "research-physics",
        "command": [
            "reproduction/ising-width7-joint-density-v1/check_width7x3.py",
            "--max-seconds",
            "180",
            "--output",
            "{output}/receipt.json",
        ],
        "output_normalization": {"receipt.json": ["output", "timing_seconds.*", "receipt_sha256_self_excluded"]},
        "stdout_normalization": ["output", "timing_seconds.*"],
        "claim_boundary": "One finite 7-by-3 Ising histogram and fixed-up profiles; no thermodynamic-limit theorem.",
    },
    "ising-width8-joint-density-v1": {
        "title": "Periodic width-eight Ising finite check",
        "category": "research-physics",
        "command": [
            "reproduction/ising-width8-joint-density-v1/check_width8x3.py",
            "--max-seconds",
            "180",
            "--output",
            "{output}/receipt.json",
        ],
        "output_normalization": {"receipt.json": ["output", "timing_seconds.*", "receipt_sha256_self_excluded"]},
        "stdout_normalization": ["output", "timing_seconds.*"],
        "claim_boundary": "One finite 8-by-3 Ising histogram and fixed-up profiles; no thermodynamic-limit theorem.",
    },
    "ising-width9-joint-density-v1": {
        "title": "Periodic width-nine Ising finite check",
        "category": "research-physics",
        "command": [
            "reproduction/ising-width9-joint-density-v1/check_width9x3.py",
            "--max-seconds",
            "180",
            "--output",
            "{output}/receipt.json",
        ],
        "output_normalization": {"receipt.json": ["output", "timing_seconds.*", "receipt_sha256_self_excluded"]},
        "stdout_normalization": ["output", "timing_seconds.*"],
        "claim_boundary": "One finite 9-by-3 Ising histogram and fixed-up profiles; no thermodynamic-limit theorem.",
    },
    "ramsey-r66-paley101-v1": {
        "title": "Paley graph R(6,6) finite certificate",
        "category": "discrete",
        "command": [
            "reproduction/ramsey-r66-paley101-v1/verify_paley101_independent.py",
            "reproduction/ramsey-r66-paley101-v1/graph-certificate.json",
            "--out-dir",
            "{output}/run",
        ],
        "output_normalization": {"run/receipt.json": ["elapsed_seconds"]},
        "stdout_json_suffix_normalization": ["elapsed_seconds"],
        "claim_boundary": "Finite 101-vertex Paley certificate with no monochromatic K6; not the exact value of R(6,6).",
    },
    "collatz-twelve-of-twenty-v1": {
        "title": "Collatz twelve-of-twenty Lean replay",
        "category": "number-theory",
        "command": [
            "reproduction/collatz-twelve-of-twenty-v1/verify_count.py",
            "--output",
            "{output}/count.json",
        ],
        "claim_boundary": "Pinned Lean replay of the twelve-of-twenty parity-conditioned descent and count; not global Collatz convergence.",
    },
    "collatz-m31-lift-v1": {
        "title": "M31 selected Collatz progression families",
        "category": "number-theory",
        "command": [
            "reproduction/collatz-m31-lift-v1/selection/verify_selection.py",
        ],
        "claim_boundary": "Finite saved-data verification of 860 selected M31 progression families; not a claim about every starting number or Collatz convergence.",
    },
}


BRIDGE_RECORD_PATH = ROOT / "reproduction" / "CASE_BRIDGE.json"


def _load_bridge_records() -> dict[str, dict[str, Any]]:
    """Load explicit bridge records without hard-coding their adapter entries."""
    try:
        payload = json.loads(BRIDGE_RECORD_PATH.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Cannot load bridge records: {BRIDGE_RECORD_PATH}") from exc
    if not isinstance(payload, dict) or payload.get("schema") != "mathcase-case-bridge-v1":
        raise RuntimeError("Bridge record schema is invalid.")
    entries = payload.get("entries")
    if not isinstance(entries, list):
        raise RuntimeError("Bridge record entries must be a list.")
    loaded: dict[str, dict[str, Any]] = {}
    required = {"package_id", "title", "category", "command", "input_schema", "receipt_format", "evidence_class", "source", "toolchain", "claim_boundary"}
    for record in entries:
        if not isinstance(record, dict) or not required.issubset(record):
            raise RuntimeError("Each bridge record must declare its checker, inputs, receipt, evidence, source and toolchain.")
        package_id = record.get("package_id")
        if not isinstance(package_id, str) or not package_id or package_id in FLAGSHIPS or package_id in loaded:
            raise RuntimeError(f"Invalid or duplicate bridge package id: {package_id!r}")
        if not isinstance(record.get("command"), list) or not all(isinstance(item, str) for item in record["command"]):
            raise RuntimeError(f"Bridge command is invalid for {package_id}.")
        if not isinstance(record.get("evidence_class"), list) or not all(isinstance(item, str) for item in record["evidence_class"]):
            raise RuntimeError(f"Bridge evidence class is invalid for {package_id}.")
        input_schema = record.get("input_schema")
        receipt_format = record.get("receipt_format")
        source = record.get("source")
        toolchain = record.get("toolchain")
        if not isinstance(input_schema, dict) or not isinstance(receipt_format, dict):
            raise RuntimeError(f"Bridge input/receipt contracts are invalid for {package_id}.")
        if not isinstance(receipt_format.get("schema"), str) or not isinstance(receipt_format.get("verification_command"), list):
            raise RuntimeError(f"Bridge receipt format is incomplete for {package_id}.")
        if not isinstance(source, dict) or not isinstance(source.get("repository"), str) or not isinstance(source.get("revision"), str) or not isinstance(source.get("readme"), str):
            raise RuntimeError(f"Bridge source provenance is incomplete for {package_id}.")
        if not isinstance(toolchain, dict) or not isinstance(toolchain.get("runtime"), str) or not isinstance(toolchain.get("dependencies"), list):
            raise RuntimeError(f"Bridge toolchain metadata is incomplete for {package_id}.")
        if registry.get(package_id) is None:
            raise RuntimeError(f"Bridge package is absent from the generated registry: {package_id}.")
        loaded[package_id] = {key: value for key, value in record.items() if key != "package_id"}
    return loaded


BRIDGE_RECORDS = _load_bridge_records()
FLAGSHIPS.update(BRIDGE_RECORDS)


def is_live(package_id: str) -> bool:
    """Return whether the bridge may present this package as a live checker."""
    row = FLAGSHIPS.get(package_id)
    entry = registry.get(package_id)
    return bool(
        row is not None
        and entry is not None
        and entry.get("status") == "runnable"
        and not row.get("saved_native_receipt")
    )


def _canonical(value: object) -> bytes:
    try:
        return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    except (TypeError, ValueError, RecursionError) as exc:
        raise projection.ConnectRefusal("REGISTERED_REPLAY_INVALID", "Use finite JSON values.") from exc


def _digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _normalize(raw: bytes, output_dir: Path) -> bytes:
    text = raw.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace(str(output_dir), "<run-output>")
    text = text.replace(str(ROOT), "<checkout>")
    text = _PATH_RE.sub("<path>", text)
    return text.encode("utf-8")


def _remove_json_path(value: Any, parts: list[str]) -> None:
    """Remove one explicitly declared JSON path, supporting ``*`` in lists."""
    if not parts:
        return
    head, *tail = parts
    if not tail:
        if isinstance(value, dict):
            if head == "*":
                value.clear()
            else:
                value.pop(head, None)
        elif isinstance(value, list) and head == "*":
            value.clear()
        return
    if isinstance(value, dict) and head == "*":
        for item in list(value.values()):
            _remove_json_path(item, tail)
    elif isinstance(value, dict) and head in value:
        _remove_json_path(value[head], tail)
    elif isinstance(value, list) and head == "*":
        for item in value:
            _remove_json_path(item, tail)


def _stable_output_bytes(
    package_id: str,
    name: str,
    raw: bytes,
    output_dir: Path | None = None,
) -> tuple[bytes, dict[str, Any] | None]:
    if output_dir is not None and name.endswith((".stdout.txt", ".stderr.txt")):
        return _normalize(raw, output_dir), {"schema": "text-path-normalized-v1"}
    rules = describe(package_id).get("output_normalization", {}).get(name)
    if not rules:
        return raw, None
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise projection.ConnectRefusal(
            "REGISTERED_REPLAY_INVALID",
            f"Declared JSON output {name} could not be normalized.",
        ) from exc
    for dotted in rules:
        _remove_json_path(value, dotted.split("."))
    normalized = _canonical(value)
    return normalized, {"schema": "json-canonical-v1", "removed_fields": list(rules)}


def _stable_stdout_bytes(package_id: str, raw: bytes) -> bytes:
    rules = describe(package_id).get("stdout_normalization", [])
    suffix_rules = describe(package_id).get("stdout_json_suffix_normalization", [])
    if suffix_rules:
        try:
            text = raw.decode("utf-8")
            marker = text.find("{")
            if marker < 0:
                raise ValueError("JSON suffix is missing")
            prefix, suffix = text[:marker], text[marker:]
            value = json.loads(suffix)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            raise projection.ConnectRefusal(
                "REGISTERED_REPLAY_INVALID",
                "Declared JSON stdout suffix could not be normalized.",
            ) from exc
        for dotted in suffix_rules:
            _remove_json_path(value, dotted.split("."))
        return prefix.encode("utf-8") + _canonical(value)
    if not rules:
        return raw
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise projection.ConnectRefusal(
            "REGISTERED_REPLAY_INVALID",
            "Declared JSON stdout could not be normalized.",
        ) from exc
    for dotted in rules:
        _remove_json_path(value, dotted.split("."))
    return _canonical(value)


def describe(package_id: str | None = None) -> list[dict[str, Any]] | dict[str, Any]:
    if package_id is not None:
        if package_id not in FLAGSHIPS:
            raise projection.ConnectRefusal("REGISTERED_CASE_UNKNOWN", "This package is not in the flagship bridge.")
        row = FLAGSHIPS[package_id]
        entry = registry.get(package_id)
        if entry is None:
            raise projection.ConnectRefusal("REGISTERED_CASE_UNKNOWN", "The flagship package is absent from the registry.")
        return {"package_id": package_id, **row, "registry": entry}
    return [describe(package_id) for package_id in sorted(FLAGSHIPS)]


def summary() -> list[dict[str, Any]]:
    """Return compact discovery rows without embedding full registry pointers."""
    return [
        {
            "package_id": package_id,
            "title": row["title"],
            "category": row["category"],
            "claim_boundary": row["claim_boundary"],
            "status": registry.get(package_id)["status"],
            "availability": "live" if is_live(package_id) else "package-replay",
            "replay_mode": "saved-native-receipt" if row.get("saved_native_receipt") else "subprocess",
            "replay_schema": SCHEMA,
        }
        for package_id, row in sorted(FLAGSHIPS.items())
    ]


def _command(package_id: str, output_dir: Path, lean: Path | None = None) -> list[str]:
    row = describe(package_id)
    command: list[str] = []
    for token in row["command"]:
        replaced = token.replace("{output}", str(output_dir))
        if "{lean}" in replaced:
            if lean is None:
                raise projection.ConnectRefusal(
                    "REGISTERED_RUNTIME_MISSING",
                    "This registered command requires the pinned Lean 4.33.1 binary.",
                )
            replaced = replaced.replace("{lean}", str(lean))
        command.append(replaced)
    return [sys.executable, "-B", *command]


def _resolve_pinned_lean() -> Path | None:
    """Resolve the already-installed pinned Lean binary without downloading it."""
    explicit = os.environ.get("MATHCASE_LEAN")
    if explicit:
        candidate = Path(explicit).expanduser()
        if candidate.is_file():
            return candidate.resolve()
    elan = shutil.which("elan")
    if elan:
        try:
            completed = subprocess.run(
                [elan, "which", "lean"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            completed = None
        if completed and completed.returncode == 0:
            candidate = Path(completed.stdout.strip()).expanduser()
            if candidate.is_file():
                return candidate.resolve()
    direct = shutil.which("lean")
    if direct:
        candidate = Path(direct)
        if candidate.is_file():
            return candidate.resolve()
    return None


def _run_saved_native(package_id: str, row: dict[str, Any]) -> dict[str, Any]:
    """Wrap a strict package-native receipt without claiming a fresh compile."""
    receipt_name = row.get("saved_native_receipt")
    if not isinstance(receipt_name, str) or not receipt_name:
        raise projection.ConnectRefusal("REGISTERED_REPLAY_INVALID", "The saved-native descriptor is incomplete.")
    path = (ROOT / receipt_name).resolve()
    try:
        path.relative_to(ROOT.resolve())
        raw = path.read_bytes()
        native = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise projection.ConnectRefusal("REGISTERED_RUNTIME_MISSING", "The saved native receipt is unavailable.") from exc
    # The native module remains authoritative: it binds source bytes, revisions,
    # compiled hashes, axioms, and the recorded negative control.
    prime_sqrt2.replay(native)
    core = {
        "schema": SCHEMA,
        "adapter_version": VERSION,
        "package_id": package_id,
        "source_revision": registry.summary()["source_revision"],
        "command": row["command"],
        "status": "PASS",
        "exit_code": 0,
        "stdout_sha256": _digest(_canonical(native)),
        "stderr_sha256": _digest(b""),
        "output_files": [{"name": receipt_name, "sha256": _digest(raw)}],
        "evidence_class": registry.get(package_id)["evidence_class"],
        "claim_boundary": row["claim_boundary"],
        "replay_mode": "saved-native-receipt",
        "elapsed_seconds": 0.0,
    }
    return {**core, "receipt_sha256": _digest(_canonical(core))}


def run(package_id: str, *, timeout_seconds: int = 300) -> dict[str, Any]:
    row = describe(package_id)
    entry = row["registry"]
    if entry["status"] == "orphaned":
        raise projection.ConnectRefusal("REGISTERED_CASE_NOT_RUNNABLE", "An orphaned package cannot be presented as a live checker.")
    if row.get("saved_native_receipt"):
        return _run_saved_native(package_id, row)
    with tempfile.TemporaryDirectory(prefix=f"mathcase-{package_id}-") as raw_dir:
        output_dir = Path(raw_dir)
        environment = None
        lean = None
        if row.get("requires_pinned_lean"):
            lean = _resolve_pinned_lean()
            if lean is None:
                raise projection.ConnectRefusal(
                    "REGISTERED_RUNTIME_MISSING",
                    "The pinned Lean 4.33.1 binary is not installed; no download was attempted.",
                )
            environment = os.environ.copy()
            environment["PATH"] = str(lean.parent) + os.pathsep + environment.get("PATH", "")
        command = _command(package_id, output_dir, lean)
        started = time.perf_counter()
        try:
            completed = subprocess.run(
                command,
                cwd=ROOT,
                capture_output=True,
                env=environment,
                timeout=timeout_seconds,
                check=False,
            )
            status = "PASS" if completed.returncode == 0 else "FAIL"
            exit_code = completed.returncode
            if describe(package_id).get("stdout_normalization") or describe(package_id).get("stdout_json_suffix_normalization"):
                stdout = _stable_stdout_bytes(package_id, completed.stdout)
            else:
                stdout = _normalize(completed.stdout, output_dir)
            stderr = _normalize(completed.stderr, output_dir)
        except subprocess.TimeoutExpired as exc:
            status = "TIMEOUT"
            exit_code = 124
            if describe(package_id).get("stdout_normalization") or describe(package_id).get("stdout_json_suffix_normalization"):
                stdout = _stable_stdout_bytes(package_id, exc.stdout or b"")
            else:
                stdout = _normalize(exc.stdout or b"", output_dir)
            stderr = _normalize(exc.stderr or b"", output_dir)
        elapsed = round(time.perf_counter() - started, 6)
        output_files = []
        ignored_outputs = set(row.get("output_ignore", []))
        for path in sorted(output_dir.rglob("*")):
            if path.is_file():
                name = path.relative_to(output_dir).as_posix()
                if name in ignored_outputs:
                    continue
                stable, normalization = _stable_output_bytes(package_id, name, path.read_bytes(), output_dir)
                output = {"name": name, "sha256": _digest(stable)}
                if normalization is not None:
                    output["normalization"] = normalization
                output_files.append(output)
        core = {
            "schema": SCHEMA,
            "adapter_version": VERSION,
            "package_id": package_id,
            "source_revision": registry.summary()["source_revision"],
            "command": row["command"],
            "status": status,
            "exit_code": exit_code,
            "stdout_sha256": _digest(stdout),
            "stderr_sha256": _digest(stderr),
            "output_files": output_files,
            "evidence_class": entry["evidence_class"],
            "claim_boundary": row["claim_boundary"],
            "elapsed_seconds": elapsed,
        }
        return {**core, "receipt_sha256": _digest(_canonical(core))}


def verify(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict):
        raise projection.ConnectRefusal("REGISTERED_REPLAY_INVALID", "Supply a registered replay receipt object.")
    expected_digest = packet.get("receipt_sha256")
    if not isinstance(expected_digest, str) or _digest(_canonical({key: value for key, value in packet.items() if key != "receipt_sha256"})) != expected_digest:
        raise projection.ConnectRefusal("REGISTERED_REPLAY_MISMATCH", "The registered replay receipt hash is invalid.")
    package_id = packet.get("package_id")
    if not isinstance(package_id, str) or package_id not in FLAGSHIPS:
        raise projection.ConnectRefusal("REGISTERED_CASE_UNKNOWN", "The receipt package is not in the flagship bridge.")
    fresh = run(package_id)
    comparable = ("schema", "adapter_version", "package_id", "source_revision", "command", "status", "exit_code",
                  "stdout_sha256", "stderr_sha256", "output_files", "evidence_class", "claim_boundary")
    if any(packet.get(key) != fresh.get(key) for key in comparable):
        raise projection.ConnectRefusal("REGISTERED_REPLAY_MISMATCH", "The package replay differs from the saved receipt.")
    return projection.envelope(
        {"status": "REGISTERED_REPLAY_MATCH", "package_id": package_id, "receipt": fresh,
         "claim_boundary": fresh["claim_boundary"], "board_url": None},
        sources=[f"reproduction/{package_id}/README.md"],
    )
