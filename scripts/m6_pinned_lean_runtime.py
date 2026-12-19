#!/usr/bin/env python3
"""Execute the M6 expression probe against the qualified, network-none Lean image."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.m3_cache_provenance import cache_lean_path, load_cache_provenance  # noqa: E402
from scripts.m3_direct_probe_runner import (  # noqa: E402
    IMAGE,
    LEAN_TOOLCHAIN,
    REVISION,
    absent_record,
    capture,
    capture_probe,
    parse_axiom_observations,
    probe_lean_version,
)
from scripts.m3_run_instrumentation import (  # noqa: E402
    cache_volume_mount_args,
    validate_cache_volume_receipts,
)

CACHE_ROOT = ROOT / "data/local/verification/project-continuation-2026-10-21/m3-module-olean-build-r1/lake-cache"
CACHE_RECEIPT = ROOT / "data/local/verification/project-continuation-2026-10-21/m3-cache-download-r2-20261021/cache-download-run-receipt-r3.json"
CACHE_VOLUME = "mathcase-m3-cache-control-r1"
VOLUME_VERIFY = ROOT / "data/local/verification/container-cache-remedies-r1/volume-prep-r1/cache-verify-receipt.json"
VOLUME_VERIFY_SHA256 = "7778abaa5c916643e5e9143e41040c942e060f58a9cada8b8c743de09ece83ea"
VOLUME_PREP = ROOT / "data/local/verification/container-cache-remedies-r1/volume-prep-r1/volume-prep-receipt.json"
VOLUME_PREP_SHA256 = "57819815ef5959e468c4375cd6e1137611d7d7de7e5bab992008adf28b83549f"
MATHLIB_ROOT = ROOT / "data/local/raw/mathlib4"
MATHLIB_MANIFEST_SHA256 = "56f0aa1ff2fe546d0356da6f12f15c1242a3a6d6199315ec9860be9c31209453"
METRICS_MARKER = "MATHCASE_EXPR_METRICS "
RUNNER = Path(__file__)
ORCHESTRATOR = Path(__file__).with_name("lean_expr_metrics.py")
_AXIOM_FAILURE = re.compile(r"(?i)\bsorryAx\b")


class M6RuntimeError(RuntimeError):
    """An M6 run could not meet its pinned execution requirements."""


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write_new(path: Path, raw: bytes) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return sha256_bytes(raw)


def _write_json_new(path: Path, value: Any) -> str:
    return _write_new(path, (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8"))


def _verify_snapshot(snapshot_dir: Path, rows: list[dict[str, Any]], snapshot_id: str) -> None:
    """Reopen every staged byte and recompute the content-addressed snapshot before launch."""
    canonical_rows: list[dict[str, Any]] = []
    for row in rows:
        path = snapshot_dir / row["path"]
        if path.is_symlink() or not path.is_file():
            raise RuntimeError(f"M6 snapshot input is not a regular file: {row['path']}")
        raw = path.read_bytes()
        if len(raw) != row["bytes"] or sha256_bytes(raw) != row["sha256"]:
            raise RuntimeError(f"M6 snapshot input changed after staging: {row['path']}")
        canonical_rows.append(row)
    canonical = "".join(
        f"{row['path']}\0{row['bytes']}\0{row['sha256']}\n"
        for row in sorted(canonical_rows, key=lambda item: item["path"])
    ).encode("utf-8")
    if sha256_bytes(canonical) != snapshot_id:
        raise RuntimeError("M6 source snapshot identity does not match staged bytes")


def _clean_capture(record: dict[str, Any]) -> dict[str, Any]:
    """Make the shared runner's byte-bearing process record JSON-safe."""
    stdout = record.get("stdout", b"") or b""
    stderr = record.get("stderr", b"") or b""
    if isinstance(stdout, str):
        stdout = stdout.encode("utf-8")
    if isinstance(stderr, str):
        stderr = stderr.encode("utf-8")
    return {
        "argv": record.get("argv"),
        "exit_code": record.get("exit_code"),
        "timed_out": bool(record.get("timed_out")),
        "elapsed_ms": record.get("elapsed_ms"),
        "started_at_utc": record.get("started_at_utc"),
        "finished_at_utc": record.get("finished_at_utc"),
        "stdout_bytes": len(stdout),
        "stdout_sha256": sha256_bytes(stdout),
        "stderr_bytes": len(stderr),
        "stderr_sha256": sha256_bytes(stderr),
    }


