"""Resume reference-only intake from acquisition receipts, one bundle at a time."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import traceback
import reference_corpus as corpus


class ChangedSourceSpec(ValueError):
    """A completed attempt cannot represent the current acquisition policy."""


def require_matching_resume(previous, spec, workers=8):
    """Reuse only an unchanged input/policy spec and the registered artifacts."""
    output = Path(previous["index_location"])
    manifest = corpus.reopen(output)
    stored_spec = json.loads((output / "source-spec.json").read_text(encoding="utf-8"))
    if corpus.effective_spec(stored_spec) != corpus.effective_spec(spec):
        raise ChangedSourceSpec("completed bundle input or policy changed; refusing reuse: " + spec["id"])
    if (previous["revision"] != spec["revision"] or previous["locked"] != spec["locked"]
            or manifest["locked"] != spec["locked"]):
        raise ChangedSourceSpec("completed bundle revision or lock state differs from acquisition: " + spec["id"])
    for name, key in (("manifest.json", "manifest_sha256"), ("verification.json", "verification_sha256")):
        if corpus.sha(output / name) != previous[key]:
            raise ValueError("completed artifact differs from registered digest: " + name)
    if spec["kind"] == "files":
        # Old indexes may predate acquisition-manifest checks. Recheck the
        # downloaded membership and upstream digests before preserving them.
        corpus.verify(output, workers)


def preserve_completed(previous, spec, retry_limits=False, rebuild_changed=False, workers=8):
    try:
        require_matching_resume(previous, spec, workers)
    except ChangedSourceSpec:
        if not rebuild_changed:
            raise
        return False
    return not (retry_limits and previous["status"] == "ACQUIRED_WITH_INDEX_LIMITS")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--acquisition", type=Path, action="append", required=True)
    p.add_argument("--output-root", type=Path, required=True)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--retry-index-limits", action="store_true")
    p.add_argument("--rebuild-changed-spec", action="store_true",
                   help="preserve old attempts and build a fresh attempt when effective inputs or policy changed")
    args = p.parse_args()
    args.output_root.mkdir(parents=True, exist_ok=True)
    registry_path = args.output_root / "wave2-register.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.exists() else {
        "schema": "mathcase.reference-wave-register.v1", "bundles": {}, "failures": {},
        "policy": "REFERENCE_ONLY; no provider input, training, pair mining, M0 clearance or gate transitions. Evaluation material is separately locked."}

    def save():
        registry["updated_utc"] = datetime.now(timezone.utc).isoformat()
        temporary = registry_path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, registry_path)

    for acquisition in args.acquisition:
        acquisition_bytes = acquisition.read_bytes()
        acquired = json.loads(acquisition_bytes.decode("utf-8-sig"))
        for original in acquired["bundles"]:
            spec = dict(original)
            bundle_id = re.sub(r"[^a-z0-9-]", "-", spec["id"].lower()).strip("-")
            spec["acquisition_id"] = spec["id"]
            spec["id"] = bundle_id
            spec["acquisition_receipt"] = str(acquisition.resolve())
            spec["acquisition_receipt_sha256"] = hashlib.sha256(acquisition_bytes).hexdigest()
            corpus.effective_spec(spec)
            if bundle_id in registry["bundles"]:
                previous = registry["bundles"][bundle_id]
                if preserve_completed(previous, spec, args.retry_index_limits,
                                      args.rebuild_changed_spec, args.workers):
                    print(json.dumps({"bundle_id": bundle_id, "status": "PRESERVED_COMPLETED_BUNDLE"}), flush=True)
                    continue
            partition = "locked-evaluation" if spec.get("locked") else "reference"
            output = args.output_root / partition / bundle_id
            spec_dir = args.output_root / "specs"
            spec_dir.mkdir(exist_ok=True)
            attempt = 1
            while output.exists():
                attempt += 1
                output = args.output_root / partition / f"{bundle_id}-attempt-{attempt}"
            spec_path = spec_dir / f"{bundle_id}-attempt-{attempt}.json"
            while spec_path.exists():
                attempt += 1
                spec_path = spec_dir / f"{bundle_id}-attempt-{attempt}.json"
                output = args.output_root / partition / f"{bundle_id}-attempt-{attempt}"
            try:
                if spec.get("file") and spec.get("sha256"):
                    target = Path(spec["source_root"]) / spec["file"]
                    if corpus.sha(target) != spec["sha256"]:
                        raise ValueError("downloaded artifact differs from acquisition receipt")
                corpus.write_json(spec_path, spec)
                print(json.dumps({"bundle_id": bundle_id, "status": "BUILDING"}), flush=True)
                manifest = corpus.build(spec_path, output, args.workers)
                checked = corpus.verify(output, args.workers)
                corpus.write_json(output / "verification.json", checked)
                registry["bundles"][bundle_id] = {
                    "revision": spec["revision"], "canonical_url": spec["canonical_url"],
                    "source_root": spec["source_root"], "index_location": str(output.resolve()),
                    "manifest_sha256": corpus.sha(output / "manifest.json"),
                    "verification_sha256": corpus.sha(output / "verification.json"),
                    "status": manifest["status"], "locked": manifest["locked"],
                    "declared_license": manifest["declared_license"], "counts": manifest["counts"],
                    "caveats": manifest["caveats"]}
                registry["failures"].pop(bundle_id, None)
                print(json.dumps({"bundle_id": bundle_id, "status": "VERIFIED", "counts": manifest["counts"]}), flush=True)
            except Exception as exc:
                registry["failures"][bundle_id] = {"reason": str(exc), "type": type(exc).__name__, "attempt_output": str(output)}
                print(json.dumps({"bundle_id": bundle_id, "status": "FAILED", "reason": str(exc)}), flush=True)
                traceback.print_exc()
            save()
    save()
    if registry["failures"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
