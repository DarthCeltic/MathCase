"""Offline replay for the fixed-five Ising research packet.

The command is intentionally fail-closed: it refuses to overwrite an output
directory, checks the pinned source bytes, records every child exit code, and
requires the deliberately damaged polynomial to fail.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
REPLAY = ROOT / "replay"
SOURCES = ROOT / "sources"
CONTROLS = ROOT / "controls"

PINNED = {
    "replay/derive_histograms.py": "a24aab16e526979689658396bf760eed65830f7c8fc4dd794bdc26d51d9a6413",
    "replay/verify_five_up.py": "518ffb2236c028e2bf731ccb904654b37702f987dd1bcfd05d99bbdf58c0fee6",
    "replay/formulas-final.json": "2974a8ec5347929fe2814deec2ae42cadf6d9e71c005602b7ea657164ee92797",
    "sources/check_narrow_rectangles.py": "f349ef463d8dd6dc04b28ec6f51b6179d753728c54992fad77bae86c193fd47c",
    "sources/compare_meissner.py": "c06ae8ade38c1b6b1c4dc26778e7f972b0007b77924642be02911fc40a1cdf03",
    "sources/compare_sykes.py": "76a264a47163b2c84356c31b6c8be3b9773dbda89ae06b9ba1bb600c12a888df",
    "sources/verify_shortest_cycles.py": "a887e44951d84944a715a5240ef4b42a7e47e7c31dabfe9942c3503d2f1f6c24",
    "controls/altered-coefficient-control.json": "c28886788e1a8e893c17ef717fddb347595357a5c45702f8f9cbe77eef803ef5",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def run_child(label: str, args: list[str], output: Path, *, expected_exit: int = 0) -> dict:
    completed = subprocess.run(
        args,
        cwd=ROOT,
        text=False,
        capture_output=True,
    )
    (output / f"{label}.stdout.txt").write_bytes(completed.stdout)
    (output / f"{label}.stderr.txt").write_bytes(completed.stderr)
    require(
        completed.returncode == expected_exit,
        f"{label}: expected exit {expected_exit}, got {completed.returncode}; see captured stderr",
    )
    return {
        "label": label,
        "command": args,
        "exit_code": completed.returncode,
        "stdout_sha256": sha256(output / f"{label}.stdout.txt"),
        "stderr_sha256": sha256(output / f"{label}.stderr.txt"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output if args.output.is_absolute() else ROOT / args.output
    require(not output.exists(), f"refusing to overwrite existing output directory: {output}")
    output.mkdir(parents=True)

    actual_sources = {}
    for relative, expected in PINNED.items():
        path = ROOT / relative
        require(path.is_file(), f"missing pinned input: {relative}")
        actual = sha256(path)
        require(actual == expected, f"pinned input hash mismatch: {relative}")
        actual_sources[relative] = actual

    derived = output / "derived-formulas.json"
    children = []
    children.append(run_child("derive", [sys.executable, "-B", str(REPLAY / "derive_histograms.py"), "--output", str(derived)], output))

    pinned_formula = json.loads((REPLAY / "formulas-final.json").read_text(encoding="utf-8"))
    derived_formula = json.loads(derived.read_text(encoding="utf-8"))
    require(derived_formula.get("formula") == pinned_formula.get("formula"), "derived formula differs from pinned formula")

    children.append(run_child(
        "wide-verification",
        [sys.executable, "-B", "-O", str(REPLAY / "verify_five_up.py"), str(REPLAY / "formulas-final.json"), "--output", str(output / "wide-verification.json")],
        output,
    ))
    children.append(run_child(
        "narrow-verification",
        [sys.executable, "-B", "-O", str(SOURCES / "check_narrow_rectangles.py"), "--output", str(output / "narrow-verification.json")],
        output,
    ))
    children.append(run_child(
        "meissner-comparison",
        [sys.executable, "-B", str(SOURCES / "compare_meissner.py"), "--formulas", str(REPLAY / "formulas-final.json"), "--output", str(output / "meissner-comparison.json")],
        output,
    ))
    children.append(run_child(
        "sykes-comparison",
        [sys.executable, "-B", "-O", str(SOURCES / "compare_sykes.py"), "--formulas", str(REPLAY / "formulas-final.json"), "--output", str(output / "sykes-comparison.json")],
        output,
    ))

    children.append(run_child(
        "shortest-cycle-audit",
        [sys.executable, "-B", "-O", str(SOURCES / "verify_shortest_cycles.py")],
        output,
    ))

    negative = output / "negative-control-output.json"
    negative_result = run_child(
        "damaged-formula",
        [sys.executable, "-B", "-O", str(REPLAY / "verify_five_up.py"), str(CONTROLS / "altered-coefficient-control.json"), "--output", str(negative)],
        output,
        expected_exit=1,
    )

    output_hashes = {
        path.relative_to(output).as_posix(): sha256(path)
        for path in output.rglob("*")
        if path.is_file()
    }
    receipt = {
        "status": "PASS_ISING_FIXED_CARDINALITY_REPLAY",
        "scope": "finite fixed-five-up wrapped-rectangle classification plus source comparisons and shortest-cycle constant audit",
        "python": sys.version,
        "source_sha256": actual_sources,
        "derived_formula_matches_pinned": True,
        "child_runs": children,
        "negative_control": negative_result,
        "output_sha256": output_hashes,
        "limitations": [
            "No Lean process or network call is used.",
            "The shortest-cycle argument remains a proof draft pending independent human review.",
            "Published coefficient overlap is not a priority determination.",
        ],
    }
    (output / "replay-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({
        "status": receipt["status"],
        "output": str(output),
        "children": len(children),
        "negative_control_exit": negative_result["exit_code"],
    }))


if __name__ == "__main__":
    main()
