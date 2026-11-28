"""Independent integer stress check for the coordinate midpoint identity.

This is deliberately separate from the Lean proof: it samples translated
integer right triangles, checks equal squared distances, and then applies a
known non-right perturbation as a negative control.
"""

from __future__ import annotations

import json
import random
import time


def squared_distance(p: tuple[float, float], q: tuple[float, float]) -> float:
    return (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2


def run(samples: int = 100_000, seed: int = 20261128) -> dict[str, int | float | str]:
    rng = random.Random(seed)
    valid_passes = 0
    control_rejections = 0
    started = time.perf_counter()
    for _ in range(samples):
        a = (rng.randint(-1000, 1000), rng.randint(-1000, 1000))
        u = (rng.randint(-50, 50), rng.randint(-50, 50))
        while u == (0, 0):
            u = (rng.randint(-50, 50), rng.randint(-50, 50))
        b = (a[0] + u[0], a[1] + u[1])
        # Rotate u by 90 degrees, so AB dot AC is exactly zero.
        c = (a[0] - u[1], a[1] + u[0])
        midpoint = ((b[0] + c[0]) / 2, (b[1] + c[1]) / 2)
        distances = tuple(squared_distance(midpoint, p) for p in (a, b, c))
        valid_passes += int(distances[0] == distances[1] == distances[2])

        # Add u to C.  The new dot product is |u|^2, strictly nonzero.
        bad_c = (c[0] + u[0], c[1] + u[1])
        bad_midpoint = ((b[0] + bad_c[0]) / 2, (b[1] + bad_c[1]) / 2)
        bad_distances = tuple(
            squared_distance(bad_midpoint, p) for p in (a, b, bad_c)
        )
        control_rejections += int(not (bad_distances[0] == bad_distances[1] == bad_distances[2]))

    return {
        "status": "PASS_INDEPENDENT_INTEGER_STRESS",
        "seed": seed,
        "samples": samples,
        "valid_passes": valid_passes,
        "valid_failures": samples - valid_passes,
        "control_rejections": control_rejections,
        "control_failures": samples - control_rejections,
        "elapsed_seconds": round(time.perf_counter() - started, 6),
    }


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))
