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
from mathcase.connect.claim_labels import connector_labels
from mathcase.connect import registered_replay, registry as registry_reader


REGISTRY = ROOT / "reproduction" / "CASE_REGISTRY.json"
OUTPUT = ROOT / "visitor" / "case-index.js"
SCHEMA = "mathcase-visitor-case-index-v1"

# These live catalog connectors intentionally sit outside the 79-directory
# reproduction registry.  The visitor still needs to discover them, but the
# metadata must say exactly what they are: a bounded connector, not an
# archived package and not an implicit proof.
CONNECTOR_CASES = {
    "egyptian-fractions": {
        "title": "Check a unit-fraction identity",
        "purpose": "Exact equality for one supplied 4/n unit-fraction identity under the stated denominator scope.",
        "category": "number theory",
        "source_path": "mathcase/connect/fractions.py",
    },
    "right-triangle-midpoint": {
        "title": "Check a right triangle's midpoint",
        "purpose": "Exact integer-coordinate check for the midpoint relation under the right-triangle assumptions.",
        "category": "geometry",
        "source_path": "mathcase/connect/midpoint.py",
    },
    "rational-arithmetic": {
        "title": "Check an exact rational equality",
        "purpose": "Exact equality of a closed rational expression; no Lean or provider process is started by this connector.",
        "category": "arithmetic",
        "source_path": "mathcase/connect/receipt_tools.py",
    },
    "linear-integer-implication": {
        "title": "Prove an integer linear implication or find a counterexample",
        "purpose": "Bounded typed integer-inequality check with satisfiable premises and an explicit counterexample when false.",
        "category": "formal arithmetic",
        "source_path": "mathcase/connect/linear_smt.py",
    },
    "kit-order": {
        "title": "Find the minimum whole-pack order for usable kits",
        "purpose": "Exact finite pack-order calculation under the stated usable-yield assumptions.",
        "category": "everyday arithmetic",
        "source_path": "mathcase/connect/kit_order.py",
    },
    "finite-binomial-probability": {
        "title": "Check an exact fair-trial probability",
        "purpose": "Exact C(n,k)/2^n probability for independent fair Bernoulli trials; not an empirical-frequency claim.",
        "category": "probability",
        "source_path": "mathcase/connect/probability.py",
    },
    "polynomial-derivative": {
        "title": "Check an exact derivative of a polynomial",
        "purpose": "Exact derivative of a finite integer-coefficient polynomial at a rational point.",
        "category": "calculus",
        "source_path": "mathcase/connect/calculus.py",
    },
    "orbital-escape-speed-squared": {
        "title": "Check a units-aware orbital model relation",
        "purpose": "Exact v^2 = 2 mu/r calculation in SI units under a stated two-body model; not a measured trajectory prediction.",
        "category": "physical model",
        "source_path": "mathcase/connect/orbital.py",
    },
}

CONNECTOR_EXAMPLES = {
    "egyptian-fractions": {"n": "157", "denominators": ["40", "2094", "6575160"]},
    "right-triangle-midpoint": {"A": [0, 0], "B": [1, 0], "C": [0, 2]},
    "rational-arithmetic": {"claim": "(7/12 + 5/18) * 36 = 31"},
    "linear-integer-implication": {
        "kind": "universally_quantified_affine_integer_inequality",
        "variables": [
            {"name": "x", "type": "Int", "lower": 0, "upper": 10},
            {"name": "y", "type": "Int", "lower": 0, "upper": 10},
        ],
        "premises": [{
            "type": "affine_integer_inequality",
            "coefficients": {"x": 1, "y": -1},
            "relation": "<=",
            "constant": 0,
        }],
        "conclusion": {
            "type": "affine_integer_inequality",
            "coefficients": {"x": 2, "y": -2},
            "relation": "<=",
            "constant": 0,
        },
    },
    "kit-order": {"target_kits": 120, "on_hand_kits": 9, "kits_per_pack": 18, "unusable_per_pack": 3, "loss_assumption": "fixed-per-pack"},
    "finite-binomial-probability": {"n": 4, "k": 2, "expected_numerator": "3", "expected_denominator": "8"},
    "polynomial-derivative": {"coefficients": [1, 0, 1], "x": {"numerator": 2, "denominator": 1}, "expected": {"numerator": 4, "denominator": 1}},
    "orbital-escape-speed-squared": {"mu_m3_s2": "398600441800000", "radius_m": "7000000", "expected_numerator": "3986004418", "expected_denominator": "35"},
}


