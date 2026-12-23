"""Build the machine-readable registry for every reproduction package.

The registry is deliberately derived from the package tree and a small set of
public indexes.  It does not rewrite package receipts or guess that a package
is executable merely because a script happens to be present.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import subprocess
import tarfile
import sys
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mathcase.connect.claim_labels import classify
from mathcase.connect.research_evidence import fetch_formal_index

OUTPUT = ROOT / "reproduction" / "CASE_REGISTRY.json"
DOC_OUTPUT = ROOT / "docs" / "CASE_REGISTRY.md"
REGISTRY_SCHEMA = "mathcase-case-registry-v1"
BRIDGE_RECORD_PATH = ROOT / "reproduction" / "CASE_BRIDGE.json"
EXTERNAL_IDS_PATH = ROOT / "reproduction" / "CASE_EXTERNAL_IDS.json"

REFERENCE_FILES = (
    "reproduction/CASE_CATALOG.md",
    "reproduction/README.md",
    "README.md",
    "DATASETS.md",
    "docs/MATHCASE-WIKI.md",
    "docs/MATHCASE_RESEARCH_ROADMAP.md",
    "docs/diagnostics/README.md",
)
RUNNER_FILES = ("scripts/run_public_case.py", "scripts/run_frontier_case.py")
SCRIPT_SUFFIXES = {".py", ".go", ".lean", ".sh", ".ps1", ".js", ".cpp"}
RECEIPT_WORDS = ("receipt", "manifest", "verification", "status", "checkpoint", "result")
INPUT_DIRS = {"input", "inputs", "fixture", "fixtures", "data", "sources"}
INPUT_SUFFIXES = {".g6", ".graph6", ".tsv", ".seq", ".json", ".jsonl", ".txt", ".csv", ".yaml", ".yml"}

# Offline fixtures used by connector tests are not research packages.  Keep
# them outside the public registry so a test corpus cannot become an orphaned
# catalog row or change the published package count.
EXCLUDED_REPRODUCTION_DIRS = {"formal-index-v1"}

# These packages intentionally preserve audit tables, source checks, inventories,
# or search records rather than a package-native receipt.  Keep the distinction
# explicit in the registry instead of making a result file look like an input or
# pretending that a shared receipt adapter can replay it.  Paths are reviewed
# package-local names and are fail-closed if a future edit removes one.
RETAINED_EVIDENCE = {
    "collatz-23-14-monotone-envelope-v1": (
        "basis-run.json",
        "small-audit.json",
        "small-crosscheck.json",
    ),
    "collatz-parity-basis-audit-v1": (
        "evidence/screen-v1-failure-audit.json",
        "evidence/screen-v1-invalid.json",
        "evidence/screen-v2.json",
        "evidence/screen-v3-byte-binding.json",
        "evidence/screen-v3.json",
        "evidence/screen-v3.original-crlf.bin",
    ),
    "collatz-window-atlas-v1": (
        "atlas-12-12.json",
        "atlas-16-8.json",
        "atlas-8-16.json",
        "affine-audit-12-12.csv",
        "affine-audit-16-8.csv",
        "affine-audit-8-16.csv",
    ),
    "egyptian-fractions-v9": ("inventory.json",),
    "ising-fixed-cardinality-log-concavity-v1": (
        "replay/formulas-final.json",
        "controls/altered-coefficient-control.json",
    ),
    "intake-antedb-v1": ("checks.json",),
    "intake-equational-theories-v1": ("checks.json",),
    "intake-fungrim-v1": ("checks.json",),
    "intake-leaps-in-bounds-v1": ("records.json",),
    "ising-square-grid-data-comparison-v1": ("comparison.json",),
    "mcp-question-coverage-v1": ("audit-summary-1.9.0.json",),
    "riemann-source-audit-v1": ("source-check.json",),
    "weak-schur-5-candidate-checker-v1": ("adaptive-run.json",),
}


def _retained_evidence(package_id: str, package: Path) -> list[str]:
    """Return explicitly reviewed non-receipt evidence paths for a package."""
    paths: list[str] = []
    for relative in RETAINED_EVIDENCE.get(package_id, ()):
        path = package / Path(relative)
        if not path.is_file():
            raise RuntimeError(f"retained evidence path is missing: {package_id}/{relative}")
        paths.append(_relative(path))
    return paths


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _relative(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def _path_order(path: Path) -> tuple[tuple[str, ...], tuple[str, ...]]:
    # Match the published component-wise order on every OS, including case ties.
    return tuple(part.casefold() for part in path.parts), path.parts


def _git_revision() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
            encoding="utf-8", errors="strict", stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return "working-tree"


def _tracked_duplicate_audit() -> dict:
    """Return a conservative exact-byte duplicate summary for tracked files.

    The generated registry is excluded so adding this index cannot create a
    self-referential change in its own audit.  Historical receipts, logs and
    package-local copies remain counted: the point is inventory, not deletion.
    """
    try:
        raw = subprocess.check_output(
            ["git", "ls-files", "-z"], cwd=ROOT, stderr=subprocess.DEVNULL
        )
    except (OSError, subprocess.CalledProcessError):
        return {"hash_groups": 0, "participating_files": 0, "extra_files": 0, "groups": []}
    excluded = {"reproduction/CASE_REGISTRY.json", "docs/CASE_REGISTRY.md"}
    # Hash the committed revision, not the checkout bytes.  On Windows a
    # text checkout may be CRLF while the pinned Git blobs are LF; using the
    # worktree here makes the generated registry vary by checkout settings.
    # A single archive keeps this deterministic without spawning one Git
    # process per tracked file.  Fall back to the worktree only outside Git.
    committed_bytes: dict[str, bytes] = {}
    try:
        archive = subprocess.check_output(
            ["git", "archive", "--format=tar", "HEAD"],
            cwd=ROOT,
            stderr=subprocess.DEVNULL,
        )
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tar:
            for member in tar.getmembers():
                if not member.isfile():
                    continue
                stream = tar.extractfile(member)
                if stream is not None:
                    committed_bytes[member.name] = stream.read()
    except (OSError, subprocess.CalledProcessError, tarfile.TarError):
        committed_bytes = {}
    by_hash: dict[str, list[str]] = {}
    for encoded in raw.split(b"\0"):
        if not encoded:
            continue
        relative = encoded.decode("utf-8")
        if relative in excluded:
            continue
        path = ROOT / relative
        if not path.is_file():
            continue
        payload = committed_bytes.get(relative)
        if payload is None:
            payload = path.read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        by_hash.setdefault(digest, []).append(relative)
    groups = [
        {"sha256": digest, "count": len(paths), "paths": sorted(paths)}
        for digest, paths in by_hash.items() if len(paths) > 1
    ]
    groups.sort(key=lambda group: (-group["count"], group["sha256"]))
    return {
        "hash_groups": len(groups),
        "participating_files": sum(group["count"] for group in groups),
        "extra_files": sum(group["count"] - 1 for group in groups),
        "groups": groups[:20],
    }


def _title_and_purpose(readme: Path | None, package_id: str) -> tuple[str, str]:
    if readme is None:
        return package_id.replace("-", " ").title(), "Package has no root README; inspect its retained evidence files."
    text = _read(readme)
    heading = next((line.strip()[1:].strip() for line in text.splitlines() if line.startswith("# ")), "")
    paragraphs = [
        re.sub(r"[`*_]", "", line.strip())
        for line in text.splitlines()
        if line.strip() and not line.startswith("#") and not line.startswith("-") and not line.startswith("|")
    ]
    purpose = " ".join(paragraphs[:3]).strip()
    purpose = re.sub(r"\s+", " ", purpose)
    if len(purpose) > 280:
        purpose = purpose[:277].rstrip() + "..."
    return heading or package_id.replace("-", " ").title(), purpose or "See the package README and retained replay files."


def _candidate_files(package: Path, words: Iterable[str], suffixes: set[str] | None = None) -> list[str]:
    found: list[str] = []
    for path in sorted(package.rglob("*"), key=_path_order):
        if not path.is_file() or (suffixes is not None and path.suffix.lower() not in suffixes):
            continue
        lowered = path.name.casefold()
        if any(word in lowered for word in words):
            found.append(_relative(path))
    return found


def _entrypoints(files: list[Path]) -> list[str]:
    candidates: list[str] = []
    for path in files:
        if path.suffix.lower() not in SCRIPT_SUFFIXES:
            continue
        name = path.name.casefold()
        if any(word in name for word in ("replay", "verify", "check", "audit", "runner", "count")):
            candidates.append(_relative(path))
    def priority(path: str) -> tuple[int, str]:
        name = Path(path).name.casefold()
        if name.startswith("replay"):
            return (0, path)
        if name.startswith("verify"):
            return (1, path)
        if name.startswith("check"):
            return (2, path)
        if name.startswith("audit"):
            return (3, path)
        return (4, path)

    return sorted(candidates, key=priority)


def _inputs(package: Path, files: list[Path]) -> list[str]:
    found: list[str] = []
    for path in files:
        if path.suffix.lower() not in INPUT_SUFFIXES:
            continue
        parts = {part.casefold() for part in path.relative_to(package).parts[:-1]}
        name = path.name.casefold()
        if parts & INPUT_DIRS or not any(word in name for word in RECEIPT_WORDS + ("output", "result", "log", "stdout", "stderr")):
            found.append(_relative(path))
    return found[:24]


def _receipts(files: list[Path]) -> list[str]:
    found: list[str] = []
    for path in files:
        name = path.name.casefold()
        replay_json = path.suffix.casefold() == ".json" and "replay" in name
        if (
            path.suffix.casefold() not in SCRIPT_SUFFIXES
            and (any(word in name for word in RECEIPT_WORDS) or replay_json)
        ):
            found.append(_relative(path))
    return found[:24]


def _receipt_format(receipts: list[str]) -> dict[str, object]:
    """Describe the native receipt boundary without guessing a schema.

    Package receipts are deliberately not normalized into the shared envelope
    here.  The registry only records what a reviewer can expect to find and
    where the package-local verifier is documented.
    """
    extensions = sorted({Path(path).suffix.casefold() for path in receipts if Path(path).suffix})
    return {
        "kind": "package-native" if receipts else "package-native-undisclosed",
        "extensions": extensions,
        "verification": (
            "Use the package README and its pinned checker; the shared adapter does not infer this schema."
            if receipts
            else "No package-native receipt file is tracked; use the explicit evidence pointers and package README."
        ),
    }


def _package_contract(package: Path, package_id: str) -> dict[str, object] | None:
    """Project the package-v1 contract without creating a second registry.

    CASE_REGISTRY remains the inventory source of truth.  When a package has a
    portable manifest, retain only the release-facing contract metadata here:
    the exact manifest binding, claim/evidence labels, and recorded checker
    boundary.  Inputs and outputs remain owned by the package verifier/index so
    the registry stays compact and does not duplicate every file hash.
    """
    manifest_path = package / "mathcase-package.json"
    if not manifest_path.is_file():
        return None
    try:
        raw = manifest_path.read_bytes()
        manifest = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"package manifest is unreadable: {package_id}") from exc
    if not isinstance(manifest, dict) or manifest.get("schema") != "mathcase-package-v1":
        raise RuntimeError(f"package manifest has unsupported schema: {package_id}")
    manifest_package_id = manifest.get("package_id")
    if not isinstance(manifest_package_id, str) or not manifest_package_id:
        raise RuntimeError(f"package manifest ID is missing: {package_id}")
    version = manifest.get("version")
    claim_scope = manifest.get("claim_scope")
    evidence_class = manifest.get("evidence_class")
    checker = manifest.get("checker")
    inputs = manifest.get("inputs")
    outputs = manifest.get("outputs")
    if (
        not isinstance(version, str) or not version
        or not isinstance(claim_scope, str) or not claim_scope
        or not isinstance(evidence_class, str) or not evidence_class
        or not isinstance(checker, dict)
        or not isinstance(inputs, list) or not isinstance(outputs, list)
    ):
        raise RuntimeError(f"package manifest is missing contract metadata: {package_id}")
    return {
        "schema": manifest["schema"],
        "manifest_package_id": manifest_package_id,
        "directory_id": package_id,
        "id_matches_directory": manifest_package_id == package_id,
        "version": version,
        "path": _relative(manifest_path),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "claim_scope": claim_scope,
        "evidence_class": evidence_class,
        "checker": checker,
        "input_count": len(inputs),
        "output_count": len(outputs),
        "execution_mode": "EXPLICIT_OPT_IN_RECORDED_CHECKER",
    }


INTAKE_EVIDENCE_CLASS = "exact-or-finite-checks-replayed-on-read"
# Packages whose records have no checker are not described as checked.
INTAKE_REPORTED_ONLY = {"intake-leaps-in-bounds-v1": "outside-reports-not-checked"}


def _evidence_classes(text: str) -> list[str]:
    lowered = text.casefold()
    classes: list[str] = []
    rules = (
        ("lean/formal-check", ("lean", "axiom", "theorem")),
        ("exact-finite-computation", ("exact", "enumerat", "histogram", "transfer", "finite")),
        ("source-replay", ("source replay", "published", "upstream", "source-audit", "archive")),
        ("bounded-search", ("search", "candidate", "unknown", "frontier", "timeout")),
        ("proof-candidate", ("proof candidate", "specialist review", "priority review")),
        ("product/protocol", ("mcp", "visitor", "board", "protocol")),
    )
    for label, needles in rules:
        if any(needle in lowered for needle in needles):
            classes.append(label)
    return classes or ["diagnostic"]


# A retained packet may mention Lean in its narrative while containing no Lean
# proof. Keep that keyword searchable only where it is an honest search facet;
# user-facing trust labels come from claim_class/check_class.
EVIDENCE_CLASS_OVERRIDES = {
    "mcp-question-coverage-v1": [
        "exact-finite-computation",
        "source-replay",
        "bounded-search",
        "product/protocol",
    ],
}


def _bridge_records() -> dict[str, dict]:
    """Read optional bridge metadata without importing the runtime adapter."""
    try:
        payload = json.loads(BRIDGE_RECORD_PATH.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    records = payload.get("entries") if isinstance(payload, dict) else None
    if not isinstance(records, list):
        return {}
    return {
        record["package_id"]: record
        for record in records
        if isinstance(record, dict) and isinstance(record.get("package_id"), str)
    }


def _external_ids(package_ids: set[str]) -> dict[str, dict]:
    """Read the read-only crosswalk to the same problem elsewhere (formal-conjectures, Erdos, arXiv, OEIS)."""
    payload = json.loads(EXTERNAL_IDS_PATH.read_text(encoding="utf-8"))
    source = payload["formal_conjectures"]
    vocabulary = payload["relation_vocabulary"]
    result: dict[str, dict] = {}
    for package_id, row in payload["entries"].items():
        if package_id not in package_ids:
            raise SystemExit(f"EXTERNAL_IDS_UNKNOWN_PACKAGE {package_id}")
        if row["relation"] not in vocabulary:
            raise SystemExit(f"EXTERNAL_IDS_UNKNOWN_RELATION {package_id}")
        result[package_id] = {
            "erdos_problem": row.get("erdos_problem"),
            "formal_conjectures": {
                "repository": source["repository"],
                "commit": source["commit"],
                "declaration": row["declaration"],
                "file": row["file"],
            },
            "arxiv": list(row.get("arxiv", [])),
            "oeis": list(row.get("oeis", [])),
            "relation": row["relation"],
        }
    return result


def _replay_command(package_id: str, entrypoints: list[str]) -> str:
    if package_id == "prime-sqrt2-source-replay-v1":
        return (
            "python -I -B reproduction/prime-sqrt2-source-replay-v1/verify_prime_sqrt2.py "
            "--mathlib PATH_TO_PINNED_MATHLIB --output prime-sqrt2-replay.json "
            "--stage-timeout 600"
        )
    relative = [path for path in entrypoints if path.casefold().endswith("replay.py")]
    if not relative:
        relative = [path for path in entrypoints if path.casefold().endswith("verify.py")]
    if relative:
        path = relative[0]
        return f"python -I -B {path}  # read the package README for required options"
    return "See the package README; no single default replay command is inferred."


def _search_blob(paths: Iterable[Path]) -> str:
    return "\n".join(_read(path) for path in paths if path.is_file())


def build_registry(*, source_revision: str | None = None) -> dict:
    reproduction = ROOT / "reproduction"
    package_dirs = sorted(
        (path for path in reproduction.iterdir() if path.is_dir() and path.name not in EXCLUDED_REPRODUCTION_DIRS),
        key=_path_order,
    )
    reference_paths = [ROOT / relative for relative in REFERENCE_FILES]
    reference_blobs = {relative: _read(ROOT / relative) for relative in REFERENCE_FILES}
    runner_blob = _search_blob(ROOT / relative for relative in RUNNER_FILES)
    bridge_records = _bridge_records()
    external_ids = _external_ids({path.name for path in package_dirs})
    entries: list[dict] = []

    for package in package_dirs:
        package_id = package.name
        package_files = sorted((path for path in package.rglob("*") if path.is_file()), key=_path_order)
        root_notes = [path for path in package_files if path.parent == package and path.suffix.casefold() == ".md"]
        readme = next((path for path in root_notes if path.name == "README.md"), None)
        if readme is None and root_notes:
            readme = root_notes[0]
        title, purpose = _title_and_purpose(readme, package_id)
        relative_id = f"reproduction/{package_id}"
        package_blob = _read(readme) if readme else ""
        all_text = package_blob + "\n" + _search_blob(package_files[:80])
        entrypoints = _entrypoints(package_files)
        receipts = _receipts(package_files)
        evidence = _retained_evidence(package_id, package)
        inputs = _inputs(package, package_files)
        cataloged = package_id in reference_blobs[REFERENCE_FILES[0]]
        indexed = package_id in reference_blobs[REFERENCE_FILES[1]]
        documented = any(package_id in blob for blob in reference_blobs.values())
        runner_wired = package_id in runner_blob
        if not documented and not runner_wired:
            status = "orphaned"
            capability = "archive-candidate"
        elif runner_wired:
            status = "runnable"
            capability = "top-level-check"
        elif entrypoints:
            status = "documented"
            capability = "package-replay"
        else:
            status = "documented"
            capability = "explain-only"
        if not (readme and readme.name == "README.md"):
            capability = "explain-only" if status != "orphaned" else capability

        # Intake packages mention the sources' Lean proofs, which MathCase does not run.
        evidence_class = (
            [INTAKE_REPORTED_ONLY.get(package_id, INTAKE_EVIDENCE_CLASS)] if package_id.startswith("intake-")
            else EVIDENCE_CLASS_OVERRIDES.get(package_id, _evidence_classes(all_text))
        )
        labels = classify(
            text=all_text,
            receipts=receipts,
            evidence=evidence,
            bridge=bridge_records.get(package_id),
            runner_wired=runner_wired,
        )
        if package_id in INTAKE_REPORTED_ONLY:
            # No checker replays a reported bound, so no receipt label applies.
            labels = {**labels, "check_class": "recorded_not_checked"}
        docs = [relative for relative in REFERENCE_FILES if package_id in reference_blobs[relative]]
        entry = {
            "id": package_id,
            "path": relative_id,
            "title": title,
            "purpose": purpose,
            "status": status,
            "capability": capability,
            # ``evidence_class`` remains a search-tag list for compatibility.
            # These two labels are the user-facing trust statement.
            "evidence_class": evidence_class,
            **labels,
            "cataloged": cataloged,
            "indexed": indexed,
            "runner_wired": runner_wired,
            "package_contract": _package_contract(package, package_id),
            "pointers": {
                "readme": _relative(readme) if readme else None,
                "entrypoints": entrypoints[:24],
                "inputs": inputs,
                "receipts": receipts,
                "evidence": evidence,
                "receipt_format": _receipt_format(receipts),
                "documentation": docs,
                "replay_command": _replay_command(package_id, entrypoints),
            },
        }
        if package_id in external_ids:
            entry["external_ids"] = external_ids[package_id]
        entries.append(entry)

    summary = {
        "packages": len(entries),
        "runnable": sum(entry["status"] == "runnable" for entry in entries),
        "documented": sum(entry["status"] == "documented" for entry in entries),
        "orphaned": sum(entry["status"] == "orphaned" for entry in entries),
        "cataloged": sum(entry["cataloged"] for entry in entries),
        "indexed": sum(entry["indexed"] for entry in entries),
        "runner_wired": sum(entry["runner_wired"] for entry in entries),
        "packages_without_root_readme": sum(
            entry["pointers"]["readme"] is None
            or Path(entry["pointers"]["readme"]).name != "README.md"
            for entry in entries
        ),
        "packages_without_native_receipts": sum(
            not entry["pointers"]["receipts"] for entry in entries
        ),
        "receiptless_with_evidence": sum(
            not entry["pointers"]["receipts"] and bool(entry["pointers"]["evidence"])
            for entry in entries
        ),
        "receiptless_without_evidence": sum(
            not entry["pointers"]["receipts"] and not entry["pointers"]["evidence"]
            for entry in entries
        ),
        "package_manifests": sum(entry["package_contract"] is not None for entry in entries),
        "package_manifest_id_mismatches": sum(
            bool(entry["package_contract"] and not entry["package_contract"]["id_matches_directory"])
            for entry in entries
        ),
    }
    return {
        "schema": REGISTRY_SCHEMA,
        "project": "MathCase",
        "source_revision": source_revision or _git_revision(),
        "status_vocabulary": {
            "runnable": "A top-level public runner names this package.",
            "documented": "The package is indexed or referenced and retains its own replay/checker when available.",
            "orphaned": "No selected public index or runner references the package; preserve it until disposition is reviewed.",
        },
        "capability_vocabulary": {
            "top-level-check": "Discoverable through the public runner.",
            "package-replay": "Runnable from package-local instructions, but not yet wired into the top-level runner.",
            "explain-only": "Readable evidence or context without a single verified default command.",
            "archive-candidate": "Unindexed evidence requiring catalog, archive, or retirement decision.",
        },
        "summary": summary,
        "reference_files": list(REFERENCE_FILES),
        "orphan_packages": [entry["id"] for entry in entries if entry["status"] == "orphaned"],
        "duplicate_audit": _tracked_duplicate_audit(),
        "entries": entries,
    }


def render_markdown(registry: dict) -> str:
    summary = registry["summary"]
    lines = [
        "# MathCase case registry",
        "",
        f"Generated from `{registry['source_revision']}` by `scripts/build_case_registry.py`.",
        "",
        f"This index is derived from the {summary['packages']} tracked `reproduction/` package directories. "
        "`runnable` means a top-level public runner exists; `documented` means the package "
        "is indexed or referenced and may have a package-local replay; `orphaned` means "
        "no selected index or runner points to it. Historical evidence is not deleted by this registry.",
        "",
        "| Total | Runnable | Documented | Orphaned | Cataloged | Indexed | Runner-wired |",
        "| ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        f"| {summary['packages']} | {summary['runnable']} | {summary['documented']} | {summary['orphaned']} | "
        f"{summary['cataloged']} | {summary['indexed']} | {summary['runner_wired']} |",
        "",
        "## Audit totals",
        "",
        f"- Exact tracked-file duplicate groups: **{registry['duplicate_audit']['hash_groups']}** "
        f"({registry['duplicate_audit']['participating_files']} files, "
        f"{registry['duplicate_audit']['extra_files']} extras). Historical evidence is retained.",
        f"- Package directories without a literal root `README.md`: **{summary['packages_without_root_readme']}** "
        "(an alternate package note may still be indexed).",
        f"- True zero-reference package directories: **{summary['orphaned']}**; see the `orphan_packages` "
        "field in JSON before assigning a catalog/archive disposition.",
        f"- Packages without a package-native receipt: **{summary['packages_without_native_receipts']}**; "
        f"of these, **{summary['receiptless_with_evidence']}** have explicit retained evidence pointers "
        f"and **{summary['receiptless_without_evidence']}** have none.",
        f"- Top-level `mathcase-package-v1` manifests: **{summary['package_manifests']}**; "
        f"manifest IDs differing from their directory name: **{summary['package_manifest_id_mismatches']}** "
        "(retained explicitly rather than rewritten).",
        "",
        "| Package | Status | Capability | Claim | Check | Search tags | README | Replay/check entry point |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for entry in registry["entries"]:
        pointers = entry["pointers"]
        readme = pointers["readme"] or "(none)"
        entrypoint = pointers["entrypoints"][0] if pointers["entrypoints"] else "(see package files)"
        evidence = ", ".join(entry["evidence_class"])
        lines.append(
            f"| `{entry['id']}` | `{entry['status']}` | `{entry['capability']}` | "
            f"`{entry['claim_class']}` | `{entry['check_class']}` | {evidence} | "
            f"`{readme}` | `{entrypoint}` |"
        )
    lines += [
        "",
        "## Reading the fields",
        "",
        "Each JSON entry includes the package purpose, selected documentation pointers, "
        "candidate entry points, input files, retained evidence files, receipt/manifest files, and a conservative "
        "replay-command description. A command marked “see README” is intentionally not "
        "pretended to be a safe one-command runner. `claim_class` and `check_class` are the "
        "two trust labels; `evidence_class` remains a search-tag list and never upgrades a saved receipt.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--docs-output", type=Path, default=DOC_OUTPUT)
    parser.add_argument("--source-revision", default=None)
    parser.add_argument(
        "--fetch-formal-index",
        type=Path,
        default=None,
        metavar="DESTINATION",
        help="fetch the pinned formal index atomically (opt-in; never used by the offline suite)",
    )
    parser.add_argument("--check", action="store_true", help="fail if committed outputs differ")
    args = parser.parse_args()
    if args.fetch_formal_index is not None:
        result = fetch_formal_index(args.fetch_formal_index)
        print(f"FETCHED_FORMAL_INDEX {result['revision']} files={len(result['files'])}")
        return 0
    effective_revision = args.source_revision
    if effective_revision is None and args.output.is_file():
        try:
            effective_revision = json.loads(args.output.read_text(encoding="utf-8")).get("source_revision")
        except (OSError, json.JSONDecodeError):
            effective_revision = None
    registry = build_registry(source_revision=effective_revision)
    data = json.dumps(registry, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    docs = render_markdown(registry)
    if args.check:
        current_data = args.output.read_text(encoding="utf-8") if args.output.is_file() else ""
        current_docs = args.docs_output.read_text(encoding="utf-8") if args.docs_output.is_file() else ""
        if current_data != data or current_docs != docs:
            raise SystemExit("CASE_REGISTRY_OUT_OF_DATE")
        print(f"PASS_CASE_REGISTRY {registry['summary']['packages']} packages")
        return 0
    args.output.write_text(data, encoding="utf-8", newline="\n")
    args.docs_output.write_text(docs, encoding="utf-8", newline="\n")
    print(f"WROTE_CASE_REGISTRY {registry['summary']['packages']} packages")
    print(f"REGISTRY_SHA256 {hashlib.sha256(data.encode('utf-8')).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
