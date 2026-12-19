"""Resolve the Lean executables named by a Lake project's toolchain pin."""

from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess
import sys


_LEAN_VERSION = re.compile(r"Lean \(version ([^, )]+)")
LEAN_VERSION_PROBE_TIMEOUT_SECONDS = 5


def resolve_lean_bin_dir(toolchain: str, *, timeout_seconds: int = LEAN_VERSION_PROBE_TIMEOUT_SECONDS) -> Path:
    """Return a binary directory whose Lean release matches ``toolchain``.

    Container images set LEAN_SYSROOT; local elan installs use the exact
    toolchain directory. A configured but invalid sysroot fails closed.
    """
    pin = toolchain.strip()
    if not pin or any(character in pin for character in "\x00\r\n") or ":" not in pin:
        raise ValueError("Lean toolchain pin is malformed")
    if type(timeout_seconds) is not int or timeout_seconds <= 0:
        raise ValueError("Lean toolchain probe timeout must be a positive integer")
    expected = pin.rsplit(":", maxsplit=1)[-1].removeprefix("v")
    sysroot = os.environ.get("LEAN_SYSROOT")
    if sysroot:
        root = Path(sysroot).resolve(strict=True)
    else:
        root = (
            Path.home()
            / ".elan"
            / "toolchains"
            / pin.replace("/", "--").replace(":", "---")
        ).resolve(strict=True)
    bin_dir = root / "bin"
    suffix = ".exe" if sys.platform == "win32" else ""
    lean = bin_dir / f"lean{suffix}"
    lake = bin_dir / f"lake{suffix}"
    if not lean.is_file() or not lake.is_file():
        raise FileNotFoundError("pinned Lean and Lake executables are unavailable")
    try:
        result = subprocess.run(
            [str(lean), "--version"],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError("could not verify the configured Lean executable") from error
    match = _LEAN_VERSION.search(result.stdout + "\n" + result.stderr)
    if result.returncode != 0 or match is None or match.group(1) != expected:
        raise RuntimeError("configured Lean executable does not match the project's toolchain pin")
    return bin_dir
