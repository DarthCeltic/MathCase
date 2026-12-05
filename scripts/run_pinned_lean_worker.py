"""Run only the pinned R0b Lean theorem in a bounded local worker process."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
PACKET = ROOT / "proofs" / "r0b" / "teaching-trace-v1"
ORIGINAL = PACKET / "MathCaseR0b.lean"
WORKER_SOURCE = PACKET / "R0bRewrite.lean"
WORKER_STDOUT = PACKET / "R0bRewrite.lean.stdout.jsonl"
PINNED_VERSION = "Lean (version 4.33.1, x86_64-w64-windows-gnu, commit 819816b2e0a3bf405af45ae5c7af2491d8f5bee6, Release)"
PINNED_EXE_SHA256 = "af49bacfabaa1fea71332ca0feae0fa1a60912219d5902291adc79f905bffb8d"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _resource_job(process: subprocess.Popen[bytes], memory_bytes: int = 512 * 1024 * 1024):
    """Attach the fixed Lean child to a Windows job with memory/process caps."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes

    class BasicLimit(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
            ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD),
        ]

    class IoCounters(ctypes.Structure):
        _fields_ = [(name, ctypes.c_ulonglong) for name in ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount", "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class ExtendedLimit(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", BasicLimit), ("IoInfo", IoCounters),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    job = kernel.CreateJobObjectW(None, None)
    if not job:
        raise OSError(ctypes.get_last_error(), "CreateJobObjectW failed")
    limits = ExtendedLimit()
    # PROCESS_TIME, ACTIVE_PROCESS, PROCESS_MEMORY, KILL_ON_JOB_CLOSE.
    limits.BasicLimitInformation.LimitFlags = 0x0002 | 0x0008 | 0x0100 | 0x2000
    limits.BasicLimitInformation.PerProcessUserTimeLimit = 20 * 10_000_000
    limits.BasicLimitInformation.ActiveProcessLimit = 1
    limits.ProcessMemoryLimit = memory_bytes
    if not kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
        kernel.CloseHandle(job)
        raise OSError(ctypes.get_last_error(), "SetInformationJobObject failed")
    if not kernel.AssignProcessToJobObject(job, wintypes.HANDLE(int(process._handle))):
        kernel.CloseHandle(job)
        raise OSError(ctypes.get_last_error(), "AssignProcessToJobObject failed")
    return job


def run(lean: Path) -> tuple[dict, bytes]:
    lean = lean.resolve(strict=True)
    if sha(lean.read_bytes()) != PINNED_EXE_SHA256:
        raise SystemExit("Refusing a Lean executable with a different pinned binary digest.")
    saved = subprocess.run([os.fspath(Path(os.sys.executable)), "-I", "-B", os.fspath(PACKET / "replay.py"), "--check-saved"],
                          cwd=PACKET, capture_output=True, timeout=10, check=False)
    if saved.returncode != 0 or saved.stdout.strip() != b"PASS_SAVED_R0B_TEACHING_TRACE checkpoints=3":
        raise SystemExit("The immutable original/instrumented/broken R0b saved evidence did not pass its package replay.")
    original = ORIGINAL.read_bytes()
    replacement = b"    rw [ih]\n"
    if original.count(replacement) != 1:
        raise SystemExit("The pinned source does not contain exactly one final `rw [ih]` step.")
    derived = original.replace(replacement, b"    trace_state -- mathcase-before-final-rewrite\n" + replacement + b"    trace_state -- mathcase-after-final-rewrite\n")
    if WORKER_SOURCE.read_bytes() != derived:
        raise SystemExit("The checked-in worker target is not the exact additive insertion into the pinned original source.")
    version = subprocess.run([os.fspath(lean), "--version"], capture_output=True, timeout=15, check=False)
    if version.returncode != 0 or version.stderr or version.stdout.decode("utf-8").strip() != PINNED_VERSION:
        raise SystemExit("Lean version or platform differs from the pinned theorem artifact.")
    with tempfile.TemporaryDirectory(prefix="mathcase-r0b-worker-") as directory:
        def run_one(name: str, contents: bytes):
            (Path(directory) / name).write_bytes(contents)
            child = subprocess.Popen([os.fspath(lean), "--json", name], cwd=directory,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=False,
                                     close_fds=True, creationflags=0x00000200 if os.name == "nt" else 0)
            job = None
            try:
                job = _resource_job(child)
                out, err = child.communicate(timeout=30)
            except subprocess.TimeoutExpired:
                child.kill()
                out, err = child.communicate()
                raise SystemExit("The pinned local Lean worker exceeded its 30-second wall-time bound.")
            finally:
                if job:
                    import ctypes
                    ctypes.WinDLL("kernel32", use_last_error=True).CloseHandle(job)
            return child.returncode, out, err

        exit_code, stdout, stderr = run_one("R0bRewrite.lean", derived)
        broken_source = (PACKET / "R0bBroken.lean").read_bytes()
        broken_exit, broken_stdout, broken_stderr = run_one("R0bBroken.lean", broken_source)
    if exit_code != 0 or stderr:
        raise SystemExit(f"The pinned local Lean theorem worker failed: exit={exit_code}, stderr_bytes={len(stderr)}")
    broken_recorded = (PACKET / "R0bBroken.lean.stdout.jsonl").read_bytes()
    if broken_exit != 1 or broken_stderr or broken_stdout != broken_recorded:
        raise SystemExit("The fresh worker's broken rewrite control differs from its exact saved output.")
    broken_events = [json.loads(line) for line in broken_stdout.splitlines()]
    broken_errors = [event for event in broken_events if event.get("severity") == "error"]
    if len(broken_errors) != 1 or broken_errors[0].get("pos", {}).get("line") != 17 or "Tactic `rfl` failed" not in broken_errors[0].get("data", ""):
        raise SystemExit("The fresh worker did not reproduce the pinned changed-line rejection.")
    events = [json.loads(line) for line in stdout.splitlines()]
    traces = [event for event in events if event.get("kind") == "trace" and event.get("fileName") == "R0bRewrite.lean"]
    expected_before = "case succ\nn m k : Nat\nih : n + m + k = n + (m + k)\n⊢ (n + m + k).succ = (n + (m + k)).succ"
    if len(traces) != 2 or traces[0].get("data") != expected_before or traces[1].get("data") != "":
        raise SystemExit("Lean's before/after rewrite goal stream did not match the pinned control.")
    if not any(event.get("data") == "'mathcaseNatAddAssoc' does not depend on any axioms" for event in events):
        raise SystemExit("The worker did not report the expected no-axiom declaration.")
    report = {
        "schema": "mathcase-pinned-local-lean-worker-v1",
        "case_id": "r0b-nat-add-assoc-v1",
        "status": "FRESH_WORKER_PASS_LOCAL_OFFLINE",
        "host_execution_status": "NOT_RUN_ON_HOST",
        "source_revision": "17004de20cde4cb3727400745cb41c8e72e932bf",
        "worker_source_revision": "0c84b2aee9c4b4102b68d3b4798cab03db9cf9e8",
        "source_path": "proofs/r0b/teaching-trace-v1/MathCaseR0b.lean",
        "worker_source_path": "proofs/r0b/teaching-trace-v1/R0bRewrite.lean",
        "worker_source_sha256": sha(derived),
        "toolchain": PINNED_VERSION,
        "lean_executable_sha256": PINNED_EXE_SHA256,
        "argv": ["--json", "R0bRewrite.lean"],
        "exit_code": exit_code,
        "stderr_bytes": len(stderr),
        "stdout_path": "proofs/r0b/teaching-trace-v1/R0bRewrite.lean.stdout.jsonl",
        "stdout_sha256": sha(stdout),
        "worker_limits": {"wall_timeout_seconds": 30, "user_cpu_seconds": 20, "process_memory_bytes": 536870912, "active_process_limit": 1, "network": "not used by Lean invocation; saved source only"},
        "pre_rewrite_goal_line": traces[0]["pos"]["line"],
        "pre_rewrite_goal": traces[0]["data"],
        "post_rewrite_trace_line": traces[1]["pos"]["line"],
        "post_rewrite_trace_data": traces[1]["data"],
        "rewrite_step": "rw [ih] rewrites the left subexpression to n + (m + k); the resulting equality is reflexive and Lean closes it directly. No separate trailing rfl command is accepted after rw because no goals remain.",
        "fresh_negative_control": {
            "source_path": "proofs/r0b/teaching-trace-v1/R0bBroken.lean",
            "source_sha256": sha(broken_source),
            "status": "FRESH_WORKER_NEGATIVE_CONTROL_PASS",
            "argv": ["--json", "R0bBroken.lean"],
            "exit_code": broken_exit,
            "saved_stdout_sha256": sha(broken_recorded),
            "fresh_stdout_sha256": sha(broken_stdout),
            "matches_saved_stdout": True,
            "error_line": broken_errors[0]["pos"]["line"],
            "diagnostic": broken_errors[0]["data"],
            "diagnostic_utf8_sha256": sha(broken_errors[0]["data"].encode("utf-8")),
        },
        "axiom_output": "'mathcaseNatAddAssoc' does not depend on any axioms",
    }
    return report, stdout


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", type=Path, required=True, help="Exact pinned Lean 4.33.1 executable; no target/source argument is accepted.")
    parser.add_argument("--write-record", action="store_true", help="Save the generated stdout and worker record into the pinned packet directory.")
    args = parser.parse_args()
    report, stdout = run(args.lean)
    if args.write_record:
        WORKER_STDOUT.write_bytes(stdout)
        (PACKET / "fresh-worker-receipt.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    sys.stdout.buffer.write((json.dumps(report, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
