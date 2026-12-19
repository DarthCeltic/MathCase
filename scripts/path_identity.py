"""Filesystem identity checks that tolerate Windows short-path aliases."""

from __future__ import annotations

import os
from pathlib import Path


def same_existing_path(left: str | os.PathLike[str], right: str | os.PathLike[str]) -> bool:
    """Return whether two existing paths name the same filesystem object."""
    try:
        return os.path.samefile(left, right)
    except (OSError, ValueError):
        return False


def existing_path_is_within(candidate: str | os.PathLike[str], root: str | os.PathLike[str]) -> bool:
    """Check containment by filesystem identity, not path spelling."""
    try:
        current = Path(candidate).resolve(strict=True)
        resolved_root = Path(root).resolve(strict=True)
    except (OSError, ValueError):
        return False

    while True:
        if same_existing_path(current, resolved_root):
            return True
        parent = current.parent
        if parent == current:
            return False
        current = parent
