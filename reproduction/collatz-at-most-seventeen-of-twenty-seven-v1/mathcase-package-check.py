"""Package-local launcher: select the pinned Lean toolchain before the preserved runner."""
from __future__ import annotations

import os
import subprocess
import sys

os.environ["ELAN_TOOLCHAIN"] = "leanprover/lean4:v4.33.1"
python_flags = ["-I", "-B"]
if sys.flags.optimize:
    python_flags.append("-O")
raise SystemExit(
    subprocess.call(
        [sys.executable, *python_flags, "verify_at_most_seventeen_27.py", *sys.argv[1:]],
        env=os.environ.copy(),
    )
)
