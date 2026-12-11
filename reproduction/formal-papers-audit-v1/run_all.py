#!/usr/bin/env python3
"""Run every independent-check script listed in include.json and compare its output with expected/.

usage (from the repository root):
    python -I -B reproduction/formal-papers-audit-v1/run_all.py
    python -I -B reproduction/formal-papers-audit-v1/run_all.py --verify-sums
    python -I -B reproduction/formal-papers-audit-v1/run_all.py --sources
    python -I -B reproduction/formal-papers-audit-v1/run_all.py --all

Each script runs in its own process with the interpreter that runs this file (the recorded outputs were produced on
Python 3.12; a different version is reported, not refused), in an empty working directory, with a fixed string-hash
seed and UTF-8 output. Standard output is compared byte for byte with expected/<id>.txt after CRLF is turned
into LF. A row passes only when the exit status is 0, the output is identical, and the last VERDICT line is the one
recorded in receipt.json. The last line printed is "N of N scripts match"; the exit status is 0 only when all of them do.

--verify-sums also checks every file named in SHA256SUMS. Standard library only; no network.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECORDED_ON = (3, 12)


def last_verdict(text: str):
    lines = [l for l in text.split("\n") if l.startswith("VERDICT")]
    return lines[-1] if lines else None


def run_one(script: Path) -> tuple[int, bytes, str]:
    env = {"PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1"}
    for key in ("SYSTEMROOT", "SystemDrive", "TEMP", "TMP", "PATH"):
        if key in os.environ:
            env[key] = os.environ[key]
    with tempfile.TemporaryDirectory() as cwd:
        done = subprocess.run([sys.executable, "-B", "-s", "-X", "utf8", str(script)], cwd=cwd, env=env,
                              capture_output=True, timeout=1800, check=False)
    return done.returncode, done.stdout.replace(b"\r\n", b"\n"), done.stderr.decode("utf-8", "replace")


def verify_sums() -> int:
    bad = 0
    for line in (HERE / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        path = HERE / name
        actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "missing"
        if actual != digest:
            print(f"SUM MISMATCH {name}")
            bad += 1
    print("SHA256SUMS: " + ("all files match" if not bad else f"{bad} file(s) differ"))
    return bad


def source_rows() -> list[tuple[str, str, str, str, str]]:
    """Read one primary replay source for each finished result from LEDGER.md."""
    ledger = (HERE / "lean" / "LEDGER.md").read_text(encoding="utf-8")
    full_commits = {
        m.group(1): m.group(2)
        for m in re.finditer(
            r"\[google-deepmind/(formal-papers-\d+)\]\(https://github\.com/google-deepmind/[^/]+/tree/([0-9a-f]{40})\)",
            ledger,
        )
    }
    prior = {}
    source_csv = HERE / "lean" / "lean-sources.csv"
    if source_csv.exists():
        for line in source_csv.read_text(encoding="utf-8").splitlines()[1:]:
            cells = line.split(",", 4)
            if len(cells) == 5:
                prior[cells[0]] = (cells[3], cells[4])
    # Headings include both numeric ranks and "Rank class A" rows; split at
    # every level-two heading so one paper's source cannot be borrowed from a
    # neighboring class-A block.
    blocks = re.split(r"\n(?=## )", ledger)[1:]
    ids = sorted(p.stem for p in (HERE / "lean" / "results").glob("*.lean"))
    rows: list[tuple[str, str, str, str, str]] = []
    for arxiv in ids:
        block = next((b for b in blocks if re.search(rf"arXiv {re.escape(arxiv)}\b", b)), "")
        corpus = re.search(r"- Corpus: (?:\[(formal-papers-\d+)\]\(.*?\)|(formal-papers-\d+))\s+at `([0-9a-f]+)`", block)
        if corpus is None:
            raise ValueError(f"no corpus pin for {arxiv}")
        repo = corpus.group(1) or corpus.group(2)
        short = corpus.group(3)
        commit = full_commits.get(repo)
        if commit is None:
            # The ledger's top table may use a repository not repeated in a block.
            commit = short
        candidates = re.findall(r"`([^`]+\.lean)`(?:,|\s+)?(?:SHA-256|File SHA-256)", block)
        source_path = prior.get(arxiv, (None, None))[0]
        if source_path not in candidates:
            source_path = candidates[0] if candidates else None
        source = re.match(r"(.*)", source_path) if source_path else None
        if source is None:
            source = re.search(r"`([^`]+\.lean)`", block)
        digest = re.search(r"(?:SHA-256|SHA-256:|File SHA-256:)[^`\n]*`([0-9a-f]{64})`", block)
        if source is None or digest is None:
            raise ValueError(f"no primary source or digest for {arxiv}")
        source_path = source.group(1)
        source_digest = prior.get(arxiv, (None, None))[1] if prior.get(arxiv, (None, None))[0] == source_path else digest.group(1)
        rows.append((arxiv, repo, commit, source_path, source_digest))
    seen_paths: set[tuple[str, str, str]] = set()
    for arxiv, repo, commit, path, _digest in rows:
        own_marker = "arxiv_" + arxiv.replace(".", "_")
        # The 2102.03576 corpus pin stores the source at the repository root;
        # its immutable path predates the per-paper directory convention.
        if arxiv != "2102.03576" and own_marker not in path:
            raise ValueError(f"source path for {arxiv} does not name its own paper: {path}")
        key = (repo, commit, path)
        if key in seen_paths:
            raise ValueError(f"source path is shared by multiple rows: {repo}@{commit}:{path}")
        seen_paths.add(key)
    return rows


def write_sources() -> int:
    rows = source_rows()
    target = HERE / "lean" / "lean-sources.csv"
    lines = ["arxiv,repository,commit,path,sha256"]
    lines.extend(",".join(row) for row in rows)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"Lean source list: {len(rows)} rows")
    return 0 if len(rows) == 32 else 1


def tally_axioms() -> int:
    outputs = sorted((HERE / "lean" / "results").glob("*.out"))
    pattern = re.compile(r"depends on axioms:\s*\[\s*propext\s*,\s*Classical\.choice\s*,\s*Quot\.sound\s*\]")
    text = "\n".join(p.read_text(encoding="utf-8") for p in outputs)
    count = len(pattern.findall(text))
    ok = len(outputs) == 32 and count == 184
    print(f"Lean axiom tally: {len(outputs)} result files, {count} standard lists")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    if "--sources" in argv:
        return write_sources()
    if "--all" in argv:
        stages = [
            ("SHA256SUMS", lambda: verify_sums()),
            ("independent scripts", lambda: main(["--verify-scripts"])),
            ("sampling draw", lambda: subprocess.run(
                [sys.executable, "-I", "-B", str(HERE / "sample" / "reproduce_draw.py")],
                cwd=HERE, capture_output=True, text=True, encoding="utf-8", check=False,
            ).returncode),
            ("keyword rule", lambda: subprocess.run(
                [sys.executable, "-I", "-B", str(HERE / "sample" / "key_rule.py")],
                cwd=HERE, capture_output=True, text=True, encoding="utf-8", check=False,
            ).returncode),
            ("Lean sources", write_sources),
            ("Lean axioms", tally_axioms),
        ]
        failed = 0
        for name, stage in stages:
            code = stage()
            print(f"ALL {name}: {'PASS' if code == 0 else 'FAIL'}")
            failed += code != 0
        return 0 if not failed else 1
    bad_sums = verify_sums() if "--verify-sums" in argv else 0
    if "--verify-scripts" in argv:
        argv = []
    include = json.loads((HERE / "include.json").read_text(encoding="utf-8"))
    rows = [r for r in include["rows"] if r["script"]]
    receipt = {x["arxiv"]: x for x in json.loads((HERE / "receipt.json").read_text(encoding="utf-8"))["rows"]}
    listed = {Path(r["script"]).name for r in rows}
    on_disk = {p.name for p in (HERE / "scripts").glob("*.py")}
    problems = []
    if listed != on_disk:
        problems.append(f"scripts/ and include.json disagree: {sorted(listed ^ on_disk)}")
    if sys.version_info[:2] != RECORDED_ON:
        print(f"note: outputs were recorded on Python {RECORDED_ON[0]}.{RECORDED_ON[1]}; this is {sys.version_info[0]}.{sys.version_info[1]}")
    matched = 0
    for row in rows:
        script = HERE / row["script"]
        expected_path = HERE / "expected" / (script.stem + ".txt")
        if not script.is_file() or not expected_path.is_file():
            print(f"FAIL {row['arxiv']}  missing script or expected output")
            continue
        code, out, err = run_one(script)
        expected = expected_path.read_bytes().replace(b"\r\n", b"\n")
        text = out.decode("utf-8", "replace")
        want = receipt[row["arxiv"]]["verdict"] if row["arxiv"] in receipt else "missing from receipt.json"
        got = last_verdict(text)
        why = None
        if code != 0:
            why = f"exit status {code}: {err.strip()[-120:]}"
        elif out != expected:
            n = next((i for i, (a, b) in enumerate(zip(out.split(b"\n"), expected.split(b"\n")), 1) if a != b),
                     min(len(out.split(b"\n")), len(expected.split(b"\n"))) + 1)
            why = f"output differs from expected/ (first difference at line {n})"
        elif got != want:
            why = "last VERDICT line differs from the recorded one"
        if why:
            print(f"FAIL {row['arxiv']}  {why}")
        else:
            matched += 1
            print(f"OK   {row['arxiv']}  {got if got else '(no VERDICT line)'}")
    for p in problems:
        print("PROBLEM", p)
    print(f"{matched} of {len(rows)} scripts match")
    return 0 if matched == len(rows) and not problems and not bad_sums else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
