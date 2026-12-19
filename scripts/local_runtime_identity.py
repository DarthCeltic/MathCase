"""Small, local-only runtime fingerprints for MathCase Python bridges."""

from __future__ import annotations

import hashlib
import importlib.metadata
import importlib.util
import json
import os
import platform
import re
import signal
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Iterable

if __package__:
    from .lean_toolchain import resolve_lean_bin_dir
else:
    from lean_toolchain import resolve_lean_bin_dir


SCHEMA_VERSION = "mathcase-python-runtime-identity-v1"
_PACKAGE_NAME_SEPARATORS = re.compile(r"[-_.]+")
_WORKER_MAX_REQUEST_BYTES = 256 * 1024
_WORKER_CLEANUP_SECONDS = 2.0


class RuntimeIdentityCaptureTimeout(TimeoutError):
    def __init__(self, worker_pid: int, *, worker_exit_confirmed: bool):
        confirmation = "confirmed" if worker_exit_confirmed else "not confirmed"
        super().__init__(
            "runtime identity capture exceeded its process budget; worker exit "
            + confirmation
        )
        self.worker_pid = worker_pid
        self.worker_exit_confirmed = worker_exit_confirmed


def canonical_package_name(name: str) -> str:
    return _PACKAGE_NAME_SEPARATORS.sub("-", name).lower()


