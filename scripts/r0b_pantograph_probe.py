from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from importlib.metadata import version
from pathlib import Path

from pantograph.server import Server


def git_value(path: Path, *args: str) -> str | None:
    result = subprocess.run(
        ["git", "-C", str(path), *args],
        check=False,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1]
        / "proofs"
        / "r0b"
        / "pantograph_receipt.json",
    )
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be at least 1")
    if args.output.exists():
        parser.error(f"refusing to overwrite existing receipt: {args.output}")

    root = Path(__file__).resolve().parents[1]
    proof_root = root / "proofs" / "r0b"
    proof_file = proof_root / "MathCaseR0b.lean"
    plan = json.loads((proof_root / "pantograph_plan.json").read_text(encoding="utf-8"))
    if plan.get("schema_version") != "mathcase-pantograph-plan-v1":
        parser.error("unsupported local Pantograph tactic-plan schema")
    expression = plan.get("statement")
    tactics = plan.get("tactics")
    if not isinstance(expression, str) or not isinstance(tactics, list) or not all(
        isinstance(tactic, str) for tactic in tactics
    ):
        parser.error("local Pantograph tactic plan is incomplete")
    toolchain = (proof_root / "lean-toolchain").read_text(encoding="utf-8").strip()
    version_text = toolchain.rsplit(":", maxsplit=1)[-1]
    toolchain_dir = (
        Path.home()
        / ".elan"
        / "toolchains"
        / toolchain.replace("/", "--").replace(":", "---")
        / "bin"
    )
    if not toolchain_dir.is_dir():
        raise FileNotFoundError(f"Lean toolchain bin not found: {toolchain_dir}")

    env_paths = [str(toolchain_dir), str(Path.home() / ".elan" / "bin")]
    os.environ["PATH"] = os.pathsep.join(env_paths + [os.environ.get("PATH", "")])

    lean_version = subprocess.run(
        [str(toolchain_dir / "lean.exe"), "--version"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    prover_source = root / ".tools" / "PyPantograph" / "src"
    prover_commit = git_value(prover_source, "rev-parse", "HEAD")

    startup_started = time.perf_counter()
    server = Server(
        imports=["Init"],
        project_path=str(proof_root),
        timeout=60,
    )
    startup_seconds = time.perf_counter() - startup_started

    runs: list[dict[str, object]] = []
    tactic_samples: dict[str, list[float]] = {tactic: [] for tactic in tactics}
    try:
        for run_number in range(1, args.runs + 1):
            step_started = time.perf_counter()
            state = server.goal_start(expression)
            steps = [
                {
                    "step": "goal_start",
                    "seconds": time.perf_counter() - step_started,
                    "goals_after": len(state.goals),
                }
            ]
            for tactic in tactics:
                goals_before = len(state.goals)
                step_started = time.perf_counter()
                state = server.goal_tactic(state, tactic)
                elapsed = time.perf_counter() - step_started
                tactic_samples[tactic].append(elapsed)
                steps.append(
                    {
                        "step": tactic,
                        "seconds": elapsed,
                        "goals_before": goals_before,
                        "goals_after": len(state.goals),
                        "solved": state.is_solved,
                    }
                )
            if not state.is_solved:
                raise RuntimeError(f"run {run_number} left unsolved goals")
            runs.append({"run": run_number, "steps": steps, "solved": True})

        failure_state = server.goal_start("True")
        failure_type: str | None = None
        try:
            server.goal_tactic(failure_state, "mathcase_not_a_tactic")
        except Exception as exc:  # The receipt records the actual tool response.
            failure_type = type(exc).__name__
        process_alive_after_failure = bool(
            server.proc is not None and server.proc.returncode is None
        )
        recovered_after_failure = False
        if process_alive_after_failure and failure_type is not None:
            recovered_after_failure = server.goal_tactic(
                failure_state, "trivial"
            ).is_solved
    finally:
        server._close()

    summary = {
        tactic: {
            "samples": len(samples),
            "median_seconds": statistics.median(samples),
            "max_seconds": max(samples),
        }
        for tactic, samples in tactic_samples.items()
    }
    receipt = {
        "status": "passed",
        "experiment": "R0b known-proof direct Pantograph interaction",
        "recorded_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sample_count": args.runs,
        "statement": expression,
        "tactic_sequence": tactics,
        "branching": {
            "induction_creates_two_goals": all(
                step["goals_after"] == 2
                for run in runs
                for step in run["steps"]
                if step["step"] == "induction k"
            ),
            "zero_branch_closes_and_successor_remains": all(
                next_step["goals_after"] == 1
                for run in runs
                for index, step in enumerate(run["steps"])
                if step["step"] == "rfl"
                for next_step in [step]
            ),
        },
        "failure_recovery": {
            "bad_tactic_exception": failure_type,
            "process_alive_after_failure": process_alive_after_failure,
            "subsequent_valid_tactic_solved_goal": recovered_after_failure,
        },
        "timing": {
            "server_start_seconds": startup_seconds,
            "per_tactic": summary,
            "runs": runs,
            "timing_note": "Single local session; tactic medians are across the recorded runs.",
        },
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "lean_toolchain": toolchain,
            "lean_version": lean_version,
            "pantograph_python_version": version("pantograph"),
            "pantograph_source_commit": prover_commit,
            "mathcase_git_head": git_value(root, "rev-parse", "HEAD"),
            "mathcase_worktree_dirty": bool(git_value(root, "status", "--porcelain")),
            "proof_sha256": hashlib.sha256(proof_file.read_bytes()).hexdigest(),
        },
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
