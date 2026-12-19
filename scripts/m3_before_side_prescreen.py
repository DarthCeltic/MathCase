#!/usr/bin/env python3
"""Native before-proof pre-screen for the pinned M3 bank; no after proofs run."""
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
DEFAULT_MANIFEST = ROOT / "data/local/verification/goal-continuation-2026-10-22/m3-vector-remeasurement-r3/input-manifest.json"
OUT = ROOT / "data/local/verification/goal-continuation-2026-10-22/m3-vector-remeasurement-r3/native-before-prescreen-r1"
MATHLIB = ROOT / "data/local/raw/mathlib4"
CACHE_ROOT = ROOT / "data/local/verification/project-continuation-2026-10-21/m3-module-olean-build-r1/lake-cache"
CACHE_RECEIPT = ROOT / "data/local/verification/project-continuation-2026-10-21/m3-cache-download-r2-20261021/cache-download-run-receipt-r3.json"
NATIVE_RUN = ROOT / "data/local/verification/native-lane-2026-10-22/rank218-native-attempt1/native-run-receipt-r1.json"
FIREWALL_RECEIPT = ROOT / "data/local/verification/native-lane-2026-10-22/rank218-native-attempt1/firewall-recheck-r1.json"
FIREWALL_PROBE = ROOT / "data/local/verification/native-lane-2026-10-22/rank218-native-attempt1/firewall-connection-probe-r1.lean"
REVISION = "0df444a360eaa60ab8c11dca51a86af692955474"
DECL_RE = re.compile(r"^(?:theorem|lemma)\s+([^\s:(]+)")
COMMAND_RE = re.compile(
    r"^(?:import|prelude|namespace|section|end|variable|variables|open|set_option|"
    r"attribute|local|scoped|universe|#print|#check|theorem|lemma|def|abbrev|"
    r"instance|class|structure|inductive|syntax|macro|initialize|register_option)\b"
)
AXIOM_RE = re.compile(r"(?m)^'([^\r\n]+?)' (?:does not depend on any axioms|depends on axioms:)")
ERROR_RE = re.compile(r"(?im)^.*\berror:\s*(.*)$")
EXPECTED_TOOLCHAIN_FILES = {
    "cadical.exe", "clang.exe", "lake.exe", "ld.lld.exe", "lean.exe", "leanc.exe",
    "leanchecker.exe", "leanir.exe", "leantar.exe", "lld.exe", "llvm-ar.exe",
}


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_new(path: Path, raw: bytes) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    return sha(raw)


def normalize_proof(value: str) -> str:
    value = value.lstrip()
    if value.startswith("by") and len(value) > 2 and value[2].isspace():
        value = value[2:]
    return "".join(value.split())


def _block_end(lines: list[str], start: int) -> int:
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if line and not line[0].isspace() and COMMAND_RE.match(line):
            return index
    return len(lines)


def _scope_names(commands: list[str]) -> list[tuple[str, str]]:
    scopes: list[tuple[str, str]] = []
    for raw in commands:
        command = raw.strip()
        begin = re.match(r"^(namespace|section)(?:\s+([A-Za-z0-9_'.]+))?\s*$", command)
        if begin:
            scopes.append((begin.group(1), begin.group(2) or ""))
            continue
        finish = re.match(r"^end(?:\s+([A-Za-z0-9_'.]+))?\s*$", command)
        if not finish or not scopes:
            continue
        requested = finish.group(1)
        if requested is None:
            scopes.pop()
            continue
        match = next((i for i in range(len(scopes) - 1, -1, -1) if scopes[i][1] == requested or scopes[i][1].split(".")[-1] == requested), None)
        if match is not None:
            del scopes[match:]
    return scopes


