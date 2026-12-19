#!/usr/bin/env python3
"""Build a reference-only family lookup from a pinned OpenAI Math checkout.

Standard library only. This reads upstream claims; it does not verify mathematics,
build Lean, fetch dependencies, create training labels, or infer family ownership
from similar names. Output must be a NEW directory outside the source checkout.
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import posixpath
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

PIN = "1581d4cbdd69a0faf34b2089614fe2a814316a6a"


def group(text: str, start: int) -> tuple[str, int]:
    """Read one balanced TeX brace group; escaped braces/comments do not nest."""
    while start < len(text) and text[start].isspace():
        start += 1
    if start >= len(text) or text[start] != "{":
        raise ValueError(f"Expected brace group at offset {start}")
    depth, i = 1, start + 1
    while i < len(text):
        ch = text[i]
        if ch == "\\":
            i += 2
            continue
        if ch == "%":
            end = text.find("\n", i)
            i = len(text) if end < 0 else end + 1
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i], i + 1
        i += 1
    raise ValueError(f"Unclosed TeX group at offset {start}")


def commands(text: str, name: str, arity: int):
    pattern = re.compile(r"\\" + re.escape(name) + r"(?![A-Za-z])")
    offset = 0
    while match := pattern.search(text, offset):
        offset = match.end()
        cursor = offset
        while cursor < len(text) and text[cursor].isspace():
            cursor += 1
        # Ignore the command name inside its \newcommand definition.
        if cursor >= len(text) or text[cursor] != "{":
            continue
        args = []
        for _ in range(arity):
            value, cursor = group(text, cursor)
            args.append(value)
        yield match.start(), args
        offset = cursor


def local_link(target: str, origin: str = "") -> str | None:
    """Resolve explicit relative links or this repository's GitHub blob URLs."""
    parts = urlsplit(target)
    if parts.scheme:
        prefix = "/openai/math/blob/"
        if parts.netloc.lower() != "github.com" or not parts.path.startswith(prefix):
            return None
        tail = parts.path[len(prefix):].split("/", 1)
        if len(tail) != 2:
            return None
        candidate = unquote(tail[1])
    else:
        candidate = posixpath.join(posixpath.dirname(origin), unquote(parts.path))
    candidate = posixpath.normpath(candidate)
    if candidate == ".." or candidate.startswith("../") or candidate.startswith("/"):
        return None
    return candidate


def markdown_links(text: str):
    # Link destinations can contain balanced parentheses, e.g. CAT(0) paths.
    targets, offset = [], 0
    while (start := text.find("](", offset)) >= 0:
        i, depth = start + 2, 1
        begin = i
        while i < len(text) and depth:
            if text[i] == "\\":
                i += 2
                continue
            if text[i] == "(":
                depth += 1
            elif text[i] == ")":
                depth -= 1
            i += 1
        if depth:
            break
        target = text[begin:i - 1]
        if target and not any(c.isspace() for c in target):
            targets.append(target)
        offset = i
    return targets