def _git_identity() -> dict[str, Any]:
    git = shutil.which("git")
    if not git:
        return {"status": "UNAVAILABLE", "branch": None, "head": None, "dirty_paths": None}
    branch = capture([git, "-C", str(ROOT), "branch", "--show-current"], timeout=10)
    head = capture([git, "-C", str(ROOT), "rev-parse", "HEAD"], timeout=10)
    status = capture([git, "-C", str(ROOT), "status", "--short", "--untracked-files=all"], timeout=20)
    if any(item.get("exit_code") != 0 or item.get("timed_out") for item in (branch, head, status)):
        return {"status": "FAILED", "branch": None, "head": None, "dirty_paths": None}
    status_lines = status["stdout"].decode("utf-8", errors="replace").splitlines()
    return {
        "status": "CAPTURED",
        "branch": branch["stdout"].decode("utf-8", errors="replace").strip(),
        "head": head["stdout"].decode("utf-8", errors="replace").strip(),
        "dirty_paths": status_lines,
    }


def _metrics_from_output(stdout: bytes, stderr: bytes, declaration: str) -> tuple[dict[str, Any], dict[str, list[str]]]:
    from scripts.lean_expr_metrics import parse_metrics_output

    combined = (stdout + b"\n" + stderr).decode("utf-8", errors="replace")
    metrics = parse_metrics_output(combined)
    if metrics.get("declaration") != declaration:
        raise ValueError("Lean returned metrics for a different declaration")
    axioms = parse_axiom_observations(combined)
    if declaration not in axioms:
        raise ValueError("Lean output has no #print axioms observation for the selected declaration")
    if any(_AXIOM_FAILURE.search(name) for values in axioms.values() for name in values):
        raise ValueError("Lean #print axioms output contains sorryAx")
    return metrics, axioms