def extract_before_only(template: str, before_name: str, expected_before_proof: str) -> tuple[str, dict[str, Any]]:
    """Keep only one verified Before declaration plus its existing Lean context."""
    lines = template.replace("\r\n", "\n").replace("\r", "\n").splitlines()
    declarations: list[tuple[int, int, str, str]] = []
    for start, line in enumerate(lines):
        match = DECL_RE.match(line)
        if match:
            end = _block_end(lines, start)
            declarations.append((start, end, match.group(1), "\n".join(lines[start:end]).rstrip()))
    target_short = before_name.rsplit(".", 1)[-1]
    target_rows = [row for row in declarations if row[2].rsplit(".", 1)[-1] == target_short]
    if len(target_rows) != 1:
        raise ValueError(f"expected one Before declaration {before_name}; found {len(target_rows)}")
    start, end, _, target_block = target_rows[0]
    if ":=" not in target_block or normalize_proof(target_block.split(":=", 1)[1]) != normalize_proof(expected_before_proof):
        raise ValueError(f"Before proof does not match the hash-bound pair record: {before_name}")

    # Preserve the original attributes attached directly to the target theorem.
    target_start = start
    while target_start > 0 and lines[target_start - 1].strip().startswith("@["):
        target_start -= 1
    if target_start < start:
        target_block = "\n".join(lines[target_start:end]).rstrip()

    prelude: list[str] = []
    index = 0
    declaration_starts = {row[0]: row[1] for row in declarations}
    while index < target_start:
        if index in declaration_starts:
            # An attribute before a removed theorem must not slide onto the target.
            if prelude and prelude[-1].strip().startswith("@["):
                prelude.pop()
            index = declaration_starts[index]
            continue
        stripped = lines[index].strip()
        if stripped.startswith("import ") or stripped.startswith("#print axioms "):
            index += 1
            continue
        prelude.append(lines[index])
        index += 1

    context = "\n".join(prelude).strip("\n")
    if "import " in context:
        raise ValueError("template import leaked into the candidate-specific pre-screen context")
    scopes = _scope_names(prelude)
    details = {
        "before_declaration": before_name,
        "before_proof_sha256": sha(expected_before_proof.encode("utf-8")),
        "removed_declaration_count": len(declarations) - 1,
        "context_sha256": sha(context.encode("utf-8")),
        "open_scope_stack": scopes,
    }
    return (context + "\n" if context else "") + target_block + "\n", details


def close_scope_lines(scopes: list[tuple[str, str]]) -> list[str]:
    return [f"end {name}" if name else "end" for _, name in reversed(scopes)]


def compose_before_only_source(template: str, before_name: str, expected_before_proof: str, module: str) -> tuple[str, dict[str, Any]]:
    """Build a source-file-specific, import-derived probe for one Before proof."""
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_'.]*", module):
        raise ValueError(f"invalid derived Mathlib module name: {module!r}")
    body, detail = extract_before_only(template, before_name, expected_before_proof)
    namespace_parts = [name for kind, name in detail["open_scope_stack"] if kind == "namespace" and name]
    qualified_before_name = ".".join([*namespace_parts, before_name.rsplit(".", 1)[-1]])
    source = (
        f"import {module}\n\n"
        + body.rstrip()
        + "\n"
        + "\n".join(close_scope_lines(detail["open_scope_stack"]))
        + f"\n#print axioms {qualified_before_name}\n"
    )
    detail = {
        **detail,
        "module_import": module,
        "qualified_before_name": qualified_before_name,
        "after_declaration_included": False,
        "source_policy": "ONE_HASH_BOUND_BEFORE_PROOF_ONLY; IMPORT_DERIVED_FROM_EXACT_CANDIDATE_SOURCE_MODULE",
    }
    return source, detail


