"""Replay the bounded C7 degree-eight root-0 search without changing the checkout.

The search is deliberately narrow: one pinned 367-word seed, one rooted
deleted-union class, and one exact degree-eight outsider requirement.  The
canonical receipt is verified separately; this command emits a deterministic
normalized result on stdout (or to a new file with ``--output``).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
import tempfile
from pathlib import Path


PACKAGE = Path(__file__).resolve().parent
SOURCE = PACKAGE / "search_rooted_four.py"
BASE = PACKAGE / "base_c7.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize(result: dict) -> dict:
    result = dict(result)
    result.pop("started_at", None)
    result["schema"] = "mathcase-c7-rooted-degree8-v1"
    result["base_sha256"] = sha(BASE)
    result["runner_source_sha256"] = sha(SOURCE)
    result.pop("source_sha256", None)
    result["status"] = {
        "EXHAUSTED_NO_DEGREE4_GAIN": "EXHAUSTED_NO_DEGREE8_GAIN",
        "PARTIAL_UNKNOWN": "PARTIAL_UNKNOWN",
        "VERIFIED_GAIN": "VERIFIED_GAIN",
    }.get(result.get("status"), result.get("status"))
    rows = {}
    for key, row in result.get("root_status", {}).items():
        row = dict(row)
        row.pop("elapsed_seconds", None)
        row["degree8_unions"] = row.pop("degree4_unions", 0)
        rows[key] = row
    result["root_status"] = rows
    result["degree8_unions"] = result.pop("degree4_unions", 0)
    result["scope"] = (
        "pinned Tang 367-word seed; root 0 only; connected deleted unions of "
        "size at most 8; selected outsiders include an exact degree-eight mask; "
        "no global 368-word conclusion"
    )
    return result


def replay() -> bytes:
    spec = importlib.util.spec_from_file_location("c7_degree8_source", SOURCE)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load pinned search source")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.MASK_CAP = 8
    module.REQUIRE_DEGREE = 8
    module.UNION_CAP = 8
    module.TARGET = 8
    with tempfile.TemporaryDirectory(prefix="mathcase-c7-degree8-") as temp:
        checkpoint = Path(temp) / "checkpoint.json"
        result = normalize(module.run(BASE, checkpoint, 30.0, [0]))
    if result.get("status") != "EXHAUSTED_NO_DEGREE8_GAIN" or result.get("candidate") is not None:
        raise RuntimeError("replay did not reproduce the sealed no-gain result")
    return (json.dumps(result, indent=2, sort_keys=True) + "\n").encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, help="write to a new file; existing files are rejected")
    args = parser.parse_args()
    payload = replay()
    if args.output is None:
        sys.stdout.buffer.write(payload)
    else:
        with args.output.open("xb") as handle:
            handle.write(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
