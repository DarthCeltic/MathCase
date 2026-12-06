"""Render the README structured-check inventory from the engine coverage map."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mathcase.connect import coverage


START = "<!-- GENERATED-STRUCTURED-DOOR:START -->"
END = "<!-- GENERATED-STRUCTURED-DOOR:END -->"


def render() -> str:
    entries = coverage.get_map()["data"]["entries"]
    lines = [
        START,
        "## The structured door",
        "",
        "`mathcase_check_math` accepts the documented kinds below. The examples are "
        "formal inputs, not English interpretation. A kind marked as recognised "
        "but not yet checkable is explained so a caller knows what to supply; it "
        "does not produce a checked result until its listed checker is available.",
        "",
        "| Kind | State | Example | Checked by |",
        "| --- | --- | --- | --- |",
    ]
    for entry in entries:
        examples = "<br>".join(str(value).replace("|", "\\|") for value in entry["examples"])
        lines.append(
            "| " + " | ".join(
                (
                    str(entry["kind"]).replace("|", "\\|"),
                    str(entry["state"]).replace("|", "\\|"),
                    examples,
                    str(entry["checked_by"]).replace("|", "\\|"),
                )
            ) + " |"
        )
    lines.extend(
        [
            "",
            "If a question does not fit one of these bounded forms, MathCase declines "
            "with the nearest kind, the missing input or assumption, and an example "
            "that can be checked. Open research questions are evidence-up-to-a-bound "
            "and belong in Explore, not a proof claim.",
            END,
        ]
    )
    return "\n".join(lines) + "\n"


def update(path: Path) -> bool:
    text = path.read_text(encoding="utf-8")
    start = text.index(START)
    end = text.index(END, start) + len(END)
    generated = render().rstrip("\n")
    new_text = text[:start] + generated + text[end:]
    if new_text == text:
        return False
    path.write_text(new_text, encoding="utf-8", newline="\n")
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--readme", type=Path, default=Path("README.md"))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = render()
    text = args.readme.read_text(encoding="utf-8")
    start = text.index(START)
    end = text.index(END, start) + len(END)
    actual = text[start:end]
    if args.check:
        if actual != expected.rstrip("\n"):
            raise SystemExit("README structured door is stale; run scripts/generate_structured_door.py")
        print("PASS_STRUCTURED_DOOR_GENERATED")
        return 0
    update(args.readme)
    print("WROTE_STRUCTURED_DOOR", args.readme)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