def classify_before_only_result(
    *,
    exit_code: int | None,
    timed_out: bool,
    stdout: bytes,
    stderr: bytes,
    qualified_before_name: str,
) -> dict[str, Any]:
    """Classify a native pre-screen without converting ambiguity into a close."""
    output = (stdout + b"\n" + stderr).decode("utf-8", errors="replace")
    observed_names = set(AXIOM_RE.findall(output))
    errors = ERROR_RE.findall(output)
    sorry_ax = bool(re.search(r"\bsorryAx\b", output))
    if timed_out or exit_code is None:
        status = "INFRASTRUCTURE_BLOCK_NO_CONTAINER_REPLAY"
        classification = "INFRASTRUCTURE_OR_ELABORATION_UNRESOLVED"
    elif exit_code == 0 and qualified_before_name in observed_names and not errors and not sorry_ax:
        status = "BEFORE_ELABORATED_NATIVE_PRESCREEN_PASS"
        classification = "PASS_BEFORE_ONLY"
    elif sorry_ax:
        status = "BEFORE_SORRYAX_NO_CONTAINER_REPLAY"
        classification = "CONTENT_BEFORE_PROOF_FAILURE"
    elif errors and re.search(r"(?i)(unknown module|failed to open|cannot open|object file|module .* not found|file not found)", output):
        status = "IMPORT_OR_CACHE_FAILURE_NO_CONTAINER_REPLAY"
        classification = "INFRASTRUCTURE_OR_IMPORT_CONTEXT_FAILURE"
    elif errors:
        status = "BEFORE_ELABORATION_ERROR_NO_CONTAINER_REPLAY"
        classification = "CONTENT_OR_GENERATED_CONTEXT_FAILURE_UNRESOLVED"
    else:
        status = "BEFORE_NOT_VERIFIED_NO_CONTAINER_REPLAY"
        classification = "PRESCREEN_EVIDENCE_INCOMPLETE"
    return {
        "status": status,
        "classification": classification,
        "qualified_before_name": qualified_before_name,
        "observed_axiom_declarations": sorted(observed_names),
        "error_diagnostics": errors,
        "sorryAx_observed": sorry_ax,
        "container_replay_authorized": status == "BEFORE_ELABORATED_NATIVE_PRESCREEN_PASS",
        "candidate_closed": False,
        "candidate_attempt_consumed": False,
        "infrastructure_strike_consumed": False,
    }


def firewall_snapshot(lean_executable: Path) -> dict[str, Any]:
    command = (
        "$rows = Get-NetFirewallRule -Direction Outbound -Action Block -Enabled True | "
        "Where-Object { $_.DisplayName -like 'MathCase temporary outbound block:*' } | "
        "ForEach-Object { $r = $_; $a = Get-NetFirewallApplicationFilter -AssociatedNetFirewallRule $r; "
        "[pscustomobject]@{name=$r.DisplayName;enabled=[string]$r.Enabled;direction=[string]$r.Direction;"
        "action=[string]$r.Action;program=$a.Program} }; $rows | ConvertTo-Json -Compress"
    )
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    if not powershell:
        raise RuntimeError("PowerShell unavailable for current firewall rule verification")
    result = subprocess.run([powershell, "-NoProfile", "-NonInteractive", "-Command", command], capture_output=True, timeout=30, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"firewall rule query failed: {result.stderr.decode('utf-8', errors='replace')}")
    decoded = json.loads(result.stdout.decode("utf-8-sig"))
    rows = decoded if isinstance(decoded, list) else [decoded]
    names = {Path(str(row.get("program", ""))).name.casefold() for row in rows}
    executable = str(lean_executable.resolve()).casefold()
    exact = all(
        row.get("enabled") == "True" and row.get("direction") == "Outbound" and row.get("action") == "Block"
        and str(row.get("program", "")).casefold() == str(lean_executable.resolve()).casefold()
        for row in rows if Path(str(row.get("program", ""))).name.casefold() == "lean.exe"
    )
    if names != {name.casefold() for name in EXPECTED_TOOLCHAIN_FILES} or len(rows) != 11 or not exact:
        raise RuntimeError(f"native outbound block is not the verified 11-toolchain rule set: {len(rows)} rules / {sorted(names)}")
    return {"rules": rows, "query_stdout_sha256": sha(result.stdout), "query_stderr_sha256": sha(result.stderr), "rule_count": len(rows), "lean_path_blocked": True}


