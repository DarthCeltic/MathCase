#!/usr/bin/env python3
"""Check project text for checkout damage and private coordination leaks."""

# needs full history: commit-range scan (run it where the whole history is fetched)

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


TEXT_SUFFIXES = {
    ".bib",
    ".cff",
    ".css",
    ".csv",
    ".go",
    ".htm",
    ".html",
    ".js",
    ".json",
    ".jsonl",
    ".lean",
    ".lock",
    ".md",
    ".mod",
    ".ps1",
    ".psm1",
    ".py",
    ".rst",
    ".sh",
    ".sum",
    ".svg",
    ".tex",
    ".toml",
    ".ts",
    ".tsx",
    ".txt",
    ".xml",
    ".yaml",
    ".yml",
}
TEXT_NAMES = {
    ".editorconfig",
    ".gitattributes",
    ".gitignore",
    "pre-push",
    "dockerfile",
    "license",
    "makefile",
    "notice",
    "readme",
}
MOJIBAKE = re.compile(
    r"(?:\u00c3[\u0080-\u00ff]|\u00c2(?:[\u0080-\u00bf]|\u00b0|\u00b1|\u00b2|\u00b3|\u00b5|\u00b7)|"
    r"\u00e2\u20ac[\u2122\u0153\u017e\u201c\u201d\u2018\u2019\u2013\u2014]|"
    r"\u00ef\u00bb\u00bf|\u00f0\u0178)"
)
ATTRIBUTE_RULE = "* text=auto eol=lf"
PRIVATE_DOCUMENT_NAME = re.compile(
    r"(?i)(?:^|/)(?:agents\.md|[^/]*(?:handoff|owner[-_ ]pickup|chat[-_ ]transcript|conversation[-_ ]log)[^/]*\.md)$"
)
PRIVATE_CONVERSATION_MARKERS = (
    re.compile(r"(?i)<(?:codex_delegation|send_user_message_question_reply|oai-mem-citation|in-app-browser-context)>"),
    re.compile(r"(?im)^\s*(?:#+\s*)?AGENTS\.md instructions\b"),
    re.compile(r"(?im)^\s*(?:#+\s*)?(?:owner|user)\s+(?:asked|instructed|directed|requested)\b"),
)


def inspect_content_boundary(path: str, text: str) -> list[str]:
    """Reject coordination artifacts without inspecting legitimate model prompts."""
    normalized = path.replace("\\", "/")
    if PRIVATE_DOCUMENT_NAME.search(normalized):
        return ["private coordination document path"]
    if any(marker.search(text) for marker in PRIVATE_CONVERSATION_MARKERS):
        return ["private conversation or agent instruction marker"]
    return []


def inspect_text_bytes(
    path: str,
    content: bytes,
    *,
    preserve_line_endings: bool = False,
) -> list[str]:
    """Return hygiene defects for one source-like file, without changing it."""
    errors: list[str] = []
    try:
        text = content.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        return [f"invalid UTF-8 at byte {exc.start}"]

    if b"\r" in content and not preserve_line_endings:
        errors.append("working-tree line endings must be LF (see .gitattributes)")
    if b"\0" in content:
        errors.append("NUL byte present in text file")
    if content.startswith(b"\xef\xbb\xbf") and Path(path).suffix.lower() != ".csv":
        errors.append("UTF-8 BOM is not allowed for source/config/document files")
    if "\ufffd" in text:
        errors.append("literal replacement character indicates lost text")
    match = MOJIBAKE.search(text)
    if match:
        errors.append(f"likely mojibake sequence {match.group(0)!r}")
    errors.extend(inspect_content_boundary(path, text))
    return errors


def _repo_root() -> Path:
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    return Path(result.stdout.strip()).resolve()


def _project_text_paths(root: Path) -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    paths: list[Path] = []
    for raw in result.stdout.split(b"\0"):
        if not raw:
            continue
        relative = os.fsdecode(raw)
        candidate = root / relative
        if candidate.suffix.lower() in TEXT_SUFFIXES or candidate.name.lower() in TEXT_NAMES:
            paths.append(candidate)
    return paths


