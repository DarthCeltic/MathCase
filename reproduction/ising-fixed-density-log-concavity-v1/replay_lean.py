"""Replay the two Lean declarations in the fixed-density Ising note."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
SOURCE = "CheckerboardCut.lean"
SOURCE_COMMIT = "8506e16998c6a6574950c0c43818133426d93a64"
SOURCE_SHA256 = "0e3c34b83d28f6d4d052724dc0eea02509aa62bba9884c6c463403414f50a139"
TOOLCHAIN = "leanprover/lean4:v4.33.1"
LEAN_COMMIT = "819816b2e0a3bf405af45ae5c7af2491d8f5bee6"
DECLARATIONS = (
    "MathCase.Ising.checkerboard_deficit",
    "MathCase.Ising.positive_bin_violation",
)
AXIOMS = ["propext", "Quot.sound"]
VERSION_LINE = re.compile(rf"Lean \(version 4\.33\.1, [^,\n]+, commit {LEAN_COMMIT}, Release\)\n?")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run_lean(argument: str) -> dict:
    command = ["elan", "run", TOOLCHAIN, "lean", argument]
    result = subprocess.run(
        command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        check=False, timeout=180,
    )
    if result.returncode != 0 or result.stderr:
        raise ValueError(f"Lean {argument} exited {result.returncode}: {result.stderr or result.stdout}")
    return {
        "command": command,
        "exit_code": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "stdout_sha256": sha256(result.stdout.encode("utf-8")),
        "stderr_sha256": sha256(result.stderr.encode("utf-8")),
    }


def replay() -> dict:
    if sha256((ROOT / SOURCE).read_bytes()) != SOURCE_SHA256:
        raise ValueError("pinned Lean source hash mismatch")
    version = run_lean("--version")
    if not VERSION_LINE.fullmatch(version["stdout"]):
        raise ValueError(f"unexpected Lean version: {version['stdout']!r}")
    compile_result = run_lean(SOURCE)
    expected_lines = [f"'{name}' depends on axioms: [{', '.join(AXIOMS)}]" for name in DECLARATIONS]
    if compile_result["stdout"].splitlines() != expected_lines:
        raise ValueError("unexpected axiom report or compiler diagnostics")
    return {
        "schema": "mathcase.ising-lean-receipt.v1",
        "status": "PASS_LEAN_KERNEL_AND_AXIOM_CHECK",
        "scope": "Checkerboard edge-list identity and strict inequality from count hypotheses.",
        "source_commit": SOURCE_COMMIT,
        "source_file": SOURCE,
        "source_sha256": SOURCE_SHA256,
        "toolchain": TOOLCHAIN,
        "lean_commit": LEAN_COMMIT,
        "declarations": {name: AXIOMS for name in DECLARATIONS},
        "commands": {"version": version, "compile": compile_result},
    }


def verify(saved: dict, observed: dict) -> None:
    # The version command prints the operating system and CPU architecture.
    # Its digest is checked against the saved text rather than the current host.
    if not isinstance(saved, dict) or not isinstance(saved.get("commands"), dict):
        raise ValueError("invalid Lean receipt")
    saved_version = saved["commands"].get("version")
    if not isinstance(saved_version, dict) or not isinstance(saved_version.get("stdout"), str):
        raise ValueError("invalid Lean version log")
    original = saved_version["stdout"]
    if not VERSION_LINE.fullmatch(original):
        raise ValueError("invalid recorded Lean version")
    expected_version = observed["commands"]["version"] | {
        "stdout": original,
        "stdout_sha256": sha256(original.encode("utf-8")),
    }
    expected = observed | {"commands": observed["commands"] | {"version": expected_version}}
    if saved != expected:
        raise ValueError("Lean receipt does not match the replay")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path, metavar="RECEIPT")
    parser.add_argument("--output", type=Path, help="Write the fresh Lean receipt to a new file")
    args = parser.parse_args()
    try:
        result = replay()
        if args.verify:
            verify(json.loads(args.verify.read_bytes()), result)
        payload = json.dumps(result, indent=2) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8", newline="\n") as receipt:
                receipt.write(payload)
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    if args.output:
        print(result["status"])
    else:
        print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