def connection_probe(lean_executable: Path, lean_path: str) -> dict[str, Any]:
    prior_raw = FIREWALL_RECEIPT.read_bytes()
    prior = json.loads(prior_raw.decode("utf-8"))
    expected = prior.get("stdout_sha256")
    probe_source = FIREWALL_PROBE.read_bytes()
    if prior.get("enforcement") != "BLOCK_CONFIRMED" or prior.get("connection_succeeded") is not False:
        raise RuntimeError("prior native firewall connection test is not a confirmed block")
    if sha(probe_source) != prior.get("script_sha256"):
        raise RuntimeError("firewall test source changed from its prior receipt")
    env = os.environ.copy()
    env["LEAN_PATH"] = lean_path
    argv = [str(lean_executable), "--run", str(FIREWALL_PROBE)]
    started = now()
    tick = time.monotonic()
    try:
        result = subprocess.run(argv, cwd=MATHLIB, env=env, capture_output=True, timeout=45, check=False)
        timed_out = False
        exit_code = result.returncode
        stdout, stderr = result.stdout, result.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out, exit_code = True, None
        stdout, stderr = exc.stdout or b"", exc.stderr or b""
    output = stdout.decode("utf-8", errors="replace")
    blocked = not timed_out and exit_code == 0 and "CONNECT_ERROR permission denied" in output and "CONNECT_OK" not in output
    if not blocked:
        raise RuntimeError(f"current firewall connection probe did not confirm an OS-level block: {output!r}")
    return {
        "prior_receipt_path": FIREWALL_RECEIPT.relative_to(ROOT).as_posix(),
        "prior_receipt_sha256": sha(prior_raw),
        "prior_probe_stdout_sha256": expected,
        "probe_script_path": FIREWALL_PROBE.relative_to(ROOT).as_posix(),
        "probe_script_sha256": sha(probe_source),
        "endpoint": prior.get("endpoint"),
        "argv": argv,
        "started_at_utc": started,
        "elapsed_ms": round((time.monotonic() - tick) * 1000, 3),
        "exit_code": exit_code,
        "timed_out": timed_out,
        "stdout_sha256": sha(stdout),
        "stderr_sha256": sha(stderr),
        "stdout_text": output.strip(),
        "stderr_text": stderr.decode("utf-8", errors="replace"),
        "connection_succeeded": False,
        "enforcement": "BLOCK_CONFIRMED",
    }


