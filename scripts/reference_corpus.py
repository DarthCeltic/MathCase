"""Inventory and index pinned research references without granting downstream rights.

Wave 2 is reference-only. Locked evaluations have no content-search route. This
tool never executes source code, installs source dependencies, or creates M0
clearances. Its receipts establish local integrity, not mathematical truth.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from urllib.parse import quote

import verify_openai_math_corpus as safe

SCHEMA = "mathcase.reference-corpus.v1"
DENIED = ["TRAINING", "PAIR_MINING", "PROVIDER_INPUT", "M0_CLEARANCE", "PUBLIC_EXPORT"]
ACQUISITION_FIELDS = (
    "file_inventory", "extracted_files", "files", "file", "sha256", "bytes",
    "tracked_files", "tracked_bytes", "downloaded_files", "downloaded_bytes",
    "git_export_map", "git_export_map_sha256",
    "archive_sha256", "archive_bytes", "archives",
)


def effective_spec(spec):
    """Fields that determine input identity, extraction, attribution and policy.

    Acquisition receipt timestamps, audit status and receipt hashes are excluded:
    finishing an independent audit does not change these effective inputs.
    """
    if spec.get("kind") not in ("git", "files"):
        raise ValueError("source kind must be git or files")
    if type(spec.get("locked")) is not bool:
        raise ValueError("locked must be an explicit boolean")
    for key in ("provider_input", "provider_input_allowed", "training", "training_allowed",
                "pair_mining", "pair_mining_allowed", "m0_clearance", "m0_cleared"):
        if key in spec and spec[key] is not False:
            raise ValueError("Wave 2 denies " + key)
    result = {key: spec[key] for key in ("id", "kind", "revision", "canonical_url", "locked")}
    result["source_root"] = str(Path(spec["source_root"]).resolve())
    result["license_files"] = sorted(spec.get("license_files", []))
    result["declared_license"] = spec.get("declared_license", "UNKNOWN")
    result["claim_status"] = spec.get("claim_status", "UPSTREAM_UNVERIFIED_CLAIM")
    result["acquisition"] = {key: spec[key] for key in ACQUISITION_FIELDS if key in spec}
    if "git_export_map" in result["acquisition"]:
        result["acquisition"]["git_export_map"] = str(Path(spec["git_export_map"]).resolve())
    return result


def acquisition_files(spec):
    """Normalize supplied download manifests, without inferring missing rights."""
    inventories = []
    for field in ("file_inventory", "extracted_files", "files"):
        if field not in spec:
            continue
        items = spec[field]
        if not isinstance(items, list) or not items:
            raise ValueError("acquisition file inventory must be a nonempty list: " + field)
        expected, seen = {}, set()
        for item in items:
            if field == "file_inventory":
                rel, size = item["rfilename"], item["size"]
                lfs = item.get("lfs")
                evidence = ({"acquired_sha256": lfs["sha256"]} if lfs
                            else {"acquired_git_blob_oid": item["blobId"]})
                if lfs and lfs.get("size") != size:
                    raise ValueError("HF LFS size differs from acquired file size: " + rel)
            else:
                rel, size = item["path"], item["bytes"]
                evidence = {"acquired_sha256": item["sha256"]}
            safe._validate_git_path(rel.encode("utf-8"), seen)
            if type(size) is not int or size < 0:
                raise ValueError("invalid acquired file size: " + rel)
            for key, value in evidence.items():
                pattern = r"[a-f0-9]{64}" if key == "acquired_sha256" else r"[a-f0-9]{40}|[a-f0-9]{64}"
                if not isinstance(value, str) or not re.fullmatch(pattern, value):
                    raise ValueError("invalid acquired file digest: " + rel)
            expected[rel] = {"acquired_size": size, **evidence}
        inventories.append(expected)
    if "file" in spec:
        rel = spec["file"]
        safe._validate_git_path(rel.encode("utf-8"), set())
        if type(spec.get("bytes")) is not int or spec["bytes"] < 0:
            raise ValueError("single-file acquisition requires bytes")
        if not isinstance(spec.get("sha256"), str) or not re.fullmatch(r"[a-f0-9]{64}", spec["sha256"]):
            raise ValueError("single-file acquisition requires SHA-256")
        inventories.append({rel: {"acquired_size": spec["bytes"], "acquired_sha256": spec["sha256"]}})
    if any(inventory != inventories[0] for inventory in inventories[1:]):
        raise ValueError("supplied acquisition file inventories disagree")
    return inventories[0] if inventories else None


def bind_acquisition_inventory(spec, rows):
    """Refuse missing, extra or differently sized downloaded source files."""
    expected = acquisition_files(spec) if spec["kind"] == "files" else None
    if expected is not None and set(expected) != {row["path"] for row in rows}:
        raise ValueError("source membership differs from acquisition file inventory")
    count, size = len(rows), sum(row["git_size"] for row in rows)
    has_counts = False
    for count_key, size_key in (("tracked_files", "tracked_bytes"), ("downloaded_files", "downloaded_bytes")):
        if count_key in spec or size_key in spec:
            if (type(spec.get(count_key)) is not int or type(spec.get(size_key)) is not int
                    or spec[count_key] < 0 or spec[size_key] < 0):
                raise ValueError("acquisition requires nonnegative file and byte totals")
            has_counts = True
            if spec[count_key] != count or spec[size_key] != size:
                raise ValueError("source count or bytes differ from acquisition receipt")
    if spec["kind"] == "files" and expected is None and not spec.get("git_export_map") and not has_counts:
        raise ValueError("files acquisition requires a file inventory or explicit file/byte totals")
    bound = []
    for row in rows:
        evidence = expected[row["path"]] if expected is not None else {}
        if evidence and row["git_size"] != evidence["acquired_size"]:
            raise ValueError("source size differs from acquisition inventory: " + row["path"])
        bound.append({**row, **evidence})
    return bound


def acquisition_binding(spec):
    if spec["kind"] == "git":
        return "PINNED_GIT_TREE_AND_BLOBS"
    if spec.get("git_export_map"):
        return "PINNED_GIT_EXPORT_MAP_AND_BLOBS"
    if acquisition_files(spec) is not None:
        return "ACQUIRED_FILE_MEMBERSHIP_AND_DIGESTS"
    return "ACQUISITION_COUNTS_ONLY_NO_UPSTREAM_PER_FILE_DIGESTS"


def sha(path):
    return safe._sha256_path(Path(path))


def write_json(path, data):
    with Path(path).open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")


def inventory(spec):
    effective_spec(spec)
    supplied_root = Path(spec["source_root"]).absolute()
    safe._assert_no_reparse_components(supplied_root, require_exists=True)
    root = supplied_root.resolve(strict=True)
    rows, dependencies, seen = [], [], set()
    if spec["kind"] == "git":
        commit = safe._git_commit(root, spec["revision"])
        fmt = safe._run_git(root, "rev-parse", "--show-object-format").decode().strip()
        tree = safe._run_git(root, "ls-tree", "-r", "-z", "-l", commit)
        for raw in tree.split(b"\0"):
            if not raw:
                continue
            head, raw_path = raw.split(b"\t", 1)
            mode, typ, oid, size = head.split()
            rel = safe._validate_git_path(raw_path, seen)
            if mode == b"160000":
                dependencies.append({"path": rel, "commit": oid.decode(), "acquired": False})
                continue
            if typ != b"blob" or mode not in (b"100644", b"100755", b"120000"):
                raise ValueError("unsupported Git entry: " + rel)
            rows.append({"path": rel, "git_mode": mode.decode(), "blob_oid": oid.decode(),
                         "git_size": int(size), "object_format": fmt})
    elif spec.get("git_export_map"):
        mapping_path = Path(spec["git_export_map"])
        safe._assert_no_reparse_components(mapping_path, require_exists=True)
        if sha(mapping_path) != spec["git_export_map_sha256"]:
            raise ValueError("Git export map hash mismatch")
        data = mapping_path.read_text(encoding="utf-8-sig")
        mapping = json.loads(data) if mapping_path.suffix == ".json" else [json.loads(line) for line in data.splitlines() if line.strip()]
        if isinstance(mapping, dict):
            mapping = mapping.get("files", mapping.get("entries"))
        for item in mapping:
            rel = safe._validate_git_path(item["export_path"].encode(), seen)
            oid = item["git_blob_oid"]
            if not re.fullmatch(r"[a-f0-9]{40}", oid):
                raise ValueError("invalid exported Git blob hash")
            rows.append({"path": rel, "original_path": item["original_path"],
                         "git_mode": item["git_mode"], "blob_oid": oid,
                         "git_size": item["git_size"], "object_format": "sha1"})
    else:
        for directory, dirs, files in os.walk(root, followlinks=False):
            dirs[:] = sorted(d for d in dirs if d not in (".git", ".cache"))
            for d in dirs:
                safe._assert_no_reparse_components(Path(directory) / d, require_exists=True)
            for name in sorted(files):
                path = Path(directory) / name
                rel = path.relative_to(root).as_posix()
                safe._validate_git_path(rel.encode(), seen)
                safe._assert_no_reparse_components(path, require_exists=True)
                rows.append({"path": rel, "git_mode": None, "blob_oid": None,
                             "git_size": path.stat().st_size, "object_format": None})
    rows = bind_acquisition_inventory(spec, rows)
    return root, sorted(rows, key=lambda r: r["path"]), dependencies


def hash_row(root, row):
    if row["blob_oid"]:
        _, digest, size, _ = safe._hash_file(root, row, row["object_format"], capture_text=False)
    elif row.get("acquired_git_blob_oid"):
        oid = row["acquired_git_blob_oid"]
        pinned = {**row, "blob_oid": oid, "git_size": row["acquired_size"]}
        _, digest, size, _ = safe._hash_file(root, pinned, "sha1" if len(oid) == 40 else "sha256", capture_text=False)
    else:
        path = safe._safe_tracked_file(root, row["path"])
        before = path.stat()
        digest = sha(path)
        after = path.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError("file changed while hashing: " + row["path"])
        size = after.st_size
    if row.get("acquired_size", size) != size:
        raise ValueError("source size differs from acquisition inventory: " + row["path"])
    if row.get("acquired_sha256", digest) != digest:
        raise ValueError("source SHA-256 differs from acquisition inventory: " + row["path"])
    return {**row, "sha256": digest, "bytes": size}


def licenses(root, rows, spec):
    paths = set(spec.get("license_files", []))
    tracked = {row["path"] for row in rows}
    for r in rows:
        name = Path(r["path"]).name.lower()
        if name in ("license", "copying", "notice", "license-content", "license-code") or name.startswith(("license.", "copying.")):
            paths.add(r["path"])
    evidence = []
    for rel in sorted(paths):
        if rel not in tracked:
            raise ValueError("license evidence is not part of the pinned inventory: " + rel)
        path = safe._safe_tracked_file(root, rel)
        evidence.append({"path": rel, "sha256": sha(path), "bytes": path.stat().st_size})
    return evidence


def governing_evidence(rel, evidence):
    candidates = [e for e in evidence if str(Path(e["path"]).parent).replace("\\", "/") == "."
                  or rel.startswith(str(Path(e["path"]).parent).replace("\\", "/") + "/")]
    return candidates


def text_units(path, max_unit=65536):
    """Stream index units; never return their content to the agent/operator log."""
    suffix = path.suffix.lower()
    if suffix == ".parquet":
        import pyarrow.parquet as pq
        file = pq.ParquetFile(path)
        offset = 0
        for batch in file.iter_batches(batch_size=128):
            for value in batch.to_pylist():
                text = json.dumps(value, ensure_ascii=False, default=str)
                for part in range(0, len(text), max_unit):
                    yield f"row:{offset}:part:{part // max_unit}", text[part:part + max_unit]
                offset += 1
    elif suffix == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(path, strict=False)
        for number, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            # Some PDFs expose UTF-16 surrogate pairs as separate Python code
            # points. Decode those pairs; keep raw PDF bytes/hash unchanged.
            text = text.encode("utf-16-le", errors="surrogatepass").decode("utf-16-le", errors="replace")
            for part in range(0, len(text), max_unit):
                yield f"page:{number + 1}:part:{part // max_unit}", text[part:part + max_unit]
    elif suffix in safe.TEXT_EXTENSIONS or path.name.lower() in safe.TEXT_FILENAMES:
        with path.open("r", encoding="utf-8-sig", errors="strict") as stream:
            number = 0
            while True:
                text = stream.read(max_unit)
                if not text:
                    break
                if "\0" in text:
                    raise ValueError("binary NUL in text")
                yield f"chunk:{number}", text
                number += 1


def prepare_row(root, row):
    """Parallelize bounded small text work; large datasets stay streamed."""
    item = hash_row(root, row)
    path = root / row["path"]
    item["_lfs_pointer"] = False
    if item["bytes"] < 1024:
        with path.open("rb") as small:
            item["_lfs_pointer"] = small.read(100).startswith(b"version https://git-lfs.github.com/spec/v1")
    plain_text = path.suffix.lower() in safe.TEXT_EXTENSIONS or path.name.lower() in safe.TEXT_FILENAMES
    item["_prepared"] = bool(plain_text and item["bytes"] <= 2 * 1024 * 1024 and not item["_lfs_pointer"] and item["git_mode"] != "120000")
    if item["_prepared"]:
        try:
            item["_units"] = list(text_units(path))
        except Exception as exc:
            item["_extraction_error"] = {"error_type": type(exc).__name__, "reason": str(exc)[:300]}
        after = hash_row(root, row)
        if (after["sha256"], after["bytes"]) != (item["sha256"], item["bytes"]):
            raise ValueError("source changed during text extraction: " + row["path"])
    return item


def build(spec_path, output, workers=8):
    spec_path, output = Path(spec_path), Path(output)
    spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}", spec["id"]):
        raise ValueError("invalid bundle ID")
    if not 1 <= workers <= 32:
        raise ValueError("workers must be 1..32")
    root, rows, dependencies = inventory(spec)
    if not rows:
        raise ValueError("empty source bundle")
    output = safe._resolve_output_dir(output, root, must_exist=False)
    output.mkdir(parents=True, exist_ok=False)
    evidence = licenses(root, rows, spec)
    db_path, inventory_path = output / "search.sqlite3", output / "files.jsonl"
    db = sqlite3.connect(db_path)
    db.execute("CREATE TABLE files(source_id TEXT PRIMARY KEY,path TEXT UNIQUE,sha256 TEXT,bytes INTEGER,license_evidence TEXT,status TEXT)")
    db.execute("CREATE VIRTUAL TABLE text_index USING fts5(source_id UNINDEXED,path,unit UNINDEXED,content)")
    counts = {"files": 0, "bytes": 0, "indexed_files": 0, "text_units": 0,
              "metadata_only_files": 0, "extraction_failures": 0, "lfs_pointers": 0}
    failures, lfs = [], []
    try:
        with inventory_path.open("x", encoding="utf-8", newline="\n") as out, ThreadPoolExecutor(max_workers=workers) as pool:
            for start in range(0, len(rows), workers * 4):
                for item in pool.map(lambda r: prepare_row(root, r), rows[start:start + workers * 4]):
                    rel = item["path"]
                    prepared = item.pop("_prepared")
                    prepared_units = item.pop("_units", [])
                    prepared_error = item.pop("_extraction_error", None)
                    pointer = item.pop("_lfs_pointer")
                    path = root / rel if prepared else safe._safe_tracked_file(root, rel)
                    source_id = spec["id"] + "-" + hashlib.sha256(rel.encode()).hexdigest()[:24]
                    scope = governing_evidence(rel, evidence)
                    status, units = "metadata_only", 0
                    if pointer:
                        lfs.append(rel)
                        counts["lfs_pointers"] += 1
                        status = "unresolved_lfs_pointer"
                    if status != "unresolved_lfs_pointer" and item["git_mode"] != "120000":
                        db.execute("SAVEPOINT extract")
                        try:
                            if prepared_error:
                                raise ValueError(prepared_error["reason"])
                            for unit, text in (prepared_units if prepared else text_units(path)):
                                if text.strip():
                                    db.execute("INSERT INTO text_index VALUES(?,?,?,?)", (source_id, rel, unit, text))
                                    units += 1
                            db.execute("RELEASE extract")
                            if units:
                                status = "indexed_reference_text"
                        except (Exception,) as exc:
                            db.execute("ROLLBACK TO extract")
                            db.execute("RELEASE extract")
                            status, units = "extraction_failed", 0
                            failures.append({"path": rel, "error_type": type(exc).__name__, "reason": str(exc)[:300]})
                            counts["extraction_failures"] += 1
                    if not prepared:
                        after_extraction = hash_row(root, item)
                        if (after_extraction["sha256"], after_extraction["bytes"]) != (item["sha256"], item["bytes"]):
                            raise ValueError("source changed during text extraction: " + rel)
                    record = {**item, "source_id": source_id, "search_status": status,
                        "indexed_units": units, "license_evidence": scope,
                        "upstream_declared_license": spec.get("declared_license", "UNKNOWN"),
                        "rights_status": "LOCKED_EVALUATION" if spec.get("locked") else "REFERENCE_ONLY_UNCLEARED",
                        "allowed_uses": ["LOCAL_STORAGE", "HUMAN_REFERENCE", "LOCAL_INDEX"],
                        "denied_uses": DENIED, "claim_status": spec.get("claim_status", "UPSTREAM_UNVERIFIED_CLAIM"),
                        "license_scope_caveat": "License evidence is attribution, not M0 clearance; embedded third-party terms may differ."}
                    out.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
                    db.execute("INSERT INTO files VALUES(?,?,?,?,?,?)", (source_id, rel, item["sha256"], item["bytes"], json.dumps(scope), status))
                    counts["files"] += 1
                    counts["bytes"] += item["bytes"]
                    counts["text_units"] += units
                    counts["indexed_files" if units else "metadata_only_files"] += 1
                    if counts["files"] % 5000 == 0:
                        print(f"{spec['id']}: {counts['files']}/{len(rows)} files", file=sys.stderr, flush=True)
        db.commit()
        db.execute("INSERT INTO text_index(text_index) VALUES('integrity-check')")
        db.commit()
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("SQLite integrity check failed")
    finally:
        db.close()
    # Detect source-list or revision changes during the complete build.
    _, after_rows, after_deps = inventory(spec)
    if rows != after_rows or dependencies != after_deps:
        raise ValueError("source inventory changed during build")
    spec_copy = output / "source-spec.json"
    write_json(spec_copy, spec)
    manifest = {"schema": SCHEMA, "generated_utc": datetime.now(timezone.utc).isoformat(),
        "bundle_id": spec["id"], "source_root": str(root), "revision": spec["revision"],
        "canonical_url": spec["canonical_url"], "locked": bool(spec.get("locked")),
        "status": "COMPLETE_REFERENCE" if not lfs and not failures else "ACQUIRED_WITH_INDEX_LIMITS",
        "counts": counts, "license_evidence": evidence, "declared_license": spec.get("declared_license", "UNKNOWN"),
        "pdf_text_normalization": "UTF-16 surrogate pairs decoded; lone surrogates replaced by U+FFFD in extracted text only. Original PDF bytes unchanged.",
        "denied_uses": DENIED, "m0_cleared": False, "claim_status": spec.get("claim_status", "UPSTREAM_UNVERIFIED_CLAIM"),
        "external_git_dependencies": dependencies, "unresolved_lfs_pointers": lfs,
        "acquisition_binding": acquisition_binding(spec),
        "extraction_failures": failures, "caveats": spec.get("caveats", []),
        "files_sha256": sha(inventory_path), "search_sha256": sha(db_path), "spec_sha256": sha(spec_copy),
        "evidence_boundary": "Unsigned local integrity inventory. No theorem verification, model-input approval, or training approval."}
    write_json(output / "manifest.json", manifest)
    (output / "manifest.sha256").write_text(sha(output / "manifest.json") + "  manifest.json\n", encoding="ascii")
    return manifest


def reopen(output):
    output = Path(output).absolute()
    safe._assert_no_reparse_components(output, require_exists=True)
    output = output.resolve(strict=True)
    for name in ("manifest.json", "manifest.sha256", "files.jsonl", "search.sqlite3", "source-spec.json"):
        safe._assert_no_reparse_components(output / name, require_exists=True)
    digest, name = (output / "manifest.sha256").read_text().split()
    if name != "manifest.json" or sha(output / name) != digest:
        raise ValueError("manifest hash mismatch")
    manifest = json.loads((output / name).read_text(encoding="utf-8"))
    if manifest.get("schema") != SCHEMA:
        raise ValueError("unsupported schema")
    for filename, key in (("files.jsonl", "files_sha256"), ("search.sqlite3", "search_sha256"), ("source-spec.json", "spec_sha256")):
        if sha(output / filename) != manifest[key]:
            raise ValueError("artifact hash mismatch: " + filename)
    spec = json.loads((output / "source-spec.json").read_text(encoding="utf-8"))
    policy = effective_spec(spec)
    if (type(manifest.get("locked")) is not bool or manifest["locked"] != policy["locked"]
            or manifest.get("bundle_id") != policy["id"] or manifest.get("revision") != policy["revision"]
            or manifest.get("source_root") != policy["source_root"]
            or manifest.get("canonical_url") != policy["canonical_url"]
            or manifest.get("declared_license") != policy["declared_license"]
            or manifest.get("claim_status") != policy["claim_status"]
            or manifest.get("denied_uses") != DENIED or manifest.get("m0_cleared") is not False):
        raise ValueError("manifest identity or policy differs from source spec")
    return manifest


def verify(output, workers=8):
    if not 1 <= workers <= 32:
        raise ValueError("workers must be 1..32")
    output = Path(output)
    manifest = reopen(output)
    spec = json.loads((output / "source-spec.json").read_text(encoding="utf-8"))
    root, rows, dependencies = inventory(spec)
    if licenses(root, rows, spec) != manifest["license_evidence"]:
        raise ValueError("license evidence changed")
    expected = {}
    with (output / "files.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            r = json.loads(line)
            if r["path"] in expected:
                raise ValueError("duplicate source path")
            expected[r["path"]] = r
    if set(expected) != {r["path"] for r in rows} or dependencies != manifest["external_git_dependencies"]:
        raise ValueError("complete source inventory mismatch")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for start in range(0, len(rows), workers * 4):
            for r in pool.map(lambda row: hash_row(root, row), rows[start:start + workers * 4]):
                if any(r[k] != expected[r["path"]][k] for k in ("sha256", "bytes", "blob_oid", "git_mode")):
                    raise ValueError("source content mismatch: " + r["path"])
    return {"status": "VERIFIED", "bundle_id": manifest["bundle_id"], "files": len(rows),
            "locked": manifest["locked"], "acquisition_binding": acquisition_binding(spec)}


def search_metadata(output, query, limit=20):
    manifest = reopen(output)
    if manifest["locked"]:
        raise ValueError("LOCKED_EVALUATION: search is disabled to prevent problem exposure")
    uri = "file:" + quote(str(Path(output).resolve() / "search.sqlite3").replace("\\", "/"), safe="/:") + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        # Deliberately no content/snippet return before item-scoped M0 clearance.
        rows = db.execute("SELECT DISTINCT source_id,path FROM text_index WHERE text_index MATCH ? LIMIT ?", (query, min(max(limit, 1), 100))).fetchall()
    return [{"source_id": r[0], "path": r[1], "provider_input": False} for r in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    p = subs.add_parser("build")
    p.add_argument("--spec", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--workers", type=int, default=8)
    p = subs.add_parser("verify")
    p.add_argument("--output", required=True)
    p.add_argument("--workers", type=int, default=8)
    p = subs.add_parser("search-metadata")
    p.add_argument("--output", required=True)
    p.add_argument("query")
    args = parser.parse_args()
    if args.command == "build":
        value = build(args.spec, args.output, args.workers)
        value = {k: value[k] for k in ("bundle_id", "status", "counts", "locked")}
    elif args.command == "verify":
        value = verify(args.output, args.workers)
    else:
        value = search_metadata(args.output, args.query)
    print(json.dumps(value, ensure_ascii=False))


if __name__ == "__main__":
    main()
