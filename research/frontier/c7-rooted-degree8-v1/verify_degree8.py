"""Fail-closed verifier for the bounded C7 degree-eight root-0 receipt."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


PACKAGE = Path(__file__).resolve().parent
SOURCE = PACKAGE / "search_rooted_four.py"
BASE = PACKAGE / "base_c7.json"
RECEIPT = PACKAGE / "degree8_root0.json"
BASE_SHA = "2395d9ce16e068010a5f2a57f3fbfec5a607fa9272b02afd6c9e4a95fc70016b"
SOURCE_SHA = "358392e1fd304be8bedbbb60d1f04918b94e31e61a11811abe19b39de95af428"
MASKS = {"1": 8, "2": 254, "3": 1505, "4": 3039, "5": 3712, "6": 3897, "7": 2842, "8": 921}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fail(message: str) -> None:
    raise SystemExit("VERIFY_FAILED: " + message)


def verify(path: Path) -> None:
    if sha(SOURCE) != SOURCE_SHA:
        fail("pinned runner source digest mismatch")
    if sha(BASE) != BASE_SHA:
        fail("pinned base digest mismatch")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"receipt is unreadable: {exc}")
    if data.get("schema") != "mathcase-c7-rooted-degree8-v1":
        fail("schema mismatch")
    if data.get("base_sha256") != BASE_SHA or data.get("runner_source_sha256") != SOURCE_SHA:
        fail("source binding mismatch")
    if data.get("mask_cap") != 8 or data.get("required_selected_degree") != 8:
        fail("degree-eight scope mismatch")
    if data.get("union_cap") != 8 or data.get("target") != 8:
        fail("search boundary mismatch")
    if data.get("roots_requested") != [0] or data.get("candidate") is not None:
        fail("root plan or candidate mismatch")
    if data.get("status") != "EXHAUSTED_NO_DEGREE8_GAIN":
        fail("non-exhausted status")
    if data.get("eligible_outsiders") != 16178 or data.get("eligible_masks_by_size") != MASKS:
        fail("eligible outsider census mismatch")
    row = (data.get("root_status") or {}).get("0")
    if not isinstance(row, dict) or row.get("status") != "EXHAUSTED":
        fail("root 0 is not exhausted")
    if row.get("unions") != 334029 or row.get("pools") != 17 or row.get("degree8_unions") != 17:
        fail("root 0 counts mismatch")
    if data.get("total_unions") != 334029 or data.get("total_pools") != 17 or data.get("degree8_unions") != 17:
        fail("aggregate counts mismatch")
    print("VERIFIED_C7_DEGREE8_ROOT0_EXHAUSTED_NO_EIGHT_GAIN")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--receipt", type=Path, default=RECEIPT)
    args = parser.parse_args()
    verify(args.receipt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
