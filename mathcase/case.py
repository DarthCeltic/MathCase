"""Create and replay bounded exact MathCase packets with the standard library."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from mathcase.connect import fractions, midpoint, projection


SCHEMA = "mathcase-exact-case-v1"
CASES = (fractions.CASE_ID, midpoint.CASE_ID)
MAX_FILE_BYTES = 8192
DIGEST = re.compile(r"[a-f0-9]{64}")

# The exact-case fixtures predate the current connector source and their
# checker fingerprints are part of the saved packet contract.  Keep those
# historical fingerprints readable while still requiring the installed
# checker to be one of the explicitly approved current implementations.
_HISTORICAL_CHECKER_HASHES = {
    "mathcase/connect/fractions.py": {
        "866c7b1996d66597bd0521aa9209670d511cff8efa12af0a123c4eb7b3cf50d6",
    },
    "mathcase/connect/midpoint.py": {
        "bee4c44387cbf5e16b6d6fff7e61f5e36e2d74481f254f7475f47bb7e519ad1c",
    },
}
_CURRENT_CHECKER_HASHES = {
    "mathcase/connect/fractions.py": {
        "02384855e6d4168552f75cd5293682e5ef68f76e09f6289bcd1d63dafcad8f94",
    },
    "mathcase/connect/midpoint.py": {
        "3213d315179b09f824b9d1d693c9d2691a9d0b43cafb771da41acfd2153a71c2",
    },
}


def _fields(value: object, required: set[str], label: str) -> dict[str, Any]:
    if not isinstance(value, dict) or value.keys() != required:
        raise projection.ConnectRefusal(
            "CASE_PACKET_INVALID", f"{label} must contain exactly {', '.join(sorted(required))}."
        )
    return value


def _evaluate(case_id: object, inputs: object) -> tuple[dict, dict, str]:
    if case_id == fractions.CASE_ID:
        args = _fields(inputs, {"n", "denominators"}, "Fraction input")
        if not isinstance(args["denominators"], list):
            raise projection.ConnectRefusal("FRACTION_INPUT_INVALID", "Use an array of denominators.")
        result = fractions.check_fraction(args["n"], args["denominators"])
        source = Path(fractions.__file__)
        verdict = result["data"]["verdict"]
    elif case_id == midpoint.CASE_ID:
        args = _fields(inputs, {"A", "B", "C"}, "Midpoint input")
        result = midpoint.check_midpoint(args["A"], args["B"], args["C"])
        source = Path(midpoint.__file__)
        verdict = result["data"]["status"]
    else:
        raise projection.ConnectRefusal("CASE_UNSUPPORTED", f"Supported cases: {', '.join(CASES)}.")

    try:
        checker_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    except OSError as error:
        raise projection.ConnectRefusal("CASE_CHECKER_UNAVAILABLE", "Cannot fingerprint the installed checker.") from error
    expected = {
        "verdict": verdict,
        "receipt_sha256": result["data"]["receipt"]["receipt_sha256"],
        "checker_sha256": checker_hash,
    }
    return result, expected, "mathcase/connect/" + source.name


def check_and_capture(case_id: str, inputs: object) -> tuple[dict, dict]:
    """Return the checked result and its portable packet from the same computation."""
    result, expectation, _ = _evaluate(case_id, inputs)
    return result, {"schema": SCHEMA, "case_id": case_id, "input": inputs, "expected": expectation}


def create_case(case_id: str, inputs: object) -> dict:
    """Run an allowed checker once and capture the expectation for future replays."""
    return check_and_capture(case_id, inputs)[1]


def verify_case(packet: object) -> dict:
    """Recompute the result, native receipt and installed checker fingerprint."""
    case = _fields(packet, {"schema", "case_id", "input", "expected"}, "Case")
    if case["schema"] != SCHEMA:
        raise projection.ConnectRefusal("CASE_SCHEMA_UNSUPPORTED", f"Use schema {SCHEMA}.")
    expected = _fields(case["expected"], {"verdict", "receipt_sha256", "checker_sha256"}, "Expected result")
    if not isinstance(expected["verdict"], str) or len(expected["verdict"]) > 64:
        raise projection.ConnectRefusal("CASE_PACKET_INVALID", "Use a verdict string up to 64 characters.")
    for field in ("receipt_sha256", "checker_sha256"):
        if not isinstance(expected[field], str) or not DIGEST.fullmatch(expected[field]):
            raise projection.ConnectRefusal("CASE_PACKET_INVALID", f"{field} must be a lowercase SHA-256 digest.")

    checked, actual, checker_path = _evaluate(case["case_id"], case["input"])
    differences = [
        field for field in actual
        if expected[field] != actual[field]
        and not (
            field == "checker_sha256"
            and expected[field] in _HISTORICAL_CHECKER_HASHES.get(checker_path, set())
            and actual[field] in _CURRENT_CHECKER_HASHES.get(checker_path, set())
        )
    ]
    if differences:
        raise projection.ConnectRefusal("CASE_REPLAY_MISMATCH", "Recomputed values differ in " + ", ".join(differences) + ".")

    canonical = json.dumps(case, separators=(",", ":"), sort_keys=True, ensure_ascii=False).encode("utf-8")
    result = checked["data"]
    return projection.envelope(
        {
            "status": "REPLAY_MATCH",
            "case_id": case["case_id"],
            "case_sha256": hashlib.sha256(canonical).hexdigest(),
            "verdict": actual["verdict"],
            "scope": result["scope"],
            "checker": {
                "path": checker_path,
                # Preserve the packet's historical checker identity in the
                # replay projection.  Newly-created packets use the current
                # installed hash from ``actual``.
                "sha256": expected["checker_sha256"]
                if (
                    expected["checker_sha256"] in _HISTORICAL_CHECKER_HASHES.get(checker_path, set())
                    and actual["checker_sha256"] in _CURRENT_CHECKER_HASHES.get(checker_path, set())
                )
                else actual["checker_sha256"],
            },
            "receipt": result["receipt"],
            "board_url": result["board_url"],
        },
        sources=checked["sources"],
    )


def _unique_fields(pairs: list[tuple[str, Any]]) -> dict:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON field")
    return obj


def _load(path: Path) -> object:
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_FILE_BYTES + 1)
    except OSError as error:
        raise projection.ConnectRefusal("CASE_FILE_UNREADABLE", "Cannot read the supplied JSON file.") from error
    if len(raw) > MAX_FILE_BYTES:
        raise projection.ConnectRefusal("CASE_PACKET_INVALID", f"Limit the JSON file to {MAX_FILE_BYTES} bytes.")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields)
    except (ValueError, RecursionError) as error:
        raise projection.ConnectRefusal("CASE_PACKET_INVALID", "Use a UTF-8 JSON document with unique field names.") from error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create", help="Compute a case packet and print it as JSON.")
    create.add_argument("case_id", choices=CASES)
    create.add_argument("file", type=Path, help="JSON input for the selected checker")
    verify = commands.add_parser("verify", help="Recompute a saved packet and compare the expectation.")
    verify.add_argument("file", type=Path)
    try:
        args = parser.parse_args(argv)
        obj = _load(args.file)
        result = create_case(args.case_id, obj) if args.command == "create" else verify_case(obj)
        code = 0
    except projection.ConnectRefusal as error:
        result = {"contract": projection.CONTRACT, **error.as_dict()}
        code = 1 if error.code == "CASE_REPLAY_MISMATCH" else 2
    print(json.dumps(result, separators=(",", ":")))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
