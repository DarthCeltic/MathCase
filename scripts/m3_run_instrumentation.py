"""Lean replay markers and verified Docker cache-volume launch helpers."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from typing import Any

if __package__:
    from .path_identity import existing_path_is_within, same_existing_path
else:
    from path_identity import existing_path_is_within, same_existing_path


class M3RunInstrumentationError(ValueError):
    """Raised when run instrumentation or cache-volume evidence is invalid."""


_VOLUME_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")
_IMPORT_LINE = re.compile(r"(?m)^(?:\s*(?:(?:public|private|protected|meta|noncomputable)\s+)*)import\s+[^\r\n]+$")
_BEFORE_DECLARATION = re.compile(r"(?m)^\s*theorem\s+[A-Za-z_][A-Za-z0-9_'.]*Before\b")
_PRINT_AXIOMS = re.compile(r"(?m)^\s*#print\s+axioms\s+")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_PROJECT_ROOT = Path(__file__).resolve().parents[1]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def instrument_replay_source(source: str) -> tuple[str, dict[str, Any]]:
    """Add process-observed phase markers without changing the theorem bodies."""
    if "MATHCASE_IMPORTS_LOADED" in source or "MATHCASE_PROOFS_BEGIN" in source or "MATHCASE_PROOFS_END" in source:
        raise M3RunInstrumentationError("replay already contains MathCase phase markers")
    imports = list(_IMPORT_LINE.finditer(source))
    before = _BEFORE_DECLARATION.search(source)
    prints = list(_PRINT_AXIOMS.finditer(source))
    if not imports:
        raise M3RunInstrumentationError("replay has no derived import directive")
    if before is None:
        raise M3RunInstrumentationError("replay has no named Before theorem to mark")
    if not prints:
        raise M3RunInstrumentationError("replay has no #print axioms section to delimit proofing")
    if before.start() >= prints[0].start():
        raise M3RunInstrumentationError("theorem proof region is not before the axiom audit")

    marker = {
        "imports_loaded": '#eval (do\n  IO.FS.writeFile "/markers/imports_loaded" "MATHCASE_IMPORTS_LOADED"\n  : IO Unit)\n',
        "proofs_begin": '#eval (do\n  IO.FS.writeFile "/markers/proofs_begin" "MATHCASE_PROOFS_BEGIN"\n  : IO Unit)\n',
        "proofs_end": '#eval (do\n  IO.FS.writeFile "/markers/proofs_end" "MATHCASE_PROOFS_END"\n  : IO Unit)\n',
    }
    insertions = [
        (imports[-1].end(), "\n" + marker["imports_loaded"]),
        (before.start(), marker["proofs_begin"]),
        (prints[0].start(), marker["proofs_end"]),
    ]
    instrumented = source
    for offset, text in sorted(insertions, reverse=True):
        instrumented = instrumented[:offset] + text + instrumented[offset:]
    return instrumented, {
        "schema_version": "mathcase-m3-lean-phase-markers-v1",
        "markers": ["imports_loaded", "proofs_begin", "proofs_end"],
        "marker_mount": "/markers",
        "derived_import_directive_count": len(imports),
        "imports_loaded_marker_position": "after the last derived import directive",
        "before_source_sha256": sha256_bytes(source.encode("utf-8")),
        "instrumented_source_sha256": sha256_bytes(instrumented.encode("utf-8")),
        "proofing_boundary": "first named Before declaration through immediately before the first #print axioms command",
    }


def cache_volume_mount_args(volume_name: str) -> list[str]:
    """Return a read-only Docker mount for a strictly validated named volume."""
    if not isinstance(volume_name, str) or not _VOLUME_NAME.fullmatch(volume_name):
        raise M3RunInstrumentationError("cache Docker volume name is invalid")
    return ["--mount", f"type=volume,source={volume_name},target=/mathcase/cache,readonly"]


def cache_manifest_from_inventory(inventory_path: Path, expected_inventory_sha256: str) -> bytes:
    """Rebuild a canonical sha256sum manifest from a validated cache inventory."""
    if not _SHA256.fullmatch(str(expected_inventory_sha256).lower()):
        raise M3RunInstrumentationError("expected cache inventory SHA-256 is invalid")
    if inventory_path.is_symlink() or not inventory_path.is_file():
        raise M3RunInstrumentationError("cache inventory must be a regular, non-symlink file")
    inventory_bytes = inventory_path.read_bytes()
    if sha256_bytes(inventory_bytes) != expected_inventory_sha256.lower():
        raise M3RunInstrumentationError("cache inventory SHA-256 does not match the verified inventory")
    manifest_lines: list[bytes] = []
    seen_paths: set[str] = set()
    try:
        for line_number, line in enumerate(inventory_bytes.splitlines(), start=1):
            if not line.strip():
                continue
            entry = json.loads(line.decode("utf-8"))
            if not isinstance(entry, dict):
                raise M3RunInstrumentationError(f"cache inventory row {line_number} is not an object")
            relative_path = entry.get("path")
            kind = entry.get("kind")
            if not isinstance(relative_path, str) or not relative_path:
                raise M3RunInstrumentationError(f"cache inventory row {line_number} has no path")
            rel = PurePosixPath(relative_path)
            if rel.is_absolute() or any(part in {"", ".", ".."} for part in rel.parts):
                raise M3RunInstrumentationError(f"cache inventory row {line_number} has an unsafe path")
            if relative_path in seen_paths:
                raise M3RunInstrumentationError(f"cache inventory contains duplicate path: {relative_path}")
            seen_paths.add(relative_path)
            if kind != "file":
                continue
            digest = entry.get("sha256")
            if not isinstance(digest, str) or not _SHA256.fullmatch(digest.lower()):
                raise M3RunInstrumentationError(f"cache inventory row {line_number} has an invalid file SHA-256")
            manifest_lines.append(f"{digest.lower()}  ./{relative_path}\n".encode("ascii"))
    except (UnicodeDecodeError, json.JSONDecodeError, UnicodeEncodeError) as exc:
        raise M3RunInstrumentationError("cache inventory cannot be converted to the canonical sha256sum manifest") from exc
    if not manifest_lines:
        raise M3RunInstrumentationError("cache inventory contains no files")
    return b"".join(manifest_lines)


def normalize_cache_manifest_line_endings(manifest_bytes: bytes) -> bytes:
    """Accept canonical LF or Windows CRLF manifests, rejecting mixed endings."""
    if not manifest_bytes or not manifest_bytes.endswith(b"\n"):
        raise M3RunInstrumentationError("cache manifest must end with a line terminator")
    crlf_count = manifest_bytes.count(b"\r\n")
    lf_count = manifest_bytes.count(b"\n")
    if crlf_count:
        if crlf_count != lf_count or b"\r" in manifest_bytes.replace(b"\r\n", b""):
            raise M3RunInstrumentationError("cache manifest has mixed or invalid line endings")
        return manifest_bytes.replace(b"\r\n", b"\n")
    if b"\r" in manifest_bytes:
        raise M3RunInstrumentationError("cache manifest has mixed or invalid line endings")
    return manifest_bytes


def _read_bound_artifact(
    raw_path: Any,
    expected_sha256: Any,
    *,
    project_root: Path,
    label: str,
) -> tuple[Path, bytes]:
    if not isinstance(raw_path, str) or not raw_path:
        raise M3RunInstrumentationError(f"{label} path is missing")
    if not isinstance(expected_sha256, str) or not _SHA256.fullmatch(expected_sha256.lower()):
        raise M3RunInstrumentationError(f"{label} SHA-256 is invalid")
    path_value = Path(raw_path)
    if path_value.is_absolute():
        candidate = path_value
    else:
        relative = PurePosixPath(raw_path.replace("\\", "/"))
        if relative.is_absolute() or any(part in {"", ".", ".."} for part in relative.parts):
            raise M3RunInstrumentationError(f"{label} path is unsafe")
        candidate = project_root.joinpath(*relative.parts)
    root = project_root.resolve(strict=True)
    current = candidate
    while not same_existing_path(current, root):
        if current.is_symlink():
            raise M3RunInstrumentationError(f"{label} crosses a symbolic link")
        if current.parent == current:
            raise M3RunInstrumentationError(f"{label} is outside the evidence root")
        current = current.parent
    try:
        resolved = candidate.resolve(strict=True)
    except (OSError, ValueError) as exc:
        raise M3RunInstrumentationError(f"{label} is unavailable or outside the evidence root") from exc
    if not existing_path_is_within(resolved, root):
        raise M3RunInstrumentationError(f"{label} is unavailable or outside the evidence root")
    if resolved.is_symlink() or not resolved.is_file():
        raise M3RunInstrumentationError(f"{label} must be a regular file")
    data = resolved.read_bytes()
    if sha256_bytes(data) != expected_sha256.lower():
        raise M3RunInstrumentationError(f"{label} SHA-256 does not match its receipt")
    return resolved, data


def validate_cache_volume_receipts(
    *,
    volume_name: str,
    expected_inventory_sha256: str,
    cache_inventory_path: Path,
    verify_receipt_path: Path,
    verify_receipt_sha256: str,
    prep_receipt_path: Path,
    prep_receipt_sha256: str,
    project_root: Path = _PROJECT_ROOT,
) -> dict[str, Any]:
    """Bind a Docker volume to the full-cache copy and its successful hash audit."""
    if not _VOLUME_NAME.fullmatch(volume_name):
        raise M3RunInstrumentationError("cache Docker volume name is invalid")
    for label, path, expected_sha in (
        ("cache volume verification receipt", verify_receipt_path, verify_receipt_sha256),
        ("cache volume preparation receipt", prep_receipt_path, prep_receipt_sha256),
    ):
        if path.is_symlink() or not path.is_file():
            raise M3RunInstrumentationError(f"{label} is unavailable or not a regular file")
        if sha256_bytes(path.read_bytes()) != expected_sha:
            raise M3RunInstrumentationError(f"{label} SHA-256 mismatch")
    try:
        verify = json.loads(verify_receipt_path.read_text(encoding="utf-8"))
        prep = json.loads(prep_receipt_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise M3RunInstrumentationError("cache volume receipt is unreadable JSON") from exc

    expected_entries = verify.get("expected_entries")
    expected_manifest = cache_manifest_from_inventory(cache_inventory_path, expected_inventory_sha256)
    manifest_path, manifest_bytes = _read_bound_artifact(
        verify.get("manifest_path"),
        verify.get("manifest_sha256"),
        project_root=project_root,
        label="cache volume verification manifest",
    )
    stdout_path, stdout_bytes = _read_bound_artifact(
        verify.get("stdout_path"),
        verify.get("stdout_sha256"),
        project_root=project_root,
        label="cache volume verification stdout",
    )
    stderr_path, stderr_bytes = _read_bound_artifact(
        verify.get("stderr_path"),
        verify.get("stderr_sha256"),
        project_root=project_root,
        label="cache volume verification stderr",
    )
    expected_output = [
        line.decode("ascii").rstrip("\n").split("  ", 1)[1] + ": OK"
        for line in expected_manifest.splitlines(keepends=True)
    ]
    try:
        actual_output = stdout_bytes.decode("utf-8").splitlines()
    except UnicodeDecodeError as exc:
        raise M3RunInstrumentationError("cache volume verifier stdout is not UTF-8") from exc
    if stderr_bytes:
        raise M3RunInstrumentationError("cache volume verifier stderr is not empty")
    normalized_manifest = normalize_cache_manifest_line_endings(manifest_bytes)
    if normalized_manifest != expected_manifest:
        raise M3RunInstrumentationError("cache volume verifier manifest does not match the validated cache inventory")
    if actual_output != expected_output:
        raise M3RunInstrumentationError("cache volume verifier stdout does not report every inventory entry as OK")

    checks = {
        "verification_schema": verify.get("schema_version") == "mathcase-container-cache-content-verify-v1",
        "verification_variant": verify.get("variant") == "docker-volume",
        "verification_volume": verify.get("volume") == volume_name,
        "verification_pass": verify.get("exit_code") == 0 and isinstance(expected_entries, int) and not isinstance(expected_entries, bool) and expected_entries > 0 and verify.get("success_lines") == expected_entries,
        "manifest_inventory_binding": normalized_manifest == expected_manifest,
        "manifest_bytes_reopened": sha256_bytes(manifest_bytes) == verify.get("manifest_sha256"),
        "stdout_bytes_reopened": sha256_bytes(stdout_bytes) == verify.get("stdout_sha256"),
        "stdout_matches_manifest": actual_output == expected_output and len(actual_output) == expected_entries,
        "stderr_bytes_reopened_and_empty": not stderr_bytes,
        "network_disabled": verify.get("network_none") is True,
        "root_read_only": verify.get("read_only_root") is True,
        "volume_read_only": verify.get("volume_read_only") is True,
        "preparation_schema": prep.get("schema_version") == "mathcase-cache-remedy-volume-preparation-v2",
        "preparation_volume": prep.get("volume") == volume_name,
        "preparation_pass": prep.get("copy_exit_code") == 0 and prep.get("copy_network_none") is True,
        "inventory_binding": prep.get("cache_inventory_sha256") == expected_inventory_sha256,
        "preparation_receipt_binding": verify.get("prep_receipt_sha256") == prep_receipt_sha256,
    }
    if not all(checks.values()):
        failed = ", ".join(key for key, passed in checks.items() if not passed)
        raise M3RunInstrumentationError(f"cache volume evidence refused: {failed}")
    return {
        "schema_version": "mathcase-m3-cache-volume-provenance-v1",
        "backend": "docker-volume-read-only",
        "volume": volume_name,
        "cache_inventory_sha256": expected_inventory_sha256,
        "cache_inventory_path": str(cache_inventory_path.resolve(strict=True)),
        "manifest_path": str(manifest_path),
        "manifest_sha256": sha256_bytes(manifest_bytes),
        "verification_stdout_path": str(stdout_path),
        "verification_stdout_sha256": sha256_bytes(stdout_bytes),
        "verification_stderr_path": str(stderr_path),
        "verification_stderr_sha256": sha256_bytes(stderr_bytes),
        "entry_count": expected_entries,
        "volume_prep_receipt_path": str(prep_receipt_path),
        "volume_prep_receipt_sha256": prep_receipt_sha256,
        "volume_verification_receipt_path": str(verify_receipt_path),
        "volume_verification_receipt_sha256": verify_receipt_sha256,
        "network_none_during_copy_and_verification": True,
        "read_only_during_replay": True,
        "checks": checks,
    }


def phase_split(marker_times_ms: dict[str, float], total_elapsed_ms: float) -> dict[str, float | None]:
    """Return measured import/proof intervals from host-observed marker times."""
    imports = marker_times_ms.get("imports_loaded")
    begin = marker_times_ms.get("proofs_begin")
    end = marker_times_ms.get("proofs_end")
    return {
        "process_start_to_imports_loaded": imports,
        "imports_loaded_to_proofs_begin": round(begin - imports, 3) if imports is not None and begin is not None else None,
        "proofing": round(end - begin, 3) if begin is not None and end is not None else None,
        "postproof_to_exit": round(total_elapsed_ms - end, 3) if end is not None else None,
    }
