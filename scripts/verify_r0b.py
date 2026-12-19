"""Run fixed-file V1/V2 checks for the known Nat.add_assoc R0b proof."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROOF_PROJECT = PROJECT_ROOT / "proofs" / "r0b"
PROOF_FILE = PROOF_PROJECT / "MathCaseR0b.lean"
TOOLCHAIN_FILE = PROOF_PROJECT / "lean-toolchain"
RECEIPT_FILE = PROOF_PROJECT / "verification_receipt.json"
THEOREM_NAME = "mathcaseNatAddAssoc"
EXPECTED_STATEMENT = "forall (n m k : Nat), (n + m) + k = n + (m + k)"
FORBIDDEN_PROOF_HOLES = re.compile(r"\b(?:sorry|admit)\b")


def git_value(*args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", *args], cwd=PROJECT_ROOT, check=True, capture_output=True, text=True
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip()


def source_tree_sha256(root: Path) -> str:
    """Hash a clean R0b source copy, excluding regenerable Lake output."""
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if ".lake" in path.relative_to(root).parts:
            continue
        if path.is_symlink():
            raise ValueError("R0b source snapshot contains a symlink")
        if path.is_file():
            relative = path.relative_to(root).as_posix().encode("utf-8")
            content = path.read_bytes()
            digest.update(relative)
            digest.update(b"\0")
            digest.update(hashlib.sha256(content).digest())
    return digest.hexdigest()


def full_r0b_gate_passed(*, clean_snapshot_rebuild: bool, axiom_audit: bool) -> bool:
    """R0b requires only the clean-snapshot rebuild and the axiom audit."""
    return all((clean_snapshot_rebuild, axiom_audit))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--lake",
        help="explicit Lake executable path; otherwise use the current PATH",
    )
    parser.add_argument(
        "--receipt",
        type=Path,
        default=RECEIPT_FILE,
        help="new receipt path (created exclusively; existing files are never overwritten)",
    )
    args = parser.parse_args()

    try:
        proof_path = PROOF_FILE.resolve(strict=True)
        proof_path.relative_to(PROJECT_ROOT.resolve())
    except (OSError, ValueError):
        print("R0b verifier refused: fixed proof path is missing or escapes MathCase", file=sys.stderr)
        return 2

    source_bytes = proof_path.read_bytes()
    source = source_bytes.decode("utf-8")
    if FORBIDDEN_PROOF_HOLES.search(source):
        print("R0b verifier refused: proof source contains sorry or admit", file=sys.stderr)
        return 2
    toolchain = TOOLCHAIN_FILE.read_text(encoding="utf-8").strip()
    if toolchain != "leanprover/lean4:v4.33.1":
        print(f"R0b verifier refused: unexpected pinned toolchain {toolchain!r}", file=sys.stderr)
        return 2

    lake = args.lake or shutil.which("lake")
    if not lake:
        print("R0b verifier unavailable: Lake is not on PATH; pass --lake", file=sys.stderr)
        return 2

    git_head_before = git_value("rev-parse", "HEAD")
    git_status_before = git_value("status", "--porcelain=v1", "--untracked-files=all")
    try:
        with tempfile.TemporaryDirectory(prefix="mathcase-r0b-clean-") as temporary:
            clean_project_root = Path(temporary) / "checkout"
            clean_proof_project = clean_project_root / "proofs" / "r0b"
            clean_proof_project.parent.mkdir(parents=True)
            shutil.copytree(PROOF_PROJECT, clean_proof_project, ignore=shutil.ignore_patterns(".lake"))
            clean_proof_file = clean_proof_project / PROOF_FILE.name
            clean_toolchain_file = clean_proof_project / TOOLCHAIN_FILE.name
            clean_source_bytes = clean_proof_file.read_bytes()
            clean_source_matches = clean_source_bytes == source_bytes
            clean_toolchain_matches = clean_toolchain_file.read_text(encoding="utf-8").strip() == toolchain
            clean_tree_sha256 = source_tree_sha256(clean_proof_project)
            build = subprocess.run(
                [lake, "build"], cwd=clean_proof_project, capture_output=True, text=True, timeout=180
            )
            lean_version = subprocess.run(
                [lake, "env", "lean", "--version"],
                cwd=clean_proof_project,
                capture_output=True,
                text=True,
                timeout=60,
            )
            axiom_audit = subprocess.run(
                [lake, "env", "lean", clean_proof_file.name],
                cwd=clean_proof_project,
                capture_output=True,
                text=True,
                timeout=180,
            )
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"R0b clean-snapshot verifier failed to run: {type(error).__name__}", file=sys.stderr)
        return 2

    version_text = (lean_version.stdout + lean_version.stderr).strip()
    audit_text = (axiom_audit.stdout + axiom_audit.stderr).strip()
    expected_version = "Lean (version 4.33.1"
    version_matches = expected_version in version_text
    v1_passed = build.returncode == 0 and version_matches
    axiom_audit_passed = (
        axiom_audit.returncode == 0
        and f"'{THEOREM_NAME}' does not depend on any axioms" in audit_text
        and version_matches
    )

    git_head = git_value("rev-parse", "HEAD")
    git_status = git_value("status", "--porcelain=v1", "--untracked-files=all")
    git_head_after = git_value("rev-parse", "HEAD")
    git_status_after = git_value("status", "--porcelain=v1", "--untracked-files=all")
    tracked_proof = git_value("ls-files", "--error-unmatch", "proofs/r0b/MathCaseR0b.lean")
    clean_git_checkout = bool(git_head and git_status == "" and tracked_proof)
    primary_worktree_unchanged = (
        git_head_before is not None
        and git_head_before == git_head_after
        and git_status_before is not None
        and git_status_before == git_status_after
    )
    clean_source_snapshot_rebuild = bool(
        clean_source_matches
        and clean_toolchain_matches
        and build.returncode == 0
        and version_matches
        and primary_worktree_unchanged
    )
    proof_hash = hashlib.sha256(source_bytes).hexdigest()
    statement_hash = hashlib.sha256(EXPECTED_STATEMENT.encode("utf-8")).hexdigest()
    r0b_gate_passed = full_r0b_gate_passed(
        clean_snapshot_rebuild=clean_source_snapshot_rebuild,
        axiom_audit=axiom_audit_passed,
    )
    receipt = {
        "schema_version": "mathcase-r0b-verification-v2",
        "recorded_at_utc": datetime.now(UTC).isoformat(),
        "problem": "Nat.add_assoc",
        "theorem": THEOREM_NAME,
        "statement": EXPECTED_STATEMENT,
        "statement_sha256": statement_hash,
        "proof_sha256": proof_hash,
        "toolchain": toolchain,
        "lean_version": version_text,
        "gates": {
            "V1_kernel_build": "PASSED" if v1_passed else "FAILED",
            "V2_axiom_audit": "PASSED" if axiom_audit_passed else "FAILED",
        },
        "axiom_output": audit_text,
        "build_exit_code": build.returncode,
        "axiom_command_exit_code": axiom_audit.returncode,
        "git_head": git_head,
        "primary_worktree_unchanged": primary_worktree_unchanged,
        "clean_git_checkout_with_tracked_proof": clean_git_checkout,
        "clean_source_snapshot_rebuild": clean_source_snapshot_rebuild,
        "axiom_audit_passed": axiom_audit_passed,
        "clean_source_snapshot_sha256": clean_tree_sha256,
        "clean_snapshot_proof_matches_worktree": clean_source_matches,
        "same_proof_pantograph_leandojo_comparison_required": False,
        "same_proof_pantograph_leandojo_comparison_status": "REMOVED_AS_MOOT",
        "gate_amendment": {
            "amended_at_date": "2026-10-19",
            "authorized_by": "Ryan",
            "removed_check": "same-proof Pantograph/LeanDojo comparison",
            "reason": "The original LeanDojo is deprecated, and LeanDojo-v2 uses Pantograph internally, so this is not an independent comparison.",
            "required_checks": ["clean_source_snapshot_rebuild", "axiom_audit_passed"],
        },
        "full_r0b_closed": r0b_gate_passed,
        "r0b_gate_status": "PASSED" if r0b_gate_passed else "OPEN",
        "remaining_r0b_work": (
            []
            if r0b_gate_passed
            else ["pass the exact R0b clean-snapshot rebuild and axiom audit"]
        ),
    }
    try:
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        with args.receipt.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(receipt, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
    except FileExistsError:
        print(f"R0b verifier refused to overwrite existing receipt: {args.receipt}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"R0b verifier could not write receipt: {type(error).__name__}", file=sys.stderr)
        return 2

    print(json.dumps(receipt, indent=2, ensure_ascii=False))
    return 0 if receipt["full_r0b_closed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
