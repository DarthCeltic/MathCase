"""Regenerate checks.json by running the existing MathCase checkers on records.json.

Usage, from anywhere in a checkout: python -I -B build_checks.py [--check]
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from mathcase.connect import records  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(records.build_checks_main(HERE, sys.argv[1:]))
