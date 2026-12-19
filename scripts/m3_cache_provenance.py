"""Validate and bind the Mathlib cache used by an M3 replay."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Any

if __package__:
    from .path_identity import same_existing_path
else:
    from path_identity import same_existing_path


CACHE_MOUNT_PATH = "/mathcase/cache"
CACHE_PACKAGE_IDS = (
    "aesop",
    "batteries",
    "importGraph",
    "LeanSearchClient",
    "plausible",
    "proofwidgets",
    "Qq",
)
REQUIRED_TARGET_MODULES = (
    "Mathlib.Analysis.SpecialFunctions.Pow.Real",
    "Mathlib.Geometry.Euclidean.Basic",
    "Mathlib.MeasureTheory.Measure.FiniteMeasure",
    "Mathlib.NumberTheory.Divisors",
    "Mathlib.Topology.Basic",
)
CACHE_PROVENANCE_CLASSES = {
    "LOCAL_ISOLATED_SOURCE_BUILD",
    "OFFICIAL_CI_PREBUILT_CACHE",
    "MIXED_CACHE_PROVENANCE",
}
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_REVISION = re.compile(r"^[0-9a-f]{40}$")
_MODULE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+$")


class CacheProvenanceError(ValueError):
    """A cache cannot be used without a complete, matching provenance chain."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _artifact_path(receipt_path: Path, artifact: dict[str, Any], label: str) -> Path:
    raw_path = artifact.get("path")
    expected_sha = artifact.get("sha256")
    if not isinstance(raw_path, str) or not raw_path:
        raise CacheProvenanceError(f"cache receipt is missing {label} path")
    if not isinstance(expected_sha, str) or not _SHA256.fullmatch(expected_sha.lower()):
        raise CacheProvenanceError(f"cache receipt has invalid {label} SHA-256")
    path = Path(raw_path)
    if not path.is_absolute():
        path = receipt_path.parent / path
    if path.is_symlink():
        raise CacheProvenanceError(f"cache {label} must not be a symlink")
    try:
        path = path.resolve(strict=True)
    except OSError as exc:
        raise CacheProvenanceError(f"cache {label} is unavailable") from exc
    if path.is_symlink() or not path.is_file():
        raise CacheProvenanceError(f"cache {label} must be a regular file")
    if sha256_file(path) != expected_sha.lower():
        raise CacheProvenanceError(f"cache {label} SHA-256 does not match its receipt")
    return path