def main() -> int:
    import argparse
    from scripts.m3_cache_provenance import load_cache_provenance
    from scripts.m3_replay_imports import source_module_from_record
    from scripts.prepare_m3_vector_remeasurement import verify_template_pair

    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--timeout-seconds", type=int, default=300)
    args = parser.parse_args()
    manifest_path = args.manifest.resolve(strict=True)
    manifest_raw = manifest_path.read_bytes()
    manifest = json.loads(manifest_raw.decode("utf-8"))
    if manifest.get("bank_n_over_60") != "60/60" or manifest.get("remeasurement_targets_n") != 49:
        raise SystemExit("remeasurement manifest does not bind the 60/60 bank and 49 missing vectors")
    if manifest.get("mathlib_revision") != REVISION:
        raise SystemExit("manifest Mathlib revision changed")
    targets = [case for case in manifest.get("cases", []) if case.get("status_before_remeasurement") == "MISSING_NO_VECTOR_IN_PINNED_ACCEPTED_ARTIFACTS"]
    if len(targets) != 49 or len({case["pair_id"] for case in targets}) != 49:
        raise SystemExit("expected exactly 49 distinct missing vector cases")
    if OUT.exists():
        raise SystemExit(f"refusing to overwrite {OUT}")

    native = json.loads(NATIVE_RUN.read_text(encoding="utf-8"))
    lean_executable = Path(native["lean_executable"]).resolve(strict=True)
    lean_sha = sha(lean_executable.read_bytes())
    if lean_sha != native.get("lean_executable_sha256"):
        raise SystemExit("native Lean executable digest changed")
    lean_path = native["lean_path"]
    missing_paths = [path for path in lean_path.split(";") if not Path(path).is_dir()]
    if missing_paths:
        raise SystemExit(f"one or more qualified LEAN_PATH directories are missing: {missing_paths}")
    firewall = firewall_snapshot(lean_executable)
    connection = connection_probe(lean_executable, lean_path)

    env = os.environ.copy()
    env["LEAN_PATH"] = lean_path
    version = subprocess.run([str(lean_executable), "--version"], cwd=MATHLIB, env=env, capture_output=True, timeout=30, check=False)
    if version.returncode != 0 or b"Lean (version 4.33.1" not in version.stdout:
        raise SystemExit("native Lean version did not match pinned 4.33.1")

    by_module: dict[str, list[dict[str, Any]]] = {}
    for case in targets:
        module = source_module_from_record({"source_path": case["source_path"]})
        by_module.setdefault(module, []).append(case)
    for cases in by_module.values():
        cases.sort(key=lambda case: (case.get("rank") is None, case.get("rank") or 0, case["pair_id"]))

    OUT.mkdir(parents=True)
    environment = {
        "schema_version": "mathcase-m3-native-before-prescreen-environment-v1",
        "recorded_at_utc": now(),
        "manifest_path": manifest_path.relative_to(ROOT).as_posix(),
        "manifest_sha256": sha(manifest_raw),
        "lean_executable": str(lean_executable),
        "lean_executable_sha256": lean_sha,
        "lean_version_argv": [str(lean_executable), "--version"],
        "lean_version_stdout": version.stdout.decode("utf-8", errors="replace").strip(),
        "lean_version_stdout_sha256": sha(version.stdout),
        "lean_path": lean_path,
        "lean_path_sha256": sha(lean_path.encode("utf-8")),
        "firewall_snapshot": firewall,
        "firewall_connection_probe": connection,
        "cache_root": str(CACHE_ROOT.resolve(strict=True)),
        "cache_run_receipt_path": CACHE_RECEIPT.relative_to(ROOT).as_posix(),
        "cache_run_receipt_sha256": sha(CACHE_RECEIPT.read_bytes()),
        "execution_boundary": "NATIVE_BEFORE_DECLARATIONS_ONLY; NO_AFTER_PROOF; NO ACCEPTANCE; NO COUNT CHANGE",
        "network_isolation": "OS OUTBOUND BLOCK VERIFIED FOR LEAN TOOLCHAIN",
    }
    environment_path = OUT / "environment-receipt.json"
    environment_sha = write_new(environment_path, (json.dumps(environment, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))

    group_receipts: list[dict[str, Any]] = []
    case_results: list[dict[str, Any]] = []
    for group_index, (module, cases) in enumerate(sorted(by_module.items()), 1):
        module_key = module.replace(".", "_")
        group_dir = OUT / f"group-{group_index:02d}-{module_key}"
        source_path = group_dir / "before-only.lean"
        stdout_path = group_dir / "stdout.bin"
        stderr_path = group_dir / "stderr.bin"
        receipt_path = group_dir / "run-receipt.json"
        if receipt_path.exists():
            raise SystemExit(f"refusing to overwrite pre-screen group: {group_dir}")
        cache = load_cache_provenance(
            CACHE_ROOT,
            CACHE_RECEIPT,
            expected_mathlib_revision=REVISION,
            expected_lean_toolchain="Lean 4.33.1",
            expected_lake_manifest_sha256=manifest["lake_manifest_sha256"],
            module=module,
        )
        source_parts = [f"import {module}\n"]
        context_by_case: dict[str, dict[str, Any]] = {}
        for local_index, case in enumerate(cases, 1):
            template_path = (ROOT / case["replay_template_path"]).resolve(strict=True)
            if not template_path.is_relative_to(ROOT.resolve(strict=True)):
                raise SystemExit(f"template escapes project root: {case['pair_id']}")
            verify_template_pair(
                template_path,
                case["replay_template_sha256"],
                case["before_declaration"],
                case["after_declaration"],
                case["before_proof"],
                case["after_proof"],
            )
            template_text = template_path.read_text(encoding="utf-8-sig")
            body, context_detail = extract_before_only(template_text, case["before_declaration"], case["before_proof"])
            if case["after_declaration"].rsplit(".", 1)[-1] in DECL_RE.findall(body):
                raise SystemExit(f"after declaration leaked into before-only source for {case['pair_id']}")
            scope_name = f"MathCaseBeforePrescreen{group_index:02d}_{local_index:02d}"
            qualified_name = case["before_declaration"]
            source_parts.append(f"\nsection {scope_name}\n{body}")
            source_parts.append(f"\n#print axioms {qualified_name}\n")
            source_parts.extend(f"{line}\n" for line in close_scope_lines(context_detail["open_scope_stack"]))
            source_parts.append(f"end {scope_name}\n")
            context_by_case[case["pair_id"]] = {
                "before_declaration": qualified_name,
                "before_proof_sha256": case["before_proof_sha256"],
                "after_declaration_excluded": case["after_declaration"],
                "template_path": case["replay_template_path"],
                "template_sha256": case["replay_template_sha256"],
                "source_context": context_detail,
                "group_scope": scope_name,
            }
        source_raw = "".join(source_parts).encode("utf-8")
        source_sha = write_new(source_path, source_raw)
        argv = [str(lean_executable), str(source_path)]
        started = now()
        tick = time.monotonic()
        try:
            result = subprocess.run(argv, cwd=MATHLIB, env=env, capture_output=True, timeout=args.timeout_seconds, check=False)
            timed_out = False
            exit_code = result.returncode
            stdout, stderr = result.stdout, result.stderr
        except subprocess.TimeoutExpired as exc:
            timed_out, exit_code = True, None
            stdout, stderr = exc.stdout or b"", exc.stderr or b""
        elapsed = round((time.monotonic() - tick) * 1000, 3)
        stdout_sha = write_new(stdout_path, stdout)
        stderr_sha = write_new(stderr_path, stderr)
        output = (stdout + b"\n" + stderr).decode("utf-8", errors="replace")
        observed_names = set(AXIOM_RE.findall(output))
        errors = ERROR_RE.findall(output)
        outcomes = []
        for case in cases:
            name = case["before_declaration"]
            passed = not timed_out and exit_code == 0 and name in observed_names and not errors
            if passed:
                disposition = "BEFORE_ELABORATED_NATIVE_PRESCREEN_PASS"
            elif timed_out:
                disposition = "PRE_SCREEN_TIMEOUT_NO_CONTAINER_REPLAY"
            elif name not in observed_names:
                disposition = "BEFORE_NOT_VERIFIED_NO_CONTAINER_REPLAY"
            else:
                disposition = "PRE_SCREEN_NONZERO_EXIT_NO_CONTAINER_REPLAY"
            row = {
                "pair_id": case["pair_id"],
                "rank": case.get("rank"),
                "before_declaration": name,
                "before_proof_sha256": case["before_proof_sha256"],
                "outcome": disposition,
                "container_replay_authorized_by_prescreen": passed,
                "source_context": context_by_case[case["pair_id"]]["source_context"],
                "diagnostics": errors,
            }
            outcomes.append(row)
            case_results.append(row)
        group = {
            "schema_version": "mathcase-m3-native-before-prescreen-run-v1",
            "recorded_at_utc": now(),
            "module": module,
            "case_count": len(cases),
            "source_path": source_path.relative_to(ROOT).as_posix(),
            "source_sha256": source_sha,
            "source_declaration_policy": "Only one exact hash-bound Before theorem per banked pair; no After declarations included",
            "template_bindings": context_by_case,
            "lean_executable": str(lean_executable),
            "lean_executable_sha256": lean_sha,
            "lean_version": environment["lean_version_stdout"],
            "lean_path_sha256": environment["lean_path_sha256"],
            "cache_provenance": cache,
            "firewall_environment_receipt_path": environment_path.relative_to(ROOT).as_posix(),
            "firewall_environment_receipt_sha256": environment_sha,
            "argv": argv,
            "started_at_utc": started,
            "finished_at_utc": now(),
            "elapsed_ms": elapsed,
            "exit_code": exit_code,
            "timed_out": timed_out,
            "stdout_path": stdout_path.relative_to(ROOT).as_posix(),
            "stdout_sha256": stdout_sha,
            "stderr_path": stderr_path.relative_to(ROOT).as_posix(),
            "stderr_sha256": stderr_sha,
            "axiom_observations": sorted(observed_names),
            "diagnostics": errors,
            "case_outcomes": outcomes,
            "container_replays_started": 0,
            "accepted_pairs_added": 0,
        }
        group_sha = write_new(receipt_path, (json.dumps(group, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
        group_receipts.append({"path": receipt_path.relative_to(ROOT).as_posix(), "sha256": group_sha, "module": module, "case_count": len(cases), "passed_n": sum(row["container_replay_authorized_by_prescreen"] for row in outcomes)})
        print(json.dumps({"module": module, "cases": len(cases), "passed": sum(row["container_replay_authorized_by_prescreen"] for row in outcomes), "exit_code": exit_code, "elapsed_ms": elapsed, "receipt_sha256": group_sha}, ensure_ascii=True), flush=True)

    summary = {
        "schema_version": "mathcase-m3-native-before-prescreen-summary-v1",
        "recorded_at_utc": now(),
        "status": "ALL_49_BEFORE_SIDES_ELABORATED" if len(case_results) == 49 and all(row["container_replay_authorized_by_prescreen"] for row in case_results) else "PRESCREEN_COMPLETE_WITH_NONPASS_CASES",
        "manifest_path": manifest_path.relative_to(ROOT).as_posix(),
        "manifest_sha256": sha(manifest_raw),
        "environment_receipt_path": environment_path.relative_to(ROOT).as_posix(),
        "environment_receipt_sha256": environment_sha,
        "target_n": 49,
        "passed_n": sum(row["container_replay_authorized_by_prescreen"] for row in case_results),
        "nonpass_n": sum(not row["container_replay_authorized_by_prescreen"] for row in case_results),
        "group_count": len(group_receipts),
        "group_receipts": group_receipts,
        "case_outcomes": case_results,
        "container_replays_started": 0,
        "measurement_vectors_produced": 0,
        "claim_boundary": "NATIVE_BEFORE_ELABORATION_SCREEN_ONLY; NOT_ACCEPTANCE; NOT_VECTOR_MEASUREMENT; DOES NOT CHANGE 60/60 BANK",
    }
    summary_path = OUT / "summary.json"
    summary_sha = write_new(summary_path, (json.dumps(summary, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
    receipt = {
        "schema_version": "mathcase-m3-native-before-prescreen-run-receipt-v1",
        "recorded_at_utc": now(),
        "status": summary["status"],
        "runner_path": Path(__file__).resolve().relative_to(ROOT.resolve()).as_posix(),
        "runner_sha256": sha(Path(__file__).read_bytes()),
        "summary_path": summary_path.relative_to(ROOT).as_posix(),
        "summary_sha256": summary_sha,
        "environment_receipt_path": environment_path.relative_to(ROOT).as_posix(),
        "environment_receipt_sha256": environment_sha,
        "target_n": 49,
        "passed_n": summary["passed_n"],
        "nonpass_n": summary["nonpass_n"],
        "group_count": len(group_receipts),
        "group_receipts": group_receipts,
        "container_replays_started": 0,
        "measurement_vectors_produced": 0,
    }
    receipt_path = OUT / "run-receipt.json"
    receipt_sha = write_new(receipt_path, (json.dumps(receipt, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
    print(json.dumps({"status": receipt["status"], "targets": 49, "passed": summary["passed_n"], "nonpass": summary["nonpass_n"], "groups": len(group_receipts), "run_receipt": receipt_path.relative_to(ROOT).as_posix(), "run_receipt_sha256": receipt_sha}, indent=2))
    return 0 if summary["status"] == "ALL_49_BEFORE_SIDES_ELABORATED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
