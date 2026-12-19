#!/usr/bin/env python3
"""Build, verify, and search an integrity-pinned local Git corpus snapshot.

The tool reads only Git metadata and tracked file bytes. It never executes
corpus content. The manifest and JSONL inventory are unsigned local integrity
records; they are not proof certificates or independently accepted evidence.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
from typing import Any, Iterable, Iterator
from urllib.parse import quote


SCHEMA = "mathcase.openai-math-corpus.v1"
INDEX_NAME = "corpus_index.jsonl"
DATABASE_NAME = "corpus_search.sqlite3"
MANIFEST_NAME = "corpus_manifest.json"
MANIFEST_HASH_NAME = "corpus_manifest.sha256"
REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)

TEXT_EXTENSIONS = {
    ".adoc", ".bib", ".c", ".cc", ".cfg", ".csv", ".css", ".cxx", ".go",
    ".h", ".hh", ".hpp", ".htm", ".html", ".ipynb", ".java", ".js", ".mod", ".sum",
    ".json", ".json5", ".jsonl", ".lean", ".log", ".lua", ".md", ".mjs",
    ".org", ".ps1", ".py", ".r", ".rst", ".rs", ".scala", ".sh", ".sql",
    ".sty", ".tex", ".toml", ".ts", ".tsx", ".txt", ".vue", ".xml",
    ".yaml", ".yml", ".zsh",
}
BINARY_EXTENSIONS = {
    ".7z", ".a", ".bmp", ".bz2", ".class", ".dll", ".doc", ".docx", ".eot",
    ".exe", ".gif", ".gz", ".ico", ".jpeg", ".jpg", ".m4a", ".m4v", ".mp3",
    ".mp4", ".o", ".onnx", ".otf", ".pdf", ".pickle", ".pkl", ".png", ".ppt",
    ".pptx", ".pt", ".pth", ".sqlite", ".sqlite3", ".so", ".tar", ".tif", ".tiff",
    ".ttf", ".wav", ".webp", ".woff", ".woff2", ".xls", ".xlsx", ".xz", ".zip",
}
POLICY_EXCLUDED_TEXT_EXTENSIONS = {".cls", ".sty"}
TEXT_FILENAMES = {
    ".dockerignore", ".editorconfig", ".gitattributes", ".gitignore", ".gitmodules",
    ".mailmap", "authors", "changelog", "copying", "dockerfile", "gnumakefile",
    "justfile", "license", "makefile", "notice", "readme", "lean-toolchain",
}
WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}
DEFAULT_MAX_TEXT_FILE_BYTES = 64 * 1024 * 1024
READ_CHUNK_BYTES = 1024 * 1024


class CorpusError(RuntimeError):
    """An integrity, source, or output-contract failure."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _run_git(repo: Path, *args: str) -> bytes:
    env = os.environ.copy()
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    try:
        result = subprocess.run(
            ["git", "-C", str(repo), *args],
            check=True,
            capture_output=True,
            env=env,
        )
    except FileNotFoundError as exc:
        raise CorpusError("git executable is unavailable") from exc
    except subprocess.CalledProcessError as exc:
        message = exc.stderr.decode("utf-8", errors="replace").strip()
        raise CorpusError(f"git {' '.join(args)} failed: {message}") from exc
    return result.stdout


def _assert_no_reparse_components(path: Path, *, require_exists: bool) -> None:
    """Reject symlinks/junctions along a path, without following them first."""
    absolute = Path(os.path.abspath(path))
    current = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError as exc:
            if require_exists:
                raise CorpusError(f"required path does not exist: {current}") from exc
            continue
        except OSError as exc:
            if require_exists:
                raise CorpusError(f"cannot inspect path {current}: {exc}") from exc
            continue
        if current.is_symlink() or bool(getattr(info, "st_file_attributes", 0) & REPARSE_POINT):
            raise CorpusError(f"reparse point or symlink is not allowed: {current}")


def _canonical_repo(source: str | os.PathLike[str]) -> Path:
    supplied = Path(source)
    _assert_no_reparse_components(supplied, require_exists=True)
    try:
        root = supplied.resolve(strict=True)
    except OSError as exc:
        raise CorpusError(f"source path cannot be resolved: {supplied}") from exc
    if not root.is_dir():
        raise CorpusError(f"source is not a directory: {root}")
    top = _run_git(root, "rev-parse", "--show-toplevel").decode("utf-8").strip()
    try:
        git_root = Path(top).resolve(strict=True)
    except OSError as exc:
        raise CorpusError("git reported an unavailable worktree root") from exc
    if os.path.normcase(str(git_root)) != os.path.normcase(str(root)):
        raise CorpusError(f"source must be the repository root; git root is {git_root}")
    return root


