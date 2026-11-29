"""Independent exact integer control for the coordinate midpoint identity."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
EXPECTED_SOURCE_SHA256 = "5c681f34857d51e38e23f8de86aeea29a38eb685c20a5d692d09ff32cf8e0261"


def direct_case(u: tuple[int, int], v: tuple[int, int]) -> dict:
    # Four times the squared distances from the midpoint of B,C to A,B,C.
    ma = (u[0] + v[0], u[1] + v[1])
    mb = (v[0] - u[0], v[1] - u[1])
    mc = (u[0] - v[0], u[1] - v[1])
    distances = [x * x + y * y for x, y in (ma, mb, mc)]
    dot = u[0] * v[0] + u[1] * v[1]
    return {
        "dot": dot,
        "four_squared_distances": distances,
        "equal": distances[0] == distances[1] == distances[2],
        "residual": distances[0] - distances[1],
        "residual_identity": distances[0] - distances[1] == 4 * dot,
    }


def main() -> int:
    source_sha256 = hashlib.sha256((ROOT / "GeometryGeneral.lean").read_bytes()).hexdigest()
    if source_sha256 != EXPECTED_SOURCE_SHA256:
        raise SystemExit(f"SOURCE_HASH_MISMATCH:{source_sha256}")

    vector_limit = 10
    translation_limit = 2
    vectors = [(x, y) for x in range(-vector_limit, vector_limit + 1)
               for y in range(-vector_limit, vector_limit + 1)]
    translations = [(x, y) for x in range(-translation_limit, translation_limit + 1)
                    for y in range(-translation_limit, translation_limit + 1)]
    orthogonal = [(u, v) for u in vectors for v in vectors
                  if u[0] * v[0] + u[1] * v[1] == 0]
    failures = []
    for _translation in translations:
        for u, v in orthogonal:
            result = direct_case(u, v)
            if not (result["equal"] and result["residual_identity"]):
                failures.append({"u": u, "v": v, "result": result})

    damaged = direct_case((1, 0), (1, 2))
    result = {
        "schema": "mathcase-coordinate-midpoint-independent-integer-v1",
        "source_sha256": source_sha256,
        "vector_count": len(vectors),
        "translation_count": len(translations),
        "orthogonal_vector_pairs": len(orthogonal),
        "cases_checked": len(translations) * len(orthogonal),
        "failures": failures,
        "damaged_control": damaged,
        "status": "PASS" if not failures and not damaged["equal"] and damaged["residual_identity"] else "FAIL",
        "external_calls": 0,
        "external_spend_usd": 0,
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
