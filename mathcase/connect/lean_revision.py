"""A small, pinned Lean proof-revision loop for the local MathCase MCP.

This is deliberately an allowlisted teaching/revision case, not an arbitrary
code execution service.  The frozen target is the Lean-core reconstruction of
``Nat.add_assoc`` in ``proofs/r0b/MathCaseR0b.lean``.  Callers submit source
bytes, receive the real compiler diagnostic, and can replay the resulting
receipt in a fresh process.  No network, provider, or package download is
performed by this module.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_PATH = PROJECT_ROOT / "proofs" / "r0b" / "MathCaseR0b.lean"
TOOLCHAIN_PATH = PROJECT_ROOT / "proofs" / "r0b" / "lean-toolchain"
CASE_ID = "r0b-nat-add-assoc-v1"
SCHEMA = "mathcase-lean-proof-revision-v1"
TARGET = "(n m k : Nat), (n + m) + k = n + (m + k)"
TARGET_DESCRIPTION = "For all natural numbers n, m, and k, (n + m) + k equals n + (m + k)."
DECLARATION = "theorem mathcaseNatAddAssoc (n m k : Nat) : (n + m) + k = n + (m + k) :="
MAX_SOURCE_BYTES = 256 * 1024
TIMEOUT_SECONDS = 30
# Optional: a folder holding one subfolder per installed Lean toolchain, named as
# elan names them (leanprover--lean4---v4.33.1). When set, the pinned toolchain
# is taken from there instead of from PATH, so no elan link is needed.
TOOLCHAINS_ENV = "MATHCASE_LEAN_TOOLCHAINS"


class LeanRevisionError(ValueError):
    """A revision request or receipt failed its fixed contract."""


def _sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _canonical(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _sha_value(value: Any) -> str:
    return _sha_bytes(_canonical(value))


def _toolchain() -> str:
    try:
        value = TOOLCHAIN_PATH.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise LeanRevisionError("PINNED_TOOLCHAIN_UNAVAILABLE") from exc
    if value != "leanprover/lean4:v4.33.1":
        raise LeanRevisionError("PINNED_TOOLCHAIN_MISMATCH")
    return value


def _toolchain_folder_name(toolchain: str) -> str:
    """The folder elan gives a toolchain: leanprover/lean4:v4.33.1 -> leanprover--lean4---v4.33.1."""
    return toolchain.replace("/", "--").replace(":", "---")


def _pinned_toolchain_lean(folder: str) -> Path:
    toolchain = _toolchain()
    name = _toolchain_folder_name(toolchain)
    binaries = Path(folder).expanduser() / name / "bin"
    for candidate in (binaries / "lean", binaries / "lean.exe"):
        if candidate.is_file():
            return candidate
    raise LeanRevisionError(
        f"LEAN_TOOLCHAIN_UNAVAILABLE: {TOOLCHAINS_ENV} names the folder {folder}, "
        f"which has no {name}/bin/lean for the pinned toolchain {toolchain}."
    )


def _lean_command() -> list[str]:
    folder = os.environ.get(TOOLCHAINS_ENV, "").strip()
    if folder:
        return [str(_pinned_toolchain_lean(folder)), "--stdin"]
    executable = shutil.which("lean")
    if not executable:
        raise LeanRevisionError("LEAN_EXECUTABLE_UNAVAILABLE")
    return [executable, "--stdin"]


def _lean_version(command: list[str]) -> str:
    try:
        result = subprocess.run(command[:1] + ["--version"], cwd=SOURCE_PATH.parent,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise LeanRevisionError("LEAN_VERSION_UNAVAILABLE") from exc
    version = result.stdout.decode("utf-8", errors="replace").strip()
    if result.returncode != 0 or not version.startswith("Lean (version 4.33.1,"):
        raise LeanRevisionError("LEAN_VERSION_MISMATCH")
    return version


def _validate_request(source: Any, target: Any) -> tuple[str, str, bytes]:
    toolchain = _toolchain()
    if not isinstance(target, str) or target != TARGET:
        raise LeanRevisionError("TARGET_MISMATCH: the frozen target is unchanged Nat.add_assoc")
    if not isinstance(source, str) or not source.strip():
        raise LeanRevisionError("SOURCE_INVALID: supply the complete Lean source")
    source_bytes = source.encode("utf-8")
    if len(source_bytes) > MAX_SOURCE_BYTES:
        raise LeanRevisionError("SOURCE_TOO_LARGE")
    if DECLARATION not in source:
        raise LeanRevisionError("TARGET_MISMATCH: source declaration does not bind the frozen target")
    for forbidden in ("import ", "axiom ", "sorry", "admit", "unsafe", "run_tac"):
        if forbidden in source:
            raise LeanRevisionError(f"SOURCE_RESTRICTED: {forbidden.strip()} is not allowed in this case")
    return toolchain, target, source_bytes


def _helper_lemmas(source: str) -> list[str]:
    # The proof's explicit induction step rewrites with this Lean-core lemma.
    return ["Nat.add_succ"] if "Nat.add_succ" in source else []


def _diagnostics(stdout: str, stderr: str) -> str:
    return "\n".join(part for part in (stdout.strip(), stderr.strip()) if part)


def check_lean_revision(source: Any, target: Any = TARGET, attempt_label: Any = "") -> dict[str, Any]:
    """Compile one revision of the frozen target and return a replayable receipt."""
    toolchain, target_text, source_bytes = _validate_request(source, target)
    label = attempt_label if isinstance(attempt_label, str) else ""
    label = label.strip()[:120]
    command = _lean_command()
    version = _lean_version(command)
    try:
        result = subprocess.run(command, cwd=SOURCE_PATH.parent, input=source_bytes,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=TIMEOUT_SECONDS, check=False)
        stdout_bytes = result.stdout or b""
        stderr_bytes = result.stderr or b""
        status = "target_accepted" if result.returncode == 0 else "target_rejected"
        exit_code: int | None = result.returncode
    except subprocess.TimeoutExpired as exc:
        stdout_bytes = exc.stdout or b""
        stderr_bytes = exc.stderr or b""
        status = "timeout"
        exit_code = 124
    except OSError as exc:
        stdout_bytes = b""
        stderr_bytes = str(exc).encode("utf-8", errors="replace")
        status = "toolchain_error"
        exit_code = None
    stdout = stdout_bytes.decode("utf-8", errors="replace")
    stderr = stderr_bytes.decode("utf-8", errors="replace")
    body: dict[str, Any] = {
        "schema": SCHEMA,
        "case_id": CASE_ID,
        "target": target_text,
        "target_description": TARGET_DESCRIPTION,
        "attempt_label": label,
        "source": source,
        "source_sha256": _sha_bytes(source_bytes),
        "toolchain": toolchain,
        "lean_version": version,
        "command": ["lean", "--stdin"],
        "status": status,
        "exit_code": exit_code,
        "stdout": stdout,
        "stderr": stderr,
        "stdout_sha256": _sha_bytes(stdout_bytes),
        "stderr_sha256": _sha_bytes(stderr_bytes),
        "diagnostics": _diagnostics(stdout, stderr),
        "helper_lemmas": _helper_lemmas(source),
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    body["receipt_sha256"] = _sha_value(body)
    return body


def verify_receipt(receipt: Any) -> None:
    if not isinstance(receipt, dict) or receipt.get("schema") != SCHEMA:
        raise LeanRevisionError("RECEIPT_INVALID")
    expected = receipt.get("receipt_sha256")
    if not isinstance(expected, str):
        raise LeanRevisionError("RECEIPT_DIGEST_MISSING")
    body = dict(receipt)
    body.pop("receipt_sha256", None)
    if _sha_value(body) != expected:
        raise LeanRevisionError("RECEIPT_DIGEST_MISMATCH")
    if receipt.get("case_id") != CASE_ID or receipt.get("target") != TARGET:
        raise LeanRevisionError("RECEIPT_TARGET_MISMATCH")


def replay_lean_revision(receipt: Any) -> dict[str, Any]:
    """Recompile a saved attempt and compare all result-bound fields."""
    verify_receipt(receipt)
    fresh = check_lean_revision(receipt.get("source"), receipt.get("target"), receipt.get("attempt_label", ""))
    fields = ("case_id", "target", "source_sha256", "toolchain", "lean_version", "status",
              "exit_code", "stdout_sha256", "stderr_sha256", "helper_lemmas")
    if any(receipt.get(field) != fresh.get(field) for field in fields):
        return {
            "schema": SCHEMA,
            "status": "REPLAY_MISMATCH",
            "expected_receipt_sha256": receipt.get("receipt_sha256"),
            "actual_receipt_sha256": fresh.get("receipt_sha256"),
            "fields": list(fields),
        }
    return {
        "schema": SCHEMA,
        "status": "REPLAY_MATCH",
        "receipt_sha256": receipt.get("receipt_sha256"),
        "status_replayed": fresh.get("status"),
        "helper_lemmas": fresh.get("helper_lemmas", []),
        "lean_version": fresh.get("lean_version"),
    }


def case_info() -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "case_id": CASE_ID,
        "title": "Lean-core revision: Nat.add_assoc",
        "target": TARGET,
        "target_description": TARGET_DESCRIPTION,
        "source_path": "proofs/r0b/MathCaseR0b.lean",
        "toolchain": _toolchain(),
        "checker": "lean --stdin (Lean 4.33.1; no network or provider calls)",
        "helper_lemmas": ["Nat.add_succ"],
        "claim_boundary": "Kernel checks this fixed theorem only; the English interpretation remains a human review step.",
    }
