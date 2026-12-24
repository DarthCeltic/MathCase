#!/usr/bin/env python3
"""Build and check the served-assets manifest for the board front end.

The files in visitor/ are the single source of the board front end. A published
copy is the source with one mechanical change: references written as
`name?v=@STAMP` are served as `name?v=<engine pin>-<16 hex>`, where the 16 hex
digits are the start of the SHA-256 of the referenced file as served and the
engine pin is the repository revision the in-browser engine loads its Python from.

    python scripts/build_visitor_manifest.py --check
    python scripts/build_visitor_manifest.py --write
    python scripts/build_visitor_manifest.py --compare-site-root PATH_TO/mathcase
    python scripts/build_visitor_manifest.py --compare-live https://example.invalid/mathcase/

`--compare-site-root` and `--compare-live` are read only: the first reads a
checkout, the second makes plain GET requests. Both fail on any byte difference,
missing file or extra file. The home page and root assets of the published site
are maintained in the site repository; the manifest lists the few of them that
the board loads and compares them, but does not import them.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import subprocess
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "visitor/SERVED-ASSETS.json"
SCHEMA = "mathcase-visitor-served-assets-v1"
PLACEHOLDER = b"?v=@STAMP"
STAMP = re.compile(rb"(?P<ref>[^\"'()\s?]+)\?v=(?P<pin>[0-9a-f]{40})-(?P<tag>[0-9a-f]{16})")
REFERENCE = re.compile(rb"(?P<ref>[^\"'()\s?]+)" + re.escape(PLACEHOLDER))
ENGINE_PIN_LITERAL = re.compile(rb'SOURCE_REVISION\s*=\s*"([0-9a-f]{40})"')
STAMP_RULE = (
    "served = source with each `<ref>?v=@STAMP` replaced by `<ref>?v=<engine pin>-<first 16 hex of the "
    "SHA-256 of the referenced file as served>`; source = served with each stamp replaced by `?v=@STAMP`"
)
SERVED_SUFFIXES = {".html", ".js", ".css", ".py", ".md", ".json"}
# Files in visitor/ that the published board does not serve.
REPOSITORY_ONLY = ("visitor/examples/MyCase.lean",)
# Edits made to the imported files, with the reason. The import itself (site commit and
# the hash of every imported file) stays recorded under `import_provenance`.
CHANGE_NOTES = {
    "visitor/workbench.js": (
        "the See steps button is hidden when the answer has no checked working to show, so it no longer opens a panel that only says there is none; the lines that say an answer was checked, and its method row, say when the verdict rests on a cited result or an assumption"),
    "visitor/pyodide-engine.js": (
        "module list no longer names mathcase/connect/lean_revision.py (not in this tree) or ten server-only modules the "
        "board never imports; data list adds research/public-mcp-evidence-v1/allowlist.json and research/public-question-catalog-v1/catalog.json, which the case search reads; the expected worker hash follows the edited worker"),
    "visitor/pyodide-worker.js": (
        "module list no longer names mathcase/connect/lean_revision.py (not in this tree) or ten server-only modules the "
        "board never imports; data list adds the two research files the case search reads"),
}
# Files outside visitor/ that the board loads. The first group is maintained in
# the site repository (presentation only); the second is a repository file the
# site serves unchanged.
SITE_OWNED = {
    "board-view.js": ("presentation only: chalkboard or whiteboard preference", ["visitor/index.html"]),
    "board-view.css": ("presentation only: styles for that preference", ["visitor/index.html"]),
}
REPOSITORY_ASSETS = {
    "assets/mathcase-branding-kit/favicon.ico": "visitor/*.html",
    "assets/mathcase-branding-kit/mathcase-icon-128.png": "visitor/*.html",
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def to_source(served: bytes) -> bytes:
    """Replace every stamp by the placeholder."""
    return STAMP.sub(lambda match: match.group("ref") + PLACEHOLDER, served)


def _resolve(page: str, reference: str) -> str:
    """Key of a referenced file, relative to the site's mathcase/ root."""
    return posixpath.normpath(posixpath.join(posixpath.dirname(page), reference))


def to_served(source: bytes, page: str, pin: str, served_sha: dict[str, str]) -> bytes:
    """Replace every placeholder by the stamp of the file it references."""
    def stamp(match: re.Match[bytes]) -> bytes:
        reference = match.group("ref").decode("utf-8")
        key = _resolve(page, reference)
        if key not in served_sha:
            raise ValueError(f"{page}: stamped reference {reference!r} names no known served file")
        return match.group("ref") + b"?v=" + pin.encode("ascii") + b"-" + served_sha[key][:16].encode("ascii")
    return REFERENCE.sub(stamp, source)


