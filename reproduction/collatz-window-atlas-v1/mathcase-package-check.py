"""Replay a small direct oracle and validate the saved parity-window atlases."""

from __future__ import annotations

import csv
import json
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CONFIGS = ((12, 12), (8, 16), (16, 8))


def check_saved_atlas(first: int, second: int) -> dict:
    atlas_path = ROOT / f"atlas-{first}-{second}.json"
    audit_path = ROOT / f"affine-audit-{first}-{second}.csv"
    atlas = json.loads(atlas_path.read_text(encoding="utf-8"))
    if atlas.get("schema_version") != 1:
        raise SystemExit(f"{atlas_path.name}: schema mismatch")
    if atlas.get("window_lengths") != {"first": first, "second": second}:
        raise SystemExit(f"{atlas_path.name}: window lengths mismatch")
    if atlas.get("horizon") != 24 or atlas.get("class_modulus") != 1 << 24:
        raise SystemExit(f"{atlas_path.name}: horizon/modulus mismatch")
    cells = atlas.get("exact_cells")
    gates = atlas.get("upper_cap_gates")
    expected_rows = (first + 1) * (second + 1)
    if not isinstance(cells, list) or len(cells) != expected_rows:
        raise SystemExit(f"{atlas_path.name}: exact-cell count mismatch")
    if not isinstance(gates, list) or len(gates) != expected_rows:
        raise SystemExit(f"{atlas_path.name}: upper-cap count mismatch")
    with audit_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != expected_rows:
        raise SystemExit(f"{audit_path.name}: affine-row count mismatch")
    if len({(row.get("cap1"), row.get("cap2")) for row in rows}) != expected_rows:
        raise SystemExit(f"{audit_path.name}: duplicate affine cap rows")
    if any(not isinstance(row.get("fully_covered"), bool) for row in gates):
        raise SystemExit(f"{atlas_path.name}: invalid coverage flag")
    return {"atlas": atlas_path.name, "cells": len(cells), "gates": len(gates), "affine_rows": len(rows)}


def main() -> int:
    saved = [check_saved_atlas(first, second) for first, second in CONFIGS]
    with tempfile.TemporaryDirectory(prefix="mathcase-window-atlas-") as temporary:
        temporary_path = Path(temporary)
        executable = temporary_path / "window_atlas.exe"
        compile_result = subprocess.run(
            [
                "g++",
                "-std=c++17",
                "-O2",
                "-Wall",
                "-Wextra",
                "-pedantic",
                str(ROOT / "window_atlas.cpp"),
                "-o",
                str(executable),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if compile_result.returncode != 0:
            raise SystemExit(f"window_atlas.cpp compile failed: {compile_result.stderr}")
        oracle = subprocess.run(
            [
                "python",
                "-I",
                "-B",
                "verify_small_oracle.py",
                "--executable",
                str(executable),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=180,
        )
        if oracle.returncode != 0:
            raise SystemExit(f"small oracle failed: {oracle.stderr or oracle.stdout}")
    print(
        json.dumps(
            {
                "schema": "mathcase-collatz-window-atlas-package-check-v1",
                "status": "PASS_SAVED_ATLASES_AND_SMALL_ORACLE",
                "saved_atlases": saved,
                "small_oracle": "PASS_256_RESIDUES_24_CAP_PAIRS",
                "full_curated_atlas_regeneration": "NOT_RUN",
                "global_collatz_claim": "NOT_MADE",
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
