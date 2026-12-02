"""Check an unchanged Git blob and an independent type against an already built pinned Mathlib."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from datetime import datetime, timezone


REV = "11b6c7e3c927df2658f513b6b68ea7f8929c62c5"
SOURCE_SHA256 = "ae26842182c09a0154db023ecb736b11e86137632f5e852c0f192e3e1c28316b"
HERE = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest()


def git(path, *args):
    return subprocess.check_output(["git", "-C", str(path), *args])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--packages", required=True, type=Path)
    parser.add_argument("--lean", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / "Nc").mkdir()
    tmp = out / "tmp"
    tmp.mkdir()
    evidence = {"upstream_commit": REV, "dependencies": {}, "inputs": {}, "runs": {}, "status": "INCOMPLETE"}
    log = out / "replay.json"

    def record():
        log.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    record()
    for name in ("Nc/LowDegree.lean", "lake-manifest.json", "lakefile.toml", "lean-toolchain", "LICENSE", "NOTICE"):
        obj = REV + ":vp-vnp/" + name
        data = git(args.repo, "show", obj)
        if name == "Nc/LowDegree.lean" and sha(data) != SOURCE_SHA256:
            raise ValueError("upstream module digest mismatch")
        (out / name).write_bytes(data)
        evidence["inputs"][name] = {"git_blob": git(args.repo, "rev-parse", obj).decode().strip(), "sha256": sha(data)}
    for name in ("Exact.lean", "Changed.lean"):
        data = (HERE / name).read_bytes()
        (out / name).write_bytes(data)
        evidence["inputs"][name] = {"sha256": sha(data)}
    lock = json.loads((out / "lake-manifest.json").read_text(encoding="utf8"))
    paths = [str(out)]
    for pkg in lock["packages"]:
        repo = args.packages.resolve() / pkg["name"]
        rev = git(repo, "rev-parse", "HEAD").decode().strip()
        if rev != pkg["rev"]:
            raise ValueError("dependency revision mismatch: " + pkg["name"])
        evidence["dependencies"][pkg["name"]] = rev
        lib = repo / ".lake/build/lib/lean"
        if lib.is_dir():
            paths.append(str(lib))
    env = dict(os.environ, LEAN_PATH=os.pathsep.join(paths), TMP=str(tmp), TEMP=str(tmp), TMPDIR=str(tmp))
    lean = args.lean.resolve()

    def run(label, *args):
        evidence["active_step"] = label
        evidence["active_step_started_utc"] = datetime.now(timezone.utc).isoformat()
        record()
        started = time.monotonic()
        try:
            proc = subprocess.run([str(lean), *args], cwd=out, env=env, capture_output=True, timeout=7200)
        except subprocess.TimeoutExpired as exc:
            evidence["status"] = "TIMEOUT"
            evidence["runs"][label] = {"args": list(args), "exit_code": None, "timeout_seconds": 7200}
            (out / (label + ".stdout.txt")).write_bytes(exc.stdout or b"")
            (out / (label + ".stderr.txt")).write_bytes(exc.stderr or b"")
            record()
            raise
        (out / (label + ".stdout.txt")).write_bytes(proc.stdout)
        (out / (label + ".stderr.txt")).write_bytes(proc.stderr)
        evidence["runs"][label] = {"args": list(args), "exit_code": proc.returncode,
                                   "elapsed_seconds": round(time.monotonic() - started, 3),
                                   "stdout_sha256": sha(proc.stdout), "stderr_sha256": sha(proc.stderr)}
        record()
        return proc.returncode, (proc.stdout + proc.stderr).decode("utf8", errors="replace")

    code, version = run("version", "--version")
    if code or "version 4.33.1," not in version:
        raise RuntimeError("toolchain does not match pinned version: " + version)
    code, diagnostics = run("module", "-DautoImplicit=false", "-o", "Nc/LowDegree.olean", "Nc/LowDegree.lean")
    if code or "sorry" in diagnostics:
        raise RuntimeError("upstream module failed: " + diagnostics)
    code, axioms = run("exact", "-DautoImplicit=false", "Exact.lean")
    reports = [line for line in axioms.splitlines() if " depends on axioms: " in line]
    allowed = {"propext", "Classical.choice", "Quot.sound"}
    def check_report(name):
        lines = [line for line in reports if line.startswith("'" + name + "' depends on axioms: [") and line.endswith("]")]
        return len(lines) == 1 and set(lines[0].split("[", 1)[1][:-1].split(", ")).issubset(allowed)
    if code or "sorryAx" in axioms or not all(map(check_report, ("Nc.eval_one_line", "MathCase_exact"))):
        raise RuntimeError("exact target or axiom inspection failed: " + axioms)
    code, error = run("changed", "-DautoImplicit=false", "Changed.lean")
    if code == 0 or "type mismatch" not in error.lower() or "eval 0" not in error or "eval 1" not in error:
        raise RuntimeError("changed target rejection missing or ambiguous: " + error)
    evidence.pop("active_step", None)
    evidence.pop("active_step_started_utc", None)
    evidence["status"] = "PASS_UPSTREAM_MODULE_EXACT_TARGET_AND_CHANGED_TARGET_REJECTION"
    record()
    print(evidence["status"])


if __name__ == "__main__":
    main()
