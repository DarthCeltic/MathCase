"""Build the static case index used by the provider-free visitor board.

The board cannot call the MCP catalog from a static page.  This small derived
index gives it the same registry status and replay pointers without copying a
checker or pretending that package-replay evidence is a live route.  The
registry JSON remains the source of truth; ``--check`` fails if this artifact
was not regenerated from the committed registry bytes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mathcase.connect.registered_replay import FLAGSHIPS


REGISTRY = ROOT / "reproduction" / "CASE_REGISTRY.json"
OUTPUT = ROOT / "visitor" / "case-index.js"
SCHEMA = "mathcase-visitor-case-index-v1"


def build() -> bytes:
    raw = REGISTRY.read_bytes()
    registry = json.loads(raw.decode("utf-8"))
    entries = []
    for row in registry["entries"]:
        pointers = row["pointers"]
        entries.append(
            {
                "id": row["id"],
                "title": row["title"],
                "status": row["status"],
                "capability": row["capability"],
                # Registry runnable means a package-local/top-level runner
                # exists.  A visitor may call it live only when the shared
                # adapter also names it; this keeps the board honest.
                "live_checker": row["id"] in FLAGSHIPS and row["status"] == "runnable",
                "purpose": row["purpose"],
                "path": row["path"],
                "source_url": (
                    "https://github.com/DarthCeltic/MathCase/tree/"
                    + registry["source_revision"] + "/" + row["path"]
                ),
                "readme": pointers.get("readme"),
                "replay_command": pointers.get("replay_command"),
                "evidence_class": row["evidence_class"],
            }
        )
    payload = {
        "schema": SCHEMA,
        "registry_schema": registry["schema"],
        "source_revision": registry["source_revision"],
        "registry_sha256": hashlib.sha256(raw).hexdigest(),
        "entries": entries,
    }
    # Keep the artifact valid in older browser parsers too; JSON escapes avoid
    # raw line-separator characters inside this JavaScript object literal.
    body = json.dumps(payload, ensure_ascii=True, indent=2, sort_keys=True)
    return ("window.MathCaseRegistryIndex = " + body + ";\n").encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="verify instead of writing")
    args = parser.parse_args()
    expected = build()
    if args.check:
        actual = OUTPUT.read_bytes() if OUTPUT.exists() else b""
        if actual != expected:
            print("FAIL_VISITOR_CASE_INDEX")
            return 1
        print(f"PASS_VISITOR_CASE_INDEX {len(json.loads(expected.decode('utf-8').split(' = ', 1)[1][:-2])['entries'])} cases")
        return 0
    OUTPUT.write_bytes(expected)
    print(f"WROTE_VISITOR_CASE_INDEX {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
