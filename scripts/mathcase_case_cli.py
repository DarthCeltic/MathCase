#!/usr/bin/env python3
"""Run the same bounded MathCase catalog used by MCP and the board.

This command is intentionally provider-free and read-only. It accepts JSON on
the command line so a receipt can be copied between a terminal, an MCP client,
and a saved board case without a second adapter or a hidden network call.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mathcase.connect import catalog
from mathcase.connect.projection import ConnectRefusal


def _json_object(raw: str, label: str) -> dict:
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ConnectRefusal("CLI_JSON_INVALID", f"{label} is not valid JSON: {exc.msg}.") from exc
    if not isinstance(value, dict):
        raise ConnectRefusal("CLI_JSON_INVALID", f"{label} must be a JSON object.")
    return value


def _read_json(path: Path, label: str) -> dict:
    try:
        return _json_object(path.read_text(encoding="utf-8"), label)
    except OSError as exc:
        raise ConnectRefusal("CLI_INPUT_UNAVAILABLE", f"Cannot read {label}: {exc}.") from exc


def _emit(value: dict) -> None:
    print(json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    find = commands.add_parser("find", help="find cases for a question, or list all cases")
    find.add_argument("question", nargs="?", default="")

    evidence = commands.add_parser("evidence", help="show assumptions, scope and example input")
    evidence.add_argument("case_id")

    check = commands.add_parser("check", help="run a catalog checker against a JSON object")
    check.add_argument("case_id")
    check.add_argument("--inputs", help="JSON object; use --inputs-file for a saved object")
    check.add_argument("--inputs-file", type=Path)

    replay = commands.add_parser("replay", help="recompute a saved receipt")
    replay.add_argument("receipt", type=Path)

    args = parser.parse_args(argv)
    try:
        if args.command == "find":
            result = catalog.find_case(args.question)
        elif args.command == "evidence":
            result = catalog.get_evidence(args.case_id)
        elif args.command == "check":
            if (args.inputs is None) == (args.inputs_file is None):
                raise ConnectRefusal("CLI_INPUT_INVALID", "Supply exactly one of --inputs or --inputs-file.")
            inputs = (_read_json(args.inputs_file, "inputs file") if args.inputs_file else
                      _json_object(args.inputs, "inputs"))
            result = catalog.check_case(args.case_id, inputs)
        else:
            result = catalog.replay(_read_json(args.receipt, "receipt"))
        _emit(result)
        return 0
    except (OSError, ValueError, ConnectRefusal) as exc:
        _emit({"contract": "mathcase-connect-v1", "refused": True,
               "code": getattr(exc, "code", "CLI_ERROR"), "why": str(exc)})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
