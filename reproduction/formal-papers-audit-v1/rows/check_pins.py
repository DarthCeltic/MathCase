#!/usr/bin/env python3
"""Check the paper snapshot pins and named-item drift.

The check is read-only.  It uses the public GitHub tree API so a reviewer can
rerun it without cloning the large formal-papers repositories.  For offline
work, pass ``--repo-root`` once per repository name; the same comparison then
uses ``git ls-tree`` and never contacts the network.

The sample pin table records the last DeepMind main snapshot before reading
started (2026-12-07 UTC) as ``snapshot_commit``.  ``same_bytes`` compares every
blob below ``arxiv/<id>/`` at that snapshot and at the public-link
``pinned_commit``.  ``status`` compares the snapshot with today's main branch
and makes later drift visible without changing the historical link.  A changed
row records the commits that touched its case after the snapshot.
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parent
GITHUB_API = "https://api.github.com/repos/google-deepmind"
SNAPSHOT_DATE = "2026-12-07T23:59:59Z"
README_LINK_STATUS = "README link path edited upstream 2026-12-08 (09f408b0); statement files unchanged"


class SourceError(RuntimeError):
    pass


class Trees:
    def __init__(self, repo_roots: dict[str, Path], offline: bool):
        self.repo_roots = repo_roots
        self.offline = offline
        self.cache: dict[tuple[str, str], dict[str, str]] = {}
        self.heads: dict[str, str] = {}
        self.commit_cache: dict[tuple[str, str], list[str]] = {}

    @staticmethod
    def _api(url: str) -> dict:
        req = Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "MathCase-audit-pin-check"})
        try:
            with urlopen(req, timeout=45) as response:
                return json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError) as exc:
            raise SourceError(f"GitHub request failed: {exc}") from exc

    def _local(self, repo: str, commit: str) -> dict[str, str]:
        root = self.repo_roots.get(repo)
        if root is None:
            raise SourceError(f"no local clone supplied for {repo}; pass --repo-root {repo}=PATH")
        check = subprocess.run(
            ["git", "-C", str(root), "cat-file", "-e", f"{commit}^{{commit}}"],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        if check.returncode:
            raise SourceError(f"{repo}@{commit}: commit is not present in {root}")
        result = subprocess.run(
            ["git", "-C", str(root), "ls-tree", "-r", "-t", commit],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        if result.returncode:
            raise SourceError(f"{repo}@{commit}: git ls-tree failed: {result.stderr.strip()}")
        tree: dict[str, str] = {}
        for line in result.stdout.splitlines():
            meta, path = line.split("\t", 1)
            mode, kind, sha = meta.split()
            if kind == "blob":
                tree[path] = sha
        return tree

    def tree(self, repo: str, commit: str) -> dict[str, str]:
        key = (repo, commit)
        if key in self.cache:
            return self.cache[key]
        if self.offline or repo in self.repo_roots:
            result = self._local(repo, commit)
        else:
            url = f"{GITHUB_API}/{quote(repo)}/git/trees/{quote(commit)}?recursive=1"
            payload = self._api(url)
            if payload.get("truncated"):
                # Large formal-papers repositories exceed the API's recursive
                # response limit.  Walk only the arxiv subtree instead.
                root = self._api(f"{GITHUB_API}/{quote(repo)}/git/trees/{quote(commit)}")
                arxiv = next((entry for entry in root.get("tree", []) if entry.get("path") == "arxiv" and entry.get("type") == "tree"), None)
                if arxiv is None:
                    raise SourceError(f"{repo}@{commit}: no arxiv tree in truncated response")
                subtree = self._api(f"{GITHUB_API}/{quote(repo)}/git/trees/{quote(arxiv['sha'])}?recursive=1")
                if subtree.get("truncated"):
                    raise SourceError(f"{repo}@{commit}: arxiv subtree is also truncated")
                result = {f"arxiv/{entry['path']}": entry["sha"] for entry in subtree.get("tree", []) if entry.get("type") == "blob"}
            else:
                result = {entry["path"]: entry["sha"] for entry in payload.get("tree", []) if entry.get("type") == "blob"}
        self.cache[key] = result
        return result

    def head(self, repo: str) -> str:
        if repo in self.heads:
            return self.heads[repo]
        root = self.repo_roots.get(repo)
        if root is not None:
            result = subprocess.run(
                ["git", "-C", str(root), "rev-parse", "origin/main"],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            if result.returncode:
                result = subprocess.run(
                    ["git", "-C", str(root), "rev-parse", "HEAD"],
                    capture_output=True, text=True, encoding="utf-8", check=False,
                )
            if result.returncode:
                raise SourceError(f"{repo}: could not determine main in {root}")
            value = result.stdout.strip()
        else:
            url = f"{GITHUB_API}/{quote(repo)}/git/ref/heads/main"
            try:
                value = self._api(url)["object"]["sha"]
            except (SourceError, KeyError) as exc:
                raise SourceError(f"{repo}: main ref request failed: {exc}") from exc
        self.heads[repo] = value
        return value

    def commits_touching(self, repo: str, path: str, snapshot: str) -> list[str]:
        """Return commits touching *path* after the fixed snapshot.

        Offline runs use ``git log`` from the supplied clone.  Online runs use
        GitHub's path-filtered commits endpoint.  The recorded list is checked
        exactly, so a changed row cannot silently lose its provenance.
        """
        key = (repo, path)
        if key in self.commit_cache:
            return self.commit_cache[key]
        root = self.repo_roots.get(repo)
        if root is not None:
            result = subprocess.run(
                ["git", "-C", str(root), "log", "--format=%H", "--since=" + SNAPSHOT_DATE,
                 "--all", "--", path],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            if result.returncode:
                raise SourceError(f"{repo}: git log failed: {result.stderr.strip()}")
            commits = [line.strip() for line in result.stdout.splitlines() if line.strip()]
        else:
            payload = self._api(
                f"{GITHUB_API}/{quote(repo)}/commits?path={quote(path)}&since={quote(SNAPSHOT_DATE)}&per_page=100"
            )
            commits = [item["sha"] for item in payload]
        self.commit_cache[key] = commits
        return commits


def scoped(tree: dict[str, str], arxiv: str) -> dict[str, str]:
    prefix = f"arxiv/{arxiv}/"
    return {path: sha for path, sha in tree.items() if path.startswith(prefix)}


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    required = {
        "arxiv", "repository", "snapshot_commit", "pinned_commit", "path",
        "same_bytes", "removed_in", "changed_commits", "status",
    }
    if rows and not required.issubset(rows[0]):
        raise SourceError(f"{path}: expected columns {sorted(required)}")
    return rows


def check_sample(trees: Trees, rows: list[dict[str, str]]) -> tuple[int, list[dict[str, str]]]:
    errors = 0
    report: list[dict[str, str]] = []
    for row in rows:
        arxiv = row["arxiv"]
        repo = row["repository"]
        snapshot = row["snapshot_commit"]
        pinned = row["pinned_commit"]
        snapshot_scope = scoped(trees.tree(repo, snapshot), arxiv)
        pinned_scope = scoped(trees.tree(repo, pinned), arxiv)
        same = snapshot_scope == pinned_scope
        current = scoped(trees.tree(repo, trees.head(repo)), arxiv)
        if not snapshot_scope or not pinned_scope:
            print(f"FAIL {arxiv}: missing case tree at snapshot/pinned commit")
            errors += 1
        if row["same_bytes"] != ("yes" if same else "no"):
            print(f"FAIL {arxiv}: same_bytes={row['same_bytes']} but computed {'yes' if same else 'no'}")
            errors += 1
        if not same and snapshot != pinned:
            print(f"FAIL {arxiv}: snapshot and pinned bytes differ but the public pin is not the snapshot")
            errors += 1
        if row["path"] not in pinned_scope:
            print(f"FAIL {arxiv}: pinned path does not resolve: {row['path']}")
            errors += 1
        removed = not current
        if removed:
            status = row["status"]
            if not row["removed_in"] or not status.startswith("removed upstream"):
                print(f"FAIL {arxiv}: current case is absent but removal is not recorded")
                errors += 1
            if current != snapshot_scope:
                expected_commits = trees.commits_touching(repo, f"arxiv/{arxiv}", snapshot)
                recorded = [value for value in row["changed_commits"].split(";") if value]
                if recorded != expected_commits:
                    print(f"FAIL {arxiv}: changed_commits does not match repository history")
                    errors += 1
        elif current != snapshot_scope:
            if not (row["status"].startswith("changed upstream after 2026-12-07") or row["status"] == README_LINK_STATUS):
                print(f"FAIL {arxiv}: current bytes differ but status is {row['status']!r}")
                errors += 1
            expected_commits = trees.commits_touching(repo, f"arxiv/{arxiv}", snapshot)
            recorded = [value for value in row["changed_commits"].split(";") if value]
            if recorded != expected_commits:
                print(f"FAIL {arxiv}: changed_commits does not match repository history")
                errors += 1
            changed_paths = sorted(path for path in set(snapshot_scope) | set(current) if snapshot_scope.get(path) != current.get(path))
            print(f"{arxiv}: changed files: {', '.join(changed_paths)}")
        elif row["changed_commits"]:
            print(f"FAIL {arxiv}: unchanged row has changed_commits")
            errors += 1
        elif row["status"] not in ("unchanged", "unchanged since read"):
            print(f"FAIL {arxiv}: current bytes match but status is {row['status']!r}")
            errors += 1
        report.append({"arxiv": arxiv, "repository": repo, "snapshot_commit": snapshot, "pinned_commit": pinned,
                       "current_commit": trees.head(repo), "status": row["status"],
                       "same_bytes": "yes" if same else "no", "current_exists": "no" if removed else "yes"})
    print(f"sample pins: {len(rows)} rows, {errors} error(s)")
    return errors, report


def check_named(trees: Trees, path: Path) -> tuple[int, list[dict[str, str]]]:
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    errors = 0
    report: list[dict[str, str]] = []
    for row in rows:
        arxiv, repo, read = row["arxiv"], row["repository"], row["read_commit"]
        read_scope = scoped(trees.tree(repo, read), arxiv)
        current_commit = trees.head(repo)
        current_scope = scoped(trees.tree(repo, current_commit), arxiv)
        if not current_scope:
            status = "removed upstream"
            errors += 1
        elif not read_scope:
            status = "not present at read commit"
            errors += 1
        elif current_scope != read_scope:
            status = "changed upstream since read"
            errors += 1
        else:
            status = "unchanged"
        recorded_status = row.get("status", "")
        if recorded_status and recorded_status != status and not (
            arxiv == "2211.06645" and recorded_status.startswith("changed upstream 2026-12-09") and status == "changed upstream since read"
        ):
            errors += 1
            print(f"{arxiv}: recorded status {recorded_status!r} does not match computed {status!r}")
        changed = sorted(path for path in set(read_scope) | set(current_scope) if read_scope.get(path) != current_scope.get(path))
        report.append({"arxiv": arxiv, "repository": repo, "read_commit": read,
                       "current_commit": current_commit, "status": status,
                       "changed_files": changed})
        print(f"{arxiv}: {status} ({repo}@{read} -> {current_commit})")
    print(f"named items: {len(rows)} rows, {errors} alert(s)")
    return errors, report


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="use only clones supplied with --repo-root")
    parser.add_argument("--repo-root", action="append", default=[], metavar="REPO=PATH")
    parser.add_argument("--named", action="store_true", help="check rows/named-items.csv against current main")
    parser.add_argument("--json", type=Path, help="write the machine-readable report")
    args = parser.parse_args(argv)
    repo_roots: dict[str, Path] = {}
    for value in args.repo_root:
        if "=" not in value:
            parser.error("--repo-root must be REPO=PATH")
        repo, raw = value.split("=", 1)
        repo_roots[repo] = Path(raw)
    trees = Trees(repo_roots, args.offline)
    try:
        if args.named:
            errors, report = check_named(trees, HERE / "named-items.csv")
        else:
            errors, report = check_sample(trees, read_rows(HERE / "pins.csv"))
    except SourceError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2
    if args.json:
        args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
