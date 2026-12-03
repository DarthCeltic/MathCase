"""Create or verify the shared receipt envelope for a flagship package replay."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

if __package__ in (None, ""):
    # This file is also a documented direct script entry point.  Keep the
    # bootstrap limited to the project root; package code never imports by path.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mathcase.connect import registered_replay
from mathcase.connect.projection import ConnectRefusal


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    list_command = commands.add_parser("list", help="list the ten bridged flagship packages")
    list_command.set_defaults(package_id=None)
    create = commands.add_parser("create", help="run one native package checker and print its envelope")
    create.add_argument("package_id", choices=sorted(registered_replay.FLAGSHIPS))
    verify = commands.add_parser("verify", help="replay a saved envelope and compare exact output digests")
    verify.add_argument("receipt", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "list":
            result = {"schema": registered_replay.SCHEMA, "flagships": registered_replay.summary()}
        elif args.command == "create":
            result = registered_replay.run(args.package_id)
        else:
            result = registered_replay.verify(json.loads(args.receipt.read_text(encoding="utf-8")))
        # ASCII output keeps the direct PowerShell/Windows-console entrypoint
        # copy-pasteable even when package prose contains Unicode inequalities.
        print(json.dumps(result, ensure_ascii=True, sort_keys=True, indent=2))
        return 0
    except (OSError, ValueError, json.JSONDecodeError, ConnectRefusal) as exc:
        print(json.dumps({"schema": registered_replay.SCHEMA, "refused": True, "why": str(exc)}, sort_keys=True))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
