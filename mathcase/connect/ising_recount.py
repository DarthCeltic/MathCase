"""Fixed-input live finite Ising transfer recount for the published 8x8 case."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from threading import Lock
from typing import Any

from mathcase.connect import projection


CASE_ID = "ising-fixed-eight-by-eight-cut-counts"
SCHEMA = "mathcase-ising-fixed-eight-by-eight-transfer-v1"
SOURCE_COMMIT = "4d1aea2f1124e60371a50265e739b740f03bcdbe"
SOURCE_SHA256 = "077fda881ea5b6afe2247c01bef8a5cf64f6fe824fb3388763e1f120e78c4f86"
SOURCE_FILE = Path(__file__).with_name("ising_low_boundary_transfer.cpp")
EXECUTABLE = Path("/usr/local/bin/mathcase-ising-low-boundary-transfer")
SOURCE_URL = (
    "https://raw.githubusercontent.com/DarthCeltic/MathCase/" + SOURCE_COMMIT
    + "/reproduction/ising-fixed-density-transfer-v1/low_boundary_transfer.cpp"
)
README_URL = (
    "https://github.com/DarthCeltic/MathCase/blob/" + SOURCE_COMMIT
    + "/reproduction/ising-fixed-density-transfer-v1/README.md"
)
INPUT = {"side": 8, "marked_sites": 32, "max_deficit": 12}
EXPECTED_COUNTS = {
    "0": 2, "1": 0, "2": 0, "3": 0, "4": 0, "5": 0,
    "6": 256, "7": 0, "8": 1920, "9": 0, "10": 2048,
    "11": 0, "12": 37504,
}
TIMEOUT_SECONDS = 6
_TRANSFER_LOCK = Lock()


def _canonical(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def _sha(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _same_json_shape(left: Any, right: Any) -> bool:
    try:
        return _canonical(left) == _canonical(right)
    except (TypeError, ValueError):
        return False


def _unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result


def find_case(question: str) -> dict[str, Any]:
    query = question.casefold()
    ising_context = re.search(r"\bising\b", query)
    fixed_board = re.search(r"\b8\s*[x×]\s*8\b", query)
    fixed_cuts = all(re.search(rf"\b{cut}\b", query) for cut in (116, 118, 120))
    if CASE_ID in query or (ising_context and (fixed_board or fixed_cuts)):
        return projection.envelope({"matches": [{
            "case_id": CASE_ID,
            "title": "Recount the finite half-filled 8x8 Ising torus",
            "tool": "mathcase_check_case",
            "availability": "live-finite-computation",
            "reason": "Recomputes one fixed 8x8 transfer histogram; it does not check the all-rectangles theorem.",
        }]}, sources=[SOURCE_URL, README_URL])
    return projection.envelope({"matches": []}, sources=[SOURCE_URL])


def get_evidence(case_id: str) -> dict[str, Any]:
    if case_id != CASE_ID:
        raise projection.ConnectRefusal("CASE_NOT_FOUND", f"Use the public case ID {CASE_ID}.")
    return projection.envelope({
        "case_id": CASE_ID,
        "availability": "live-finite-computation",
        "scope": "Exact cyclic row-transfer count for the fixed half-filled 8x8 square torus, with same-spin deficit at most 12.",
        "example_input": dict(INPUT),
        "expected_cut_counts": {"116": 37504, "118": 2048, "120": 1920},
        "interpretation": "The middle count squared is less than the product of its neighbors. This finite computation is evidence for the stated example, not a proof of the all-rectangles theorem.",
        "source_commit": SOURCE_COMMIT,
        "source_sha256_lf": SOURCE_SHA256,
        "source": SOURCE_URL,
        "package_readme": README_URL,
        "build_command": "g++ -std=c++17 -O2 -static -Wall -Wextra -Wpedantic mathcase/connect/ising_low_boundary_transfer.cpp -o /usr/local/bin/mathcase-ising-low-boundary-transfer",
        "run_command": "/usr/local/bin/mathcase-ising-low-boundary-transfer 8 4 low8.json",
        "independent_package_replay": "From the public package folder: compile low_boundary_transfer.cpp, run sizes 6/3, 8/4, and 10/5, then run verify_low_boundary_transfer.py against all three outputs.",
        "replay": "Pass the returned receipt unchanged to mathcase_replay; it reruns the fixed transfer computation.",
        "boundary": "No arbitrary grid size, Lean compilation, or provider/model call is available through this case.",
    }, sources=[SOURCE_URL, README_URL])


def _run_fixed_transfer_once() -> dict[str, Any]:
    try:
        source = SOURCE_FILE.read_bytes().replace(b"\r\n", b"\n")
    except OSError as error:
        raise projection.ConnectRefusal("ISING_SOURCE_UNAVAILABLE", "The pinned finite-check source is unavailable.") from error
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise projection.ConnectRefusal("ISING_SOURCE_MISMATCH", "The pinned finite-check source digest does not match.")
    try:
        with tempfile.TemporaryDirectory(prefix="mathcase-ising-") as directory:
            output = Path(directory) / "low8.json"
            executable = EXECUTABLE
            if not executable.exists():
                compiler = shutil.which("g++") or shutil.which("c++")
                if compiler is None:
                    raise projection.ConnectRefusal(
                        "ISING_COMPUTATION_UNAVAILABLE",
                        "The bounded Ising checker needs its pinned binary or a local C++17 compiler.",
                    )
                executable = Path(directory) / ("mathcase-ising-low-boundary-transfer.exe" if os.name == "nt" else "mathcase-ising-low-boundary-transfer")
                built = subprocess.run(
                    [compiler, "-std=c++17", "-O2", "-Wall", "-Wextra", str(SOURCE_FILE), "-o", str(executable)],
                    check=False, capture_output=True, text=True, timeout=30,
                    close_fds=True, shell=False,
                )
                if built.returncode != 0:
                    raise projection.ConnectRefusal(
                        "ISING_COMPUTATION_UNAVAILABLE",
                        "The pinned C++17 Ising checker could not be compiled locally.",
                    )
            completed = subprocess.run(
                [str(executable), "8", "4", str(output)],
                check=False, capture_output=True, text=True, timeout=TIMEOUT_SECONDS,
                close_fds=True, shell=False,
            )
            if completed.returncode != 0:
                raise projection.ConnectRefusal("ISING_COMPUTATION_FAILED", "The bounded 8x8 transfer checker did not complete successfully.")
            raw = output.read_bytes()
            result = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields)
    except projection.ConnectRefusal:
        raise
    except (OSError, subprocess.TimeoutExpired, UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
        raise projection.ConnectRefusal("ISING_COMPUTATION_FAILED", "The bounded 8x8 transfer checker did not return a valid result within six seconds.") from error
    if not isinstance(result, dict) or set(result) != {"schema", "L", "m", "N", "max_boundary", "boundary_counts", "status"}:
        raise projection.ConnectRefusal("ISING_COMPUTATION_INVALID", "The transfer checker returned an unexpected result shape.")
    if (result.get("schema") != "mathcase-ising-low-boundary-transfer-v1"
            or result.get("status") != "PASS_EXACT_LOW_BOUNDARY_TRANSFER"
            or any(type(result.get(key)) is not int or result[key] != value for key, value in (("L", 8), ("m", 4), ("N", 64), ("max_boundary", 12)))):
        raise projection.ConnectRefusal("ISING_COMPUTATION_INVALID", "The transfer checker returned unexpected fixed-case metadata.")
    counts = result.get("boundary_counts")
    if (not isinstance(counts, dict) or counts.keys() != EXPECTED_COUNTS.keys()
            or any(type(value) is not int or value < 0 for value in counts.values())
            or not _same_json_shape(counts, EXPECTED_COUNTS)):
        raise projection.ConnectRefusal("ISING_COMPUTATION_INVALID", "The exact finite histogram did not match the pinned 8x8 result.")
    return result


def _run_fixed_transfer() -> dict[str, Any]:
    if not _TRANSFER_LOCK.acquire(blocking=False):
        raise projection.ConnectRefusal("ISING_COMPUTATION_BUSY", "The fixed Ising recount is already running; retry after it finishes.")
    try:
        return _run_fixed_transfer_once()
    finally:
        _TRANSFER_LOCK.release()


def check(inputs: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(inputs, dict) or not _same_json_shape(inputs, INPUT):
        raise projection.ConnectRefusal("ISING_INPUT_INVALID", "This live recount accepts only side=8, marked_sites=32, max_deficit=12.")
    result = _run_fixed_transfer()
    deficit_counts = result["boundary_counts"]
    cut_counts = {str(128 - int(deficit)): deficit_counts[str(deficit)] for deficit in ("8", "10", "12")}
    core = {
        "schema": SCHEMA,
        "case_id": CASE_ID,
        "input": dict(INPUT),
        "source_commit": SOURCE_COMMIT,
        "source_sha256": SOURCE_SHA256,
        "engine": "C++17 exact cyclic row transfer",
        "status": "PASS_EXACT_FINITE_RECOUNT",
        "boundary_deficit_counts": deficit_counts,
        "cut_counts": cut_counts,
        "log_concavity_violation": cut_counts["118"] ** 2 < cut_counts["116"] * cut_counts["120"],
    }
    receipt = {**core, "receipt_sha256": _sha(core)}
    return projection.envelope({
        "case_id": CASE_ID,
        "availability": "live-finite-computation",
        "verdict": "FINITE_COUNTS_VERIFIED",
        "receipt": receipt,
    }, sources=[SOURCE_URL, README_URL])


def replay(receipt: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(receipt, dict) or receipt.get("schema") != SCHEMA:
        raise projection.ConnectRefusal("ISING_REPLAY_MISMATCH", "Supply the complete finite Ising recount receipt.")
    try:
        fresh = check(receipt.get("input"))["data"]["receipt"]
    except projection.ConnectRefusal as error:
        if error.code != "ISING_INPUT_INVALID":
            raise
        raise projection.ConnectRefusal("ISING_REPLAY_MISMATCH", "The finite Ising receipt input is invalid.") from error
    if not _same_json_shape(receipt, fresh):
        raise projection.ConnectRefusal("ISING_REPLAY_MISMATCH", "The receipt differs from exact finite recomputation.")
    return projection.envelope({"verdict": "RECEIPT_VERIFIED", "receipt": fresh}, sources=[SOURCE_URL, README_URL])
