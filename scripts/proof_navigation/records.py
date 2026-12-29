"""Canonical JSON and checksum envelopes for local files."""

import hashlib
import json
from pathlib import Path


def digest(x):
    if not isinstance(x, bytes):
        x = json.dumps(
            x, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode()
    return hashlib.sha256(x).hexdigest()


def save(path, data):
    h = digest(data)
    with Path(path).open("x", encoding="utf8") as f:
        json.dump(dict(data=data, sha256=h), f, ensure_ascii=False, indent=1)
    return h


def read(path):
    a = json.loads(Path(path).read_text(encoding="utf8"))
    if digest(a["data"]) != a["sha256"]:
        raise ValueError("receipt mismatch")
    return a["data"]