def scalar(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        if value[0] == '"':
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                pass
        return value[1:-1]
    return value


def yaml_references(text: str):
    """Extract only the pinned manifest's explicit simple scalar link fields.

    This deliberately is not a general YAML parser. Unrecognized structures are
    not interpreted as relationships; source lines remain the authority.
    """
    sources, results, section, current = set(), [], "", None
    for number, line in enumerate(text.splitlines(), 1):
        if top := re.match(r"^([A-Za-z_]+):", line):
            section = top.group(1)
        if section == "sources" and (item := re.match(r"^    id: (.+)$", line)):
            resolved = local_link(scalar(item.group(1)), "lean/formalization.yaml")
            if resolved:
                sources.add(resolved)
        if section == "status":
            if item := re.match(r"^    - comparator_config: (.+)$", line):
                current = {"comparator_config": "lean/" + scalar(item.group(1)),
                           "manifest_line": number}
                results.append(current)
            elif current and (item := re.match(r"^      (declaration|file): (.+)$", line)):
                value = scalar(item.group(2))
                current[item.group(1)] = "lean/" + value if item.group(1) == "file" else value
    return sources, results


def build(snapshot: Path, output: Path, expected_commit: str) -> dict:
    snapshot, output = snapshot.resolve(), output.resolve()
    if output == snapshot or snapshot in output.parents:
        raise ValueError("Output must be outside the pristine source checkout")
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite output directory: {output}")
    git = ["git", "-C", str(snapshot), "-c", "core.longpaths=true"]
    commit = subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip()
    if commit != expected_commit:
        raise ValueError(f"Wrong source commit: {commit}")
    raw_paths = subprocess.check_output(git + ["ls-tree", "-r", "--name-only", "-z", "HEAD"])
    tracked = {p.decode("utf-8") for p in raw_paths.split(b"\0") if p}
    issues: list[dict] = []

    def read(path: str) -> str:
        return (snapshot / path).read_text(encoding="utf-8")

    def exists(path: str) -> bool:
        present = path in tracked and (snapshot / path).is_file()
        if not present:
            issues.append({"kind": "missing_explicit_link", "path": path})
        return present

    overview = read("overview.tex")
    sections = list(commands(overview, "cataloguesection", 2))
    positions = [p for p, _ in sections]
    formal_sources, formal_results = yaml_references(read("lean/formalization.yaml"))
    results_by_config: dict[str, list] = {}
    for result in formal_results:
        results_by_config.setdefault(result["comparator_config"], []).append(result)
    configs_by_challenge: dict[str, list] = {}
    for config_path in sorted(tracked):
        if not config_path.startswith("lean/ComparatorChallenges/") or not config_path.endswith(".json"):
            continue
        config = json.loads(read(config_path))
        module = config.get("challenge_module")
        if isinstance(module, str):
            challenge_file = "lean/" + module.replace(".", "/") + ".lean"
            configs_by_challenge.setdefault(challenge_file, []).append((config_path, config))
    traces: dict[str, list] = {}
    for match in re.finditer(r"^\|\s*(\d{3})\s*\|\s*\[([^\]]+)\]\(([^)]+)\)", read("README.md"), re.M):
        target = local_link(match.group(3), "README.md")
        if target and exists(target):
            traces.setdefault(match.group(1), []).append({"path": target, "title": match.group(2),
                                                        "evidence": "README.md family table"})

    families = []
    mapped_pdfs, mapped_dirs, mapped_lean, mapped_configs, seen_ids = set(), set(), set(), set(), set()
    for position, (family_id, title, summary, links) in commands(overview, "resultentry", 4):
        if not re.fullmatch(r"\d{3}", family_id) or family_id in seen_ids:
            raise ValueError(f"Invalid or repeated family ID {family_id!r}")
        seen_ids.add(family_id)
        section_index = bisect.bisect_right(positions, position) - 1
        entry = {"family_id": family_id, "title_tex": title, "summary_tex": summary,
                 "summary_status": "UPSTREAM_CLAIM_NOT_MATHCASE_VERIFIED",
                 "subject_tex": sections[section_index][1][0] if section_index >= 0 else None,
                 "source_commit": commit, "overview_line": overview.count("\n", 0, position) + 1,
                 "manuscripts": [], "scope_notes": [], "lean_links": [],
                 "reasoning_summaries": traces.get(family_id, [])}
        for _, (url, label) in commands(links, "href", 2):
            target = local_link(url)
            if not target or not target.startswith("preprints/") or not exists(target):
                issues.append({"kind": "unmapped_overview_link", "family_id": family_id, "url": url})
                continue
            directory = "/".join(target.split("/")[:2])
            record = {"path": target, "label_tex": label, "upstream_url": url,
                      "pinned_url": f"https://github.com/openai/math/blob/{commit}/{target}",
                      "manuscript_directory": directory, "evidence": "overview.tex explicit href",
                      "listed_in_formalization_sources": target in formal_sources}
            for name in ("README.md", "build", "verification"):
                candidate = directory + "/" + name
                if (snapshot / candidate).exists():
                    record[name.replace(".md", "").lower() + "_path"] = candidate
            entry["manuscripts"].append(record)
            mapped_pdfs.add(target)
            mapped_dirs.add(directory)

        scope_path = f"lean/docs/{family_id}.md"
        if scope_path in tracked and exists(scope_path):
            scope = read(scope_path)
            scope_manuscripts = sorted({p for target in markdown_links(scope)
                                        if (p := local_link(target, scope_path)) and p.startswith("preprints/")})
            overlap = sorted({m["path"] for m in entry["manuscripts"]}.intersection(scope_manuscripts))
            entry["scope_notes"].append({"path": scope_path, "evidence": "upstream numbered scope note",
                                         "manuscript_links": scope_manuscripts,
                                         "current_catalogue_manuscript_overlap": overlap})
            if not overlap:
                issues.append({"kind": "scope_manuscript_differs_from_current_catalogue",
                               "family_id": family_id, "scope_note": scope_path,
                               "scope_manuscript_links": scope_manuscripts})
            for target in markdown_links(scope):
                resolved = local_link(target, scope_path)
                if not resolved or not resolved.startswith("lean/ComparatorChallenges/") or not exists(resolved):
                    continue
                for config_path, config in configs_by_challenge.get(resolved, []):
                    linked = {"challenge_file": resolved, "config_path": config_path,
                              "evidence": f"{scope_path} explicit challenge link and JSON challenge_module",
                              "config_theorem_names": config.get("theorem_names", []),
                              "formalization_records": results_by_config.get(config_path, [])}
                    module = config.get("solution_module")
                    if isinstance(module, str):
                        solution_path = "lean/" + module.replace(".", "/") + ".lean"
                        if exists(solution_path):
                            linked["solution_file"] = solution_path
                            mapped_lean.add(solution_path)
                    for record in linked["formalization_records"]:
                        if "file" in record and exists(record["file"]):
                            mapped_lean.add(record["file"])
                    mapped_configs.add(config_path)
                    entry["lean_links"].append(linked)
        families.append(entry)

    all_dirs = {"/".join(p.split("/")[:2]) for p in tracked if p.startswith("preprints/")}
    all_pdfs = {p for p in tracked if p.startswith("preprints/") and p.endswith(".pdf")}
    all_lean = {p for p in tracked if p.startswith("lean/OAI/") and p.endswith(".lean")}
    all_configs = {p for p in tracked if p.startswith("lean/ComparatorChallenges/") and p.endswith(".json")}
    metadata_inputs = ["overview.tex", "README.md", "lean/formalization.yaml", "history.md"]
    coverage = {"schema": "mathcase.openai_math.family_index.v1", "source_commit": commit,
                "snapshot_path": str(snapshot), "family_count": len(families),
                "tracked_file_count": len(tracked), "mapped_manuscript_pdf_count": len(mapped_pdfs),
                "preprint_pdf_count": len(all_pdfs), "mapped_manuscript_directory_count": len(mapped_dirs),
                "preprint_directory_count": len(all_dirs), "families_with_scope_notes": sum(bool(f["scope_notes"]) for f in families),
                "families_with_lean_links": sum(bool(f["lean_links"]) for f in families),
                "families_with_reasoning_summaries": sum(bool(f["reasoning_summaries"]) for f in families),
                "explicitly_linked_lean_file_count": len(mapped_lean), "oai_lean_file_count": len(all_lean),
                "unmapped_oai_lean_file_count": len(all_lean - mapped_lean),
                "unmapped_preprint_pdfs": sorted(all_pdfs - mapped_pdfs),
                "unmapped_preprint_directories": sorted(all_dirs - mapped_dirs),
                "unmapped_formalization_source_paths": sorted(formal_sources - mapped_pdfs),
                "unmapped_comparator_configs": sorted(all_configs - mapped_configs),
                "issues": issues,
                "metadata_sha256": {p: hashlib.sha256((snapshot / p).read_bytes()).hexdigest() for p in metadata_inputs},
                "limitations": ["Reference relationships and upstream claims only; no theorem verification or training eligibility.",
                                "Unmapped files remain in the source snapshot; no ownership guessed by topic or directory similarity.",
                                "Only explicit entry-point Lean links are mapped; transitive imports are not family ownership.",
                                "Formalization YAML extraction covers known simple source/config/declaration/file scalars only.",
                                "Revision and withdrawal history must be consulted before using manuscript claims."]}
    if not families:
        raise ValueError("No catalogue families parsed")
    output.mkdir(parents=True, exist_ok=False)
    with (output / "families.jsonl").open("x", encoding="utf-8", newline="\n") as handle:
        for family in families:
            handle.write(json.dumps(family, ensure_ascii=False, sort_keys=True) + "\n")
    with (output / "coverage.json").open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(coverage, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
    return coverage


def self_test():
    text = r"\newcommand{\resultentry}[4]{} \resultentry{001}{A \{literal\} {nested}}{x\%y}{\href{a}{b}}"
    parsed = list(commands(text, "resultentry", 4))
    assert len(parsed) == 1 and parsed[0][1][1] == r"A \{literal\} {nested}"
    assert list(commands(parsed[0][1][3], "href", 2))[0][1] == ["a", "b"]
    assert markdown_links("[CAT(0)](../CAT(0)-spaces/paper.pdf)") == ["../CAT(0)-spaces/paper.pdf"]
    assert group("{a% } ignored\n{b}}", 0)[0] == "a% } ignored\n{b}"
    try:
        group("{unclosed", 0)
    except ValueError:
        pass
    else:
        raise AssertionError("Unclosed group accepted")
    print("TeX brace parser self-test passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--expected-commit", default=PIN)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        if args.snapshot is None and args.output_dir is None:
            return
    if args.snapshot is None or args.output_dir is None:
        parser.error("--snapshot and --output-dir are required for a build")
    result = build(args.snapshot, args.output_dir, args.expected_commit)
    print(json.dumps({k: v for k, v in result.items() if k.endswith("count") or k.startswith("families_with")}, indent=2))


if __name__ == "__main__":
    main()
