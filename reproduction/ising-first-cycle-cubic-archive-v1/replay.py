"""Replay the cubic archive checks against the original, SHA-pinned inputs."""

import argparse
from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
VERIFIER = ROOT / "verify.py"


def fetch_inputs(folder):
    source = runpy.run_path(str(VERIFIER))
    for order, (_, digest) in source["ARCHIVES"].items():
        name = f"cubic_no4_8_n{order}.g6"
        with urlopen(source["ARCHIVE_ROOT"] + name, timeout=30) as response:
            data = response.read(1 << 20)
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"Download digest mismatch: {name}")
        (folder / name).write_bytes(data)


def verify_archive(folder):
    python = [sys.executable, "-I", "-B"]
    if sys.flags.optimize:
        python.append("-" + "O" * sys.flags.optimize)
    return subprocess.run(
        [*python, str(VERIFIER), "--archive-dir", str(folder),
         "--expect", str(ROOT / "receipt.json")],
        check=False,
    ).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-dir", type=Path, help="Use existing original graph6 inputs")
    args = parser.parse_args()
    try:
        if args.archive_dir:
            return verify_archive(args.archive_dir)
        with TemporaryDirectory(prefix="mathcase-cubic-") as temporary:
            folder = Path(temporary)
            fetch_inputs(folder)
            return verify_archive(folder)
    except (OSError, ValueError) as error:
        parser.exit(1, f"FAIL: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
