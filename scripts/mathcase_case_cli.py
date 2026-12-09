#!/usr/bin/env python3
"""Run the same bounded MathCase catalog used by MCP and the board.

This command is intentionally provider-free and read-only. It accepts JSON on
the command line so a receipt can be copied between a terminal, an MCP client,
and a saved board case without a second adapter or a hidden network call.
"""

from __future__ import annotations

import argparse
import hashlib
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


PACKAGE_SCHEMA = "mathcase-submission-package-v1"
# What each kind of destination accepts.  MathCase only prepares the folder; it
# has no code that contacts any of them.
PACKAGE_TARGETS = {
    "erdos-problems": {"counterexample": True, "lean": False},
    "formal-conjectures": {"counterexample": False, "lean": True},
    "palomar": {"counterexample": False, "lean": True},
}
PACKAGE_TEXT_LIMIT = 5000
REPLAY_LINE = "python scripts/mathcase_case_cli.py replay receipt.json"


def _text_field(value: str | None, name: str) -> str:
    text = (value or "").strip()
    if not text:
        raise ConnectRefusal("CLI_PACKAGE_FIELD_MISSING", f"--{name} is required: say it in your own words.")
    if len(text) > PACKAGE_TEXT_LIMIT:
        raise ConnectRefusal("CLI_PACKAGE_FIELD_TOO_LONG", f"--{name} is longer than {PACKAGE_TEXT_LIMIT} characters.")
    return text


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def build_package(args: argparse.Namespace) -> dict:
    """Write a folder a person can review and, if they choose, send themselves."""
    rules = PACKAGE_TARGETS[args.target]
    statement = _text_field(args.statement, "statement")
    wording = _text_field(args.source_wording, "source-wording")
    reference = _text_field(args.source_ref, "source-ref")
    found_by = _text_field(args.found_by, "found-by")
    try:
        receipt_bytes = args.receipt.read_bytes()
    except OSError as exc:
        raise ConnectRefusal("CLI_INPUT_UNAVAILABLE", f"Cannot read the receipt: {exc}.") from exc
    receipt = _json_object(receipt_bytes.decode("utf-8", "replace"), "receipt")
    replayed = catalog.replay(receipt)
    if replayed.get("data", {}).get("verdict") != "RECEIPT_VERIFIED":
        raise ConnectRefusal("CLI_PACKAGE_RECEIPT_NOT_REPLAYED", "The receipt did not replay, so no package was written.")
    core = replayed["data"].get("receipt") or receipt
    counterexample = (core.get("result") or {}).get("counterexample") if isinstance(core.get("result"), dict) else None
    if rules["counterexample"] and counterexample is None:
        raise ConnectRefusal(
            "CLI_PACKAGE_COUNTEREXAMPLE_MISSING",
            f"{args.target} takes a counterexample, and this receipt records none (it may have held on its whole domain).",
        )
    lean_bytes = b""
    if rules["lean"]:
        if args.lean_file is None or args.lean_file.suffix != ".lean":
            raise ConnectRefusal("CLI_PACKAGE_LEAN_MISSING", f"{args.target} takes a Lean file; pass --lean-file <file>.lean.")
        try:
            lean_bytes = args.lean_file.read_bytes()
        except OSError as exc:
            raise ConnectRefusal("CLI_INPUT_UNAVAILABLE", f"Cannot read the Lean file: {exc}.") from exc
        if not lean_bytes.strip():
            raise ConnectRefusal("CLI_PACKAGE_LEAN_MISSING", "The Lean file is empty.")
    elif args.lean_file is not None:
        lean_bytes = args.lean_file.read_bytes()
    out = args.out
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ConnectRefusal("CLI_PACKAGE_OUT_EXISTS", "The output folder exists and is not empty; nothing was overwritten.")
    out.mkdir(parents=True, exist_ok=True)

    files: dict[str, bytes] = {
        "statement.md": (statement + "\n").encode("utf-8"),
        "source-wording.md": (f"Source: {reference}\n\nWording as read:\n\n{wording}\n").encode("utf-8"),
        "receipt.json": receipt_bytes,
        "replay.txt": (REPLAY_LINE + "\n\nRun it from a MathCase checkout, in the folder that holds receipt.json.\n").encode("utf-8"),
        "found-by.md": (found_by + "\n").encode("utf-8"),
    }
    if counterexample is not None:
        files["counterexample.json"] = (json.dumps(counterexample, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if lean_bytes:
        files["proof.lean"] = lean_bytes
    manifest = {
        "schema": PACKAGE_SCHEMA,
        "target": args.target,
        "sent": False,
        "case_id": core.get("case_id"),
        "verdict": core.get("verdict"),
        "receipt_sha256": core.get("receipt_sha256"),
        "files": {name: _sha256(data) for name, data in sorted(files.items())},
    }
    files["MANIFEST.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
    files["README.md"] = (
        "# Submission package, prepared and NOT sent\n\n"
        f"Target: {args.target}. MathCase wrote this folder and has no code that contacts anyone; "
        "the person who owns it decides whether anything is sent, and to whom.\n\n"
        "Before sending, a person should:\n\n"
        "- read `statement.md` and `source-wording.md` against the source, at the version named there;\n"
        "- run the line in `replay.txt` and see `RECEIPT_VERIFIED`;\n"
        "- check that the files match the hashes in `MANIFEST.json`;\n"
        "- confirm the finding themselves.\n\n"
        "A receipt shows that a bounded computation was repeated. It does not show that the source says what "
        "`source-wording.md` says it does.\n"
    ).encode("utf-8")
    for name, data in files.items():
        (out / name).write_bytes(data)
    return {"contract": "mathcase-connect-v1", "schema": PACKAGE_SCHEMA, "sent": False, "target": args.target,
            "folder_files": sorted(files), "receipt_sha256": manifest["receipt_sha256"]}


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

    package = commands.add_parser(
        "package", help="prepare a review folder for a confirmed check; nothing is sent",
    )
    package.add_argument("receipt", type=Path)
    package.add_argument("--out", type=Path, required=True)
    package.add_argument("--target", choices=sorted(PACKAGE_TARGETS), required=True)
    package.add_argument("--statement", help="the statement the check is about, in words")
    package.add_argument("--source-wording", help="the source's own wording of the claim")
    package.add_argument("--source-ref", help="where the source is, with its version")
    package.add_argument("--found-by", help="who found it and how")
    package.add_argument("--lean-file", type=Path)

    args = parser.parse_args(argv)
    try:
        if args.command == "package":
            result = build_package(args)
        elif args.command == "find":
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
