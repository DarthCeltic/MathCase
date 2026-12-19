"""Derive each M3 replay's import and active file-level open context from its pinned source item."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath
import re
from typing import Any


class M3ReplayImportError(ValueError):
    """Raised when a replay cannot be bound to one exact Mathlib module."""


IMPORT_LINE = re.compile(
    r"^\s*(?:(?:public|private|protected|meta|noncomputable)\s+)*import\s+(.+?)\s*$"
)
MODULE_COMPONENT = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_']*$")
SOURCE_CONTEXT_BEGIN = "-- MATHCASE_DERIVED_SOURCE_OPEN_CONTEXT_BEGIN"
SOURCE_CONTEXT_END = "-- MATHCASE_DERIVED_SOURCE_OPEN_CONTEXT_END"
METRICS_COMMAND = "#mathcase_expr_metrics"
METRICS_SUPPORT_IMPORT = "Lean"
METRICS_COMMAND_LINE = re.compile(r"^\s*#mathcase_expr_metrics(?:\s|$)")
OPEN_COMMAND = re.compile(r"^\s*open(?:\s+|$)")
LOCAL_OPEN_MODIFIER = re.compile(r"\s+in\s*$")
SCOPE_START = re.compile(r"^\s*(namespace|section)(?:\s+([A-Za-z0-9_'.]+))?\s*$")
SCOPE_END = re.compile(r"^\s*end(?:\s+([A-Za-z0-9_'.]+))?\s*$")


@dataclass(frozen=True)
class ReplayImportRewrite:
    source_path: str
    source_module: str
    discarded_template_imports: tuple[str, ...]
    emitted_imports: tuple[str, ...]
    source_statement_sha256: str | None = None
    source_declaration_line: int | None = None
    source_open_commands: tuple[str, ...] = ()


def _remove_lean_comments(line: str, block_depth: int) -> tuple[str, int]:
    """Mask Lean comments while preserving ordinary command text on the line."""
    visible: list[str] = []
    index = 0
    in_string = False
    escaped = False
    while index < len(line):
        if block_depth:
            if line.startswith("/-", index):
                block_depth += 1
                index += 2
            elif line.startswith("-/", index):
                block_depth -= 1
                index += 2
            else:
                index += 1
            continue
        char = line[index]
        if in_string:
            visible.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            index += 1
            continue
        if line.startswith("--", index):
            break
        if line.startswith("/-", index):
            block_depth = 1
            index += 2
            continue
        if char == '"':
            in_string = True
        visible.append(char)
        index += 1
    return "".join(visible), block_depth


def source_open_context(source_text: str, source_statement: str) -> tuple[int, tuple[str, ...]]:
    """Return active source-level `open` commands immediately before a declaration.

    Imports load declarations, but Lean file-local `open` and `open scoped` commands
    are not exported by the imported module. Replays of extracted proof bodies must
    restore the persistent commands active at the exact source declaration. A local
    `open ... in` modifier belongs to one command and is never carried forward.
    """
    if not isinstance(source_statement, str) or not source_statement.strip():
        raise M3ReplayImportError("candidate source record is missing source_statement")
    normalized = source_text.replace("\r\n", "\n").replace("\r", "\n")
    position = normalized.find(source_statement)
    if position < 0 or normalized.find(source_statement, position + 1) >= 0:
        raise M3ReplayImportError("source_statement must occur exactly once in the pinned source file")
    declaration_line = normalized.count("\n", 0, position) + 1
    lines = normalized.splitlines()
    active_scopes: list[tuple[str, str]] = []
    opens: list[tuple[tuple[tuple[str, str], ...], str]] = []
    block_depth = 0
    for raw_line in lines[: declaration_line - 1]:
        visible, block_depth = _remove_lean_comments(raw_line, block_depth)
        command = visible.strip()
        if not command:
            continue
        scope_start = SCOPE_START.match(command)
        if scope_start:
            active_scopes.append((scope_start.group(1), scope_start.group(2) or ""))
            continue
        scope_end = SCOPE_END.match(command)
        if scope_end:
            requested = scope_end.group(1)
            if not active_scopes:
                continue
            if requested is None:
                active_scopes.pop()
                continue
            matching_index = next(
                (
                    index
                    for index in range(len(active_scopes) - 1, -1, -1)
                    if active_scopes[index][1] == requested
                    or active_scopes[index][1].split(".")[-1] == requested
                ),
                None,
            )
            if matching_index is not None:
                del active_scopes[matching_index:]
            continue
        if OPEN_COMMAND.match(visible):
            # `open ... in` scopes only the following command. Treating it as
            # persistent file context leaks that local scope into later replays.
            if not LOCAL_OPEN_MODIFIER.search(command):
                opens.append((tuple(active_scopes), command))

    current = tuple(active_scopes)
    commands = tuple(
        command
        for scope, command in opens
        if len(scope) <= len(current) and current[: len(scope)] == scope
    )
    return declaration_line, commands


def source_module_from_record(source_record: dict[str, Any]) -> str:
    """Map an exact source record path such as Mathlib/Data/Option/Basic.lean to its module."""
    source_path = source_record.get("source_path")
    if not isinstance(source_path, str) or not source_path:
        raise M3ReplayImportError("candidate source record is missing source_path")
    normalized = source_path.replace("\\", "/")
    path = PurePosixPath(normalized)
    if path.is_absolute() or path.suffix != ".lean" or path.parts[0] != "Mathlib":
        raise M3ReplayImportError(f"candidate source_path is not a relative Mathlib .lean file: {source_path!r}")
    if any(part in {"", ".", ".."} for part in path.parts):
        raise M3ReplayImportError(f"candidate source_path contains an unsafe path component: {source_path!r}")
    components = (*path.parts[:-1], path.stem)
    if not components or any(not MODULE_COMPONENT.fullmatch(part) for part in components):
        raise M3ReplayImportError(f"candidate source_path cannot form a Lean module name: {source_path!r}")
    module = ".".join(components)
    recorded_module = source_record.get("source_module")
    if recorded_module is not None and recorded_module != module:
        raise M3ReplayImportError(
            f"candidate source_module {recorded_module!r} disagrees with source_path module {module!r}"
        )
    return module


def import_modules(replay_source: str) -> list[str]:
    """Return module names from top-level Lean import lines in source order."""
    modules: list[str] = []
    for line in replay_source.replace("\r\n", "\n").splitlines():
        match = IMPORT_LINE.match(line)
        if match:
            modules.extend(match.group(1).split())
    return modules


def has_metrics_command(replay_source: str) -> bool:
    """Recognize the metrics command outside Lean line and block comments."""
    block_depth = 0
    for raw_line in replay_source.replace("\r\n", "\n").splitlines():
        visible, block_depth = _remove_lean_comments(raw_line, block_depth)
        if METRICS_COMMAND_LINE.match(visible):
            return True
    return False


def rewrite_replay_imports(
    source_record: dict[str, Any], replay_source: str, *, source_file_text: str | None = None
) -> tuple[str, ReplayImportRewrite]:
    """Emit the candidate's exact source module, derived tooling imports, and active opens.

    Template imports are always discarded. The expression-metrics command has one
    explicit toolchain dependency (`Lean`), derived from that command in this replay,
    so the dependency cannot leak from another candidate's template.
    """
    source_module = source_module_from_record(source_record)
    support_imports = [METRICS_SUPPORT_IMPORT] if has_metrics_command(replay_source) else []
    lines = replay_source.replace("\r\n", "\n").splitlines()
    discarded: list[str] = []
    body: list[str] = []
    in_source_context = False
    source_context_seen = False
    for line in lines:
        if line.strip() == SOURCE_CONTEXT_BEGIN:
            if in_source_context or source_context_seen:
                raise M3ReplayImportError("template has a duplicate or nested source-context block")
            in_source_context = True
            source_context_seen = True
            continue
        if line.strip() == SOURCE_CONTEXT_END:
            if not in_source_context:
                raise M3ReplayImportError("template has an unmatched source-context end marker")
            in_source_context = False
            continue
        if in_source_context:
            continue
        match = IMPORT_LINE.match(line)
        if match:
            discarded.extend(match.group(1).split())
        else:
            body.append(line)
    if in_source_context:
        raise M3ReplayImportError("template has an unterminated source-context block")

    statement_sha256: str | None = None
    declaration_line: int | None = None
    open_commands: tuple[str, ...] = ()
    if source_file_text is not None:
        source_statement = source_record.get("source_statement")
        if not isinstance(source_statement, str):
            raise M3ReplayImportError("candidate source record is missing source_statement")
        declaration_line, open_commands = source_open_context(source_file_text, source_statement)
        import hashlib

        statement_sha256 = hashlib.sha256(source_statement.encode("utf-8")).hexdigest()

    rendered_body = "\n".join(body).lstrip("\n")
    expected = [source_module, *support_imports]
    rendered = "".join(f"import {module}\n" for module in expected)
    if open_commands:
        rendered += "\n" + SOURCE_CONTEXT_BEGIN + "\n"
        rendered += "\n".join(open_commands) + "\n"
        rendered += SOURCE_CONTEXT_END + "\n"
    if rendered_body:
        rendered += f"\n{rendered_body}\n"
    actual = import_modules(rendered)
    if actual != expected:
        raise M3ReplayImportError(
            f"generated replay imports {actual!r}, expected source plus derived tooling imports {expected!r}"
        )
    return rendered, ReplayImportRewrite(
        source_path=source_record["source_path"],
        source_module=source_module,
        discarded_template_imports=tuple(discarded),
        emitted_imports=tuple(actual),
        source_statement_sha256=statement_sha256,
        source_declaration_line=declaration_line,
        source_open_commands=open_commands,
    )


def audit_replay_imports(source_record: dict[str, Any], replay_source: str) -> dict[str, Any]:
    """Check source and replay-derived tooling imports against the pinned item."""
    expected = source_module_from_record(source_record)
    expected_imports = [expected]
    if has_metrics_command(replay_source):
        expected_imports.append(METRICS_SUPPORT_IMPORT)
    observed = import_modules(replay_source)
    return {
        "status": "PASS" if observed == expected_imports else "REFUSED_IMPORT_MISMATCH",
        "source_path": source_record["source_path"],
        "expected_source_module": expected,
        "expected_imports": expected_imports,
        "observed_imports": observed,
        "import_count": len(observed),
    }
