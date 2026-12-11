#!/usr/bin/env python3
"""Small entry point for the complete offline audit check."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent


def main() -> int:
    command = [sys.executable, "-I", "-B", str(HERE / "run_all.py"), "--all"]
    return subprocess.run(command, cwd=HERE, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