def _load_json(path: Path, label: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CacheProvenanceError(f"{label} is not readable JSON") from exc
    if not isinstance(value, dict):
        raise CacheProvenanceError(f"{label} must be a JSON object")
    return value


def _load_inventory_entries(path: Path) -> dict[str, dict[str, Any]]:
    entries: dict[str, dict[str, Any]] = {}
    try:
        with path.open("r", encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, start=1):
                entry = json.loads(line)
                if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
                    raise CacheProvenanceError(f"cache inventory row {line_number} is malformed")
                relative_path = entry["path"]
                if relative_path in entries:
                    raise CacheProvenanceError(f"cache inventory contains duplicate path: {relative_path}")
                entries[relative_path] = entry
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CacheProvenanceError("cache after inventory is unreadable") from exc
    return entries


def _verify_module_entry(
    root: Path,
    inventory_entries: dict[str, dict[str, Any]],
    module: str,
) -> dict[str, str]:
    relative_path = Path("build", "lib", "lean", *module.split(".")).with_suffix(".olean")
    relative_posix = relative_path.as_posix()
    module_path = root / relative_path
    if not module_path.is_file() or module_path.is_symlink():
        raise CacheProvenanceError(f"required module OLean is missing: {module}")
    inventory_entry = inventory_entries.get(relative_posix)
    module_sha256 = sha256_file(module_path)
    if not isinstance(inventory_entry, dict) or inventory_entry.get("kind") != "file":
        raise CacheProvenanceError(f"required module OLean is absent from the pinned inventory: {module}")
    if inventory_entry.get("sha256") != module_sha256:
        raise CacheProvenanceError(f"required module OLean differs from the pinned inventory: {module}")
    return {"module": module, "relative_path": relative_posix, "sha256": module_sha256}


def load_cache_provenance(
    cache_root: Path,
    cache_run_receipt_path: Path,
    *,
    expected_mathlib_revision: str,
    expected_lean_toolchain: str,
    expected_lake_manifest_sha256: str,
    module: str,
) -> dict[str, Any]:
    """Fail closed unless this exact cache and module match the pinned evidence."""
    if not _REVISION.fullmatch(expected_mathlib_revision.lower()):
        raise CacheProvenanceError("expected Mathlib revision is not a pinned 40-character commit")
    if not _SHA256.fullmatch(expected_lake_manifest_sha256.lower()):
        raise CacheProvenanceError("expected Lake manifest SHA-256 is invalid")
    if not _MODULE.fullmatch(module):
        raise CacheProvenanceError("candidate module name is invalid")

    if cache_run_receipt_path.is_symlink():
        raise CacheProvenanceError("cache run receipt must not be a symlink")
    try:
        root = cache_root.resolve(strict=True)
        receipt_path = cache_run_receipt_path.resolve(strict=True)
    except OSError as exc:
        raise CacheProvenanceError("cache root or cache run receipt is unavailable") from exc
    if not root.is_dir():
        raise CacheProvenanceError("cache root must be a directory")
    if receipt_path.is_symlink() or not receipt_path.is_file():
        raise CacheProvenanceError("cache run receipt must be a regular file")

    receipt_bytes = receipt_path.read_bytes()
    cache_receipt = _load_json(receipt_path, "cache run receipt")
    request = cache_receipt.get("request")
    if not isinstance(request, dict):
        raise CacheProvenanceError("cache run receipt has no request binding")
    recorded_root = request.get("target_cache_copy")
    if not isinstance(recorded_root, str) or not same_existing_path(recorded_root, root):
        raise CacheProvenanceError("cache root does not match the cache run receipt")
    revision = request.get("pinned_revision")
    if not isinstance(revision, str) or revision.lower() != expected_mathlib_revision.lower():
        raise CacheProvenanceError("cache run receipt is bound to a different Mathlib revision")
    lean_toolchain = request.get("lean_toolchain")
    if not isinstance(lean_toolchain, str) or lean_toolchain != expected_lean_toolchain:
        raise CacheProvenanceError("cache run receipt is bound to a different Lean toolchain")
    manifest_sha = request.get("lake_manifest_sha256")
    if not isinstance(manifest_sha, str) or manifest_sha.lower() != expected_lake_manifest_sha256.lower():
        raise CacheProvenanceError("cache run receipt is bound to a different Lake manifest")

    after = cache_receipt.get("inventories", {}).get("after")
    if not isinstance(after, dict) or after.get("target_modules_present") != "5/5":
        raise CacheProvenanceError("cache run receipt does not verify all five target modules")
    inventory_path = _artifact_path(receipt_path, after.get("inventory", {}), "after inventory")
    inventory_sha256 = sha256_file(inventory_path)
    summary_path = _artifact_path(receipt_path, after.get("summary", {}), "after inventory summary")
    summary = _load_json(summary_path, "after inventory summary")
    if summary.get("target_present_count") != 5:
        raise CacheProvenanceError("after inventory summary does not confirm all five target modules")
    inventory_entries = _load_inventory_entries(inventory_path)

    local_build = cache_receipt.get("local_source_build")
    provenance_class = cache_receipt.get("cache_provenance_class")
    if not isinstance(local_build, dict):
        local_build = {}
    if provenance_class is None:
        provenance_class = local_build.get("provenance_class")
    if provenance_class not in CACHE_PROVENANCE_CLASSES:
        raise CacheProvenanceError("cache provenance class is missing or unsupported")

    target_modules = [
        _verify_module_entry(root, inventory_entries, target_module)
        for target_module in REQUIRED_TARGET_MODULES
    ]
    module_record = _verify_module_entry(root, inventory_entries, module)

    missing_packages = [
        package
        for package in CACHE_PACKAGE_IDS
        if not (root / "packages" / package / ".lake" / "build" / "lib" / "lean").is_dir()
    ]
    if missing_packages:
        raise CacheProvenanceError(f"cache is missing package build roots: {', '.join(missing_packages)}")

    return {
        "schema_version": "mathcase-m3-cache-provenance-v1",
        "cache_root_path": str(root),
        "cache_mount_path": CACHE_MOUNT_PATH,
        "cache_mount_read_only": True,
        "provenance_class": provenance_class,
        "mathlib_revision": revision.lower(),
        "lean_toolchain": lean_toolchain,
        "lake_manifest_sha256": manifest_sha.lower(),
        "cache_run_receipt_path": str(receipt_path),
        "cache_run_receipt_sha256": hashlib.sha256(receipt_bytes).hexdigest(),
        "inventory_path": str(inventory_path),
        "inventory_sha256": inventory_sha256,
        "target_modules": target_modules,
        "module_olean": module_record,
    }


def cache_lean_path(mount_path: str = CACHE_MOUNT_PATH) -> str:
    if not mount_path.startswith("/") or "\x00" in mount_path:
        raise CacheProvenanceError("cache mount path must be absolute in the sandbox")
    roots = [f"{mount_path}/build/lib/lean"]
    roots.extend(
        f"{mount_path}/packages/{package}/.lake/build/lib/lean"
        for package in CACHE_PACKAGE_IDS
    )
    return ":".join(roots)


def cache_mount_args(cache_root: Path, mount_path: str = CACHE_MOUNT_PATH) -> list[str]:
    if mount_path != CACHE_MOUNT_PATH:
        raise CacheProvenanceError("unexpected M3 cache mount path")
    return [
        "--mount",
        f"type=bind,source={cache_root.resolve(strict=True)},target={mount_path},readonly",
    ]
