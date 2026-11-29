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


def coordinate_case(a: tuple[int, int], u: tuple[int, int], v: tuple[int, int]) -> dict:
    """Compute the same values from translated vertices, not only vectors."""
    b = (a[0] + u[0], a[1] + u[1])
    c = (a[0] + v[0], a[1] + v[1])
    two_m = (b[0] + c[0], b[1] + c[1])
    two_a = (2 * a[0], 2 * a[1])
    two_b = (2 * b[0], 2 * b[1])
    two_c = (2 * c[0], 2 * c[1])
    distances = [
        (two_m[0] - point[0]) ** 2 + (two_m[1] - point[1]) ** 2
        for point in (two_a, two_b, two_c)
    ]
    return {
        "four_squared_distances": distances,
        "equal": distances[0] == distances[1] == distances[2],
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
    coordinate_mismatches = []
    nondegenerate_cases = 0
    zero_side_cases = 0
    for translation in translations:
        for u, v in orthogonal:
            vector_result = direct_case(u, v)
            coordinate_result = coordinate_case(translation, u, v)
            if u != (0, 0) and v != (0, 0):
                nondegenerate_cases += 1
            else:
                zero_side_cases += 1
            if not (vector_result["equal"] and vector_result["residual_identity"]):
                failures.append({"translation": translation, "u": u, "v": v, "result": vector_result})
            if coordinate_result["four_squared_distances"] != vector_result["four_squared_distances"]:
                coordinate_mismatches.append({
                    "translation": translation,
                    "u": u,
                    "v": v,
                    "vector": vector_result,
                    "coordinates": coordinate_result,
                })

    damaged = direct_case((1, 0), (1, 2))
    shifted_origin = coordinate_case((7, -3), (1, 0), (0, 2))
    result = {
        "schema": "mathcase-coordinate-midpoint-independent-integer-v1",
        "checker": Path(__file__).name,
        "source_sha256": source_sha256,
        "vector_count": len(vectors),
        "translation_count": len(translations),
        "orthogonal_vector_pairs": len(orthogonal),
        "cases_checked": len(translations) * len(orthogonal),
        "nondegenerate_cases": nondegenerate_cases,
        "zero_side_cases": zero_side_cases,
        "failures": failures,
        "coordinate_mismatches": coordinate_mismatches,
        "damaged_control": damaged,
        "shifted_origin_control": shifted_origin,
        "status": "PASS" if not failures and not coordinate_mismatches and not damaged["equal"] and damaged["residual_identity"] and shifted_origin["equal"] else "FAIL",
        "external_calls": 0,
        "external_spend_usd": 0,
        "scope": "finite integer-coordinate control only; not a new Lean proof",
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