def _is_within(path: Path, root: Path) -> bool:
    try:
        return os.path.normcase(os.path.commonpath((str(path), str(root)))) == os.path.normcase(str(root))
    except ValueError:
        return False


def _resolve_output_dir(output: str | os.PathLike[str], source_root: Path, *, must_exist: bool) -> Path:
    candidate = Path(os.path.abspath(output))
    if _is_within(candidate, source_root):
        raise CorpusError("corpus outputs must be outside the source tree")
    if must_exist:
        _assert_no_reparse_components(candidate, require_exists=True)
        try:
            result = candidate.resolve(strict=True)
        except OSError as exc:
            raise CorpusError(f"output directory cannot be resolved: {candidate}") from exc
        if not result.is_dir():
            raise CorpusError(f"output is not a directory: {result}")
        if _is_within(result, source_root):
            raise CorpusError("corpus outputs must be outside the source tree")
        return result

    _assert_no_reparse_components(candidate, require_exists=False)
    if candidate.exists() or candidate.is_symlink():
        raise CorpusError(f"refusing to overwrite existing output path: {candidate}")
    parent = candidate.parent
    _assert_no_reparse_components(parent, require_exists=False)
    parent.mkdir(parents=True, exist_ok=True)
    _assert_no_reparse_components(parent, require_exists=True)
    resolved_parent = parent.resolve(strict=True)
    result = resolved_parent / candidate.name
    if _is_within(result, source_root):
        raise CorpusError("corpus outputs must be outside the source tree")
    if result.exists():
        raise CorpusError(f"refusing to overwrite existing output path: {result}")
    return result


def _validate_git_path(raw_path: bytes, seen_casefold: set[str]) -> str:
    try:
        path = raw_path.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise CorpusError("tracked path is not valid UTF-8; refusing non-portable inventory") from exc
    if not path or path.startswith("/") or "\\" in path or ":" in path:
        raise CorpusError(f"unsafe or non-portable tracked path: {path!r}")
    if any(ord(char) < 32 or ord(char) == 127 for char in path):
        raise CorpusError(f"control character in tracked path: {path!r}")
    pure = PurePosixPath(path)
    if pure.is_absolute() or pure.as_posix() != path or any(part in ("", ".", "..") for part in pure.parts):
        raise CorpusError(f"path traversal or invalid segment in tracked path: {path!r}")
    for part in pure.parts:
        if part.endswith((".", " ")):
            raise CorpusError(f"Windows-ambiguous tracked path segment: {part!r}")
        if part.split(".", 1)[0].upper() in WINDOWS_RESERVED_NAMES:
            raise CorpusError(f"Windows-reserved tracked path segment: {part!r}")
    collision_key = path.casefold()
    if collision_key in seen_casefold:
        raise CorpusError(f"case-insensitive path collision in tracked tree: {path!r}")
    seen_casefold.add(collision_key)
    return path


def _git_tree(repo: Path, commit: str) -> tuple[str, list[dict[str, Any]]]:
    object_format = _run_git(repo, "rev-parse", "--show-object-format").decode("ascii").strip()
    if object_format not in hashlib.algorithms_available:
        raise CorpusError(f"unsupported Git object hash algorithm: {object_format}")
    tree_bytes = _run_git(repo, "ls-tree", "--full-tree", "-r", "-z", "-l", commit)
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in tree_bytes.split(b"\0"):
        if not entry:
            continue
        try:
            header, raw_path = entry.split(b"\t", 1)
            mode_b, type_b, oid_b, size_b = header.split(b" ", 3)
        except ValueError as exc:
            raise CorpusError("git returned a malformed tree entry") from exc
        mode = mode_b.decode("ascii")
        object_type = type_b.decode("ascii")
        oid = oid_b.decode("ascii")
        if mode == "160000" or object_type == "commit":
            raise CorpusError(f"gitlink/submodule is not a regular corpus file: {raw_path!r}")
        if mode == "120000":
            raise CorpusError(f"symlink is not allowed in the corpus tree: {raw_path!r}")
        if mode not in ("100644", "100755") or object_type != "blob":
            raise CorpusError(f"non-regular tracked entry is not allowed: mode={mode} type={object_type}")
        try:
            size = int(size_b)
        except ValueError as exc:
            raise CorpusError(f"git did not report a blob size for {raw_path!r}") from exc
        path = _validate_git_path(raw_path, seen)
        records.append({"path": path, "git_mode": mode, "blob_oid": oid, "git_size": size})
    records.sort(key=lambda row: row["path"].encode("utf-8"))
    if not records:
        raise CorpusError("the expected commit has no tracked regular files")
    return object_format, records


