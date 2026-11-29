"""Check the archived unrestricted Weak-Schur CSP result without searching."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).parent
RESULT = ROOT / "result.json"
EXPECTED_SOURCES = {
    "rowley": "dadba1c3277c9b360693b23f9309174c92128002785b2752d916b34db4c61e63",
    "vicenzi": "2393698ef49eba4b100b3e048e2ddc28c7db99d99cfa525ba3ba7450d0f35c0b",
}


def need(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FAIL: {message}")


def main() -> int:
    data = json.loads(RESULT.read_text(encoding="utf-8"))
    need(data.get("schema") == "mathcase-weak-schur-replay-v1", "schema")
    witnesses = data.get("witnesses")
    need(isinstance(witnesses, dict) and set(witnesses) == set(EXPECTED_SOURCES), "seed set")
    for name, expected_source in EXPECTED_SOURCES.items():
        row = witnesses[name]
        need(row.get("source_sha256") == expected_source, f"{name} source pin")
        checked = row.get("witness_check", {})
        need(checked.get("n") == 207, f"{name} control size")
        need(checked.get("admissible_pairs") == 10609, f"{name} pair count")
        need(checked.get("monochromatic") == 0, f"{name} valid 207 control")
        positive = row.get("positive_207_search_control", {})
        need(positive.get("status") == "SAT", f"{name} positive search control")
        need(positive.get("candidate_check", {}).get("monochromatic") == 0,
             f"{name} candidate control")
        search = row.get("208_search")
        need(isinstance(search, list) and len(search) == 1, f"{name} search row")
        result = search[0]
        need(result.get("n") == 208 and result.get("fixed_prefix") == 0,
             f"{name} unrestricted scope")
        need(result.get("node_cap") == 200000 and result.get("nodes") == 200000,
             f"{name} exact node cap")
        need(result.get("status") == "UNKNOWN_NODE_LIMIT", f"{name} status")
        need("candidate" not in result, f"{name} unexpected candidate")

    negative = data.get("negative_controls", {})
    corrupt = negative.get("corrupt_207_expected_conflict", {})
    need(corrupt.get("monochromatic") == 8 and corrupt.get("first_conflict")[:3] == [1, 2, 3],
         "damaged control")
    repeated = negative.get("allowed_equal_addends_1_plus_1", {})
    need(repeated.get("n") == 2 and repeated.get("monochromatic") == 0,
         "repeated-addend control")
    need(data.get("maximum_agreement_after_color_permutation") == 191,
         "seed comparison")
    print("PASS: archived unrestricted CSP result and controls")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
