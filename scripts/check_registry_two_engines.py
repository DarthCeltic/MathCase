#!/usr/bin/env python3
"""Prove that Python's served registry and the Go rebuild share one artifact."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "reproduction" / "CASE_REGISTRY.json"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mathcase", help="optional built mathcase binary for Go validation")
    args = parser.parse_args()
    raw = REGISTRY.read_bytes()
    registry = json.loads(raw)
    source_revision = registry.get("source_revision")
    if not isinstance(source_revision, str) or len(source_revision) < 12:
        raise SystemExit("REGISTRY_SOURCE_REVISION_MISSING")
    with tempfile.TemporaryDirectory(prefix="mathcase-registry-two-engines-") as directory:
        out = Path(directory) / "CASE_REGISTRY.json"
        docs = Path(directory) / "CASE_REGISTRY.md"
        subprocess.run([
            sys.executable, "-I", "-B", "scripts/build_case_registry.py",
            "--source-revision", source_revision, "--output", str(out), "--docs-output", str(docs),
        ], cwd=ROOT, check=True)
        rebuilt = out.read_bytes()
        if rebuilt != raw:
            raise SystemExit(
                "REGISTRY_REBUILD_MISMATCH "
                f"committed={hashlib.sha256(raw).hexdigest()} rebuilt={hashlib.sha256(rebuilt).hexdigest()}"
            )
        if args.mathcase:
            result = subprocess.run([
                args.mathcase, "registry-validate", "--registry", str(REGISTRY),
            ], cwd=ROOT, text=True, encoding="utf-8", errors="strict",
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=True)
            go_summary = json.loads(result.stdout)
            for key in ("schema", "source_revision", "summary"):
                if go_summary.get(key) != registry.get(key):
                    raise SystemExit(f"GO_PYTHON_REGISTRY_DIFFERENCE_{key}")
        sys.path.insert(0, str(ROOT))
        from mathcase.connect import catalog, registry as connector_registry  # noqa: PLC0415
        found = catalog.find_case("show saved fixed-density Ising log-concavity checks")
        if found["data"]["registry"]["source_revision"] != source_revision:
            raise SystemExit("CONNECTOR_SOURCE_REVISION_DIFFERENCE")
        if connector_registry.summary()["source_revision"] != source_revision:
            raise SystemExit("CONNECTOR_REGISTRY_SOURCE_REVISION_DIFFERENCE")
    print(
        "PASS_TWO_ENGINE_REGISTRY "
        f"sha256={hashlib.sha256(raw).hexdigest()} source_revision={source_revision}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
