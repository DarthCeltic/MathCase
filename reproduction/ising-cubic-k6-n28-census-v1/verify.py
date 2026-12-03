"""Replay the derived six-vertex table for Markström's order-28 archive."""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import urllib.request
from pathlib import Path

import numpy as np


SOURCE_URL = "http://abel.math.umu.se/~klasm/Data/cubicavoidcycle/cubic_no4_8_n28.g6"
SOURCE_SHA256 = "b161afb05e68fa083ed2e5c3b66b562f019a7bf56a03dfec79b9259971983e13"
TABLE_SHA256 = "5a8cadee6111758a784297a748d2fce526123713453f4d1d022a2e9363d6b56f"
ROWS = 251
SUBSETS_PER_ROW = 376740


def _source_bytes(graph: Path | None) -> bytes:
    if graph is not None:
        data = graph.read_bytes()
    else:
        with urllib.request.urlopen(SOURCE_URL, timeout=30) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != SOURCE_SHA256:
        raise ValueError("graph6 source hash mismatch")
    return data


def _table_rows(table: Path) -> list[dict[str, str]]:
    data = table.read_bytes()
    if hashlib.sha256(data).hexdigest() != TABLE_SHA256:
        raise ValueError("derived-table.tsv hash mismatch (try the committed table)")
    rows = list(csv.DictReader((line for line in data.decode("utf-8").splitlines() if not line.startswith("#")), delimiter="\t"))
    if len(rows) != ROWS:
        raise ValueError(f"expected {ROWS} table rows, got {len(rows)}")
    required = {"line", *(f"h{2 * j}" for j in range(10)), *(f"m{2 * j}" for j in range(1, 9))}
    if not required.issubset(rows[0]):
        raise ValueError("derived table header is incomplete")
    return rows


def replay(graph: Path | None, table: Path) -> dict[str, object]:
    data = _source_bytes(graph)
    source_rows = data.splitlines()
    rows = _table_rows(table)
    if len(source_rows) != ROWS:
        raise ValueError(f"expected {ROWS} graph6 rows, got {len(source_rows)}")
    subsets = np.asarray(list(itertools.combinations(range(28), 6)), dtype=np.uint8)
    edge_columns = [
        subsets[:, a].astype(np.uint16) * 28 + subsets[:, b]
        for a, b in itertools.combinations(range(6), 2)
    ]
    lower = np.tril_indices(28, -1)
    positive: list[tuple[int, int, int]] = []
    for line_no, line in enumerate(source_rows, start=1):
        if len(line) != 64 or line[0] != 91:
            raise ValueError(f"invalid graph6 row {line_no}")
        encoded = np.frombuffer(line[1:], dtype=np.uint8) - 63
        bits = ((encoded[:, None] >> np.arange(5, -1, -1)) & 1).ravel()
        adjacency = np.zeros((28, 28), dtype=np.uint8)
        adjacency[lower] = bits
        adjacency += adjacency.T.copy()
        if not np.all(adjacency.sum(axis=1) == 3):
            raise ValueError(f"row {line_no} is not cubic")
        flat = adjacency.ravel()
        induced = np.zeros(len(subsets), dtype=np.uint8)
        for indices in edge_columns:
            induced += flat[indices]
        counts = np.bincount(9 - induced, minlength=10)
        expected = [int(rows[line_no - 1][f"h{2 * j}"]) for j in range(10)]
        if counts.tolist() != expected:
            raise ValueError(f"count mismatch on row {line_no}")
        for j in range(1, 9):
            margin = int(counts[j - 1]) * int(counts[j + 1]) - int(counts[j]) ** 2
            if margin != int(rows[line_no - 1][f"m{2 * j}"]):
                raise ValueError(f"margin mismatch on row {line_no}, cut {2 * j}")
            if margin > 0:
                positive.append((line_no, 2 * j, margin))
    return {
        "status": "PASS_ALL_251_INDEPENDENT_NUMPY_PAIR_COUNTS",
        "rows": ROWS,
        "subsets_per_row": len(subsets),
        "total": ROWS * len(subsets),
        "positive_rows": len({row for row, _, _ in positive}),
        "positive_triples": len(positive),
        "cuts": sorted({cut for _, cut, _ in positive}),
        "max_margin": list(max(positive, key=lambda item: item[2])),
        "source_sha256": SOURCE_SHA256,
        "table_sha256": TABLE_SHA256,
    }


def main() -> None:
    folder = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph", type=Path, help="local graph6 file; default fetches the pinned URL")
    parser.add_argument("--table", type=Path, default=folder / "derived-table.tsv")
    parser.add_argument("--expect", type=Path, help="compare the replay summary with this JSON")
    options = parser.parse_args()
    result = replay(options.graph, options.table)
    if options.expect is not None:
        expected = json.loads(options.expect.read_text(encoding="utf-8"))
        if expected != result:
            raise SystemExit("expected replay summary differs")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
