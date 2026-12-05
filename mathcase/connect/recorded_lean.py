"""Expose a pinned, recorded Lean proof trace through the case catalog."""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

from mathcase.connect import projection


CASE_ID = "r0b-nat-add-assoc-v1"
TITLE = "Read Lean's goal trace for associativity of natural-number addition"
AVAILABILITY = "saved-lean-goal-trace"
ARTIFACT_REVISION = "c119a1eaf85cfd5014f5428f1410e35c8ff75e8e"
RECEIPT_SHA256 = "e9cd72f6f0bce61735fde6a2c32c1ad2ab1ebe4206406fb9ded0a4068079e829"
PACKET_PATH = "proofs/r0b/teaching-trace-v1"
RECEIPT = Path(__file__).resolve().parents[2] / PACKET_PATH / "trace-receipt.json"
PACKAGE_URL = f"https://github.com/DarthCeltic/MathCase/tree/{ARTIFACT_REVISION}/{PACKET_PATH}"
SOURCE_URL = "https://github.com/DarthCeltic/MathCase/blob/17004de20cde4cb3727400745cb41c8e72e932bf/proofs/r0b/MathCaseR0b.lean"
TRACE_WORKER_RECEIPT_SHA256 = "083ece146ebceb1c936a23cba09402da53adcc967a0eb7483cf0e70d4fa58bbe"
TRACE_WORKER_SOURCE_SHA256 = "994db22a6c265938404f9c3e1f449add8ec86528d8136ba0fe734076d7f0e64b"
TRACE_WORKER_STDOUT_SHA256 = "a147b0d56f000a127004fb5ab12168871b210cf04e4b178fb2dc8a601ecbc673"
TRACE_WORKER_REVISION = "0c84b2aee9c4b4102b68d3b4798cab03db9cf9e8"
TRACE_WORKER_URL = f"https://github.com/DarthCeltic/MathCase/blob/{TRACE_WORKER_REVISION}/proofs/r0b/teaching-trace-v1/"


def _verified_controls() -> dict[str, Any]:
    packet = RECEIPT.parent
    verifier = packet / "replay.py"
    try:
        saved = subprocess.run([sys.executable, "-I", "-B", str(verifier), "--check-saved"],
                               cwd=packet, capture_output=True, timeout=10, check=False)
        if saved.returncode != 0 or saved.stdout.strip() != b"PASS_SAVED_R0B_TEACHING_TRACE checkpoints=3" or saved.stderr:
            raise ValueError("the pinned saved packet replay failed")
        trace_raw = RECEIPT.read_bytes()
        trace = json.loads(trace_raw)
        broken_name = "R0bBroken.lean"
        broken_run = trace["runs"][broken_name]
        broken_stdout = (packet / broken_run["stdout_path"]).read_bytes()
        if hashlib.sha256(broken_stdout).hexdigest() != broken_run["stdout_sha256"]:
            raise ValueError("broken-control raw stdout hash differs")
        events = [json.loads(line) for line in broken_stdout.splitlines()]
        errors = [event for event in events if event.get("severity") == "error"]
        if len(errors) != 1 or errors[0].get("pos", {}).get("line") != 17:
            raise ValueError("broken-control error line differs")
        diagnostic = errors[0].get("data")
        diagnostic_sha = hashlib.sha256(diagnostic.encode("utf-8")).hexdigest()
        if diagnostic_sha != broken_run["error_utf8_sha256"] or "Tactic `rfl` failed" not in diagnostic:
            raise ValueError("broken-control diagnostic digest or text differs")

        worker_record_path = packet / "fresh-worker-receipt.json"
        worker_raw = worker_record_path.read_bytes()
        if hashlib.sha256(worker_raw).hexdigest() != TRACE_WORKER_RECEIPT_SHA256:
            raise ValueError("fresh-worker record digest differs")
        worker = json.loads(worker_raw)
        if worker.get("worker_source_revision") != TRACE_WORKER_REVISION:
            raise ValueError("fresh-worker source revision differs")
        worker_source = (packet / "R0bRewrite.lean").read_bytes()
        original = (packet / "MathCaseR0b.lean").read_bytes()
        replacement = b"    rw [ih]\n"
        derived = original.replace(replacement, b"    trace_state -- mathcase-before-final-rewrite\n" + replacement + b"    trace_state -- mathcase-after-final-rewrite\n")
        if original.count(replacement) != 1 or worker_source != derived:
            raise ValueError("fresh-worker source does not exactly instrument the pinned source around its final rewrite")
        if hashlib.sha256(worker_source).hexdigest() != TRACE_WORKER_SOURCE_SHA256:
            raise ValueError("fresh-worker source digest differs")
        worker_stdout = (packet / "R0bRewrite.lean.stdout.jsonl").read_bytes()
        if hashlib.sha256(worker_stdout).hexdigest() != TRACE_WORKER_STDOUT_SHA256:
            raise ValueError("fresh-worker raw stdout digest differs")
        worker_events = [json.loads(line) for line in worker_stdout.splitlines()]
        traces = [row for row in worker_events if row.get("kind") == "trace" and row.get("fileName") == "R0bRewrite.lean"]
        goal_before = trace["runs"]["R0bTrace.lean"]["checkpoints"][2]["goal_text"]
        if len(traces) != 2 or traces[0].get("data") != goal_before or traces[1].get("data") != "":
            raise ValueError("fresh-worker before/after rewrite trace differs")
        if worker.get("worker_source_sha256") != TRACE_WORKER_SOURCE_SHA256 or worker.get("stdout_sha256") != TRACE_WORKER_STDOUT_SHA256:
            raise ValueError("fresh-worker report does not bind the pinned source and output")
        if worker.get("status") != "FRESH_WORKER_PASS_LOCAL_OFFLINE" or worker.get("exit_code") != 0 or worker.get("host_execution_status") != "NOT_RUN_ON_HOST":
            raise ValueError("fresh-worker status boundary differs")
        negative = worker.get("fresh_negative_control", {})
        if (negative.get("status") != "FRESH_WORKER_NEGATIVE_CONTROL_PASS" or negative.get("exit_code") != 1
                or negative.get("matches_saved_stdout") is not True or negative.get("fresh_stdout_sha256") != broken_run["stdout_sha256"]
                or negative.get("error_line") != broken_run["error_line"]
                or negative.get("diagnostic_utf8_sha256") != diagnostic_sha
                or negative.get("diagnostic") != diagnostic):
            raise ValueError("fresh worker's failed-check control differs from the pinned raw diagnostic")
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError, subprocess.TimeoutExpired) as error:
        raise projection.ConnectRefusal("LEAN_TRACE_UNAVAILABLE", "The pinned Lean trace and additive worker evidence failed their local integrity checks.") from error
    return {
        "saved_trace_replay": "PASS_SAVED_R0B_TEACHING_TRACE",
        "saved_trace_receipt_sha256": hashlib.sha256(trace_raw).hexdigest(),
        "broken_control": {
            "source_revision": trace["revision"],
            "source_path": "proofs/r0b/teaching-trace-v1/R0bBroken.lean",
            "raw_stdout_path": broken_run["stdout_path"],
            "raw_stdout_sha256": broken_run["stdout_sha256"],
            "original_source_line": trace["runs"]["R0bTrace.lean"]["checkpoints"][2]["original_line"],
            "changed_line": 17,
            "replacement": "rfl",
            "replaces": "rw [ih]",
            "error_line": errors[0]["pos"]["line"],
            "diagnostic_utf8_sha256": diagnostic_sha,
            "raw_diagnostic": diagnostic,
            "axiom_output": broken_run["axiom_output"],
            "source_url": SOURCE_URL,
            "diagnostic_url": TRACE_WORKER_URL + "R0bBroken.lean.stdout.jsonl",
        },
        "fresh_local_worker": worker,
        "worker_stdout_url": TRACE_WORKER_URL + "R0bRewrite.lean.stdout.jsonl",
        "worker_source_url": TRACE_WORKER_URL + "R0bRewrite.lean",
    }


