"""Build bounded sources-only M0 shards from a verified OpenAI corpus file index."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import quote

LIMIT = 32 << 20
CORPUS_SCHEMA = "mathcase.openai-math-corpus.v1"
RIGHTS_SCHEMA = "mathcase-openai-math-rights-evidence-v1"
REFERENCE_USES = {"LOCAL_STORAGE", "REFERENCE", "INDEX", "PROVIDER_INPUT"}
DISALLOWED_USES = {"TRAINING", "DERIVATIVE", "PUBLIC_EXPORT"}
LICENSE_PATHS = {"LICENSE", "lean/LICENSE"}

def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def write_new(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=False, separators=(",", ":"))
        handle.write("\n")

def exact_string_set(value: object, expected: set[str], label: str) -> None:
    if (not isinstance(value, list) or not all(isinstance(item, str) for item in value)
            or len(value) != len(expected) or set(value) != expected):
        raise ValueError(f"{label} must match the approved reference policy exactly")

def validate_inputs(index: Path, index_sha256: str, rights_path: Path,
                    manifest_path: Path) -> tuple[dict, dict, str, str]:
    """Cross-bind completed inventory and rights evidence before creating shards."""
    manifest_bytes = manifest_path.read_bytes()
    manifest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()
    sidecar = manifest_path.with_suffix(".sha256").read_text(encoding="ascii").split()
    if sidecar != [manifest_sha256, manifest_path.name]:
        raise ValueError("corpus manifest sidecar does not match its exact bytes and filename")
    manifest = json.loads(manifest_bytes)
    rights_bytes = rights_path.read_bytes()
    rights = json.loads(rights_bytes.decode("utf-8-sig"))
    if not isinstance(manifest, dict) or manifest.get("schema") != CORPUS_SCHEMA:
        raise ValueError("unsupported corpus manifest schema")
    if not isinstance(rights, dict) or rights.get("schema") != RIGHTS_SCHEMA:
        raise ValueError("unsupported rights evidence schema")
    commit = rights.get("commit")
    if (not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit)
            or manifest.get("source_commit") != commit):
        raise ValueError("corpus manifest and rights evidence commit mismatch")
    if (manifest.get("inventory_file") != index.name
            or index.resolve() != (manifest_path.parent / index.name).resolve()
            or manifest.get("inventory_sha256") != index_sha256):
        raise ValueError("corpus manifest inventory binding mismatch")
    exact_string_set(rights.get("allowed_uses_for_other_pinned_files"), REFERENCE_USES,
                     "rights allowed uses")
    exact_string_set(rights.get("disallowed_uses"), DISALLOWED_USES,
                     "rights disallowed uses")
    pending_values = rights.get("pending_paths")
    if (not isinstance(pending_values, list)
            or not all(isinstance(path, str) for path in pending_values)
            or len(set(pending_values)) != len(pending_values)):
        raise ValueError("rights pending paths must be a unique string list")
    pending = set(pending_values)
    exact_string_set(manifest.get("explicit_text_exclusions"), pending,
                     "corpus text exclusions and pending rights paths")
    evidence = rights.get("license_evidence")
    if not isinstance(evidence, list) or len(evidence) != len(LICENSE_PATHS):
        raise ValueError("rights evidence must pin both license files")
    licenses = {}
    for item in evidence:
        if (not isinstance(item, dict) or item.get("path") not in LICENSE_PATHS
                or item["path"] in licenses or item.get("license") != "Apache-2.0"):
            raise ValueError("rights evidence requires distinct Apache-2.0 license files")
        licenses[item["path"]] = item.get("sha256")
    coverage = manifest.get("coverage")
    if not isinstance(coverage, dict):
        raise ValueError("corpus manifest coverage is required")
    for rights_key, coverage_key in (("expected_file_count", "tracked_files"),
                                     ("expected_tracked_bytes", "tracked_bytes")):
        value = rights.get(rights_key)
        if (type(value) is not int or value < 0
                or type(coverage.get(coverage_key)) is not int
                or coverage[coverage_key] != value):
            raise ValueError(f"corpus manifest and rights {coverage_key} mismatch")
    hasher = hashlib.sha256()
    seen_paths, seen_ids, pending_seen, licenses_seen = set(), set(), set(), set()
    total_bytes = 0
    with index.open("rb") as handle:
        for line in handle:
            hasher.update(line)
            item = json.loads(line)
            rel, source_id = item["relative_path"], item["source_id"]
            if not isinstance(rel, str) or not isinstance(source_id, str):
                raise ValueError("inventory paths and source IDs must be strings")
            expected_id = "openai-math-" + hashlib.sha256(rel.encode("utf-8")).hexdigest()[:24]
            if source_id != expected_id or rel in seen_paths or source_id in seen_ids:
                raise ValueError("inventory contains duplicate or mismatched source identity")
            seen_paths.add(rel)
            seen_ids.add(source_id)
            size = item.get("bytes")
            if type(size) is not int or size < 0:
                raise ValueError("inventory file bytes must be a nonnegative integer")
            total_bytes += size
            if rel in licenses:
                if item.get("sha256") != licenses[rel]:
                    raise ValueError(f"license evidence digest differs from inventory: {rel}")
                licenses_seen.add(rel)
            if rel in pending:
                pending_seen.add(rel)
                if item.get("search_status") == "indexed_text":
                    raise ValueError(f"pending rights source was text-indexed: {rel}")
    if hasher.hexdigest() != index_sha256:
        raise ValueError("file index digest mismatch")
    if len(seen_paths) != rights["expected_file_count"] or total_bytes != rights["expected_tracked_bytes"]:
        raise ValueError("inventory count or tracked bytes differs from manifest and rights")
    if licenses_seen != LICENSE_PATHS or pending_seen != pending:
        raise ValueError("inventory is missing license evidence or pending rights paths")
    return rights, manifest, hashlib.sha256(rights_bytes).hexdigest(), manifest_sha256

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--index-sha256", required=True)
    parser.add_argument("--rights-evidence", type=Path, required=True)
    parser.add_argument("--corpus-manifest", type=Path, required=True,
                        help="completed corpus manifest with adjacent .sha256 sidecar")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--mathcase-bin", type=Path, required=True)
    parser.add_argument("--shard-size", type=int, default=10000)
    args = parser.parse_args()
    if not 1 <= args.shard_size <= 10000:
        raise ValueError("shard size must be between 1 and 10000")
    if args.output_dir.exists():
        raise ValueError("output directory already exists")
    rights, manifest, rights_sha256, manifest_sha256 = validate_inputs(
        args.index, args.index_sha256, args.rights_evidence, args.corpus_manifest)
    builder_sha256 = digest(args.mathcase_bin)
    pending = set(rights["pending_paths"])
    commit = rights["commit"]
    stamp = rights["reviewed_at"]
    prefix = "https://github.com/openai/math/blob/" + commit + "/"
    args.output_dir.mkdir(parents=True, exist_ok=False)
    shards, sources, seen, pending_seen = [], [], set(), set()
    total = cleared = 0
    lookup_path = args.output_dir / "source-to-shard.jsonl"

    def flush() -> None:
        nonlocal sources
        if not sources:
            return
        number = len(shards) + 1
        draft = args.output_dir / f"sources-{number:03d}.draft.json"
        snapshot = args.output_dir / f"sources-{number:03d}.snapshot.json"
        write_new(draft, {"schema_version": "mathcase-catalog-draft-v1",
                          "captured_at": stamp, "sources": sources, "problems": []})
        if draft.stat().st_size > LIMIT:
            raise ValueError("draft exceeds catalog input bound")
        built = subprocess.run([str(args.mathcase_bin), "catalog-build", "--draft",
                                str(draft), "--output", str(snapshot)],
                               capture_output=True, text=True, check=True)
        if snapshot.stat().st_size > LIMIT:
            raise ValueError("snapshot exceeds catalog input bound")
        checked = subprocess.run([str(args.mathcase_bin), "catalog-validate",
                                  "--snapshot", str(snapshot)],
                                 capture_output=True, text=True, check=True)
        validation = json.loads(checked.stdout)
        if validation["status"] != "VALIDATED" or validation["source_count"] != len(sources):
            raise ValueError("catalog validation count mismatch")
        if validation["problem_count"] != 0:
            raise ValueError("reference catalog must not contain theorem claims")
        receipt = {"snapshot": snapshot.name, "snapshot_file_sha256": digest(snapshot),
                   "snapshot_bytes": snapshot.stat().st_size,
                   "draft": draft.name, "draft_sha256": digest(draft),
                   "build_result": json.loads(built.stdout), "validation": validation}
        shards.append(receipt)
        write_new(args.output_dir / f"sources-{number:03d}.receipt.json", receipt)
        with lookup_path.open("a", encoding="utf-8", newline="\n") as lookup:
            for source in sources:
                lookup.write(json.dumps({"source_id": source["id"],
                    "relative_path": source["item_locator"],
                    "content_sha256": source["content_sha256"],
                    "rights_status": source["rights_status"],
                    "snapshot": snapshot.name,
                    "snapshot_content_sha256": validation["content_sha256"]},
                    ensure_ascii=False, separators=(",", ":")) + "\n")
        print(json.dumps({"shard": number, "sources": len(sources),
                          "status": validation["status"]}), flush=True)
        sources = []

    with args.index.open("r", encoding="utf-8") as handle:
        for line in handle:
            item = json.loads(line)
            rel = item["relative_path"]
            source_id = item["source_id"]
            if source_id in seen:
                raise ValueError("duplicate source ID")
            seen.add(source_id)
            is_pending = rel in pending
            if is_pending:
                pending_seen.add(rel)
            else:
                cleared += 1
            license_path = "lean/LICENSE" if rel.startswith("lean/") else "LICENSE"
            source = {
                "id": source_id, "url": prefix + quote(rel, safe="/"),
                "item_locator": rel, "source_lane": "OPENAI_MATH_REFERENCE",
                "revision": commit, "retrieved_at": rights["retrieved_at"],
                "content_sha256": item["sha256"],
                "author_or_rights_holder": "OpenAI and respective credited contributors",
                "license": "LicenseRef-Upstream-Review-Required" if is_pending else "Apache-2.0",
                "license_terms_url": prefix + license_path,
                "terms_note": ("Vendored TeX helper: exact third-party rights remain pending; no downstream uses."
                               if is_pending else
                               "Pinned license and retained notices reviewed for local storage, reference, indexing and provider input. No training, derivative dataset or public export approval."),
                "attribution": "openai/math @ " + commit + ", " + rel + "; preserve credited authors and notices.",
                "allowed_uses": [] if is_pending else ["LOCAL_STORAGE", "REFERENCE", "INDEX", "PROVIDER_INPUT"],
                "rights_reviewer_id": rights["reviewer_id"],
                "rights_reviewed_at": stamp, "rights_evidence_id": rights["evidence_id"],
                "rights_status": "PENDING_REVIEW" if is_pending else "CLEARED"
            }
            sources.append(source)
            total += 1
            if len(sources) == args.shard_size:
                flush()
    flush()
    if pending_seen != pending:
        raise ValueError("not every rights exception appeared in the complete file index")
    if total != rights["expected_file_count"]:
        raise ValueError("source inventory count differs from verified Git tree")
    for path, expected in ((args.index, args.index_sha256),
                           (args.rights_evidence, rights_sha256),
                           (args.corpus_manifest, manifest_sha256),
                           (args.mathcase_bin, builder_sha256)):
        if digest(path) != expected:
            raise ValueError(f"build input changed during shard creation: {path}")
    register = {
        "schema_version": "mathcase-openai-math-m0-shard-register-v1",
        "commit": commit, "source_count": total, "cleared_count": cleared,
        "pending_count": len(pending_seen), "problem_count": 0,
        "training_eligible": False, "public_export_approved": False,
        "novelty_evaluation_eligible": False,
        "index_path": str(args.index.resolve()), "index_sha256": args.index_sha256,
        "rights_evidence_path": str(args.rights_evidence.resolve()),
        "rights_evidence_sha256": rights_sha256,
        "corpus_manifest_path": str(args.corpus_manifest.resolve()),
        "corpus_manifest_sha256": manifest_sha256,
        "tracked_bytes": manifest["coverage"]["tracked_bytes"],
        "catalog_builder_sha256": builder_sha256,
        "source_lookup": lookup_path.name, "source_lookup_sha256": digest(lookup_path),
        "shards": shards
    }
    write_new(args.output_dir / "m0-register.json", register)
    print(json.dumps({"status": "COMPLETE", "source_count": total,
                      "cleared_count": cleared, "pending_count": len(pending_seen),
                      "shard_count": len(shards)}), flush=True)

if __name__ == "__main__":
    main()
