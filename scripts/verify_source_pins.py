#!/usr/bin/env python3
"""Verify pinned source clones and local reference-item hashes without fetching content."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mathcase.source_pins import main


if __name__ == "__main__":
    raise SystemExit(main())