def _tracked_visitor(root: Path) -> list[str]:
    tracked = subprocess.run(["git", "ls-files", "-z", "visitor"], cwd=root, capture_output=True, check=True).stdout
    return sorted(name for name in tracked.decode("utf-8").split("\0") if name)


def _served_files(root: Path) -> list[str]:
    return [name for name in _tracked_visitor(root) if name not in REPOSITORY_ONLY and name != MANIFEST]


def build(root: Path, pin: str, provenance: dict[str, object] | None) -> tuple[dict[str, object], dict[str, bytes]]:
    sources = {name: (root / name).read_bytes() for name in _served_files(root)}
    # Keys are relative to the published mathcase/ directory.
    served_sha: dict[str, str] = {}
    owned = (provenance or {}).get("site_owned_sha256")
    if isinstance(owned, dict):
        served_sha.update({str(key): str(value) for key, value in owned.items()})
    for key in REPOSITORY_ASSETS:
        served_sha[key] = sha((root / key).read_bytes())
    served: dict[str, bytes] = {}
    pending = dict(sources)
    while pending:
        progress = False
        for name in sorted(pending):
            source = pending[name]
            needed = [_resolve(name, match.group("ref").decode("utf-8")) for match in REFERENCE.finditer(source)]
            if any(key not in served_sha for key in needed):
                continue
            data = to_served(source, name, pin, served_sha)
            served[name] = data
            served_sha[name] = sha(data)
            del pending[name]
            progress = True
        if not progress:
            raise SystemExit("stamped references form a cycle or name unknown files: " + ", ".join(sorted(pending)))
    engine = [name for name, data in sources.items() if ENGINE_PIN_LITERAL.search(data)]
    for name in engine:
        literal = ENGINE_PIN_LITERAL.search(sources[name]).group(1).decode("ascii")  # type: ignore[union-attr]
        if literal != pin:
            raise SystemExit(f"{name} loads the engine at {literal}, but the manifest pin is {pin}")
    manifest: dict[str, object] = {
        "schema": SCHEMA,
        "stamp_rule": STAMP_RULE,
        "engine_pin": pin,
        "engine_pin_files": engine,
        "served": [
            {"path": name, "source_sha256": sha(sources[name]), "served_sha256": sha(served[name]), "bytes": len(served[name])}
            for name in sorted(served)
        ],
        "repository_assets": [
            {"path": key, "sha256": served_sha[key], "loaded_by": loaded_by} for key, loaded_by in sorted(REPOSITORY_ASSETS.items())
        ],
        "site_owned_outside_visitor": [
            {"path": key, "sha256": served_sha[key], "kind": kind, "loaded_by": loaded_by}
            for key, (kind, loaded_by) in sorted(SITE_OWNED.items())
        ],
        "repository_only": list(REPOSITORY_ONLY),
    }
    if provenance is not None:
        manifest["changes_since_import"] = _changes_since_import(provenance, sources, served)
        manifest["import_provenance"] = provenance
    return manifest, served


def _changes_since_import(provenance: dict[str, object], sources: dict[str, bytes], served: dict[str, bytes]) -> list[dict[str, str]]:
    """Files whose served bytes differ from the bytes imported from the site.

    `edited` files have different source bytes and must carry a note in CHANGE_NOTES;
    `restamped` files have the imported source bytes and differ only because they
    reference an edited file, whose stamp changed with its bytes."""
    imported_served = provenance.get("served_sha256")
    imported_source = provenance.get("source_sha256")
    if not isinstance(imported_served, dict) or not isinstance(imported_source, dict):
        return []
    changes: list[dict[str, str]] = []
    for name in sorted(served):
        if sha(served[name]) == imported_served.get(name):
            continue
        edited = sha(sources[name]) != imported_source.get(name)
        if edited and name not in CHANGE_NOTES:
            raise SystemExit(f"{name} differs from the imported source and has no entry in CHANGE_NOTES")
        changes.append({
            "path": name,
            "kind": "edited" if edited else "restamped",
            "note": CHANGE_NOTES[name] if edited else "unchanged source; its stamp follows an edited file it references",
            "imported_served_sha256": str(imported_served.get(name)),
            "served_sha256": sha(served[name]),
        })
    return changes


def _existing(root: Path) -> dict[str, object]:
    return json.loads((root / MANIFEST).read_text(encoding="utf-8"))