def matches(question: str) -> bool:
    query = question.casefold()
    return bool(CASE_ID in query or re.search(r"\b(?:nat\.add_assoc|mathcasenataddassoc)\b", query)
                or ("natural" in query and "addition" in query and "associativ" in query))


def discovery_row() -> dict[str, str]:
    return {
        "case_id": CASE_ID,
        "title": TITLE,
        "tool": "mathcase_get_evidence",
        "availability": AVAILABILITY,
        "claim_class": "lean_kernel_checked",
        "check_class": "historical_saved_receipt",
        "reason": "Read saved compiler goal states for this exact public proof. The package has a local Lean replay.",
    }


def get_evidence() -> dict[str, Any]:
    try:
        raw = RECEIPT.read_bytes()
        if hashlib.sha256(raw).hexdigest() != RECEIPT_SHA256:
            raise ValueError("pinned digest disagrees")
        receipt = json.loads(raw)
    except (OSError, ValueError) as error:
        raise projection.ConnectRefusal("LEAN_TRACE_UNAVAILABLE", "The pinned Lean trace receipt is missing or has changed.") from error

    controls = _verified_controls()
    return projection.envelope({
        "case_id": CASE_ID,
        "title": TITLE,
        "availability": AVAILABILITY,
        "claim_class": "lean_kernel_checked",
        "check_class": "historical_saved_receipt",
        "execution_status": "SAVED_RECORD_READ",
        "lean_status": "NOT_RUN_ON_HOST",
        "recorded_theorem": "mathcaseNatAddAssoc",
        "recorded_statement": "(n m k : Nat) : (n + m) + k = n + (m + k)",
        "evidence_revision": ARTIFACT_REVISION,
        "receipt_file_sha256": RECEIPT_SHA256,
        "trace_receipt": receipt,
        "verified_controls": controls,
        "replay_command": f"python -I -B {PACKET_PATH}/replay.py --lean /path/to/pinned/lean",
        "scope": "Recorded goal states, compiler results and a rejected rewrite control for the exact pinned R0b proof. A fresh replay requires the pinned local compiler.",
    }, sources=[PACKAGE_URL, SOURCE_URL, TRACE_WORKER_URL + "R0bRewrite.lean", TRACE_WORKER_URL + "R0bBroken.lean.stdout.jsonl"])
