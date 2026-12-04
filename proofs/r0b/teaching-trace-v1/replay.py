"""Verify the saved R0b diagnostics or rerun the recorded Lean compiler."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parent
ORIGINAL = "MathCaseR0b.lean"
TRACED = "R0bTrace.lean"
BROKEN = "R0bBroken.lean"
SOURCE_SHA256 = "8685769463bbde843f4646e08b0b78938cb795dade0403a7a46aeaaf11bd5131"
SOURCE_BLOB = "9f56699db85e0103847e46e1d2e422368cbe3a31"
HISTORICAL_RECEIPT_BLOB = "99b6593cb14e54e20ee1d12b63d651458966cc72"
LEAN_EXE_SHA256 = "af49bacfabaa1fea71332ca0feae0fa1a60912219d5902291adc79f905bffb8d"
STDOUT_SHA256 = {
    ORIGINAL: "13aa625e13fa85f4df74b8ed648adeccafaa463761c1244b9ee2916836765192",
    TRACED: "aba26a66affff5fe835742b863df796fdf7ff919e49207fb1b520e650a75b244",
    BROKEN: "b956ef100e58284a7ed3c5a675f45ae58ecc8deefc74fae278b30268e4b61371",
}
LEAN_VERSION = (
    "Lean (version 4.33.1, x86_64-w64-windows-gnu, "
    "commit 819816b2e0a3bf405af45ae5c7af2491d8f5bee6, Release)"
)
AXIOM_REPORT = "'mathcaseNatAddAssoc' does not depend on any axioms"
LABELS = {
    10: "before-induction",
    13: "successor-before-simp",
    14: "successor-before-rewrite",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_sources():
    source = (ROOT / ORIGINAL).read_bytes()
    require(sha(source) == SOURCE_SHA256, "public source digest differs")
    require(git_blob(source) == SOURCE_BLOB, "public source Git blob differs")
    historical = (ROOT / "public-r0b-receipt.json").read_bytes()
    require(git_blob(historical) == HISTORICAL_RECEIPT_BLOB, "public receipt Git blob differs")
    receipt = json.loads(historical)
    require(receipt["proof_sha256"] == SOURCE_SHA256 and receipt["lean_version"] == LEAN_VERSION
            and receipt["axiom_output"] == AXIOM_REPORT, "public receipt binding differs")
    traced_lines = []
    checkpoints = {}
    for line_number, line in enumerate(source.splitlines(keepends=True), 1):
        if line_number in LABELS:
            label = LABELS[line_number]
            indent = line[:len(line) - len(line.lstrip(b" "))]
            traced_lines.append(indent + f"trace_state -- mathcase-checkpoint {label}\n".encode())
            checkpoints[len(traced_lines)] = {
                "label": label,
                "original_line": line_number,
                "next_tactic": line.decode("utf-8").strip(),
            }
        traced_lines.append(line)
    traced = (ROOT / TRACED).read_bytes()
    require(traced == b"".join(traced_lines), "instrumented source differs")
    stripped = b"".join(line for i, line in enumerate(traced.splitlines(keepends=True), 1)
                        if i not in checkpoints)
    require(stripped == source, "removing checkpoints did not recover original bytes")
    rewrite = b"    rw [ih]\n"
    require(traced.count(rewrite) == 1, "expected one final rewrite")
    broken = (ROOT / BROKEN).read_bytes()
    require(broken == traced.replace(rewrite, b"    rfl\n"), "rejected control differs")
    return {ORIGINAL: source, TRACED: traced, BROKEN: broken}, checkpoints


def check_diagnostics(name, contents, checkpoints):
    command = ["--json", name]
    raw_file = name + ".stdout.jsonl"
    stdout = (ROOT / raw_file).read_bytes()
    require(sha(stdout) == STDOUT_SHA256[name], f"{name}: archived raw diagnostic digest differs")
    events = [json.loads(line) for line in stdout.splitlines()]
    require(all(e["fileName"] == name for e in events), f"{name}: diagnostic path differs")
    traces = [e for e in events if e["kind"] == "trace"]
    expected = [] if name == ORIGINAL else list(checkpoints)
    require([e["pos"]["line"] for e in traces] == expected, f"{name}: trace locations differ")
    errors = [e for e in events if e["severity"] == "error"]
    reports = [e["data"] for e in events if e["data"].startswith("'mathcaseNatAddAssoc'")]
    if name == BROKEN:
        require(len(errors) == 1 and errors[0]["pos"]["line"] == 17
                and "Tactic `rfl` failed" in errors[0]["data"], "missing expected rfl error")
        require(reports == ["'mathcaseNatAddAssoc' depends on axioms: [sorryAx]"],
                "missing failed declaration placeholder diagnostic")
    else:
        require(not errors and reports == [AXIOM_REPORT], f"{name}: axiom or error check failed")
    record = {
        "argv_after_lean": command,
        "source_sha256": sha(contents),
        "exit_code": 1 if name == BROKEN else 0,
        "stdout_path": raw_file,
        "stdout_sha256": sha(stdout),
        "stderr_bytes": 0,
        "stderr_sha256": sha(b""),
        "axiom_output": reports[0],
    }
    if name == TRACED:
        record["checkpoints"] = [
            {**checkpoints[e["pos"]["line"]], "traced_line": e["pos"]["line"],
             "column": e["pos"]["column"], "goal_text": e["data"],
             "goal_utf8_sha256": sha(e["data"].encode("utf-8"))}
            for e in traces
        ]
    if name == BROKEN:
        record["error_line"] = errors[0]["pos"]["line"]
        record["error_utf8_sha256"] = sha(errors[0]["data"].encode("utf-8"))
    return record


def run_lean(lean, sources, runs):
    require(sha(lean.read_bytes()) == LEAN_EXE_SHA256, "Lean executable differs from recorded build")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("LEAN_", "ELAN_"))}
    with tempfile.TemporaryDirectory(prefix="mathcase-r0b-trace-") as directory:
        fresh = Path(directory)
        version = subprocess.run([lean, "--version"], cwd=fresh, env=env,
                                 capture_output=True, check=True, timeout=30)
        require(version.stdout.decode("utf-8").strip() == LEAN_VERSION and not version.stderr,
                "pinned Lean version or platform differs")
        for name, contents in sources.items():
            (fresh / name).write_bytes(contents)
            recorded = runs[name]
            run = subprocess.run([lean, *recorded["argv_after_lean"]], cwd=fresh, env=env,
                                 capture_output=True, timeout=30)
            require(run.returncode == recorded["exit_code"], f"{name}: wrong exit code")
            require(not run.stderr, f"{name}: unexpected stderr")
            require(run.stdout == (ROOT / recorded["stdout_path"]).read_bytes(),
                    f"{name}: fresh compiler output differs from recorded bytes")


def make_receipt(runs):
    return {
        "schema": "mathcase-r0b-teaching-trace-v1",
        "repository": "https://github.com/DarthCeltic/MathCase",
        "revision": "17004de20cde4cb3727400745cb41c8e72e932bf",
        "source_path": "proofs/r0b/MathCaseR0b.lean",
        "source_git_blob": SOURCE_BLOB,
        "historical_receipt_path": "proofs/r0b/verification_receipt_r0b_passed.json",
        "historical_receipt_git_blob": HISTORICAL_RECEIPT_BLOB,
        "source_sha256_after_trace_removal": SOURCE_SHA256,
        "toolchain": "leanprover/lean4:v4.33.1",
        "lean_version": LEAN_VERSION,
        "lean_executable_sha256": LEAN_EXE_SHA256,
        "runs": runs,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-saved", action="store_true", help="check recorded evidence offline")
    mode.add_argument("--lean", type=Path, help="rerun the direct executable from the recorded build")
    args = parser.parse_args()
    sources, checkpoints = check_sources()
    runs = {name: check_diagnostics(name, contents, checkpoints)
            for name, contents in sources.items()}
    result = (json.dumps(make_receipt(runs), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    require(result == (ROOT / "trace-receipt.json").read_bytes(), "receipt differs")
    if args.check_saved:
        print("PASS_SAVED_R0B_TEACHING_TRACE checkpoints=3")
        return
    run_lean(args.lean.resolve(strict=True), sources, runs)
    print("PASS_R0B_TEACHING_TRACE original=0 instrumented=0 control=1 checkpoints=3")


if __name__ == "__main__":
    main()
