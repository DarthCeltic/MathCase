"""Check that bounded Lean import closures have source and compiled modules locally."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
from typing import Any


MODULE = re.compile(r"^[A-Za-z_][A-Za-z0-9_']*(?:\.[A-Za-z_][A-Za-z0-9_']*)*$")
IMPORT_LINE = re.compile(r"^\s*(?:(?:public|meta)\s+)*import\s+(.+?)\s*(?:--.*)?$")


def digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def module_file(root: Path, module: str, suffix: str) -> Path:
    return root.joinpath(*module.split(".")).with_suffix(suffix)


def direct_imports(path: Path) -> list[str]:
    source = path.read_text(encoding="utf-8", errors="strict")
    visible: list[str] = []
    index = 0
    block_depth = 0
    line_comment = False
    in_string = False
    escaped = False
    while index < len(source):
        char = source[index]
        pair = source[index : index + 2]
        if line_comment:
            if char == "\n":
                line_comment = False
                visible.append("\n")
            else:
                visible.append(" ")
            index += 1
            continue
        if block_depth:
            if pair == "/-":
                block_depth += 1
                visible.extend((" ", " "))
                index += 2
            elif pair == "-/":
                block_depth -= 1
                visible.extend((" ", " "))
                index += 2
            else:
                visible.append("\n" if char == "\n" else " ")
                index += 1
            continue
        if in_string:
            visible.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            index += 1
            continue
        if pair == "--":
            line_comment = True
            visible.extend((" ", " "))
            index += 2
        elif pair == "/-":
            block_depth = 1
            visible.extend((" ", " "))
            index += 2
        else:
            visible.append(char)
            if char == '"':
                in_string = True
            index += 1

    imports: list[str] = []
    for line in "".join(visible).splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped in {"prelude", "module"}:
            continue
        match = IMPORT_LINE.match(line)
        if not match:
            break
        for name in match.group(1).split():
            if name in {"all", "as", "hiding"}:
                break
            if MODULE.fullmatch(name) and name not in imports:
                imports.append(name)
    return imports


def write_report(path: Path, report: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode("utf-8")
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()


def parse_modules(value: str, label: str) -> list[str]:
    modules = [item.strip() for item in value.split(",") if item.strip()]
    if not modules or any(not MODULE.fullmatch(item) for item in modules):
        raise ValueError(f"{label} must be one or more qualified Lean module names")
    return list(dict.fromkeys(modules))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lean-project", required=True, type=Path)
    parser.add_argument("--lake-cache", required=True, type=Path)
    parser.add_argument("--core-source", type=Path)
    parser.add_argument("--core-olean", type=Path)
    parser.add_argument("--imports", required=True, help="comma-separated Lean module names")
    parser.add_argument(
        "--runtime-imports",
        required=True,
        help="comma-separated Pantograph bootstrap module names, checked against this exact cache",
    )
    parser.add_argument(
        "--extra-package-build-root",
        action="append",
        default=[],
        metavar="PACKAGE=PATH",
        help="an existing package build/lib/lean root overlaid from the selected project, for example plausible=...",
    )
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    project = args.lean_project.resolve(strict=True)
    cache = args.lake_cache.resolve(strict=True)
    core_source = args.core_source.resolve(strict=True) if args.core_source else None
    core_olean = args.core_olean.resolve(strict=True) if args.core_olean else None
    if (core_source is None) != (core_olean is None):
        raise ValueError("--core-source and --core-olean must be supplied together")
    manifest_path = project / "lake-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or not isinstance(manifest.get("packages"), list):
        raise ValueError("selected Lake manifest has no package list")

    source_roots: list[tuple[str, Path]] = [("project", project)]
    olean_roots: list[tuple[str, Path]] = [("project", cache / "build/lib/lean")]
    packages: list[str] = []
    missing_dependency_roots: list[dict[str, str]] = []
    extra_package_roots: dict[str, Path] = {}
    for specification in args.extra_package_build_root:
        name, separator, raw_path = specification.partition("=")
        if not separator or not name or not raw_path or name in extra_package_roots:
            raise ValueError("extra package build roots must be unique PACKAGE=PATH values")
        if name in {".", ".."} or "/" in name or "\\" in name or Path(name).name != name:
            raise ValueError("extra package build root has an unsafe package name")
        extra_root = Path(raw_path)
        if extra_root.is_symlink() or not extra_root.is_dir():
            raise ValueError(f"extra package build root for {name!r} is unavailable or unsafe")
        extra_package_roots[name] = extra_root.resolve(strict=True)
    source_packages_root = project / ".lake" / "packages"
    for package in manifest["packages"]:
        name = package.get("name") if isinstance(package, dict) else None
        if (
            not isinstance(name, str)
            or not name
            or name in {".", ".."}
            or "/" in name
            or "\\" in name
            or Path(name).name != name
        ):
            raise ValueError("Lake manifest contains an unsafe package name")
        if name in packages:
            continue
        packages.append(name)
        source_package_root = source_packages_root / name
        if source_package_root.is_dir():
            source_roots.append((f"package:{name}", source_package_root))
        else:
            cache_source_root = cache / "packages" / name
            if cache_source_root.is_dir():
                source_roots.append((f"package:{name}", cache_source_root))

        if name in extra_package_roots and not extra_package_roots[name].is_dir():
            raise ValueError(f"extra package build root for {name!r} is not a directory")
        olean_root = cache / "packages" / name / ".lake" / "build" / "lib" / "lean"
        if not olean_root.is_dir():
            extra_root = extra_package_roots.get(name)
            if extra_root is None:
                missing_dependency_roots.append({"package": name, "expected_olean_root": str(olean_root)})
            else:
                olean_roots.append((f"package:{name}:overlay", extra_root))
        else:
            olean_roots.append((f"package:{name}", olean_root))

    undeclared_extra_roots = sorted(set(extra_package_roots) - set(packages))
    if undeclared_extra_roots:
        raise ValueError("extra package build roots include packages absent from the selected Lake manifest")
    if core_source and core_olean:
        source_roots.append(("lean-core", core_source))
        olean_roots.append(("lean-core", core_olean))

    requested = parse_modules(args.imports, "imports")
    runtime_imports = parse_modules(args.runtime_imports, "runtime imports")
    required_packages = {
        package_name
        for package_name in packages
        if any(package_name.lower() == module.split(".", 1)[0].lower() for module in runtime_imports)
    }
    queue = list(dict.fromkeys(requested + runtime_imports))
    visited: dict[str, dict[str, Any]] = {}
    missing: list[dict[str, str]] = []
    opaque: list[str] = []

    while queue:
        name = queue.pop(0)
        if name in visited:
            continue
        located: tuple[str, Path] | None = None
        for candidate in source_roots:
            _, source_root = candidate
            if module_file(source_root, name, ".lean").is_file():
                located = candidate
                break
        artifact_root = next(
            (olean_root for _, olean_root in olean_roots if module_file(olean_root, name, ".olean").is_file()),
            None,
        )
        if located is None:
            if artifact_root is None:
                missing.append({"module": name, "reason": "source_and_compiled_module_missing"})
            else:
                path = module_file(artifact_root, name, ".olean")
                visited[name] = {"module": name, "classification": "COMPILED_MODULE_SOURCE_UNAVAILABLE", "olean_path": str(path), "olean_sha256": digest(path)}
                opaque.append(name)
            continue

        label, source_root = located
        if label.startswith("package:"):
            required_packages.add(label.split(":", 2)[1])
        source_path = module_file(source_root, name, ".lean")
        if artifact_root is None:
            expected_root = next(
                (root for root_label, root in olean_roots if root_label == label),
                cache / "packages" / label.removeprefix("package:") / ".lake" / "build" / "lib" / "lean" if label.startswith("package:") else cache / "build" / "lib" / "lean",
            )
            expected_olean_path = module_file(expected_root, name, ".olean")
            missing.append({"module": name, "reason": "compiled_module_missing", "source_path": str(source_path), "expected_olean_path": str(expected_olean_path)})
            continue
        olean_path = module_file(artifact_root, name, ".olean")
        children = direct_imports(source_path)
        visited[name] = {
            "module": name,
            "source_kind": label,
            "source_path": str(source_path),
            "source_sha256": digest(source_path),
            "olean_path": str(olean_path),
            "olean_sha256": digest(olean_path),
            "olean_root": str(artifact_root),
            "direct_imports": children,
        }
        queue.extend(child for child in children if child not in visited)

    required_missing_dependency_roots = [
        {**item, "required": item["package"] in required_packages}
        for item in missing_dependency_roots
        if item["package"] in required_packages
    ]
    optional_missing_dependency_roots = [
        {**item, "required": False}
        for item in missing_dependency_roots
        if item["package"] not in required_packages
    ]
    cache_identity_material = {
        "lean_project": str(project),
        "lake_manifest_sha256": digest(manifest_path),
        "lean_toolchain_sha256": digest(project / "lean-toolchain"),
        "lake_cache": str(cache),
        "dependency_roots": [
            {
                "package": name,
                "olean_root": str(cache / "packages" / name / ".lake" / "build" / "lib" / "lean"),
                "overlay_olean_root": str(extra_package_roots[name]) if name in extra_package_roots else None,
                "required": name in required_packages,
            }
            for name in packages
        ],
        "compiled_modules": [
            {"module": name, "olean_sha256": visited[name].get("olean_sha256")}
            for name in sorted(visited)
        ],
    }
    cache_identity_sha256 = hashlib.sha256(
        json.dumps(cache_identity_material, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if required_missing_dependency_roots:
        status = "MISSING_REQUIRED_DEPENDENCY_ROOTS"
    elif missing:
        status = "MISSING_COMPILED_OR_SOURCE_MODULE"
    elif optional_missing_dependency_roots:
        status = "PRECHECK_OK_WITH_UNUSED_PACKAGE_ROOTS_MISSING"
    else:
        status = "PRECHECK_OK"
    report = {
        "schema_version": "mathcase-lean-import-cache-preflight-v1",
        "lean_project": str(project),
        "lake_manifest_sha256": digest(manifest_path),
        "lean_toolchain_sha256": digest(project / "lean-toolchain"),
        "lake_cache": str(cache),
        "cache_identity_material": cache_identity_material,
        "cache_identity_sha256": cache_identity_sha256,
        "requested_imports": requested,
        "runtime_imports": runtime_imports,
        "required_packages": sorted(required_packages),
        "missing_dependency_roots": required_missing_dependency_roots + optional_missing_dependency_roots,
        "missing_required_dependency_roots": required_missing_dependency_roots,
        "missing_optional_dependency_roots": optional_missing_dependency_roots,
        "source_roots": [{"label": label, "path": str(path)} for label, path in source_roots],
        "olean_roots": [{"label": label, "path": str(path)} for label, path in olean_roots],
        "transitive_module_count": len(visited),
        "opaque_compiled_modules": sorted(opaque),
        "missing_modules": missing,
        "status": status,
        "modules": [visited[name] for name in sorted(visited)],
    }
    write_report(args.output, report)
    root_count = len(requested) + len(runtime_imports)
    print(
        f"status={report['status']} roots={root_count} transitive={len(visited)} "
        f"missing={len(missing)} missing_required_dependency_roots={len(required_missing_dependency_roots)} "
        f"missing_optional_dependency_roots={len(optional_missing_dependency_roots)} opaque={len(opaque)} "
        f"cache_identity_sha256={cache_identity_sha256} output={args.output}"
    )
    return 0 if status in {"PRECHECK_OK", "PRECHECK_OK_WITH_UNUSED_PACKAGE_ROOTS_MISSING"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