def _render(manifest: dict[str, object]) -> bytes:
    return (json.dumps(manifest, indent=1, sort_keys=False) + "\n").encode("utf-8")


def expected_served(root: Path) -> dict[str, bytes]:
    """The bytes that must be published, derived from the source and the manifest."""
    manifest = _existing(root)
    provenance = manifest.get("import_provenance") if isinstance(manifest.get("import_provenance"), dict) else None
    return build(root, str(manifest["engine_pin"]), provenance)[1]  # type: ignore[arg-type]


def check_pin_ancestry(root: Path, pin: str) -> str:
    # needs full history: engine pin ancestry
    """'ok', 'not-ancestor' or 'unavailable' (shallow checkout or pin not fetched).

    A shallow repository can show that the pin is an ancestor but cannot show that it is not:
    the history that would connect them may be cut off. So a "no" from a shallow repository is
    'unavailable', and only a full repository can answer 'not-ancestor'."""
    if subprocess.run(["git", "cat-file", "-e", pin + "^{commit}"], cwd=root, capture_output=True).returncode:
        return "unavailable"
    result = subprocess.run(["git", "merge-base", "--is-ancestor", pin, "HEAD"], cwd=root, capture_output=True)
    if result.returncode == 0:
        return "ok"
    shallow = subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=root, capture_output=True, text=True)
    if shallow.returncode != 0 or shallow.stdout.strip() != "false":
        return "unavailable"
    return "not-ancestor"


def compare_site_root(root: Path, site_root: Path) -> list[str]:
    manifest = _existing(root)
    problems: list[str] = []
    expected = {name: sha(data) for name, data in expected_served(root).items()}
    for name, digest in expected.items():
        target = site_root / name
        if not target.is_file():
            problems.append(f"missing on the site: {name}")
        elif sha(target.read_bytes()) != digest:
            problems.append(f"bytes differ: {name}")
    published = {
        path.relative_to(site_root).as_posix()
        for path in (site_root / "visitor").rglob("*") if path.is_file()
    }
    for extra in sorted(published - set(expected)):
        problems.append(f"extra file on the site: {extra}")
    for item in manifest["site_owned_outside_visitor"]:  # type: ignore[union-attr]
        target = site_root / item["path"]
        if not target.is_file() or sha(target.read_bytes()) != item["sha256"]:
            problems.append(f"site-owned file differs or is missing: {item['path']}")
    return problems


def compare_live(root: Path, base: str) -> list[str]:
    manifest = _existing(root)
    problems: list[str] = []
    expected = {name: sha(data) for name, data in expected_served(root).items()}
    expected.update({item["path"]: item["sha256"] for item in manifest["site_owned_outside_visitor"]})  # type: ignore[union-attr]
    for name, digest in sorted(expected.items()):
        request = urllib.request.Request(base.rstrip("/") + "/" + name, method="GET", headers={"User-Agent": "mathcase-served-assets-check"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 - read-only GET of a URL given on the command line
                data = response.read()
        except OSError as exc:
            problems.append(f"cannot read {name}: {exc}")
            continue
        if sha(data) != digest:
            problems.append(f"bytes differ: {name}")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="fail if the committed manifest is not what the tree produces")
    group.add_argument("--write", action="store_true", help="rewrite the manifest (keeps the pin and the import provenance)")
    group.add_argument("--compare-site-root", type=Path, help="read-only comparison with a checkout of the published mathcase/ directory")
    group.add_argument("--compare-live", help="read-only GET comparison with the published base URL")
    args = parser.parse_args()
    current = _existing(ROOT)
    provenance = current.get("import_provenance") if isinstance(current.get("import_provenance"), dict) else None
    if args.write or args.check:
        rebuilt = _render(build(ROOT, str(current["engine_pin"]), provenance)[0])  # type: ignore[arg-type]
        if args.write:
            (ROOT / MANIFEST).write_bytes(rebuilt)
            print("WROTE", MANIFEST)
            return 0
        if (ROOT / MANIFEST).read_bytes() != rebuilt:
            print("MANIFEST_OUT_OF_DATE run: python scripts/build_visitor_manifest.py --write")
            return 1
        print("PASS_VISITOR_SERVED_ASSETS_MANIFEST")
        return 0
    problems = compare_site_root(ROOT, args.compare_site_root) if args.compare_site_root else compare_live(ROOT, args.compare_live)
    for problem in problems:
        print("FAIL", problem)
    if not problems:
        print("PASS_SERVED_ASSETS_MATCH")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