def run_pinned_metrics(
    *,
    source_path: Path,
    source_bytes: bytes,
    instrumented_bytes: bytes,
    helper_bytes: bytes,
    orchestrator_bytes: bytes,
    project_root: Path,
    declaration: str,
    timeout: int,
    artifact_dir: Path,
) -> dict[str, Any]:
    """Capture a single M6 probe and its complete, reopenable execution chain."""
    if artifact_dir.exists() or artifact_dir.is_symlink():
        raise FileExistsError(f"refusing to overwrite M6 evidence directory: {artifact_dir}")
    artifact_dir.parent.mkdir(parents=True, exist_ok=True)
    artifact_dir.mkdir()
    snapshot_dir = artifact_dir / "snapshot"
    snapshot_dir.mkdir()

    project_root = project_root.resolve(strict=True)
    source_path = source_path.resolve(strict=True)
    if not source_path.is_relative_to(project_root):
        raise ValueError("M6 source must be inside the selected project")
    if source_path.read_bytes() != source_bytes:
        raise RuntimeError("M6 source changed after the orchestrator captured its bytes")
    if not orchestrator_bytes or ORCHESTRATOR.read_bytes() != orchestrator_bytes:
        raise RuntimeError("M6 orchestrator bytes do not match the executing file")
    runtime_bytes = RUNNER.read_bytes()
    orchestrator_sha256 = sha256_bytes(orchestrator_bytes)
    runtime_sha256 = sha256_bytes(runtime_bytes)
    helper_text = helper_bytes.decode("utf-8")
    source_text = source_bytes.decode("utf-8")
    from scripts.lean_expr_metrics import instrument_source
    if instrument_source(source_text, declaration, helper_text).encode("utf-8") != instrumented_bytes:
        raise RuntimeError("M6 instrumented source is not derived from the captured source and helper")
    helper_path = ORCHESTRATOR.with_name("lean_expr_metrics_helper.lean")
    if not helper_path.is_file() or helper_path.read_bytes() != helper_bytes:
        raise RuntimeError("M6 helper bytes changed after the orchestrator captured them")
    lakefile = next((project_root / name for name in ("lakefile.toml", "lakefile.lean") if (project_root / name).is_file()), None)
    manifest = project_root / "lake-manifest.json"
    toolchain = project_root / "lean-toolchain"
    if lakefile is None or not manifest.is_file() or not toolchain.is_file():
        raise ValueError("M6 snapshot requires a Lakefile, lake-manifest.json, and lean-toolchain")
    if toolchain.read_text(encoding="utf-8").strip() != "leanprover/lean4:v4.33.1":
        raise ValueError("M6 source project toolchain does not match the qualified Lean 4.33.1 image")
    project_manifest_sha256 = sha256_bytes(manifest.read_bytes())

    source_rel = source_path.relative_to(project_root).as_posix()
    copied = {
        "source.lean": source_bytes,
        "instrumented.lean": instrumented_bytes,
        "metrics-helper.lean": helper_bytes,
        lakefile.name: lakefile.read_bytes(),
        "lake-manifest.json": manifest.read_bytes(),
        "lean-toolchain": toolchain.read_bytes(),
    }
    snapshot_files = []
    copied_paths: dict[str, Path] = {}
    for name, raw in copied.items():
        path = snapshot_dir / name
        digest = _write_new(path, raw)
        copied_paths[name] = path
        snapshot_files.append({"path": name, "bytes": len(raw), "sha256": digest})
    snapshot_files.sort(key=lambda row: row["path"])
    canonical_snapshot = "".join(
        f"{row['path']}\0{row['bytes']}\0{row['sha256']}\n" for row in snapshot_files
    ).encode("utf-8")
    snapshot_id = sha256_bytes(canonical_snapshot)
    snapshot_manifest = {
        "schema_version": "mathcase-m6-source-snapshot-v1",
        "snapshot_id": snapshot_id,
        "source_path": source_rel,
        "declaration": declaration,
        "files": snapshot_files,
        "identity_rule": "SHA-256 of canonical sorted path/byte-count/SHA-256 rows",
    }
    snapshot_manifest_sha = _write_json_new(snapshot_dir / "snapshot-manifest.json", snapshot_manifest)

    from scripts.m3_cache_provenance import load_cache_provenance
    from scripts.m3_run_instrumentation import validate_cache_volume_receipts

    cache_provenance = None
    volume_provenance = None
    preflight_evidence: dict[str, Any] = {}
    stdout = b""
    stderr = b""
    run_record: dict[str, Any] = {
        "schema_version": "mathcase-m6-pinned-lean-run-v2",
        "evidence_class": "PINNED_ISOLATED_EXECUTION",
        "recorded_at_utc": now_utc(),
        "status": "FAILED_PREFLIGHT",
        "snapshot_id": snapshot_id,
        "snapshot_manifest_path": "snapshot/snapshot-manifest.json",
        "snapshot_manifest_sha256": snapshot_manifest_sha,
        "source_path": source_rel,
        "source_sha256": sha256_bytes(source_bytes),
        "instrumented_source_sha256": sha256_bytes(instrumented_bytes),
        "metrics_helper_sha256": sha256_bytes(helper_bytes),
        "declaration": declaration,
        "orchestrator_script_path": "scripts/lean_expr_metrics.py",
        "orchestrator_script_sha256": orchestrator_sha256,
        "runtime_script_path": "scripts/m6_pinned_lean_runtime.py",
        "runtime_script_sha256": runtime_sha256,
        "runner_script_path": "scripts/m6_pinned_lean_runtime.py",
        "runner_script_sha256": runtime_sha256,
        "python_executable": sys.executable,
        "python_version": sys.version,
        "working_tree_identity": _git_identity(),
        "configuration": {
            "image_id": IMAGE,
            "lean_toolchain": LEAN_TOOLCHAIN,
            "mathlib_revision": REVISION,
            "project_lake_manifest_sha256": project_manifest_sha256,
            "mathlib_lake_manifest_sha256": MATHLIB_MANIFEST_SHA256,
            "network_mode": "none",
            "container_root_read_only": True,
            "cache_volume": CACHE_VOLUME,
            "cache_volume_read_only": True,
            "cpu_limit": 2,
            "memory_limit": "4g",
            "pids_limit": 128,
            "timeout_seconds": timeout,
            "tmpfs": "/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777",
            "mounts": [
                {"host_path": str(MATHLIB_ROOT), "container_path": "/mathlib", "read_only": True},
                {"volume": CACHE_VOLUME, "container_path": "/mathcase/cache", "read_only": True},
                {"snapshot_path": "snapshot/instrumented.lean", "container_path": "/workspace/instrumented.lean", "read_only": True},
            ],
            "proof_scope": "One known-result expression-metrics probe; no candidate attempt or M3 pair acceptance.",
        },
    }
    request_sha = _write_json_new(artifact_dir / "run-request.json", {
        "schema_version": "mathcase-m6-pinned-lean-run-request-v2",
        "snapshot_id": snapshot_id,
        "snapshot_manifest_sha256": snapshot_manifest_sha,
        "declaration": declaration,
        "source_path": source_rel,
        "source_sha256": sha256_bytes(source_bytes),
        "instrumented_source_sha256": sha256_bytes(instrumented_bytes),
        "metrics_helper_sha256": sha256_bytes(helper_bytes),
        "project_lakefile_sha256": sha256_bytes(lakefile.read_bytes()),
        "project_lake_manifest_sha256": project_manifest_sha256,
        "mathlib_lake_manifest_sha256": MATHLIB_MANIFEST_SHA256,
        "lean_toolchain_sha256": sha256_bytes(toolchain.read_bytes()),
        "orchestrator_script_sha256": orchestrator_sha256,
        "runtime_script_sha256": runtime_sha256,
        "runner_script_sha256": runtime_sha256,
        "configuration": run_record["configuration"],
    })
    run_record["run_request_path"] = "run-request.json"
    run_record["run_request_sha256"] = request_sha

    try:
        request_path = artifact_dir / "run-request.json"
        if request_path.is_symlink() or not request_path.is_file():
            raise RuntimeError("M6 launch request is not a regular file")
        request_bytes = request_path.read_bytes()
        if sha256_bytes(request_bytes) != request_sha:
            raise RuntimeError("M6 launch request changed after it was written")
        request_record = json.loads(request_bytes.decode("utf-8"))
        if request_record.get("schema_version") != "mathcase-m6-pinned-lean-run-request-v2" or \
            request_record.get("snapshot_id") != snapshot_id or \
            request_record.get("source_sha256") != sha256_bytes(source_bytes) or \
            request_record.get("orchestrator_script_sha256") != orchestrator_sha256 or \
            request_record.get("runtime_script_sha256") != runtime_sha256:
            raise RuntimeError("M6 launch request failed its pre-execution identity check")
        if ORCHESTRATOR.read_bytes() != orchestrator_bytes or RUNNER.read_bytes() != runtime_bytes:
            raise RuntimeError("M6 producer/runtime script changed before execution")
        if source_path.read_bytes() != source_bytes or helper_path.read_bytes() != helper_bytes:
            raise RuntimeError("M6 source or helper changed before execution")
        if lakefile.read_bytes() != copied[lakefile.name] or manifest.read_bytes() != copied["lake-manifest.json"] or toolchain.read_bytes() != copied["lean-toolchain"]:
            raise RuntimeError("M6 Lake project inputs changed after snapshot capture")
        _verify_snapshot(snapshot_dir, snapshot_files, snapshot_id)
        docker = shutil.which("docker")
        if not docker:
            raise RuntimeError("Docker executable was not found")
        image_probe = capture([docker, "image", "inspect", IMAGE, "--format", "{{.Id}}"], timeout=20)
        preflight_evidence["image_probe"] = _clean_capture(image_probe)
        if image_probe.get("exit_code") != 0 or image_probe.get("timed_out") or image_probe["stdout"].decode("utf-8", errors="replace").strip() != IMAGE:
            raise RuntimeError("qualified M6 container image is unavailable or has a different image ID")

        cache_provenance = load_cache_provenance(
            CACHE_ROOT,
            CACHE_RECEIPT,
            expected_mathlib_revision=REVISION,
            expected_lean_toolchain=LEAN_TOOLCHAIN,
            expected_lake_manifest_sha256=MATHLIB_MANIFEST_SHA256,
            module="Mathlib.Data.Nat.Basic",
        )
        volume_provenance = validate_cache_volume_receipts(
            volume_name=CACHE_VOLUME,
            expected_inventory_sha256=cache_provenance["inventory_sha256"],
            cache_inventory_path=Path(cache_provenance["inventory_path"]),
            verify_receipt_path=VOLUME_VERIFY,
            verify_receipt_sha256=VOLUME_VERIFY_SHA256,
            prep_receipt_path=VOLUME_PREP,
            prep_receipt_sha256=VOLUME_PREP_SHA256,
            project_root=ROOT,
        )
        version_probe = probe_lean_version(docker)
        version_record = {
            "schema_version": "mathcase-m6-lean-version-preflight-v1",
            "recorded_at_utc": now_utc(),
            "runner_script_sha256": runtime_sha256,
            "orchestrator_script_sha256": orchestrator_sha256,
            "image_id": IMAGE,
            "expected_lean_toolchain": LEAN_TOOLCHAIN,
            "network_mode": "none",
            **version_probe,
        }
        preflight_evidence["lean_version_preflight_path"] = "lean-version-preflight.json"
        preflight_evidence["lean_version_preflight_sha256"] = _write_json_new(artifact_dir / "lean-version-preflight.json", version_record)
        if version_probe.get("status") != "PASS":
            raise RuntimeError(f"pinned image Lean version preflight failed: {version_probe.get('status')}")
        docker_version = capture([docker, "version", "--format", "{{.Server.Version}}"], timeout=20)
        preflight_evidence["docker_version"] = _clean_capture(docker_version)
        if docker_version.get("exit_code") != 0 or docker_version.get("timed_out"):
            raise RuntimeError("Docker daemon version could not be verified")

        container = f"mathcase-m6-metrics-{snapshot_id[:20]}"
        before = capture([docker, "inspect", container], timeout=10)
        if before.get("exit_code") == 0 or before.get("timed_out"):
            raise RuntimeError(f"refusing occupied or unresolved M6 container name: {container}")
        marker_dir = artifact_dir / "markers"
        marker_dir.mkdir()
        instrumented_path = copied_paths["instrumented.lean"].resolve(strict=True)
        mathlib_path = MATHLIB_ROOT.resolve(strict=True)
        argv = [
            docker, "run", "--rm", "--pull=never", "--name", container,
            "--network=none", "--read-only", "--user=65532:65532", "--cap-drop=ALL",
            "--security-opt=no-new-privileges:true", "--cpus=2", "--memory=4g", "--pids-limit=128",
            "--tmpfs", run_record["configuration"]["tmpfs"],
            "--env=HOME=/tmp", "--env=TMPDIR=/tmp", "--env=TMP=/tmp",
            "--env", "LEAN_PATH=" + cache_lean_path(),
            "--mount", f"type=bind,source={mathlib_path},target=/mathlib,readonly",
            *cache_volume_mount_args(CACHE_VOLUME),
            "--mount", f"type=bind,source={marker_dir.resolve(strict=True)},target=/markers",
            "--mount", f"type=bind,source={instrumented_path},target=/workspace/instrumented.lean,readonly",
            "--workdir=/mathlib", "--entrypoint=lean", IMAGE, "/workspace/instrumented.lean",
        ]
        run_record["container_name"] = container
        run_record["command_argv"] = argv
        run_record["cache_provenance"] = cache_provenance
        run_record["cache_volume_provenance"] = {
            "schema_version": volume_provenance.get("schema_version"),
            "volume": volume_provenance.get("volume"),
            "cache_inventory_sha256": volume_provenance.get("cache_inventory_sha256"),
            "volume_verification_receipt_sha256": volume_provenance.get("volume_verification_receipt_sha256"),
            "volume_prep_receipt_sha256": volume_provenance.get("volume_prep_receipt_sha256"),
            "read_only_during_replay": volume_provenance.get("read_only_during_replay"),
            "network_none_during_copy_and_verification": volume_provenance.get("network_none_during_copy_and_verification"),
            "checks": volume_provenance.get("checks"),
        }
        run = capture_probe(argv, marker_dir, container, timeout=timeout)
        stdout = run.get("stdout", b"") or b""
        stderr = run.get("stderr", b"") or b""
        if isinstance(stdout, str):
            stdout = stdout.encode("utf-8")
        if isinstance(stderr, str):
            stderr = stderr.encode("utf-8")
        stdout_sha = _write_new(artifact_dir / "stdout.bin", stdout)
        stderr_sha = _write_new(artifact_dir / "stderr.bin", stderr)
        post = capture([docker, "inspect", container], timeout=15)
        absent = absent_record(post, container)
        cleanup: list[dict[str, Any]] = []
        if run.get("timeout_stop"):
            cleanup.append({"kind": "timeout-stop", **_clean_capture(run["timeout_stop"])})
        if not absent:
            stop = capture([docker, "stop", "--timeout", "5", container], timeout=15)
            remove = capture([docker, "rm", "--force", container], timeout=15)
            cleanup.extend(({"kind": "stop", **_clean_capture(stop)}, {"kind": "remove", **_clean_capture(remove)}))
            post = capture([docker, "inspect", container], timeout=15)
            absent = absent_record(post, container)
        try:
            metrics, axioms = _metrics_from_output(stdout, stderr, declaration)
            metrics_status = "PASS"
            metrics_error = None
        except Exception as exc:
            metrics, axioms = None, parse_axiom_observations((stdout + b"\n" + stderr).decode("utf-8", errors="replace"))
            metrics_status = "FAILED"
            metrics_error = str(exc)
        passed = (
            run.get("exit_code") == 0 and not run.get("timed_out") and absent
            and metrics_status == "PASS"
        )
        run_record.update({
            "status": "EXECUTED_PASS" if passed else "EXECUTED_FAIL_OR_INCOMPLETE",
            "docker_executable": docker,
            "docker_server_version": docker_version["stdout"].decode("utf-8", errors="replace").strip(),
            "orchestrator_script_path": "scripts/lean_expr_metrics.py",
            "orchestrator_script_sha256": orchestrator_sha256,
            "runtime_script_path": "scripts/m6_pinned_lean_runtime.py",
            "runtime_script_sha256": runtime_sha256,
            "lean_version": version_probe.get("stdout_text"),
            "image_probe": _clean_capture(image_probe),
            "lean_version_preflight_path": "lean-version-preflight.json",
            "lean_version_preflight_sha256": preflight_evidence.get("lean_version_preflight_sha256"),
            "elapsed_ms": run.get("elapsed_ms"),
            "started_at_utc": run.get("started_at_utc"),
            "finished_at_utc": run.get("finished_at_utc"),
            "elapsed_ms": run.get("elapsed_ms"),
            "exit_code": run.get("exit_code"),
            "timed_out": bool(run.get("timed_out")),
            "container_absent_after_cleanup": absent,
            "cleanup_actions": cleanup,
            "stdout_path": "stdout.bin",
            "stdout_bytes": len(stdout),
            "stdout_sha256": stdout_sha,
            "stderr_path": "stderr.bin",
            "stderr_bytes": len(stderr),
            "stderr_sha256": stderr_sha,
            "metrics_parse_status": metrics_status,
            "metrics_parse_error": metrics_error,
            "metrics_payload_sha256": sha256_bytes(json.dumps(metrics, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")) if metrics else None,
            "axiom_observations": axioms,
            "phase_marker_status": "NOT_INSTRUMENTED_FOR_SINGLE_PASS_EXPRESSION_METRICS",
            "marker_times_ms": run.get("marker_times_ms", {}),
            "preflight_evidence": preflight_evidence,
        })
        run_sha = _write_json_new(artifact_dir / "run-receipt.json", run_record)
        if not passed:
            raise M6RuntimeError(f"M6 pinned Lean run failed; preserved run receipt at {artifact_dir / 'run-receipt.json'}")
        return {
            "metrics": metrics,
            "axiom_observations": axioms,
            "lean_version": version_probe.get("stdout_text"),
            "run_receipt_path": "run-receipt.json",
            "run_receipt_sha256": run_sha,
            "run_request_path": "run-request.json",
            "run_request_sha256": request_sha,
            "stdout_path": "stdout.bin",
            "stdout_sha256": stdout_sha,
            "stderr_path": "stderr.bin",
            "stderr_sha256": stderr_sha,
            "snapshot_id": snapshot_id,
            "snapshot_manifest_path": "snapshot/snapshot-manifest.json",
            "snapshot_manifest_sha256": snapshot_manifest_sha,
            "instrumented_source_path": "snapshot/instrumented.lean",
            "instrumented_source_sha256": sha256_bytes(instrumented_bytes),
            "snapshot_files": snapshot_files,
            "orchestrator_script_sha256": orchestrator_sha256,
            "runtime_script_sha256": runtime_sha256,
            "source_sha256": sha256_bytes(source_bytes),
            "metrics_helper_sha256": sha256_bytes(helper_bytes),
        }
    except Exception as exc:
        run_record["status"] = "FAILED_PREFLIGHT"
        run_record["failure"] = {"type": type(exc).__name__, "message": str(exc)}
        run_record["preflight_evidence"] = preflight_evidence
        run_record["cache_provenance"] = cache_provenance
        run_record["cache_volume_provenance"] = None if volume_provenance is None else {
            "schema_version": volume_provenance.get("schema_version"),
            "volume": volume_provenance.get("volume"),
            "cache_inventory_sha256": volume_provenance.get("cache_inventory_sha256"),
            "volume_verification_receipt_sha256": volume_provenance.get("volume_verification_receipt_sha256"),
            "volume_prep_receipt_sha256": volume_provenance.get("volume_prep_receipt_sha256"),
            "network_none_during_copy_and_verification": volume_provenance.get("network_none_during_copy_and_verification"),
        }
        receipt_path = artifact_dir / "run-receipt.json"
        if not receipt_path.exists():
            _write_json_new(receipt_path, run_record)
        if isinstance(exc, M6RuntimeError):
            raise
        raise M6RuntimeError(f"M6 pinned Lean preflight failed; preserved run receipt at {receipt_path}: {exc}") from exc