def build() -> bytes:
    raw = REGISTRY.read_bytes()
    registry = json.loads(raw.decode("utf-8"))
    entries = []
    for row in registry["entries"]:
        pointers = row["pointers"]
        bridge = registered_replay.describe(row["id"]) if row["id"] in registered_replay.BRIDGE_RECORDS else None
        package_revision = None
        if bridge is not None:
            source = bridge.get("source") or {}
            candidate = source.get("package_revision")
            if isinstance(candidate, str) and candidate:
                package_revision = candidate
        entry = {
            "id": row["id"],
            "title": row["title"],
            "status": row["status"],
            "capability": row["capability"],
            # Registry runnable means a package-local/top-level runner
            # exists.  A visitor may call it live only when the shared
            # adapter also names it; this keeps the board honest.
            "live_checker": registered_replay.is_live(row["id"]) and row["status"] == "runnable",
            "purpose": row["purpose"],
            "path": row["path"],
            "source_url": (
                "https://github.com/DarthCeltic/MathCase/tree/"
                + (package_revision or registry["source_revision"]) + "/" + row["path"]
            ),
            "readme": pointers.get("readme"),
            "replay_command": pointers.get("replay_command"),
            "evidence_files": pointers.get("evidence", []),
            # Keep the receipt contract next to the status and replay
            # pointer.  The visitor must be able to tell a package-native
            # archive from a live route before opening it.
            "receipt_format": pointers.get("receipt_format"),
            "evidence_class": row["evidence_class"],
            # Keep package-v1 status beside the replay pointer.  The browser
            # may explain a recorded checker, but it must not turn that
            # metadata into a live execution route.
            "package_contract": registry_reader.package_contract_summary(row.get("package_contract")),
            "claim_class": row["claim_class"],
            "check_class": row["check_class"],
        }
        if bridge is not None:
            entry["replay_command"] = " ".join(bridge["command"])
            entry["receipt_format"] = bridge.get("receipt_format")
            entry["bridge"] = {
                "command": bridge["command"],
                "input_schema": bridge.get("input_schema"),
                "receipt_format": bridge.get("receipt_format"),
                "evidence_class": bridge.get("evidence_class"),
                "claim_class": row["claim_class"],
                "check_class": row["check_class"],
                "source": bridge.get("source"),
                "toolchain": bridge.get("toolchain"),
                "claim_boundary": bridge.get("claim_boundary"),
            }
        entries.append(entry)
    # The catalog has a small number of live, provider-free connectors that
    # predate the reproduction registry.  Keep them discoverable in the same
    # index, but mark their provenance distinctly so they cannot be mistaken
    # for package directories or package-local replays.
    for case_id, meta in CONNECTOR_CASES.items():
        entries.append(
            {
                "id": case_id,
                "title": meta["title"],
                "status": "connector-only",
                "capability": "live-connector",
                "kind": "connector-only",
                "live_checker": True,
                "purpose": meta["purpose"],
                "category": meta["category"],
                "path": meta["source_path"],
                "source_url": (
                    "https://github.com/DarthCeltic/MathCase/blob/"
                    + registry["source_revision"] + "/" + meta["source_path"]
                ),
                "readme": None,
                "replay_command": "Use the shared MCP mathcase_check_case or scripts/mathcase_case_cli.py check command.",
                "cli_command": "python -B scripts/mathcase_case_cli.py check " + case_id + " --inputs-file case-inputs.json",
                "example_input": CONNECTOR_EXAMPLES[case_id],
                "receipt_format": {
                    "kind": "connector-native",
                    "extensions": [".json"],
                    "verification": "Run the bounded shared checker, then replay its returned native receipt.",
                },
                "evidence_class": ["exact-finite-computation", "connector-receipt"],
                **connector_labels(case_id),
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
