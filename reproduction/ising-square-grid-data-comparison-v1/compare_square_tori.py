"""Compare exact square-torus coefficients with the original zero-field tables."""

from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path


SOURCE_PAGE = "http://abel.math.umu.se/~klasm/Data/ising/"
DATA_PAPER = "https://doi.org/10.1103/PhysRevE.69.046104"
BIVARIATE_PAPER = "https://doi.org/10.1016/j.dam.2009.02.021"
SHA256 = {
    4: "fc82efd4d89714b178e2fb6986383af459f622baf2e93ee3bc478d5cd5c46312",
    8: "8bdb3bbcf23448cc13039f45cf2ac60ea6410c1193394ed3b983d2dc2c339823",
}
HALF_FILL_FIXTURE = {8: 1920, 10: 2048, 12: 37504}


def load_reference(folder: Path, size: int) -> dict[int, int]:
    name = f"ising_x_c{size}xc{size}.dat.gz"
    raw = (folder / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256[size]:
        raise ValueError(f"Archive fingerprint mismatch for {name}")
    rows = gzip.decompress(raw).decode("ascii").splitlines()
    if rows[-1].split() != ["0", "0"]:
        raise ValueError(f"Missing end marker for {name}")
    coefficients = {}
    for row in rows[:-1]:
        value, energy = map(int, row.split())
        if value <= 0 or energy in coefficients:
            raise ValueError(f"Invalid or duplicate coefficient for {name}")
        coefficients[energy] = value
    if sum(coefficients.values()) != 1 << (size * size):
        raise ValueError(f"Incorrect state total for {name}")
    return coefficients


def joint_counts(size: int, cap: int) -> Counter:
    """Count by equal-spin edges and marked sites on a labelled square torus.

    Flip one checkerboard sublattice so an equal-spin edge in the original
    board is a disagreeing edge in the transfer. The extra index retains
    the marked-site count in the original board.
    """
    masks = tuple(range(1 << size))
    all_bits = masks[-1]
    distance = [[(a ^ b).bit_count() for b in masks] for a in masks]
    horizontal = [
        (mask ^ (((mask << 1) | (mask >> (size - 1))) & all_bits)).bit_count()
        for mask in masks
    ]
    checker = sum(1 << column for column in range(0, size, 2))
    marks = (
        [(mask ^ checker).bit_count() for mask in masks],
        [(mask ^ (all_bits ^ checker)).bit_count() for mask in masks],
    )
    transitions = [
        sorted((horizontal[following] + distance[prior][following], following) for following in masks)
        for prior in masks
    ]
    totals = Counter()
    for first in masks:
        if horizontal[first] > cap:
            continue
        partial = Counter({(first, horizontal[first], marks[0][first]): 1})
        closure = distance[first]
        for row in range(1, size):
            following_states = Counter()
            row_marks = marks[row % 2]
            for (prior, deficit, filled), ways in partial.items():
                for cost, following in transitions[prior]:
                    new_deficit = deficit + cost
                    if new_deficit > cap:
                        break
                    # Future vertical comparisons must close the row-cycle.
                    if new_deficit + closure[following] <= cap:
                        following_states[following, new_deficit, filled + row_marks[following]] += ways
            partial = following_states
        for (last, deficit, filled), ways in partial.items():
            totals[deficit + closure[last], filled] += ways
    return totals


def direct_joint_4() -> Counter:
    size = 4
    edges = []
    for row in range(size):
        for column in range(size):
            origin = row * size + column
            edges.append((origin, row * size + (column + 1) % size))
            edges.append((origin, ((row + 1) % size) * size + column))
    result = Counter()
    for board in range(1 << (size * size)):
        deficit = sum(((board >> a) & 1) == ((board >> b) & 1) for a, b in edges)
        result[deficit, board.bit_count()] += 1
    return result


def compare_row(size: int, cap: int, joint: Counter, external: dict[int, int]) -> None:
    edges = 2 * size * size
    if any(d < 0 or d > cap for d, _ in joint):
        raise ValueError(f"Computed bin outside the comparison range for side {size}")
    marginal = Counter()
    for (deficit, filled), count in joint.items():
        if joint[deficit, size * size - filled] != count:
            raise ValueError(f"Spin-flip symmetry failed for side {size}")
        marginal[deficit] += count
    for deficit in range(cap + 1):
        energy = 2 * deficit - edges
        if marginal[deficit] != external.get(energy, 0):
            raise ValueError(f"Zero-field mismatch for side {size}, energy {energy}")


def check(folder: Path) -> dict:
    reference4 = load_reference(folder, 4)
    reference8 = load_reference(folder, 8)
    full4 = joint_counts(4, 32)
    if full4 != direct_joint_4():
        raise ValueError("Direct enumeration differs from the complete 4x4 transfer")
    compare_row(4, 32, full4, reference4)
    low8 = joint_counts(8, 12)
    compare_row(8, 12, low8, reference8)
    half8 = {d: low8[d, 32] for d in HALF_FILL_FIXTURE}
    if half8 != HALF_FILL_FIXTURE:
        raise ValueError("8x8 M=0 coefficients differ from the MathCase fixture")

    changed = dict(reference8)
    changed[-112] += 1
    changed[-108] -= 1
    try:
        compare_row(8, 12, low8, changed)
    except ValueError as error:
        if "Zero-field mismatch" not in str(error):
            raise
    else:
        raise ValueError("An altered zero-field coefficient passed the comparison")

    return {
        "status": "PASS_FINITE_ISING_SOURCE_COMPARISON",
        "authors_data_page": SOURCE_PAGE,
        "zero_field_paper": DATA_PAPER,
        "bivariate_paper": BIVARIATE_PAPER,
        "archive_sha256": {f"{size}x{size}": digest for size, digest in SHA256.items()},
        "comparison_4x4": {
            "complete_energy_bins": 33,
            "assignments_in_direct_enumeration": 65536,
            "joint_direct_and_transfer": "MATCH",
            "zero_field_marginal": "MATCH",
        },
        "comparison_8x8": {
            "energy_range": [-128, -104],
            "bins_including_zeros": 13,
            "zero_field_marginal": "MATCH",
            "selected_bins": [
                {"cut_edges": 128 - d, "energy": 2 * d - 128, "M_zero": half8[d],
                 "all_magnetizations": sum(low8[d, k] for k in range(65))}
                for d in (12, 10, 8)
            ],
            "M_zero_log_concavity_margin": half8[8] * half8[12] - half8[10] ** 2,
            "zero_field_log_concavity_margin": reference8[-112] * reference8[-104] - reference8[-108] ** 2,
        },
        "altered_reference_with_preserved_total": "REJECTED",
        "scope": "Finite coefficient comparison for 4x4 and the low-energy range of 8x8",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_folder", type=Path)
    options = parser.parse_args()
    try:
        result = check(options.archive_folder)
    except (OSError, IndexError, ValueError) as error:
        parser.exit(1, f"Comparison failed: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
