"""Match the original M31 membership table to the public family certificate."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path


def verify_selection(table: Path, certificate: Path) -> dict:
    proof = json.loads(certificate.read_bytes())
    data = table.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != proof["input_hashes"]["source_candidate_membership_tsv_sha256"]:
        raise ValueError("Membership table digest differs from the family certificate")

    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8")), delimiter="\t"))
    residues = {int(row["branch_residue_mod_2_31"]) for row in rows}
    if len(rows) != 3860 or len(residues) != len(rows):
        raise ValueError("Expected 3,860 distinct membership rows")

    selected = {
        int(row["branch_residue_mod_2_31"]): (
            int(row["profile_steps"]),
            int(row["direct_first_descent_within_1024"]),
        )
        for row in rows
        if row["matching_m_levels"] == "none"
    }
    families = proof["rows"]
    expected = {
        row["residue"]: (row["m31_profile_odd_inputs"], row["first_drop_step"])
        for row in families
    }
    if len(selected) != 860 or len(expected) != len(families) or selected != expected:
        raise ValueError("The selected residues, profiles, or drop steps differ from the family certificate")

    return {
        "status": "PASS_SAVED_M31_SELECTION",
        "candidate_rows": len(rows),
        "selected_families": len(selected),
        "table_sha256": digest,
    }


def main() -> None:
    folder = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--table", type=Path, default=folder / "candidate-membership.tsv")
    options = parser.parse_args()
    try:
        result = verify_selection(options.table, folder.parent / "family-certificate.json")
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Selection replay failed: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
