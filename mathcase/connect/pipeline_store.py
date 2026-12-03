"""Small, private, file-backed storage for portable pipeline checkpoints.

The public pipeline remains stateless by default: callers can always carry the
returned checkpoint themselves.  A self-hosted deployment may opt into this
store with ``MATHCASE_PIPELINE_STORE`` so a pipeline ID survives a process
restart.  This is deliberately not an account database or a multi-tenant
service; the configured directory is a local operator trust boundary.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import stat
import tempfile
from typing import Any


MAX_RECORD_BYTES = 64 * 1024
MAX_RECORDS = 256
_PIPELINE_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\Z")


class PipelineStoreError(Exception):
    """A configured store could not be opened, read, or written."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")


class FilePipelineStore:
    """Persist one current checkpoint per pipeline ID with atomic replacement."""

    def __init__(self, root: str | os.PathLike[str]) -> None:
        text = os.fspath(root).strip()
        if not text:
            raise PipelineStoreError("pipeline store path is empty")
        path = Path(text)
        try:
            path.mkdir(parents=True, exist_ok=True)
            info = path.lstat()
        except OSError as exc:
            raise PipelineStoreError(f"cannot create pipeline store: {exc}") from exc
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise PipelineStoreError("pipeline store must be a regular directory")
        try:
            path.chmod(0o700)
        except OSError as exc:
            raise PipelineStoreError(f"cannot restrict pipeline store: {exc}") from exc
        self.root = path.resolve()

    def _path(self, pipeline_id: str) -> Path:
        if not isinstance(pipeline_id, str) or not _PIPELINE_ID.fullmatch(pipeline_id):
            raise PipelineStoreError("invalid pipeline ID")
        target = self.root / f"{pipeline_id}.json"
        try:
            info = target.lstat()
        except FileNotFoundError:
            return target
        except OSError as exc:
            raise PipelineStoreError(f"cannot inspect pipeline record: {exc}") from exc
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
            raise PipelineStoreError("pipeline record is not a regular file")
        return target

    def put(self, pipeline_id: str, checkpoint: dict[str, Any]) -> None:
        target = self._path(pipeline_id)
        body = _canonical(checkpoint)
        if not body or len(body) > MAX_RECORD_BYTES:
            raise PipelineStoreError("pipeline checkpoint exceeds the 64 KiB store limit")
        if not target.exists():
            try:
                record_count = sum(1 for candidate in self.root.glob("*.json") if candidate.is_file())
            except OSError as exc:
                raise PipelineStoreError(f"cannot inspect pipeline store capacity: {exc}") from exc
            if record_count >= MAX_RECORDS:
                raise PipelineStoreError("pipeline store has reached its 256-record limit")
        temporary = None
        try:
            handle = tempfile.NamedTemporaryFile(
                mode="wb", prefix=".mathcase-pipeline-", suffix=".tmp",
                dir=self.root, delete=False,
            )
            temporary = Path(handle.name)
            handle.write(body)
            handle.flush()
            os.fsync(handle.fileno())
            handle.close()
            temporary.chmod(0o600)
            os.replace(temporary, target)
            temporary = None
            if os.name != "nt":
                directory_fd = os.open(self.root, os.O_RDONLY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
        except OSError as exc:
            raise PipelineStoreError(f"cannot commit pipeline checkpoint: {exc}") from exc
        finally:
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass

    def get(self, pipeline_id: str) -> dict[str, Any] | None:
        target = self._path(pipeline_id)
        if not target.exists():
            return None
        try:
            info = target.stat()
            if info.st_size <= 0 or info.st_size > MAX_RECORD_BYTES:
                raise PipelineStoreError("stored pipeline checkpoint has an invalid size")
            data = target.read_bytes()
        except PipelineStoreError:
            raise
        except OSError as exc:
            raise PipelineStoreError(f"cannot read pipeline checkpoint: {exc}") from exc
        if len(data) > MAX_RECORD_BYTES:
            raise PipelineStoreError("stored pipeline checkpoint exceeds the 64 KiB limit")
        try:
            value = json.loads(data)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise PipelineStoreError("stored pipeline checkpoint is not JSON") from exc
        if not isinstance(value, dict):
            raise PipelineStoreError("stored pipeline checkpoint must be a JSON object")
        return value
