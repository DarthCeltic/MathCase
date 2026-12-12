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
_OTHER_ABSOLUTE_PATH = r"[A-Za-z]:[\\/][^\r\n ]+|/(?:[^\r\n ]+/)+[^\r\n ]+"


# These are deliberately small, read-only package-local commands.  They span
# arithmetic, geometry, discrete mathematics and research; none is a new
# checker.  A command with a required output file receives a fresh path at run
# time and the path is never placed in the portable packet.
FLAGSHIPS: dict[str, dict[str, Any]] = {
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


def _missing_scripts(row: dict[str, Any]) -> list[str]:
    """Declared Python checker scripts that are not present in this deployment."""
    return [
        token
        for token in row.get("command", [])
        if isinstance(token, str) and token.endswith(".py") and "{" not in token and not (ROOT / token).is_file()
    ]


def is_live(package_id: str) -> bool:
    """Return whether the bridge may present this package as a live checker.

    A package is live here only if this deployment holds its checker script. The
    hosted image carries a few packages' files, not every package's, so a
    package whose script is absent is a package replay, not a live checker.
    """
    row = FLAGSHIPS.get(package_id)
    entry = registry.get(package_id)
    return bool(
        row is not None
        and entry is not None
        and entry.get("status") == "runnable"
        and not row.get("package_replay_only")
        and not row.get("saved_native_receipt")
        and not _missing_scripts(row)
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

    def directory_pattern(path: Path) -> str:
        portable = str(path).replace("\\", "/")
        pattern = r"[\\/]".join(re.escape(part) for part in portable.split("/"))
        if re.match(r"^(?:[A-Za-z]:/|//)", portable):
            return f"(?i:{pattern})"
        return pattern

    # Match complete directory names before the generic absolute-path redaction.
    # Keep the printed suffix bytes: existing text-path-normalized-v1 receipts bind them.
    paths = re.compile(
        rf"(?:(?P<run>{directory_pattern(output_dir)})|(?P<checkout>{directory_pattern(ROOT)}))"
        r"""(?=$|[\\/\s'",;)\]])(?P<suffix>[\\/][^\r\n ]*)?"""
        rf"|{_OTHER_ABSOLUTE_PATH}"
    )

    def replace_path(match: re.Match) -> str:
        if match["run"] is not None or match["checkout"] is not None:
            label = "<run-output>" if match["run"] is not None else "<checkout>"
            return label + (match["suffix"] or "")
        return "<path>"

    return paths.sub(replace_path, text).encode("utf-8")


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
        # The JSON suffix is canonical, but the human-readable prefix comes
        # from a subprocess whose text mode differs between Windows and Unix.
        # Normalize both newline spellings before hashing so the same checker
        # receipt has one cross-platform stdout digest.
        prefix = prefix.replace("\r\n", "\n").replace("\r", "\n")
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
            "claim_class": registry.get(package_id)["claim_class"],
            "check_class": registry.get(package_id)["check_class"],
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
    missing = _missing_scripts(row)
    if missing:
        raise projection.ConnectRefusal(
            "REGISTERED_RUNTIME_MISSING",
            f"This deployment does not include the checker script {missing[0]}, so it cannot run this package here; "
            "a full checkout can. No download was attempted.",
        )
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


def validate_envelope(packet: object) -> str:
    """Check recorded envelope integrity only; this does not replay its check."""
    if not isinstance(packet, dict):
        raise projection.ConnectRefusal("REGISTERED_REPLAY_INVALID", "Supply a registered replay receipt object.")
    expected_digest = packet.get("receipt_sha256")
    if not isinstance(expected_digest, str) or _digest(_canonical({key: value for key, value in packet.items() if key != "receipt_sha256"})) != expected_digest:
        raise projection.ConnectRefusal("REGISTERED_REPLAY_MISMATCH", "The registered replay receipt hash is invalid.")
    package_id = packet.get("package_id")
    if not isinstance(package_id, str) or package_id not in FLAGSHIPS:
        raise projection.ConnectRefusal("REGISTERED_CASE_UNKNOWN", "The receipt package is not in the flagship bridge.")
    return package_id


def verify(packet: object) -> dict[str, Any]:
    package_id = validate_envelope(packet)
    fresh = run(package_id)
    comparable = ("schema", "adapter_version", "package_id", "source_revision", "command", "status", "exit_code",
                  "stdout_sha256", "stderr_sha256", "output_files", "evidence_class", "claim_boundary")
    # JSON types are part of the recorded bytes: False and 0 are different,
    # even though Python equality considers them equal.
    if _canonical({key: packet.get(key) for key in comparable}) != _canonical({key: fresh.get(key) for key in comparable}):
        raise projection.ConnectRefusal("REGISTERED_REPLAY_MISMATCH", "The package replay differs from the saved receipt.")
    return projection.envelope(
        {"status": "REGISTERED_REPLAY_MATCH", "package_id": package_id, "receipt": fresh,
         "claim_boundary": fresh["claim_boundary"], "claim_class": registry.get(package_id)["claim_class"],
         "check_class": registry.get(package_id)["check_class"], "board_url": None},
        sources=[f"reproduction/{package_id}/README.md"],
    )
