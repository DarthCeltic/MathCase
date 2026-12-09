#!/usr/bin/env python3
"""Fetch OEIS b-files into a local cache and check finite claims against them.

A claim that holds on a saved b-file is evidence up to that file's last term,
not a proof.  Only this script touches the network; the checker it feeds
(mathcase.connect.finite_claims) reads saved files by SHA-256 and never fetches.

    python scripts/oeis_bfile_sweep.py links --snapshot <formal-conjectures folder>
    python scripts/oeis_bfile_sweep.py fetch A005185 --cache <folder>
    python scripts/oeis_bfile_sweep.py check --cache <folder> --preset erdos-422 --out receipt.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
import urllib.request

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mathcase.connect import finite_claims
from mathcase.connect.projection import ConnectRefusal

URL = "https://oeis.org/A{number:06d}/b{number:06d}.txt"
USER_AGENT = "mathcase-evidence-sweep/1 (low-rate public b-file reader)"
MIN_DELAY_SECONDS = 2.0
DEFAULT_DELAY_SECONDS = 5.0
MAX_FETCHES_PER_RUN = 50
MAX_BYTES = finite_claims.MAX_BFILE_BYTES
A_NUMBER = re.compile(r"^A?([0-9]{1,6})$")
LINK = re.compile(r"oeis\.org/A([0-9]{1,7})")
ERDOS_FILE = re.compile(r"^([0-9]+)\.lean$")

# Each preset restates one named problem's side conditions over the saved data.
PRESETS = {
    "erdos-422": {
        "sequence": 5185,
        "statement": (
            "Erdos problem 422 (formal-conjectures IsHofstadterQ): f(1) = f(2) = 1 and, for every n > 2, "
            "f(n-1) < n, f(n-2) < n and f(n) = f(n - f(n-1)) + f(n - f(n-2))."
        ),
        "domain": "n in range(3, {last} + 1)",
        "claim": "oeis(5185, 1) == 1 and oeis(5185, 2) == 1 and oeis(5185, n-1) < n and oeis(5185, n-2) < n and oeis(5185, n) == oeis(5185, n - oeis(5185, n-1)) + oeis(5185, n - oeis(5185, n-2))",
    },
}


def a_number(text: str) -> int:
    match = A_NUMBER.match(text.strip())
    if match is None or int(match.group(1)) < 1:
        raise ConnectRefusal("OEIS_INPUT_INVALID", f"{text!r} is not an A-number.")
    return int(match.group(1))


def links(snapshot: Path) -> list[tuple[int, int]]:
    """Erdos problem number and A-number pairs named in a formal-conjectures snapshot."""
    folder = snapshot / "FormalConjectures" / "ErdosProblems"
    if not folder.is_dir():
        raise ConnectRefusal("OEIS_INPUT_INVALID", "The snapshot has no FormalConjectures/ErdosProblems folder.")
    pairs: set[tuple[int, int]] = set()
    for path in folder.glob("*.lean"):
        match = ERDOS_FILE.match(path.name)
        if match:
            for number in LINK.findall(path.read_text(encoding="utf-8", errors="replace")):
                pairs.add((int(match.group(1)), int(number)))
    return sorted(pairs)


def fetch_bfile(number: int, cache: Path, opener=urllib.request.urlopen) -> dict:
    """Download one b-file (one request), store it by name, and return its manifest record."""
    url = URL.format(number=number)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with opener(request, timeout=60) as response:
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ConnectRefusal("OEIS_FETCH_TOO_LARGE", f"The b-file for A{number:06d} is larger than {MAX_BYTES} bytes.")
    cache.mkdir(parents=True, exist_ok=True)
    (cache / f"b{number:06d}.txt").write_bytes(raw)
    record = {"sequence": f"A{number:06d}", "url": url, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    manifest_path = cache / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    manifest[record["sequence"]] = record
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return record


def fetch_all(numbers: list[int], cache: Path, delay: float, refresh: bool = False,
              opener=urllib.request.urlopen, sleep=time.sleep) -> list[dict]:
    if delay < MIN_DELAY_SECONDS:
        raise ConnectRefusal("OEIS_THROTTLE", f"The delay between requests cannot be under {MIN_DELAY_SECONDS} seconds.")
    wanted = [number for number in sorted(set(numbers)) if refresh or not (cache / f"b{number:06d}.txt").is_file()]
    if len(wanted) > MAX_FETCHES_PER_RUN:
        raise ConnectRefusal("OEIS_THROTTLE", f"{len(wanted)} files wanted; one run fetches at most {MAX_FETCHES_PER_RUN}.")
    records = []
    for position, number in enumerate(wanted):
        if position:
            sleep(delay)
        records.append(fetch_bfile(number, cache, opener))
    return records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("links", help="list Erdos problem / A-number pairs in a local formal-conjectures snapshot")
    listing.add_argument("--snapshot", type=Path, required=True)
    fetch = commands.add_parser("fetch", help="download b-files, one request at a time, into the cache folder")
    fetch.add_argument("sequences", nargs="+")
    fetch.add_argument("--cache", type=Path, default=os.environ.get(finite_claims.CACHE_ENV) or None)
    fetch.add_argument("--delay", type=float, default=DEFAULT_DELAY_SECONDS)
    fetch.add_argument("--refresh", action="store_true")
    check = commands.add_parser("check", help="check a claim against saved b-files and write the receipt")
    check.add_argument("--cache", type=Path, default=os.environ.get(finite_claims.CACHE_ENV) or None)
    check.add_argument("--preset", choices=sorted(PRESETS))
    check.add_argument("--domain")
    check.add_argument("--claim")
    check.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "links":
            for problem, number in links(args.snapshot):
                print(f"{problem}\tA{number:06d}")
            return 0
        if args.cache is None:
            raise ConnectRefusal("OEIS_INPUT_INVALID", f"Pass --cache <folder> or set {finite_claims.CACHE_ENV}.")
        if args.command == "fetch":
            for record in fetch_all([a_number(item) for item in args.sequences], args.cache, args.delay, args.refresh):
                print(json.dumps(record, sort_keys=True))
            return 0
        os.environ[finite_claims.CACHE_ENV] = str(args.cache)
        if args.preset:
            preset = PRESETS[args.preset]
            path = args.cache / f"b{preset['sequence']:06d}.txt"
            if not path.is_file():
                raise ConnectRefusal("OEIS_INPUT_INVALID", f"Fetch A{preset['sequence']:06d} first.")
            last = max(int(line.split()[0]) for line in path.read_text(encoding="ascii", errors="replace").splitlines()
                       if line.strip() and not line.startswith("#"))
            domain, claim = preset["domain"].format(last=last), preset["claim"]
        elif args.domain and args.claim:
            domain, claim = args.domain, args.claim
        else:
            raise ConnectRefusal("OEIS_INPUT_INVALID", "Pass --preset, or both --domain and --claim.")
        data = finite_claims.check_finite("finite_claim", domain, claim)["data"]
        if args.out:
            args.out.write_text(json.dumps(data["receipt"], indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        print(data["verdict"], "|", data["answer_sentence"])
        print(data["not_checked"])
        return 0 if data["verdict"] == "FINITE_TRUE" else 2
    except (OSError, ValueError, ConnectRefusal) as exc:
        print(f"REFUSED {getattr(exc, 'code', 'ERROR')}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
