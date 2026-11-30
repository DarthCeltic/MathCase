"""Check and replay fraction identities offline from the repository root."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from mathcase.connect import fractions, projection
from mathcase.connect.fraction_receipt import verify_fraction_receipt


MAX_RECEIPT_BYTES = 4096


def _reject_json_constant(constant: str) -> None:
    raise ValueError(f"{constant} is outside JSON.")


def _load_receipt(path: Path) -> object:
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_RECEIPT_BYTES + 1)
    except OSError as error:
        raise projection.ConnectRefusal(
            "FRACTION_RECEIPT_UNREADABLE", "The receipt file could not be read."
        ) from error
    if len(raw) > MAX_RECEIPT_BYTES:
        raise projection.ConnectRefusal(
            "FRACTION_RECEIPT_TOO_LARGE", "Use a receipt no larger than 4096 bytes."
        )
    try:
        return json.loads(raw.decode("utf-8-sig"), parse_constant=_reject_json_constant)
    except (ValueError, RecursionError) as error:
        raise projection.ConnectRefusal(
            "FRACTION_RECEIPT_INVALID", "Use a UTF-8 JSON receipt file."
        ) from error


def _save_receipt(path: Path, receipt: dict[str, object]) -> None:
    try:
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(receipt, indent=2) + "\n")
    except FileExistsError as error:
        raise projection.ConnectRefusal(
            "FRACTION_RECEIPT_EXISTS", "Choose a new filename for the receipt."
        ) from error
    except OSError as error:
        raise projection.ConnectRefusal(
            "FRACTION_RECEIPT_UNWRITABLE", "The receipt file could not be written."
        ) from error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="Check one supplied identity.")
    check.add_argument("n", help="Target denominator, at least 2.")
    check.add_argument("denominators", nargs=3, metavar="DENOMINATOR")
    check.add_argument("--receipt", type=Path, metavar="NEW_FILE", help="Save a board-ready JSON receipt.")
    verify = commands.add_parser("verify", help="Verify a saved receipt by recalculating its identity.")
    verify.add_argument("file", type=Path, metavar="RECEIPT_FILE")
    arguments = parser.parse_args(argv)

    try:
        if arguments.command == "check":
            result = fractions.check_fraction(arguments.n, arguments.denominators)
            if arguments.receipt is not None:
                _save_receipt(arguments.receipt, result["data"]["receipt"])
            exit_code = 0 if result["data"]["verdict"] == "IDENTITY_VERIFIED" else 1
        else:
            result = verify_fraction_receipt(_load_receipt(arguments.file))
            exit_code = 0
    except projection.ConnectRefusal as error:
        result = {"contract": projection.CONTRACT, **error.as_dict()}
        exit_code = 2

    print(json.dumps(result, separators=(",", ":")))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
