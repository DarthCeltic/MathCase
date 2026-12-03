"""Rebuild the native all-root search using the exact pinned C7 source fixture."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

PIN = "2395d9ce16e068010a5f2a57f3fbfec5a607fa9272b02afd6c9e4a95fc70016b"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("out", type=Path, help="a new directory for compiled output and logs")
    parser.add_argument("--compiler", default="g++")
    parser.add_argument("--seconds", type=int, default=300)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 3600:
        parser.error("provide a positive wall budget of at most one hour")
    selected = shutil.which(args.compiler)
    if selected is None:
        parser.error("a C++17 GCC-compatible compiler is required")
    compiler = Path(selected).resolve()
    env = dict(os.environ)
    env["PATH"] = str(compiler.parent) + os.pathsep + env["PATH"]
    raw = args.base.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        parser.error("pinned base digest does not match")
    base = json.loads(raw)["I0"]
    if len(base) != 367 or any(type(x) is not int or not 0 <= x < 16807 for x in base) or len(set(base)) != 367:
        parser.error("invalid base")
    out = args.out.resolve()
    out.mkdir()
    words = out / "base.txt"
    words.write_bytes("".join(f"{word}\n" for word in sorted(base)).encode("ascii"))
    source = Path(__file__).with_name("physical_four.cpp").resolve()
    exe = out / ("physical_four.exe" if os.name == "nt" else "physical_four")
    subprocess.run([str(compiler), "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror",
                    str(source), "-o", str(exe)], env=env, check=True)
    start = time.monotonic()
    with (out / "all-roots.jsonl").open("xb") as stdout, (out / "stderr.txt").open("xb") as stderr:
        completed = subprocess.run([str(exe), str(words), "367", str(args.seconds)],
                                   env=env, check=False, stdout=stdout, stderr=stderr,
                                   timeout=args.seconds + 20)
    elapsed = time.monotonic() - start
    print(json.dumps({"exit": completed.returncode, "seconds": round(elapsed, 3),
                      "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest()}))
    return completed.returncode


if __name__ == "__main__":
    sys.exit(main())