def package_inventory_digest(packages: Iterable[dict[str, str]]) -> str:
    ordered = sorted(
        packages,
        key=lambda package: "\0".join(
            (
                package.get("name", ""),
                package.get("version", ""),
                package.get("source_revision", ""),
                package.get("direct_url_sha256", ""),
            )
        ),
    )
    canonical = "".join(
        "\0".join(
            (
                package.get("name", ""),
                package.get("version", ""),
                package.get("source_revision", ""),
                package.get("direct_url_sha256", ""),
            )
        )
        + "\n"
        for package in ordered
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _tree_sha256(root: Path) -> str:
    files = sorted(
        path
        for path in root.rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and path.suffix not in {".pyc", ".pyo"}
    )
    digest = hashlib.sha256()
    for path in files:
        relative = path.relative_to(root).as_posix()
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(bytes.fromhex(_sha256_file(path)))
        digest.update(b"\n")
    return digest.hexdigest()


def _package_inventory() -> list[dict[str, str]]:
    packages: list[dict[str, str]] = []
    for distribution in importlib.metadata.distributions():
        raw_name = distribution.metadata.get("Name")
        if not raw_name:
            continue
        direct_url_text = distribution.read_text("direct_url.json") or ""
        source_revision = ""
        if direct_url_text:
            try:
                direct_url = json.loads(direct_url_text)
                source_revision = str(direct_url.get("vcs_info", {}).get("commit_id", ""))
            except (TypeError, ValueError):
                # Retain the direct-URL digest even if metadata is malformed.
                source_revision = ""
        package = {
            "name": canonical_package_name(raw_name),
            "version": distribution.version or "unknown",
            "source_revision": source_revision,
            "direct_url_sha256": hashlib.sha256(direct_url_text.encode("utf-8")).hexdigest()
            if direct_url_text
            else "",
        }
        packages.append(package)
    packages.sort(
        key=lambda package: "\0".join(
            (
                package["name"],
                package["version"],
                package["source_revision"],
                package["direct_url_sha256"],
            )
        )
    )
    if len({package_inventory_key(package) for package in packages}) != len(packages):
        raise RuntimeError("Python package inventory contains duplicate distribution identities")
    return packages


def package_inventory_key(package: dict[str, str]) -> str:
    return "\0".join(
        (
            package.get("name", ""),
            package.get("version", ""),
            package.get("source_revision", ""),
            package.get("direct_url_sha256", ""),
        )
    )


def _module_artifact(module_name: str) -> dict[str, str] | None:
    spec = importlib.util.find_spec(module_name)
    if spec is None or spec.origin is None:
        return None
    origin = Path(spec.origin).resolve()
    root = origin.parent if origin.name == "__init__.py" else origin
    if not root.exists():
        return None
    digest = _tree_sha256(root) if root.is_dir() else _sha256_file(root)
    return {
        "role": f"{module_name}_module_tree",
        "path": str(root),
        "sha256": digest,
    }


def _file_artifact(role: str, path: Path, *, required: bool = False) -> dict[str, str] | None:
    resolved = path.resolve()
    if not resolved.is_file():
        if required:
            raise FileNotFoundError(f"required runtime artifact is missing: {resolved}")
        return None
    return {"role": role, "path": str(resolved), "sha256": _sha256_file(resolved)}


def build_runtime_identity(
    runtime_kind: str,
    *,
    module_names: Iterable[str] = (),
    project_root: str | Path | None = None,
    derived_values: dict[str, str] | None = None,
    extra_files: Iterable[tuple[str, str | Path, bool]] = (),
) -> dict[str, Any]:
    """Fingerprint the current Python package inventory and selected runtime files.

    Environment variable values are deliberately omitted. Derived path values
    are hashed so the trace binds them without storing machine-specific paths.
    """
    packages = _package_inventory()
    artifacts: list[dict[str, str]] = []
    artifacts.append(_file_artifact("python_executable", Path(sys.executable), required=True))
    for module_name in sorted(set(module_names)):
        artifact = _module_artifact(module_name)
        if artifact is not None:
            artifacts.append(artifact)

    lake = shutil.which("lake")
    if lake:
        artifact = _file_artifact("lake_executable", Path(lake))
        if artifact is not None:
            artifacts.append(artifact)

    if project_root is not None:
        root = Path(project_root).resolve(strict=True)
        for filename, role, required in (
            ("lean-toolchain", "lean_toolchain", True),
            ("lake-manifest.json", "lake_manifest", True),
            ("lakefile.toml", "lake_configuration", False),
            ("lakefile.lean", "lake_configuration", False),
        ):
            artifact = _file_artifact(role, root / filename, required=required)
            if artifact is not None:
                artifacts.append(artifact)
        if not any(item["role"] == "lake_configuration" for item in artifacts):
            raise FileNotFoundError(f"Lake configuration is missing from {root}")

    for role, path, required in extra_files:
        artifact = _file_artifact(role, Path(path), required=required)
        if artifact is not None:
            artifacts.append(artifact)

    if runtime_kind in {"pantograph-search", "pantograph-replay"}:
        if project_root is None:
            raise ValueError("Pantograph runtime identity requires a pinned Lean project root")
        toolchain_text = (Path(project_root).resolve(strict=True) / "lean-toolchain").read_text(encoding="utf-8").strip()
        toolchain_dir = resolve_lean_bin_dir(toolchain_text)
        executable_suffix = ".exe" if sys.platform == "win32" else ""
        artifacts.append(_file_artifact("toolchain_lean", toolchain_dir / f"lean{executable_suffix}", required=True))
        artifacts.append(_file_artifact("toolchain_lake", toolchain_dir / f"lake{executable_suffix}", required=True))

    for name, value in sorted((derived_values or {}).items()):
        artifacts.append(
            {
                "role": f"derived_value:{name}",
                "path": "(value-redacted)",
                "sha256": hashlib.sha256(value.encode("utf-8")).hexdigest(),
            }
        )

    artifacts.sort(key=lambda artifact: (artifact["role"], artifact["path"]))
    return {
        "schema_version": SCHEMA_VERSION,
        "runtime_kind": runtime_kind,
        "python_implementation": platform.python_implementation(),
        "python_version": platform.python_version(),
        "package_inventory_sha256": package_inventory_digest(packages),
        "packages": packages,
        "artifacts": artifacts,
    }


def capture_runtime_identity(
    runtime_kind: str,
    *,
    timeout_seconds: float,
    module_names: Iterable[str] = (),
    project_root: str | Path | None = None,
    derived_values: dict[str, str] | None = None,
    extra_files: Iterable[tuple[str, str | Path, bool]] = (),
) -> dict[str, Any]:
    """Capture an identity in an owned child process with a hard wall deadline.

    The parent kills and reaps the worker process tree if hashing or metadata
    discovery stalls. This keeps synchronous filesystem work from escaping the
    Pantograph phase budget.
    """
    if not isinstance(timeout_seconds, (int, float)) or isinstance(timeout_seconds, bool) or timeout_seconds <= 0:
        raise ValueError("runtime identity worker timeout must be positive")
    request = {
        "runtime_kind": runtime_kind,
        "module_names": sorted(set(module_names)),
        "project_root": str(project_root) if project_root is not None else None,
        "derived_values": derived_values or {},
        "extra_files": [
            {"role": role, "path": str(path), "required": bool(required)}
            for role, path, required in extra_files
        ],
    }
    command = [sys.executable, str(Path(__file__).resolve()), "--worker"]
    return _run_identity_worker(command, request, timeout_seconds=float(timeout_seconds))


def _run_identity_worker(
    command: list[str],
    request: dict[str, Any],
    *,
    timeout_seconds: float,
) -> dict[str, Any]:
    request_bytes = json.dumps(request, separators=(",", ":")).encode("utf-8")
    if len(request_bytes) > _WORKER_MAX_REQUEST_BYTES:
        raise ValueError("runtime identity worker request exceeds its size limit")
    started = time.monotonic()
    deadline = started + timeout_seconds
    kwargs: dict[str, Any] = {
        "stdin": subprocess.PIPE,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    try:
        worker = subprocess.Popen(command, **kwargs)
    except OSError as error:
        raise RuntimeError("could not start runtime identity worker") from error

    remaining = deadline - time.monotonic()
    if remaining <= 0:
        exited = _stop_and_reap_identity_worker(worker)
        raise RuntimeIdentityCaptureTimeout(worker.pid, worker_exit_confirmed=exited)
    try:
        output, _ = worker.communicate(input=request_bytes, timeout=remaining)
    except subprocess.TimeoutExpired as error:
        exited = _stop_and_reap_identity_worker(worker)
        raise RuntimeIdentityCaptureTimeout(worker.pid, worker_exit_confirmed=exited) from error
    if worker.returncode != 0:
        raise RuntimeError("runtime identity worker failed")
    try:
        result = json.loads(output)
    except (TypeError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RuntimeError("runtime identity worker returned malformed output") from error
    if not isinstance(result, dict) or result.get("schema_version") != SCHEMA_VERSION:
        raise RuntimeError("runtime identity worker returned an incompatible identity")
    return result


def _stop_and_reap_identity_worker(worker: subprocess.Popen[bytes]) -> bool:
    cleanup_deadline = time.monotonic() + _WORKER_CLEANUP_SECONDS
    _terminate_identity_worker_tree(worker, cleanup_deadline)
    return _reap_identity_worker(worker, cleanup_deadline)


def _terminate_identity_worker_tree(
    worker: subprocess.Popen[bytes], cleanup_deadline: float
) -> None:
    if os.name == "nt":
        remaining = cleanup_deadline - time.monotonic()
        if remaining > 0:
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(worker.pid), "/T", "/F"],
                    check=False,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=remaining,
                )
            except (OSError, subprocess.TimeoutExpired):
                pass
        if worker.poll() is None:
            worker.kill()
        return
    try:
        os.killpg(worker.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except OSError:
        if worker.poll() is None:
            worker.kill()


def _reap_identity_worker(worker: subprocess.Popen[bytes], cleanup_deadline: float) -> bool:
    remaining = cleanup_deadline - time.monotonic()
    if remaining <= 0:
        return worker.poll() is not None
    try:
        worker.communicate(timeout=remaining)
    except subprocess.TimeoutExpired:
        worker.kill()
        remaining = cleanup_deadline - time.monotonic()
        if remaining <= 0:
            return worker.poll() is not None
        try:
            worker.communicate(timeout=remaining)
        except subprocess.TimeoutExpired:
            return worker.poll() is not None
    return worker.poll() is not None


def _identity_worker_main() -> int:
    raw = sys.stdin.buffer.read(_WORKER_MAX_REQUEST_BYTES + 1)
    if len(raw) > _WORKER_MAX_REQUEST_BYTES:
        return 2
    try:
        request = json.loads(raw)
        identity = build_runtime_identity(
            request["runtime_kind"],
            module_names=request["module_names"],
            project_root=request["project_root"],
            derived_values=request["derived_values"],
            extra_files=(
                (item["role"], item["path"], item["required"])
                for item in request["extra_files"]
            ),
        )
    except Exception:
        return 2
    sys.stdout.write(json.dumps(identity, separators=(",", ":")))
    sys.stdout.flush()
    return 0


if __name__ == "__main__" and sys.argv[1:] == ["--worker"]:
    raise SystemExit(_identity_worker_main())