def _git_commit(repo: Path, expected_commit: str | None = None) -> str:
    head = _run_git(repo, "rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip().lower()
    if expected_commit is None:
        return head
    expected = expected_commit.strip().lower()
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", expected):
        raise CorpusError("expected commit must be a full 40- or 64-character hexadecimal object id")
    resolved = _run_git(repo, "rev-parse", "--verify", f"{expected}^{{commit}}").decode("ascii").strip().lower()
    if resolved != expected:
        raise CorpusError("expected commit does not resolve to the same full object id")
    if head != expected:
        raise CorpusError(f"source HEAD mismatch: expected {expected}, found {head}")
    return head


def _safe_tracked_file(root: Path, git_path: str) -> Path:
    relative = PurePosixPath(git_path)
    path = root.joinpath(*relative.parts)
    _assert_no_reparse_components(path, require_exists=True)
    try:
        resolved = path.resolve(strict=True)
    except OSError as exc:
        raise CorpusError(f"tracked file is missing or inaccessible: {git_path}") from exc
    if not _is_within(resolved, root):
        raise CorpusError(f"tracked path escapes source root: {git_path}")
    if not resolved.is_file():
        raise CorpusError(f"tracked entry is not a regular file: {git_path}")
    return resolved


def _hash_file(
    root: Path,
    record: dict[str, Any],
    object_format: str,
    *,
    capture_text: bool,
) -> tuple[str, str, int, bytes | None]:
    path = _safe_tracked_file(root, str(record["path"]))
    try:
        before = path.stat()
        if before.st_size != int(record["git_size"]):
            raise CorpusError(f"tracked file size differs from Git tree: {record['path']}")
        git_hash = hashlib.new(object_format)
        git_hash.update(f"blob {before.st_size}\0".encode("ascii"))
        sha256 = hashlib.sha256()
        captured = bytearray() if capture_text else None
        with path.open("rb") as stream:
            while True:
                chunk = stream.read(READ_CHUNK_BYTES)
                if not chunk:
                    break
                git_hash.update(chunk)
                sha256.update(chunk)
                if captured is not None:
                    captured.extend(chunk)
        after = path.stat()
    except OSError as exc:
        raise CorpusError(f"cannot read tracked file {record['path']}: {exc}") from exc
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise CorpusError(f"tracked file changed while being inventoried: {record['path']}")
    actual_oid = git_hash.hexdigest()
    if actual_oid != record["blob_oid"]:
        raise CorpusError(f"Git blob hash mismatch for tracked file: {record['path']}")
    return actual_oid, sha256.hexdigest(), before.st_size, bytes(captured) if captured is not None else None


def _classify_file(path: str) -> tuple[str, bool]:
    filename = PurePosixPath(path).name.lower()
    extension = PurePosixPath(path).suffix.lower()
    if filename in TEXT_FILENAMES or extension in TEXT_EXTENSIONS:
        return "text_candidate", True
    if extension in BINARY_EXTENSIONS:
        return "binary_unparsed", False
    return "other_unindexed", False


def _source_id(relative_path: str) -> str:
    digest = hashlib.sha256(relative_path.encode("utf-8")).hexdigest()[:24]
    return f"openai-math-{digest}"


def _decode_indexable_text(data: bytes, path: str) -> str:
    try:
        text = data.decode("utf-8-sig", errors="strict")
    except UnicodeDecodeError as exc:
        raise CorpusError(f"TEXT_DECODE_FAILED:{path}") from exc
    if "\x00" in text:
        raise CorpusError(f"TEXT_DECODE_FAILED:{path}")
    return text


def _sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as stream:
            while chunk := stream.read(READ_CHUNK_BYTES):
                digest.update(chunk)
    except OSError as exc:
        raise CorpusError(f"cannot hash output artifact {path}: {exc}") from exc
    return digest.hexdigest()


def _write_jsonl_record(stream: Any, record: dict[str, Any]) -> None:
    stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
    stream.write("\n")


def build_corpus(
    source: str | os.PathLike[str],
    output_dir: str | os.PathLike[str],
    expected_commit: str,
    *,
    max_text_file_bytes: int = DEFAULT_MAX_TEXT_FILE_BYTES,
    exclude_text_paths: Iterable[str] = (),
) -> dict[str, Any]:
    if max_text_file_bytes < 0:
        raise CorpusError("max_text_file_bytes must be non-negative; use 0 for unlimited")
    root = _canonical_repo(source)
    commit = _git_commit(root, expected_commit)
    object_format, git_records = _git_tree(root, commit)
    explicit_exclusions = set(exclude_text_paths)
    tracked_paths = {str(record["path"]) for record in git_records}
    unknown_exclusions = sorted(explicit_exclusions - tracked_paths)
    if unknown_exclusions:
        raise CorpusError(f"text exclusions are not tracked paths in the expected commit: {unknown_exclusions[:5]}")
    output = _resolve_output_dir(output_dir, root, must_exist=False)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise CorpusError(f"refusing to overwrite existing output path: {output}")
    staging = Path(tempfile.mkdtemp(prefix=f".{output.name}.build-", dir=output.parent))
    index_path = staging / INDEX_NAME
    database_path = staging / DATABASE_NAME
    counts = {
        "tracked_files": len(git_records),
        "tracked_bytes": 0,
        "indexed_text_files": 0,
        "binary_unparsed_files": 0,
        "text_candidate_decode_failed": 0,
        "text_candidate_over_size_limit": 0,
        "text_policy_excluded": 0,
        "other_unindexed_files": 0,
    }
    try:
        conn = sqlite3.connect(database_path)
        try:
            conn.execute("PRAGMA journal_mode=DELETE")
            conn.execute("PRAGMA synchronous=FULL")
            conn.execute(
                "CREATE TABLE files ("
                "source_id TEXT NOT NULL UNIQUE, relative_path TEXT PRIMARY KEY, git_mode TEXT NOT NULL, "
                "git_blob_oid TEXT NOT NULL, git_blob_sha1 TEXT, bytes INTEGER NOT NULL, sha256 TEXT NOT NULL, "
                "content_class TEXT NOT NULL, search_status TEXT NOT NULL)"
            )
            conn.execute("CREATE VIRTUAL TABLE source_text USING fts5(path, content)")
            with index_path.open("x", encoding="utf-8", newline="\n") as index_stream:
                for record_number, git_record in enumerate(git_records, start=1):
                    path = str(git_record["path"])
                    content_class, text_candidate = _classify_file(path)
                    policy_excluded = text_candidate and (
                        path in explicit_exclusions
                        or Path(path).suffix.lower() in POLICY_EXCLUDED_TEXT_EXTENSIONS
                    )
                    capture_text = text_candidate and not policy_excluded and (
                        max_text_file_bytes == 0 or int(git_record["git_size"]) <= max_text_file_bytes
                    )
                    _, sha256, size, captured = _hash_file(
                        root, git_record, object_format, capture_text=capture_text
                    )
                    counts["tracked_bytes"] += size
                    search_status = content_class
                    text_content: str | None = None
                    if content_class == "binary_unparsed":
                        counts["binary_unparsed_files"] += 1
                    elif policy_excluded:
                        search_status = "text_policy_excluded"
                        counts["text_policy_excluded"] += 1
                    elif text_candidate and not capture_text:
                        search_status = "text_candidate_over_size_limit"
                        counts["text_candidate_over_size_limit"] += 1
                    elif captured is not None:
                        try:
                            text_content = _decode_indexable_text(captured, path)
                        except CorpusError:
                            search_status = "text_candidate_decode_failed"
                            counts["text_candidate_decode_failed"] += 1
                        else:
                            search_status = "indexed_text"
                            counts["indexed_text_files"] += 1
                    else:
                        counts["other_unindexed_files"] += 1
                    metadata = {
                        "source_id": _source_id(path),
                        "relative_path": path,
                        "git_mode": git_record["git_mode"],
                        "git_blob_oid": git_record["blob_oid"],
                        "git_blob_sha1": git_record["blob_oid"] if object_format == "sha1" else None,
                        "bytes": size,
                        "sha256": sha256,
                        "content_class": content_class,
                        "search_status": search_status,
                    }
                    _write_jsonl_record(index_stream, metadata)
                    conn.execute(
                        "INSERT INTO files VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            metadata["source_id"], path, metadata["git_mode"], metadata["git_blob_oid"],
                            metadata["git_blob_sha1"], size, sha256,
                            content_class, search_status,
                        ),
                    )
                    if text_content is not None:
                        conn.execute("INSERT INTO source_text(path, content) VALUES (?, ?)", (path, text_content))
                    if record_number % 5000 == 0:
                        print(
                            f"corpus inventory: {record_number}/{len(git_records)} tracked files",
                            file=sys.stderr,
                            flush=True,
                        )
            conn.commit()
            indexed_rows = int(conn.execute("SELECT count(*) FROM source_text").fetchone()[0])
            file_rows = int(conn.execute("SELECT count(*) FROM files").fetchone()[0])
            if indexed_rows != counts["indexed_text_files"] or file_rows != len(git_records):
                raise CorpusError("SQLite row counts do not match the completed inventory")
        finally:
            conn.close()

        manifest: dict[str, Any] = {
            "schema": SCHEMA,
            "generated_utc": _utc_now(),
            "source_root": str(root),
            "source_commit": commit,
            "git_object_format": object_format,
            "inventory_file": INDEX_NAME,
            "search_database": DATABASE_NAME,
            "inventory_sha256": _sha256_path(index_path),
            "search_database_sha256": _sha256_path(database_path),
            "max_text_file_bytes": max_text_file_bytes,
            "explicit_text_exclusions": sorted(explicit_exclusions),
            "policy_excluded_text_extensions": sorted(POLICY_EXCLUDED_TEXT_EXTENSIONS),
            "coverage": counts,
            "binary_handling": "Inventory metadata and hashes only; binary files, including PDFs, are not parsed.",
            "evidence_boundary": "Unsigned local corpus inventory/search artifact; not theorem proof, certification, or independent acceptance evidence.",
        }
        manifest_path = staging / MANIFEST_NAME
        manifest_bytes = (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
        with manifest_path.open("xb") as stream:
            stream.write(manifest_bytes)
            stream.flush()
            os.fsync(stream.fileno())
        manifest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()
        sidecar = staging / MANIFEST_HASH_NAME
        with sidecar.open("x", encoding="ascii", newline="\n") as stream:
            stream.write(f"{manifest_sha256}  {MANIFEST_NAME}\n")
            stream.flush()
            os.fsync(stream.fileno())
        if output.exists():
            raise CorpusError(f"refusing to overwrite output created concurrently: {output}")
        os.rename(staging, output)
        return manifest
    except Exception:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        raise


def _verify_output_integrity(output: Path) -> dict[str, Any]:
    manifest_path = output / MANIFEST_NAME
    sidecar_path = output / MANIFEST_HASH_NAME
    index_path = output / INDEX_NAME
    database_path = output / DATABASE_NAME
    for path in (manifest_path, sidecar_path, index_path, database_path):
        _assert_no_reparse_components(path, require_exists=True)
        if not path.is_file():
            raise CorpusError(f"required corpus artifact is missing or not a regular file: {path.name}")
    try:
        sidecar = sidecar_path.read_text(encoding="ascii").strip().split()
        if len(sidecar) != 2 or sidecar[1] != MANIFEST_NAME:
            raise CorpusError("manifest hash sidecar has an invalid format")
        manifest_bytes = manifest_path.read_bytes()
        if hashlib.sha256(manifest_bytes).hexdigest() != sidecar[0].lower():
            raise CorpusError("manifest SHA-256 does not match its sidecar")
        manifest = json.loads(manifest_bytes.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CorpusError(f"cannot read corpus manifest: {exc}") from exc
    if not isinstance(manifest, dict) or manifest.get("schema") != SCHEMA:
        raise CorpusError("unsupported corpus manifest schema")
    if manifest.get("inventory_file") != INDEX_NAME or manifest.get("search_database") != DATABASE_NAME:
        raise CorpusError("manifest artifact names do not match this tool version")
    if _sha256_path(index_path) != manifest.get("inventory_sha256"):
        raise CorpusError("inventory JSONL SHA-256 mismatch")
    if _sha256_path(database_path) != manifest.get("search_database_sha256"):
        raise CorpusError("search database SHA-256 mismatch")
    return manifest


def _index_records(index_path: Path) -> Iterable[dict[str, Any]]:
    try:
        with index_path.open("r", encoding="utf-8", newline="") as stream:
            for line_number, line in enumerate(stream, start=1):
                if not line.endswith("\n"):
                    raise CorpusError(f"inventory JSONL line {line_number} is unterminated")
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise CorpusError(f"invalid inventory JSONL line {line_number}") from exc
                if not isinstance(record, dict):
                    raise CorpusError(f"inventory JSONL line {line_number} is not an object")
                yield record
    except OSError as exc:
        raise CorpusError(f"cannot read inventory JSONL: {exc}") from exc


def _source_matches_manifest(source: str | os.PathLike[str], manifest: dict[str, Any]) -> tuple[Path, str, str]:
    root = _canonical_repo(source)
    commit = _git_commit(root)
    if commit != manifest.get("source_commit"):
        raise CorpusError(f"source HEAD differs from manifest commit: {commit}")
    object_format = str(manifest.get("git_object_format", ""))
    if object_format not in hashlib.algorithms_available:
        raise CorpusError(f"manifest uses unsupported Git hash algorithm: {object_format}")
    return root, commit, object_format


def _verify_file_hash_task(
    task: tuple[Path, dict[str, Any], str, int, str],
) -> tuple[str, int]:
    root, git_record, object_format, expected_size, expected_sha256 = task
    _, sha256, size, _ = _hash_file(root, git_record, object_format, capture_text=False)
    if size != expected_size or sha256 != expected_sha256:
        raise CorpusError(f"inventory SHA-256/size mismatch for tracked file: {git_record['path']}")
    return sha256, size


def _record_batches(records: Iterable[dict[str, Any]], batch_size: int) -> Iterator[list[dict[str, Any]]]:
    batch: list[dict[str, Any]] = []
    for record in records:
        batch.append(record)
        if len(batch) >= batch_size:
            yield batch
            batch = []
    if batch:
        yield batch


def verify_corpus(
    source: str | os.PathLike[str],
    output_dir: str | os.PathLike[str],
    *,
    workers: int = 1,
) -> dict[str, Any]:
    if workers < 1 or workers > 64:
        raise CorpusError("verify workers must be between 1 and 64")
    root = _canonical_repo(source)
    output = _resolve_output_dir(output_dir, root, must_exist=True)
    manifest = _verify_output_integrity(output)
    root, commit, object_format = _source_matches_manifest(root, manifest)
    git_format, git_records = _git_tree(root, commit)
    if git_format != object_format:
        raise CorpusError("source Git object format differs from the corpus manifest")
    expected = {record["path"]: record for record in git_records}
    seen: set[str] = set()
    database_uri = f"file:{quote(str(output / DATABASE_NAME).replace(os.sep, '/'), safe='/:')}?mode=ro"
    try:
        database = sqlite3.connect(database_uri, uri=True)
    except sqlite3.Error as exc:
        raise CorpusError(f"cannot open search database: {exc}") from exc
    executor = ThreadPoolExecutor(max_workers=workers) if workers > 1 else None
    verified_files = 0
    try:
        database_count = int(database.execute("SELECT count(*) FROM files").fetchone()[0])
        fts_count = int(database.execute("SELECT count(*) FROM source_text").fetchone()[0])
        for batch in _record_batches(_index_records(output / INDEX_NAME), max(1, workers * 4)):
            prepared: list[tuple[dict[str, Any], dict[str, Any]]] = []
            tasks: list[tuple[Path, dict[str, Any], str, int, str]] = []
            for record in batch:
                path = str(record.get("relative_path", ""))
                if path in seen:
                    raise CorpusError(f"duplicate path in inventory: {path}")
                seen.add(path)
                git_record = expected.get(path)
                if git_record is None:
                    raise CorpusError(f"inventory contains a file absent from expected Git tree: {path}")
                if record.get("source_id") != _source_id(path):
                    raise CorpusError(f"inventory source_id is invalid: {path}")
                if record.get("git_mode") != git_record["git_mode"] or record.get("git_blob_oid") != git_record["blob_oid"]:
                    raise CorpusError(f"inventory Git object metadata differs from expected tree: {path}")
                expected_sha1 = git_record["blob_oid"] if object_format == "sha1" else None
                if record.get("git_blob_sha1") != expected_sha1:
                    raise CorpusError(f"inventory Git SHA-1 field differs from expected tree: {path}")
                if record.get("bytes") != git_record["git_size"]:
                    raise CorpusError(f"inventory size differs from expected Git tree: {path}")
                prepared.append((record, git_record))
                tasks.append((root, git_record, object_format, record["bytes"], record["sha256"]))

            hashes = map(_verify_file_hash_task, tasks) if executor is None else executor.map(_verify_file_hash_task, tasks)
            for (record, _), _hash_result in zip(prepared, hashes):
                path = str(record["relative_path"])
                db_row = database.execute(
                    "SELECT source_id, git_mode, git_blob_oid, git_blob_sha1, bytes, sha256, content_class, search_status "
                    "FROM files WHERE relative_path=?",
                    (path,),
                ).fetchone()
                expected_db = (
                    record.get("source_id"), record.get("git_mode"), record.get("git_blob_oid"),
                    record.get("git_blob_sha1"), record.get("bytes"),
                    record.get("sha256"), record.get("content_class"), record.get("search_status"),
                )
                if db_row != expected_db:
                    raise CorpusError(f"SQLite metadata differs from JSONL inventory: {path}")
                verified_files += 1
                if verified_files % 5000 == 0:
                    print(f"verified {verified_files} tracked files", file=sys.stderr, flush=True)
        if seen != set(expected):
            missing = sorted(set(expected) - seen)[:5]
            raise CorpusError(f"inventory is incomplete; missing paths include {missing}")
        if database_count != len(seen):
            raise CorpusError("SQLite metadata row count differs from the complete inventory")
        indexed_count = sum(1 for row in _index_records(output / INDEX_NAME) if row.get("search_status") == "indexed_text")
        if indexed_count != fts_count:
            raise CorpusError("SQLite FTS row count differs from text-index coverage")
    except sqlite3.Error as exc:
        raise CorpusError(f"search database failed verification: {exc}") from exc
    finally:
        if executor is not None:
            executor.shutdown(wait=True, cancel_futures=True)
        database.close()
    coverage = manifest.get("coverage", {})
    if coverage.get("tracked_files") != len(seen) or coverage.get("indexed_text_files") != fts_count:
        raise CorpusError("manifest coverage counts differ from verified artifacts")
    return {
        "status": "verified",
        "source_commit": commit,
        "tracked_files": len(seen),
        "indexed_text_files": fts_count,
        "binary_unparsed_files": coverage.get("binary_unparsed_files", 0),
        "other_unindexed_files": coverage.get("other_unindexed_files", 0),
        "text_candidate_decode_failed": coverage.get("text_candidate_decode_failed", 0),
        "text_candidate_over_size_limit": coverage.get("text_candidate_over_size_limit", 0),
    }


def search_corpus(
    source: str | os.PathLike[str],
    output_dir: str | os.PathLike[str],
    query: str,
    *,
    limit: int = 20,
) -> list[dict[str, Any]]:
    if not query.strip():
        raise CorpusError("search query must not be empty")
    if limit < 1 or limit > 500:
        raise CorpusError("limit must be between 1 and 500")
    root = _canonical_repo(source)
    output = _resolve_output_dir(output_dir, root, must_exist=True)
    manifest = _verify_output_integrity(output)
    root, commit, object_format = _source_matches_manifest(root, manifest)
    database_uri = f"file:{quote(str(output / DATABASE_NAME).replace(os.sep, '/'), safe='/:')}?mode=ro"
    try:
        database = sqlite3.connect(database_uri, uri=True)
        try:
            matches = database.execute(
                "SELECT path, snippet(source_text, 1, '[', ']', ' … ', 28) AS excerpt, bm25(source_text) AS rank "
                "FROM source_text WHERE source_text MATCH ? ORDER BY rank LIMIT ?",
                (query, limit),
            ).fetchall()
            # Both artifacts have already passed their complete SHA-256 checks.
            # The files primary key provides bounded metadata lookups; full
            # JSONL/SQLite reconciliation remains the explicit verify command.
            indexed: dict[str, dict[str, Any]] = {}
            seen: set[str] = set()
            for path, _, _ in matches:
                if not isinstance(path, str):
                    raise CorpusError("search database returned a non-text path")
                if path in indexed:
                    raise CorpusError(f"duplicate path in search results: {path}")
                _validate_git_path(path.encode("utf-8"), seen)
                metadata_rows = database.execute(
                    "SELECT source_id, relative_path, git_mode, git_blob_oid, git_blob_sha1, "
                    "bytes, sha256, content_class, search_status FROM files WHERE relative_path=? LIMIT 2",
                    (path,),
                ).fetchall()
                if not metadata_rows:
                    raise CorpusError(f"search database returned a path absent from hashed SQLite metadata: {path}")
                if len(metadata_rows) != 1:
                    raise CorpusError(f"duplicate path in SQLite metadata: {path}")
                record = dict(zip(
                    ("source_id", "relative_path", "git_mode", "git_blob_oid", "git_blob_sha1",
                     "bytes", "sha256", "content_class", "search_status"),
                    metadata_rows[0],
                ))
                if record["relative_path"] != path or record["source_id"] != _source_id(path):
                    raise CorpusError(f"selected SQLite source identity is inconsistent: {path}")
                oid = record["git_blob_oid"]
                oid_length = hashlib.new(object_format).digest_size * 2
                if (record["git_mode"] not in ("100644", "100755")
                        or not isinstance(oid, str)
                        or not re.fullmatch(f"[0-9a-f]{{{oid_length}}}", oid)
                        or record["git_blob_sha1"] != (oid if object_format == "sha1" else None)):
                    raise CorpusError(f"selected SQLite Git metadata is inconsistent: {path}")
                if (type(record["bytes"]) is not int or record["bytes"] < 0
                        or not isinstance(record["sha256"], str)
                        or not re.fullmatch(r"[0-9a-f]{64}", record["sha256"])):
                    raise CorpusError(f"selected SQLite size/hash metadata is invalid: {path}")
                if record["content_class"] != "text_candidate" or not _classify_file(path)[1]:
                    raise CorpusError(f"selected SQLite content class is inconsistent: {path}")
                if record["search_status"] != "indexed_text":
                    raise CorpusError(f"search result is not marked as indexed text: {path}")
                if (path in manifest.get("explicit_text_exclusions", [])
                        or PurePosixPath(path).suffix.lower() in POLICY_EXCLUDED_TEXT_EXTENSIONS
                        or PurePosixPath(path).suffix.lower() in manifest.get("policy_excluded_text_extensions", [])):
                    raise CorpusError(f"search result is excluded by text policy: {path}")
                indexed[path] = record
        finally:
            database.close()
    except sqlite3.Error as exc:
        raise CorpusError(f"FTS5 search failed: {exc}") from exc
    verified_rows: list[dict[str, Any]] = []
    for path, excerpt, rank in matches:
        record = indexed[path]
        git_record = {
            "path": path,
            "git_mode": record.get("git_mode"),
            "blob_oid": record.get("git_blob_oid"),
            "git_size": record.get("bytes"),
        }
        _, sha256, size, _ = _hash_file(root, git_record, object_format, capture_text=False)
        if sha256 != record.get("sha256") or size != record.get("bytes"):
            raise CorpusError(f"selected search result failed source hash verification: {path}")
        verified_rows.append(
            {
                "source_id": record["source_id"],
                "relative_path": path,
                "sha256": sha256,
                "git_blob_oid": record["git_blob_oid"],
                "git_blob_sha1": record["git_blob_sha1"],
                "bytes": size,
                "rank": rank,
                "snippet": excerpt,
            }
        )
    if _git_commit(root) != commit:
        raise CorpusError("source HEAD changed while search was running")
    return verified_rows


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    build = subparsers.add_parser("build", help="inventory an exact commit and build a local FTS5 index")
    build.add_argument("--source", required=True, help="repository root at the pinned snapshot")
    build.add_argument("--output-dir", required=True, help="new output directory outside the source tree")
    build.add_argument("--expected-commit", required=True, help="full expected HEAD object id")
    build.add_argument(
        "--max-text-file-bytes", type=int, default=DEFAULT_MAX_TEXT_FILE_BYTES,
        help="skip indexing larger text candidates (0 means unlimited; inventory/hashes still cover all files)",
    )
    build.add_argument(
        "--exclude-text-path", action="append", default=[],
        help="exact Git-relative text path to keep in metadata but exclude from FTS; repeat as needed",
    )
    verify = subparsers.add_parser("verify", help="reopen output hashes and verify every tracked file")
    verify.add_argument("--source", required=True)
    verify.add_argument("--output-dir", required=True)
    verify.add_argument("--workers", type=int, default=1, help="bounded parallel file hashing (1-64; default 1)")
    search = subparsers.add_parser("search", help="search indexed text and recheck every selected source file")
    search.add_argument("--source", required=True)
    search.add_argument("--output-dir", required=True)
    search.add_argument("--limit", type=int, default=20)
    search.add_argument("query", help="FTS5 query expression")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "build":
            result = build_corpus(
                args.source, args.output_dir, args.expected_commit,
                max_text_file_bytes=args.max_text_file_bytes,
                exclude_text_paths=args.exclude_text_path,
            )
        elif args.command == "verify":
            result = verify_corpus(args.source, args.output_dir, workers=args.workers)
        else:
            result = {"results": search_corpus(args.source, args.output_dir, args.query, limit=args.limit)}
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
        return 0
    except CorpusError as exc:
        print(f"corpus error: {exc}", file=sys.stderr)
        return 2
    except (OSError, sqlite3.Error) as exc:
        print(f"corpus error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
