"""Render the structured-check inventory from the engine coverage map.

The README carries a small visitor-facing summary. The complete inventory is
kept in ``docs/structured-door.md``. Both are generated from the same map so
the short page cannot quietly drift from the machine-readable coverage data.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mathcase.connect import coverage


START = "<!-- GENERATED-STRUCTURED-DOOR:START -->"
END = "<!-- GENERATED-STRUCTURED-DOOR:END -->"
README_KINDS = (
    "exact arithmetic",
    "polynomial roots",
    "symbolic polynomial calculus",
    "rational matrix sums and products",
    "descriptive statistics",
    "geometry basics",
)


def _cell(value: object) -> str:
    return str(value).replace("|", "\\|")


def _display_state(value: object) -> str:
    return {
        "answers": "ask in plain words",
        "checked_structured_not_plain": "ask in a set form",
        "recognised_not_yet_checkable": "needs more input",
        "not_yet": "not yet",
    }.get(str(value), str(value))


def _table(entries: list[dict]) -> list[str]:
    lines = ["| Kind | How to ask | Example | Checked by |", "| --- | --- | --- | --- |"]
    for entry in entries:
        examples = "<br>".join(_cell(value) for value in entry["examples"])
        lines.append(
            "| "
            + " | ".join(
                (
                    _cell(entry["kind"]),
                    _cell(_display_state(entry["state"])),
                    examples,
                    _cell(entry["checked_by"]),
                )
            )
            + " |"
        )
    return lines


def _entries() -> list[dict]:
    return coverage.get_map()["data"]["entries"]


def _state_counts() -> dict[str, int]:
    """Return the engine-owned counts used by both visitor-facing inventories."""
    data = coverage.get_map()["data"]
    counts = data.get("state_counts")
    if not isinstance(counts, dict):
        raise RuntimeError("coverage map is missing engine-owned state_counts")
    expected = {"answers", "checked_structured_not_plain", "recognised_not_yet_checkable", "not_yet"}
    if set(counts) != expected or sum(counts.values()) != len(data["entries"]):
        raise RuntimeError("coverage map state_counts do not cover every entry")
    return {str(key): int(value) for key, value in counts.items()}


def _state_summary() -> str:
    counts = _state_counts()
    return (
        "Coverage states (from `mathcase_get_coverage`): "
        f"answers in plain words: {counts['answers']}; "
        f"checked in set form: {counts['checked_structured_not_plain']}; "
        f"recognised, not yet checkable: {counts['recognised_not_yet_checkable']}; "
        f"not yet: {counts['not_yet']}."
    )


def _entry_by_kind(entries: list[dict]) -> dict[str, dict]:
    return {str(entry["kind"]): entry for entry in entries}


def _tail() -> list[str]:
    return [
        "",
        "If a question does not fit one of these forms, MathCase says so, names "
        "the nearest kind and what is missing, and gives an example it can check. "
        "It does not answer open research questions.",
    ]


def render() -> str:
    """Return the generated six-row README block."""
    all_entries = _entries()
    entries = _entry_by_kind(all_entries)
    missing = [kind for kind in README_KINDS if kind not in entries]
    if missing:
        raise RuntimeError(f"README summary kinds missing from coverage map: {missing}")
    selected = [entries[kind] for kind in README_KINDS]
    lines = [
        START,
        "## The structured door",
        "",
        f"{len(selected)} of the {len(all_entries)} kinds, as examples. \"Ask in plain "
        "words\" rows go through `mathcase_plain_question`. \"Ask in a set form\" "
        "rows go through `mathcase_check_math` with a `kind`, a `problem` and an "
        "`answer`. Every kind is in [the full list](docs/structured-door.md).",
        "",
        _state_summary(),
        "",
        *_table(selected),
        "",
        *_tail(),
        END,
    ]
    return "\n".join(lines) + "\n"


def render_docs() -> str:
    """Return the generated complete inventory block."""
    lines = [
        START,
        "## The structured door: complete inventory",
        "",
        "This table comes from the coverage map "
        "(`mathcase.connect.coverage.get_map()`), with one row for each kind. "
        "\"Needs more input\" means MathCase recognises the question but needs "
        "a set form or more detail. \"Not yet\" means it declines.",
        "",
        _state_summary(),
        "",
        *_table(_entries()),
        *_tail(),
        END,
    ]
    return "\n".join(lines) + "\n"


def _replace_block(text: str, generated: str) -> str:
    start = text.index(START)
    end = text.index(END, start) + len(END)
    return text[:start] + generated.rstrip("\n") + text[end:]


def _bundle_tool_count(root: Path) -> int:
    manifest = root / "deploy" / "mcp-bundle" / "manifest.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    return len(data["tools"])


def _replace_bundle_count(text: str, count: int) -> str:
    pattern = r"(\| Downloadable MCP bundle \| )\d+( \|)"
    updated, replacements = re.subn(pattern, rf"\g<1>{count}\g<2>", text, count=1)
    if replacements != 1:
        raise ValueError("README does not contain one Downloadable MCP bundle row")
    return updated


def update(readme: Path, docs: Path) -> bool:
    root = Path(__file__).resolve().parents[1]
    readme_text = readme.read_text(encoding="utf-8")
    docs_text = docs.read_text(encoding="utf-8") if docs.exists() else ""
    new_readme = _replace_bundle_count(_replace_block(readme_text, render()), _bundle_tool_count(root))
    new_docs = _replace_block(docs_text, render_docs()) if docs.exists() else "# Structured door\n\n" + render_docs()
    changed = new_readme != readme_text or new_docs != docs_text
    if new_readme != readme_text:
        readme.write_text(new_readme, encoding="utf-8", newline="\n")
    if new_docs != docs_text:
        docs.parent.mkdir(parents=True, exist_ok=True)
        docs.write_text(new_docs, encoding="utf-8", newline="\n")
    return changed


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--readme", type=Path, default=Path("README.md"))
    parser.add_argument("--docs", type=Path, default=Path("docs/structured-door.md"))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    readme_text = args.readme.read_text(encoding="utf-8")
    docs_text = args.docs.read_text(encoding="utf-8") if args.docs.exists() else ""
    expected_readme = _replace_bundle_count(_replace_block(readme_text, render()), _bundle_tool_count(root))
    expected_docs = _replace_block(docs_text, render_docs()) if docs_text else "# Structured door\n\n" + render_docs()
    if args.check:
        if readme_text != expected_readme:
            raise SystemExit("README structured door or bundle count is stale; run scripts/generate_structured_door.py")
        if docs_text != expected_docs:
            raise SystemExit("docs/structured-door.md is stale; run scripts/generate_structured_door.py")
        print("PASS_STRUCTURED_DOOR_GENERATED")
        return 0
    update(args.readme, args.docs)
    print("WROTE_STRUCTURED_DOOR", args.readme, args.docs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
