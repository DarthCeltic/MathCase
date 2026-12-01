#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_antipodal


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("usage: make_damage.py authentic.json damaged.json")
    obj = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    obj["certificate"]["antipodal_bound_before_integrality"] = "41"
    obj["receipt_sha256"] = hashlib.sha256(check_antipodal.canonical_bytes(obj)).hexdigest()
    output = Path(sys.argv[2])
    try:
        with output.open("xb") as handle:
            handle.write(check_antipodal.receipt_bytes(obj))
    except FileExistsError:
        print(f"REPLAY_FAILED: output exists: {output}")
        return 2
    except OSError as error:
        print(f"REPLAY_FAILED: cannot write output: {error}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
