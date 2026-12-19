"""Keep project paths stable when the checkout relocates its data/local directory."""

from __future__ import annotations

import os
import re
import stat
from pathlib import Path, PurePosixPath

LOCAL_DATA_PARTS = ("data", "local")


def _is_link(metadata: os.stat_result) -> bool:
    return stat.S_ISLNK(metadata.st_mode) or bool(
        getattr(metadata, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def _checked_path(path: Path, *, strict: bool, local_link: Path | None = None) -> Path:
    """Walk components before resolution so normalization cannot hide a link."""
    absolute = path.absolute()
    cursor = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        if part == "..":
            cursor = cursor.parent
            continue
        cursor = cursor / part
        try:
            metadata = cursor.lstat()
        except FileNotFoundError:
            if strict:
                raise
            continue
        if _is_link(metadata):
            if cursor != local_link:
                raise ValueError(f"{path} crosses a link or reparse point")
            destination = _checked_local_target(cursor)
            # Windows normalizes parent components before traversing a junction.
            if os.name != "nt":
                cursor = destination
    return cursor.resolve(strict=strict)


def _checked_local_target(link: Path) -> Path:
    target = link.readlink()
    destination = _checked_path(link.parent / target, strict=True)
    if not destination.is_dir():
        raise ValueError(f"{link} must point to a directory")
    # Resolve the checked link spelling to normalize a Windows junction's extended prefix.
    return link.resolve(strict=True)


def local_data_target(root: Path) -> Path | None:
    """Return the plain directory named directly by the checkout's relocation link."""
    local = Path(root).resolve(strict=True).joinpath(*LOCAL_DATA_PARTS)
    try:
        _checked_path(local.parent, strict=True)
        if _is_link(local.lstat()):
            return _checked_local_target(local)
    except (OSError, ValueError):
        pass
    return None


def project_relative(path: Path | str, root: Path, *, strict: bool = True) -> str:
    """Return a POSIX project path, rejecting every link except this data/local."""
    canonical_root = Path(root).resolve(strict=True)
    local = canonical_root.joinpath(*LOCAL_DATA_PARTS)
    resolved = _checked_path(Path(path), strict=strict, local_link=local)
    if resolved.is_relative_to(canonical_root):
        return resolved.relative_to(canonical_root).as_posix()
    target = local_data_target(canonical_root)
    if target is not None and resolved.is_relative_to(target):
        rest = resolved.relative_to(target)
        return PurePosixPath(*LOCAL_DATA_PARTS, *rest.parts).as_posix()
    raise ValueError(f"{path} is outside the project")


def project_path(path: Path | str, root: Path, *, strict: bool = True) -> Path:
    """Return a validated path spelled under root, including relocated files."""
    return Path(root) / project_relative(path, root, strict=strict)


def is_trusted_local_link(path: Path, root: Path) -> bool:
    """Identify the checkout's own valid data/local relocation link."""
    canonical_root = Path(root).resolve(strict=True)
    local = canonical_root.joinpath(*LOCAL_DATA_PARTS)
    return Path(path).absolute() == local and local_data_target(canonical_root) is not None


def archived_relative_path(value: object, directory: str) -> str:
    """Find a trusted project suffix in a saved path without opening the original path."""
    if not isinstance(value, str) or not value or "\x00" in value:
        raise ValueError("saved artifact path is invalid")
    spelling = value.replace("\\", "/")
    anchor = re.match(r"^(?:[A-Za-z]:)?/", spelling)
    relative = spelling[anchor.end():] if anchor else spelling
    if any(part in {"", ".", ".."} or ":" in part for part in relative.split("/")):
        raise ValueError("saved artifact path contains an unsafe component")
    if anchor:
        marker = f"/{directory}/"
        _, separator, leaf = ("/" + relative).partition(marker)
        if not separator or not leaf:
            raise ValueError("saved artifact path is outside its expected project directory")
        relative = f"{directory}/{leaf}"
    if not relative.startswith(directory + "/"):
        raise ValueError("saved artifact path is outside its expected project directory")
    return relative
