#!/usr/bin/env python3
"""Generate the public Go command list from `go run ./cmd/mathcase` output."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "GO-COMMANDS.md"
USAGE = re.compile(r"usage: mathcase <([^>]+)> \[options\]")
PURPOSE = re.compile(r"^purpose ([a-z0-9-]+): (.+)$", re.MULTILINE)
REQUIREMENT = re.compile(r"^requirement ([a-z0-9-]+): (.+)$", re.MULTILINE)


def command_output(go: str = "go") -> tuple[list[str], dict[str, str]]:
    result = subprocess.run(
        [go, "run", "./cmd/mathcase"], cwd=ROOT, text=True,
        encoding="utf-8", errors="strict",
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
    )
    match = USAGE.search(result.stdout or "")
    if not match:
        raise SystemExit("MATHCASE_USAGE_NOT_FOUND")
    # `go run` reports the child exit status as 1 after printing
    # `exit status 2`; a built binary returns 2 directly.  Both are the
    # same intentional help-path result.
    if result.returncode not in {1, 2}:
        raise SystemExit(f"MATHCASE_USAGE_EXIT_{result.returncode}")
    commands = match.group(1).split("|")
    if not commands or len(set(commands)) != len(commands):
        raise SystemExit(f"MATHCASE_COMMAND_COUNT_{len(commands)}")
    purposes = dict(PURPOSE.findall(result.stdout or ""))
    requirements = dict(REQUIREMENT.findall(result.stdout or ""))
    if set(purposes) != set(commands) or len(purposes) != len(commands):
        raise SystemExit(f"MATHCASE_PURPOSE_COUNT_{len(purposes)}")
    if set(requirements) != set(commands) or len(requirements) != len(commands):
        raise SystemExit(f"MATHCASE_REQUIREMENT_COUNT_{len(requirements)}")
    if any(not value.strip() for value in purposes.values()):
        raise SystemExit("MATHCASE_EMPTY_PURPOSE")
    if any(not value.strip() for value in requirements.values()):
        raise SystemExit("MATHCASE_EMPTY_REQUIREMENT")
    return commands, purposes, requirements


def render(commands: list[str], purposes: dict[str, str], requirements: dict[str, str]) -> str:
    lines = [
        "# Go workbench commands",
        "",
        "This list is generated from the command names printed by `go run ./cmd/mathcase`; it is not a second hand-written registry.",
        "The workbench is command-line only. A command marked with provider or Lean requirements does not run those services implicitly.",
        "",
        "| Command | What it is for | Requirements |",
        "| --- | --- | --- |",
    ]
    for command in commands:
        lines.append(f"| `{command}` | {purposes[command]} | {requirements[command]}. |")
    lines += ["", f"Generated command count: **{len(commands)}**.", ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--go", default="go")
    args = parser.parse_args()
    commands, purposes, requirements = command_output(args.go)
    expected = render(commands, purposes, requirements)
    if args.check:
        actual = args.output.read_text(encoding="utf-8") if args.output.is_file() else ""
        if actual != expected:
            print("FAIL_GO_COMMAND_LIST")
            return 1
        print(f"PASS_GO_COMMAND_LIST {len(commands)}")
        return 0
    args.output.write_text(expected, encoding="utf-8", newline="\n")
    print(f"WROTE_GO_COMMAND_LIST {args.output} {len(commands)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
