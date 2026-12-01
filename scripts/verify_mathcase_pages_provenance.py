#!/usr/bin/env python3
"""Compare deployed MathCase board assets with an immutable Pages commit."""

from __future__ import annotations

import hashlib
import json
import pathlib
import sys
import urllib.request


ROOT = pathlib.Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "docs" / "mathcase-pages-provenance-v1.json"


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "MathCase-provenance-check/1"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read()


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest.get("schema") != "mathcase-pages-provenance-v1":
        raise SystemExit("FAIL: unexpected provenance schema")
    assets = manifest.get("assets")
    if not isinstance(assets, list) or not assets:
        raise SystemExit("FAIL: no pinned assets")

    for asset in assets:
        live = fetch(asset["live_url"])
        raw = fetch(asset["raw_url"])
        expected = asset["sha256"]
        if len(live) != asset["bytes"] or len(raw) != asset["bytes"]:
            raise SystemExit(f"FAIL: byte count mismatch for {asset['path']}")
        if digest(live) != expected or digest(raw) != expected:
            raise SystemExit(f"FAIL: digest mismatch for {asset['path']}")
        if live != raw:
            raise SystemExit(f"FAIL: live/raw bytes differ for {asset['path']}")
        print(f"PASS {asset['path']} {len(live)} bytes {expected}")
    print(f"PASS_PAGES_PROVENANCE {len(assets)} assets commit {manifest['pages_commit']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
