"""Fail-closed verifier for the captured finite D28 transition sweep."""

from __future__ import annotations

import json
import sys
from pathlib import Path


EXPECTED = [
    (46, 365056, 1631344, 7563872, 44882844, 99953610496),
    (48, 396288, 1793664, 8391552, 50729880, 108240814080),
    (50, 428800, 1965200, 9273600, 57061600, 114508640000),
    (52, 462592, 2146144, 10211552, 63897210, 117848194048),
    (54, 497664, 2336688, 11206944, 71255916, 117181769472),
    (56, 534016, 2537024, 12261312, 79156924, 111246012416),
    (58, 571648, 2747344, 13376192, 87619440, 98574350080),
    (60, 610560, 2967840, 14553120, 96662670, 77478681600),
    (62, 650752, 3198704, 15793632, 106305820, 46030331648),
    (64, 692224, 3440128, 17099264, 116568096, 2040266752),
]


def fail(message: str) -> int:
    print(f"VERIFY_FAILED: {message}", file=sys.stderr)
    return 1


def main() -> int:
    if len(sys.argv) != 2:
        return fail("usage: verify_receipt.py RECEIPT.json")
    try:
        saved = json.loads(Path(sys.argv[1]).read_bytes())
    except (OSError, ValueError) as exc:
        return fail(f"cannot read JSON: {exc}")
    if saved.get("schema") != "mathcase-ising-d28-transition-audit-v1":
        return fail("schema")
    if saved.get("status") != "PASS_D28_PREBOUNDARY_EXACT_SWEEP":
        return fail("status")
    rows = saved.get("new_python_sweep", {}).get("rows")
    if not isinstance(rows, list) or len(rows) != len(EXPECTED):
        return fail("row count")
    actual = []
    for row in rows:
        try:
            c = int(row["C"])
            b26, b28, b30, b32 = (int(row[key]) for key in ("B26", "B28", "B30", "B32"))
            d28 = b26 * b30 - b28 * b28
        except (KeyError, TypeError, ValueError):
            return fail("malformed row")
        if int(row.get("D28", -1)) != d28:
            return fail(f"D28 mismatch at C={c}")
        actual.append((c, b26, b28, b30, b32, d28))
    if actual != EXPECTED:
        return fail("captured rows differ from the exact sweep")
    c66 = saved.get("sealed_c66", {})
    if (c66.get("C"), c66.get("D28")) != (66, -56961425664):
        return fail("C=66 boundary")
    if not all(row[-1] > 0 for row in actual) or c66["D28"] >= 0:
        return fail("sign transition")
    print("PASS_D28_FINITE_SIGN_TRANSITION 10 positive rows C=46..64; C=66 negative")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

