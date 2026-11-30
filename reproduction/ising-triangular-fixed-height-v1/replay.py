"""Replay the saved finite controls for the fixed-height triangular-torus note."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import runpy
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
REPORT = "replay-verification.json"
CHECKS = (
    ("check_fixed_height.py", ("--verify", "receipt.json"), "receipt.json"),
    ("check_direct_subset.py", (), "direct-subset-control.json"),
    ("check_run_classes.py", (), "run-class-receipt.json"),
    ("check_middle_coefficient.py", (), "middle-coefficient-receipt.json"),
    ("check_fixed_height.py", ("--verify", "damaged-receipt.json"), None),
)
RAW_TRANSFER = ("h3.json", "h4.json", "h5.json", "h6-small.json", "h6-large.json", "h6-14-16.json")
REJECTION = b"FAIL: saved receipt differs from the exact recomputation\n"


def data(name):
    return (ROOT / name).read_bytes()


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def manifest():
    files = {}
    for line in data("SHA256SUMS").decode("ascii").splitlines():
        expected, name = line.split(maxsplit=1)
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or name in files or name == "SHA256SUMS":
            raise ValueError(f"invalid or repeated manifest path {name}")
        if digest(path.read_bytes()) != expected:
            raise ValueError(f"manifest mismatch for {name}")
        files[name] = expected
    required = {"replay.py", "PROOF.md", "receipt.json", "optimized-replay.json",
                "damaged-receipt.json", "six-row-crosscheck.json", "independent-transfer/scan_fixed_height.py"}
    required.update(
        f"author-review/{name}" for name in ("redteam-receipt.json", "reviewed-proof.md", "REDTEAM-20261130.md")
    )
    required.update(f"independent-transfer/{name}" for name in RAW_TRANSFER)
    for script, _, receipt in CHECKS:
        required.add(script)
        if receipt:
            required.add(receipt)
    if not required <= files.keys():
        raise ValueError("manifest omits a proof or replay input")
    return files


def check_fixtures(files):
    ref = json.loads(data("receipt.json"))
    if data("optimized-replay.json") != data("receipt.json"):
        raise ValueError("saved normal and optimized outputs differ")
    ref["cases"][2]["physical_transfer_counts"][1] += 1
    if ref != json.loads(data("damaged-receipt.json")):
        raise ValueError("damage fixture differs by more than the recorded one-count change")
    crosscheck = json.loads(data("six-row-crosscheck.json"))
    for name, expected in crosscheck["luna_artifact_sha256"].items():
        if files.get("independent-transfer/" + name) != expected:
            raise ValueError(f"separate implementation hash mismatch for {name}")
    if files.get("check_fixed_height.py") != crosscheck["local_transfer_source_sha256"]:
        raise ValueError("six-row cross-check source hash mismatch")
    review = json.loads(data("author-review/redteam-receipt.json"))
    if (files.get("author-review/reviewed-proof.md") != review["proof_sha256"]
            or files.get("author-review/REDTEAM-20261130.md") != review["report_sha256"]):
        raise ValueError("author-side review input hash mismatch")


def check_transfer_rows():
    ref = json.loads(data("receipt.json"))
    by_height = {row["height"]: row for row in ref["cases"]}
    crosscheck = json.loads(data("six-row-crosscheck.json"))
    six_row_counts = {row["circumference"]: row["counts"] for row in crosscheck["rows"]}
    total = overlaps = formula_checks = 0
    for name in RAW_TRANSFER:
        report = json.loads(data("independent-transfer/" + name))
        if report.get("status") != "PASS_FIXED_HEIGHT_TRANSFER":
            raise ValueError(f"unexpected source receipt status for {name}")
        h = report["h"]
        row = by_height[h]
        a, d, e = (row["two_run_template_counts"][key] for key in ("A", "D", "E"))
        for observed in report["rows"]:
            c = observed["C"]
            counts = [observed[k] for k in ("B_first", "B_middle", "B_next")]
            if observed["h"] != h or c < 6 or c % 2 or any(type(x) is not int or x < 0 for x in counts):
                raise ValueError(f"malformed exact counts in {name}")
            if c == row["circumference"]:
                if counts != row["physical_transfer_counts"]:
                    raise ValueError(f"separate transfer disagrees for {h}x{c}")
                overlaps += 1
            if c >= 2 * h + 2:
                if counts != [a * c, d * c, e * c + 2 * h**2 * c * (c - 4)]:
                    raise ValueError(f"separate transfer differs from the formula at {h}x{c}")
                formula_checks += 1
            if h == 6 and c in six_row_counts and counts != six_row_counts[c]:
                raise ValueError(f"six-row cross-check differs at {c}")
            total += 1
    boundary = runpy.run_path(str(ROOT / "check_fixed_height.py"))["transfer_targets"]
    if list(boundary(6, 12)) != six_row_counts[12]:
        raise ValueError("separate transfer disagrees for 6x12")
    return {"archived_exact_rows": total, "same_board_matches": overlaps,
            "formula_matches_in_proof_range": formula_checks, "fresh_six_by_twelve_matches": True}


def run_check(script, arguments, reference, optimized):
    flags = ["-I", "-B"]
    if optimized:
        flags.append("-O")
    args = [*flags, script, *arguments]
    run = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True,
                         timeout=180, check=False)
    stdout = run.stdout.replace(b"\r\n", b"\n")
    stderr = run.stderr.replace(b"\r\n", b"\n")
    if reference:
        if run.returncode != 0 or stderr or stdout != data(reference):
            raise ValueError(f"receipt mismatch for {' '.join(args)} ({run.returncode})")
        status = "MATCHED"
    else:
        if run.returncode != 1 or stdout or stderr != REJECTION:
            raise ValueError(f"wrong rejection for {' '.join(args)} ({run.returncode})")
        status = "REJECTED_AS_EXPECTED"
    result = {"command": ["python", *args], "exit_code": run.returncode,
              "status": status, "stdout_sha256": digest(stdout), "stderr_sha256": digest(stderr)}
    if reference:
        result["receipt"] = reference
    else:
        result["stderr"] = stderr.decode("utf-8").strip()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write the new replay receipt to this path")
    options = parser.parse_args()
    try:
        files = manifest()
        check_fixtures(files)
        rows = check_transfer_rows()
        steps = [
            run_check(script, arguments, reference, optimized)
            for optimized in (False, True)
            for script, arguments, reference in CHECKS
        ]
        result = {
            "status": "PASS_FIXED_HEIGHT_PUBLIC_REPLAY",
            "scope": "Finite Python controls, archived transfer comparisons, and hash checks.",
            "python_version": platform.python_version(),
            "operating_system": platform.system(),
            "input_sha256": {name: sha for name, sha in files.items() if name != REPORT},
            "archived_transfer_comparisons": rows,
            "checks": steps,
        }
        payload = json.dumps(result, indent=2) + "\n"
        if options.output:
            with options.output.open("x", encoding="utf-8", newline="\n") as receipt:
                receipt.write(payload)
        else:
            print(payload, end="")
    except (KeyError, OSError, TypeError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