def _git_text_attributes(root: Path, paths: list[Path]) -> dict[str, str]:
    """Read each path's effective Git text attribute without shell expansion."""
    relative_paths = [path.relative_to(root).as_posix() for path in paths]
    if not relative_paths:
        return {}
    payload = b"\0".join(os.fsencode(path) for path in relative_paths) + b"\0"
    result = subprocess.run(
        ["git", "check-attr", "-z", "text", "--stdin"],
        cwd=root,
        input=payload,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    fields = result.stdout.split(b"\0")
    if fields and fields[-1] == b"":
        fields.pop()
    if len(fields) % 3:
        raise ValueError("Git returned a malformed text-attribute response")
    attributes: dict[str, str] = {}
    for index in range(0, len(fields), 3):
        path, attribute, value = fields[index : index + 3]
        if attribute == b"text":
            attributes[os.fsdecode(path)] = os.fsdecode(value)
    return attributes


def _is_project_text_path(path: bytes) -> bool:
    name = path.rsplit(b"/", 1)[-1].lower()
    suffix = b"." + name.rsplit(b".", 1)[-1] if b"." in name else b""
    return suffix.decode("ascii", errors="ignore") in TEXT_SUFFIXES or name.decode("ascii", errors="ignore") in TEXT_NAMES


def check_git_revision(root: Path, revision: str) -> list[str]:
    """Check every source-like blob at one commit using that commit's attributes."""
    if not re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", revision):
        return ["revision must be a full Git object ID"]
    entries = subprocess.run(
        ["git", "ls-tree", "-r", "-z", "--full-tree", revision],
        cwd=root,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ).stdout.split(b"\0")
    text_entries: list[tuple[str, bytes, bytes]] = []
    attributes_blob: bytes | None = None
    for entry in entries:
        if not entry:
            continue
        metadata, separator, path = entry.partition(b"\t")
        fields = metadata.split()
        if not separator or len(fields) != 3 or fields[1] != b"blob" or fields[0] not in (b"100644", b"100755"):
            continue
        relative = os.fsdecode(path)
        if relative == ".gitattributes":
            attributes_blob = fields[2]
        if _is_project_text_path(path):
            text_entries.append((relative, fields[2], path))
    if attributes_blob is None:
        return [".gitattributes is missing from the committed tree"]

    with tempfile.TemporaryDirectory(prefix="mathcase-text-index-") as directory:
        environment = os.environ.copy()
        environment["GIT_INDEX_FILE"] = str(Path(directory) / "index")
        subprocess.run(["git", "read-tree", revision], cwd=root, env=environment, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        paths = [path for _, _, path in text_entries]
        if paths:
            attribute_result = subprocess.run(
                ["git", "check-attr", "-z", "--cached", "--stdin", "text"],
                cwd=root,
                env=environment,
                input=b"\0".join(paths) + b"\0",
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            fields = attribute_result.stdout.split(b"\0")
            if fields and fields[-1] == b"":
                fields.pop()
            if len(fields) % 3:
                raise ValueError("Git returned a malformed committed text-attribute response")
            text_attributes = {
                os.fsdecode(fields[index]): os.fsdecode(fields[index + 2])
                for index in range(0, len(fields), 3)
                if fields[index + 1] == b"text"
            }
        else:
            text_attributes = {}

    blob_ids = list(dict.fromkeys(oid for _, oid, _ in text_entries))
    if attributes_blob not in blob_ids:
        blob_ids.append(attributes_blob)
    batch = subprocess.run(
        ["git", "cat-file", "--batch"],
        cwd=root,
        input=b"".join(oid + b"\n" for oid in blob_ids),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ).stdout
    stream = memoryview(batch)
    offset = 0
    contents: dict[bytes, bytes] = {}
    for expected_oid in blob_ids:
        header_end = batch.find(b"\n", offset)
        if header_end < 0:
            raise ValueError("Git returned a truncated committed-blob header")
        header = batch[offset:header_end].split()
        if len(header) != 3 or header[0] != expected_oid or header[1] != b"blob":
            raise ValueError("Git returned an unexpected committed-blob identity")
        try:
            size = int(header[2])
        except ValueError as exc:
            raise ValueError("Git returned an invalid committed-blob size") from exc
        content_start = header_end + 1
        content_end = content_start + size
        if content_end >= len(stream) or stream[content_end] != 10:
            raise ValueError("Git returned a truncated committed blob")
        contents[expected_oid] = bytes(stream[content_start:content_end])
        offset = content_end + 1

    try:
        rules = contents[attributes_blob].decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        return [f".gitattributes is not UTF-8 at byte {exc.start}"]
    if ATTRIBUTE_RULE not in rules.splitlines():
        return [f".gitattributes must contain `{ATTRIBUTE_RULE}`"]

    errors: list[str] = []
    for relative, oid, _ in text_entries:
        for defect in inspect_text_bytes(
            relative,
            contents[oid],
            preserve_line_endings=text_attributes.get(relative) == "unset",
        ):
            errors.append(f"{relative}: {defect}")
    return errors


def check_git_range(root: Path, base: str, head: str) -> list[str]:
    """Check every commit in a fast-forward range, including superseded blobs."""
    if not re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", base) or not re.fullmatch(
        r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", head
    ):
        return ["range endpoints must be full Git object IDs"]
    ancestor = subprocess.run(
        ["git", "merge-base", "--is-ancestor", base, head],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if ancestor.returncode != 0:
        return ["range base is not an ancestor of the pushed commit"]
    commits = subprocess.run(
        ["git", "rev-list", "--reverse", "--topo-order", f"{base}..{head}"],
        cwd=root,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ).stdout.splitlines()
    errors: list[str] = []
    for commit in commits:
        try:
            errors.extend(f"{commit}: {error}" for error in check_git_revision(root, commit))
        except (OSError, subprocess.CalledProcessError, ValueError) as exc:
            errors.append(f"{commit}: committed text check failed: {exc}")
            break
    return errors


def check_repository(root: Path | None = None) -> list[str]:
    root = (root or _repo_root()).resolve()
    attributes = root / ".gitattributes"
    if not attributes.is_file():
        return [".gitattributes is missing; repository checkout line endings are unspecified"]
    try:
        rules = attributes.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f".gitattributes cannot be read as UTF-8: {exc}"]
    if ATTRIBUTE_RULE not in rules.splitlines():
        return [f".gitattributes must contain `{ATTRIBUTE_RULE}`"]

    errors: list[str] = []
    paths = _project_text_paths(root)
    try:
        text_attributes = _git_text_attributes(root, paths)
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        return [f"Git text attributes cannot be checked: {exc}"]
    for path in paths:
        try:
            if path.is_symlink() or not path.is_file():
                continue
            content = path.read_bytes()
        except OSError as exc:
            errors.append(f"{path.relative_to(root).as_posix()}: cannot read: {exc}")
            continue
        relative = path.relative_to(root).as_posix()
        for defect in inspect_text_bytes(
            relative,
            content,
            preserve_line_endings=text_attributes.get(relative) == "unset",
        ):
            errors.append(f"{relative}: {defect}")
    return errors


def main() -> int:
    root = _repo_root()
    if len(sys.argv) == 4 and sys.argv[1] == "--range":
        base, head = sys.argv[2:]
        try:
            errors = check_git_range(root, base, head)
        except (OSError, subprocess.CalledProcessError, ValueError) as exc:
            print(f"committed text-hygiene gate could not run: {exc}", file=sys.stderr)
            return 2
        if errors:
            print(f"committed text-hygiene gate FAILED ({len(errors)} issue(s)):")
            for error in errors:
                print(f"- {error}")
            return 1
        print(f"committed text-hygiene gate PASSED: all commits in {base[:12]}..{head[:12]} are clean.")
        return 0
    if len(sys.argv) == 3 and sys.argv[1] == "--revision":
        try:
            errors = check_git_revision(root, sys.argv[2])
        except (OSError, subprocess.CalledProcessError, ValueError) as exc:
            print(f"committed text-hygiene gate could not run: {exc}", file=sys.stderr)
            return 2
        if errors:
            print(f"committed text-hygiene gate FAILED ({len(errors)} issue(s)):")
            for error in errors:
                print(f"- {error}")
            return 1
        print(f"committed text-hygiene gate PASSED at {sys.argv[2][:12]}.")
        return 0
    try:
        errors = check_repository()
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"text-hygiene gate could not run: {exc}", file=sys.stderr)
        return 2
    if errors:
        print(f"text-hygiene gate FAILED ({len(errors)} issue(s)):")
        for error in errors:
            print(f"- {error}")
        return 1
    print("text-hygiene gate PASSED: LF checkout, strict UTF-8, no known mojibake.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
