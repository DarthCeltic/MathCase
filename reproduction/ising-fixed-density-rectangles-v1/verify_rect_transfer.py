"""Fail-closed verifier for the rectangular half-filling transfer outputs."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


EXPECTED = {
    (6, 8): {"0": 2, "6": 192, "8": 1056, "10": 1536, "12": 20504},
    (6, 10): {"0": 2, "6": 240, "8": 1680, "10": 1920, "12": 32850},
    (8, 6): {"0": 2, "6": 192, "8": 1056, "10": 1536, "12": 20504},
    (8, 10): {"0": 2, "6": 320, "8": 3040, "10": 2560, "12": 59680},
    (10, 8): {"0": 2, "6": 320, "8": 3040, "10": 2560, "12": 59680},
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("receipts", nargs="+", type=Path)
    args = parser.parse_args()
    checks: list[bool] = []
    rows = []
    seen: list[tuple[int, int]] = []
    for path in args.receipts:
        data = json.loads(path.read_text(encoding="utf-8"))
        r = int(data.get("rows", -1))
        c = int(data.get("cols", -1))
        expected = EXPECTED.get((r, c))
        checks.extend(
            [
                data.get("schema") == "mathcase-ising-rect-low-boundary-transfer-v1",
                data.get("status") == "PASS_EXACT_RECT_LOW_BOUNDARY_TRANSFER",
                data.get("N") == r * c,
                data.get("target_ones") == r * c // 2,
                expected is not None,
            ]
        )
        if expected is not None:
            counts = data.get("boundary_counts", {})
            parsed = {str(key): int(value) for key, value in counts.items()}
            n = r * c
            checks.extend(
                [
                    all(parsed.get(key, -1) == value for key, value in expected.items()),
                    all(value == 0 for key, value in parsed.items() if key not in expected),
                    parsed.get("8", -1) == n * n // 2 - 2 * n,
                    parsed.get("10", -1) == 32 * n,
                    parsed.get("12", -1) >= 2 * n * (2 * n - 32),
                    parsed.get("10", -1) ** 2 < parsed.get("8", -1) * parsed.get("12", -1),
                ]
            )
        seen.append((r, c))
        rows.append({"path": path.name, "rows": r, "cols": c, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    checks.append(sorted(seen) == [(6, 8), (6, 10), (8, 6), (8, 10), (10, 8)])
    result = {
        "schema": "mathcase-ising-rect-low-boundary-transfer-verification-v1",
        "checker": Path(__file__).name,
        "checker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "rows": rows,
        "checks": {"count": len(checks), "passed": sum(checks), "required_conditions": checks},
        "status": "PASS_RECT_LOW_BOUNDARY_TRANSFER_VERIFICATION" if all(checks) else "FAIL",
        "scope": "compiled exact half-filled rectangular torus controls at 6x8, 6x10, 8x6, 8x10, and 10x8; no asymptotic claim",
        "external_calls": 0,
        "external_spend_usd": 0,
    }
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["status"].startswith("PASS_") else 1


if __name__ == "__main__":
    raise SystemExit(main())
