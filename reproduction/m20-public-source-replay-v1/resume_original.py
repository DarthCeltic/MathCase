"""Resume only the final theorem and axiom audits from one hash-bound M20 timeout."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from bootstrap_original import M20_IMPORT, env_for, LEAN_REV, MATHCASE_SHA, MATHLIB_SHA, git
from replay_original import FINAL, atomic_json, check_inputs, dependency_inventory, file_hash, now, runtime, sha

PREFIX = 362
RUNNER_SHA = "100b7b827669578a93e9a6bb41d981f107e3d423d05c600252a427caacdb8b37"
STATUS_SHA = "c0a43afdae7121471424bf85d99c1389b49d094ef22d45ba0c4ba71f378d905a"
STAGES_SHA = "beb5bdc9102250122c54d0555491df435130729fa6f994ff12401a8356c6f371"


def read_json(path):
    return json.loads(path.read_bytes())


def validate_prefix(prior, compile_stages, count=PREFIX, status_sha=STATUS_SHA, stages_sha=STAGES_SHA):
    status_path, stages_path = prior / "status.json", prior / "stages.jsonl"
    if file_hash(status_path) != status_sha or file_hash(stages_path) != stages_sha:
        raise ValueError("prior status/stages hash mismatch")
    status = read_json(status_path)
    if (status.get("schema") != "mathcase-original-m20-public-replay-v2" or
        status.get("mode") != "full" or status.get("status") != "TIMED_OUT" or
        status.get("stage") != FINAL or status.get("last_completed_stage") != compile_stages[-2][1] or
        status.get("completed_compiles") != count or status.get("completed_audits") != 0 or
        status.get("completed_queries") != 0 or status.get("nov18_phase2_olean_matches") != count or
        status.get("runner_sha256") != RUNNER_SHA):
        raise ValueError("prior run is not the bound final-theorem timeout")
    try:
        elapsed = (datetime.fromisoformat(status["finished_utc"]) -
                   datetime.fromisoformat(status["stage_started_utc"])).total_seconds()
    except (KeyError, ValueError, TypeError) as exc:
        raise ValueError("prior timeout timestamps invalid") from exc
    if elapsed < status.get("timeout_seconds_per_stage", 0) - 3:
        raise ValueError("prior theorem did not reach its recorded timeout")
    lines = stages_path.read_text(encoding="utf-8").splitlines()
    olean_dir = prior / "oleans"
    if len(lines) != count or len(list(olean_dir.glob("*.olean"))) != count:
        raise ValueError("prior output does not contain exactly 362 completed OLEANs")
    if (olean_dir / (FINAL + ".olean")).exists():
        raise ValueError("possible partial final-theorem OLEAN exists")
    reused = []
    for index, (line, expected) in enumerate(zip(lines, compile_stages[:count])):
        _, name, _, row = expected
        event = json.loads(line)
        src, out = prior / "sources" / f"{name}.lean", olean_dir / f"{name}.olean"
        stdout, stderr = prior / "logs" / f"{name}.stdout", prior / "logs" / f"{name}.stderr"
        if (event.get("kind") != "compile" or event.get("module") != name or
            event.get("source_sha256") != row["source_sha256"] or event.get("exit_code") != 0 or
            event.get("normalized_stdout_matches") is not True):
            raise ValueError(f"stage order/status mismatch at row {index + 1}")
        if not src.is_file() or file_hash(src) != row["source_sha256"]:
            raise ValueError(f"source hash mismatch: {name}")
        if (not stdout.is_file() or file_hash(stdout) != event.get("stdout_sha256") or
            not stderr.is_file() or file_hash(stderr) != event.get("stderr_sha256")):
            raise ValueError(f"log hash mismatch: {name}")
        digest = file_hash(out) if out.is_file() else None
        if (digest != event.get("olean_sha256") or digest != row["olean_sha256"] or
            event.get("nov18_phase2_olean_match") is not True):
            raise ValueError(f"OLEAN hash mismatch: {name}")
        reused.append({"module": name, "source_sha256": row["source_sha256"],
                       "olean_sha256": digest})
    return status, reused


def cgroup():
    result = {}
    for key, path in (("memory_max_bytes", "/sys/fs/cgroup/memory.max"),
                      ("memory_swap_max_bytes", "/sys/fs/cgroup/memory.swap.max"),
                      ("cpu_max", "/sys/fs/cgroup/cpu.max")):
        try:
            result[key] = Path(path).read_text(encoding="ascii").strip()
        except OSError:
            result[key] = None
    return result


def record_success(status, kind, event, target):
    """Advance counters after a stage passed its output checks."""
    if kind == "audit":
        status["completed_audits"] += 1
        status["completed_queries"] += sum(
            line.startswith("#print axioms ")
            for line in target.read_text(encoding="utf-8").splitlines()
        )
    else:
        status["completed_compiles"] += 1
        status["original_olean_matches"] += int(event["historical_expected_olean_match"])
        status["nov18_phase2_olean_matches"] += int(event["nov18_phase2_olean_match"])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("workspace", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--resume-from", required=True, type=Path)
    ap.add_argument("--lake", default="lake")
    ap.add_argument("--timeout", type=int, default=1800)
    args = ap.parse_args()
    if args.timeout < 1:
        ap.error("--timeout must be positive")
    root, prior, out = args.workspace.resolve(), args.resume_from.resolve(), args.output.resolve()
    bootfile = root / "bootstrap-receipt.json"
    boot = read_json(bootfile)
    boot_script_sha = file_hash(Path(__file__).with_name("bootstrap_original.py"))
    if (boot.get("schema") != "mathcase-original-m20-bootstrap-v1" or boot.get("status") != "PASS" or
        boot.get("source_commit") != MATHCASE_SHA or boot.get("mathlib_commit") != MATHLIB_SHA or
        boot.get("bootstrap_script_sha256") != boot_script_sha or boot.get("cache_exit_code") != 0 or
        M20_IMPORT not in boot.get("cache_modules", []) or
        boot.get("lake_manifest_sha256") != file_hash(root / "mathlib" / "lake-manifest.json")):
        ap.error("pinned bootstrap does not validate")
    for name, field in (("cache-get.stdout", "cache_stdout_sha256"),
                        ("cache-get.stderr", "cache_stderr_sha256")):
        p = root / name
        if not p.is_file() or file_hash(p) != boot.get(field):
            ap.error(f"bootstrap log mismatch: {name}")
    lake = __import__("shutil").which(args.lake)
    if not lake:
        ap.error("pinned Lake unavailable")
    lake_sha, python_sha = file_hash(Path(lake).resolve()), file_hash(Path(sys.executable).resolve())
    if (boot.get("lake_executable_sha256") != lake_sha or
        boot.get("python_executable_sha256") != python_sha or boot.get("lean_commit") != LEAN_REV):
        ap.error("current tools differ from bootstrap")
    for folder, revision in ((root / "source", MATHCASE_SHA), (root / "mathlib", MATHLIB_SHA)):
        if git(folder, "rev-parse", "HEAD", capture=True).stdout.strip() != revision:
            ap.error(f"wrong pinned revision: {folder.name}")
    stages = check_inputs(root / "source")
    compiles = [x for x in stages if x[0] == "compile"]
    if len(stages) != 386 or len(compiles) != 363 or len([x for x in stages if x[0] == "audit"]) != 23:
        ap.error("unexpected input stage inventory")
    try:
        previous, reused = validate_prefix(prior, compiles)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        ap.error(f"prior attempt failed strict validation: {exc}")
    if (previous.get("source_commit") != MATHCASE_SHA or previous.get("mathlib_commit") != MATHLIB_SHA or
        previous.get("bootstrap_receipt_sha256") != file_hash(bootfile) or
        previous.get("bootstrap_script_sha256") != boot_script_sha or
        previous.get("lean_executable_sha256") != boot.get("lean_executable_sha256")):
        ap.error("prior run toolchain/source pins differ")
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()) or out == prior or out in prior.parents or prior in out.parents:
        ap.error("new output must be empty and separate from prior output")
    manifest = "".join(f"{x['olean_sha256']}  {x['module']}.olean\n" for x in reused)
    (out / "reused-olean-manifest.sha256").write_text(manifest, encoding="ascii", newline="\n")
    resume = {"schema": "mathcase-m20-resume-inputs-v1",
              "prior_status_sha256": file_hash(prior / "status.json"),
              "prior_stages_sha256": file_hash(prior / "stages.jsonl"),
              "prior_runner_sha256": previous["runner_sha256"],
              "source_commit": MATHCASE_SHA, "mathlib_commit": MATHLIB_SHA,
              "bootstrap_receipt_sha256": file_hash(bootfile),
              "reused_compiles": len(reused),
              "reused_olean_manifest_sha256": file_hash(out / "reused-olean-manifest.sha256")}
    atomic_json(out / "resume-inputs.json", resume)
    statusfile = out / "status.json"
    status = {"schema": "mathcase-original-m20-public-continuation-v1",
              "status": "PREPARING", "mode": "continuation", "started_utc": now(),
              "prior_status_sha256": resume["prior_status_sha256"],
              "prior_stages_sha256": resume["prior_stages_sha256"],
              "reused_compiles": len(reused)}
    atomic_json(statusfile, status)
    try:
        lean, search_paths, version = runtime(root, args.lake)
        if (boot.get("lean_version", "").strip() != version.strip() or
            boot.get("lean_executable_sha256") != file_hash(Path(lean).resolve())):
            raise ValueError("Lean differs from pinned bootstrap")
        inventory = dependency_inventory(root / "mathlib")
        if inventory["absent"]:
            raise ValueError("pinned Mathlib dependencies absent")
        srcdir, olandir, logdir = out / "sources", out / "oleans", out / "logs"
        srcdir.mkdir(); olandir.mkdir(); logdir.mkdir()
        env = env_for(root)
        env["LEAN_PATH"] = os.pathsep.join([str(olandir), str(prior / "oleans"), *search_paths])
        status = {"schema": "mathcase-original-m20-public-continuation-v1",
            "status": "PREPARING", "mode": "continuation", "started_utc": now(),
            "source_commit": MATHCASE_SHA, "mathlib_commit": MATHLIB_SHA,
            "runner_sha256": file_hash(Path(__file__).resolve()),
            "bootstrap_script_sha256": boot_script_sha, "bootstrap_receipt_sha256": file_hash(bootfile),
            "python_version": sys.version.split()[0], "python_executable_sha256": python_sha,
            "lake_executable_sha256": lake_sha, "lean_executable_sha256": file_hash(Path(lean).resolve()),
            "toolchain": version, "lean_jobs": 1, "timeout_seconds_per_stage": args.timeout,
            "cgroup_limits": cgroup(), "prior_status_sha256": resume["prior_status_sha256"],
            "prior_stages_sha256": resume["prior_stages_sha256"], "prior_runner_sha256": resume["prior_runner_sha256"],
            "reused_compiles": len(reused), "completed_compiles": len(reused),
            "completed_audits": 0, "completed_queries": 0,
            "original_olean_matches": previous.get("original_olean_matches", 0),
            "nov18_phase2_olean_matches": previous["nov18_phase2_olean_matches"],
            "checked_input_files": len(stages), "historical_mathlib_inventory": inventory}
        statusfile = out / "status.json"
        atomic_json(statusfile, status)
        pending = stages[len(reused):]
        if len(pending) != 24 or pending[0][1] != FINAL:
            raise ValueError("expected final theorem plus 23 axiom audits")
        for kind, name, source, row in pending:
            started = time.monotonic()
            status.update(status="RUNNING", stage=name, stage_started_utc=now())
            atomic_json(statusfile, status)
            target = srcdir / f"{name}.lean"
            target.write_bytes(source.read_bytes())
            if file_hash(target) != row["source_sha256"]:
                raise ValueError(f"source mismatch: {name}")
            command = [lean, "-j", "1", "--root=."]
            if kind == "compile":
                command += ["-o", str(olandir / f"{name}.olean")]
            command.append(target.name)
            stdout, stderr = logdir / f"{name}.stdout", logdir / f"{name}.stderr"
            try:
                with stdout.open("wb") as so, stderr.open("wb") as se:
                    rc = subprocess.run(command, cwd=srcdir, env=env, stdout=so, stderr=se,
                                        timeout=args.timeout, check=False).returncode
            except subprocess.TimeoutExpired:
                event = {"kind": kind, "module": name, "source_sha256": row["source_sha256"],
                    "status": "TIMED_OUT", "timeout_seconds": args.timeout,
                    "wall_seconds": round(time.monotonic()-started, 3),
                    "stdout_sha256": file_hash(stdout), "stderr_sha256": file_hash(stderr)}
                with (out / "stages.jsonl").open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(event)+"\n")
                status.update(status="TIMED_OUT", detail=f"{name} exceeded {args.timeout}s")
                raise
            raw = stdout.read_bytes()
            normalized = raw.replace(b"\r\n", b"\n")
            event = {"kind": kind, "module": name, "source_sha256": row["source_sha256"],
                "exit_code": rc, "stdout_sha256": sha(raw), "stderr_sha256": file_hash(stderr),
                "normalized_stdout_matches": sha(normalized) == row["stdout_sha256"],
                "wall_seconds": round(time.monotonic()-started, 3)}
            if rc == 0 and kind == "compile":
                digest = file_hash(olandir / f"{name}.olean")
                event.update(olean_sha256=digest,
                    nov18_phase2_olean_match=(digest == row["olean_sha256"]),
                    historical_expected_olean_match=(digest == row["expected_olean_sha256"]))
            with (out / "stages.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(event)+"\n")
            if rc or not event["normalized_stdout_matches"] or b"sorryAx" in normalized:
                raise ValueError(f"Lean status/axiom mismatch at {name}")
            record_success(status, kind, event, target)
            status["last_completed_stage"] = name
            atomic_json(statusfile, status)
        if (status["completed_compiles"] != 363 or status["completed_audits"] != 23 or
            status["completed_queries"] != 4262):
            raise ValueError("unexpected final compile/audit/query count")
        status.update(status="PASS", finished_utc=now())
    except subprocess.TimeoutExpired:
        status.update(status="TIMED_OUT", finished_utc=now())
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        status.update(status="FAILED", detail=str(exc), finished_utc=now())
    atomic_json(out / "status.json", status)
    print(json.dumps(status, indent=2))
    return 0 if status.get("status") == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
