"""Build the local MathCase MCP bundle and Registry metadata from HEAD."""

from __future__ import annotations

import argparse
import io
import json
import re
import subprocess
import tempfile
import tomllib
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[2]
REPOSITORY = "https://github.com/DarthCeltic/MathCase"
BUNDLE = "mathcase-fractions.mcpb"
REGISTRY_NAME = "io.github.DarthCeltic/mathcase-fractions"
SOURCES = (
    "CITATION.cff",
    "LICENSE",
    "NOTICE",
    "SOURCE_NOTICE.md",
    "assets/mathcase-branding-kit/mathcase-icon-64.png",
    "assets/mathcase-branding-kit/mathcase-icon-256.png",
    "examples/exact-case-v1/fraction-157-true.json",
    "examples/exact-case-v1/midpoint-oblique.json",
    "mathcase/__init__.py",
    "mathcase/case.py",
    "mathcase/connect/__init__.py",
    "mathcase/connect/algebra.py",
    "mathcase/connect/catalog.py",
    "mathcase/connect/calculus.py",
    "mathcase/connect/calculus_structured.py",
    "mathcase/connect/claim_labels.py",
    "mathcase/connect/complex_numbers.py",
    "mathcase/connect/concrete_math.py",
    "mathcase/connect/coverage.py",
    "mathcase/connect/finite_claims.py",
    "mathcase/connect/decimal_arithmetic.py",
    "mathcase/connect/decimal_arithmetic_v2.py",
    "mathcase/connect/exponents_roots.py",
    "mathcase/connect/formal_verifier.py",
    "mathcase/connect/answer_printout.py",
    "mathcase/connect/answer_app.html",
    "mathcase/connect/fraction_app.html",
    "mathcase/connect/fraction_app.py",
    "mathcase/connect/fraction_server.py",
    "mathcase/connect/fractions.py",
    "mathcase/connect/geometry_units.py",
    "mathcase/connect/guided_loop.py",
    "mathcase/connect/linear_smt.py",
    "mathcase/connect/linear_systems.py",
    "mathcase/connect/kit_order.py",
    "mathcase/connect/integer_factors.py",
    "mathcase/connect/integer_parity.py",
    "mathcase/connect/ising_recount.py",
    "mathcase/connect/matrices.py",
    "mathcase/connect/modular_descent.py",
    "mathcase/connect/number_theory.py",
    "mathcase/connect/orbital.py",
    "mathcase/connect/pipeline_store.py",
    "mathcase/connect/prime_sqrt2.py",
    "mathcase/connect/probability.py",
    "mathcase/connect/quadratic_roots.py",
    "mathcase/connect/pipeline.py",
    "mathcase/connect/midpoint.py",
    "mathcase/connect/receipt_adapter.py",
    "mathcase/connect/receipt_tools.py",
    "mathcase/connect/ratios_rates.py",
    "mathcase/connect/recorded_lean.py",
    "mathcase/connect/registered_replay.py",
    "mathcase/connect/registry.py",
    "mathcase/connect/research_evidence.py",
    "mathcase/connect/sequences_series.py",
    "mathcase/connect/statistics_probability.py",
    "mathcase/connect/structured_math.py",
    "mathcase/connect/tool_results.py",
    "mathcase/connect/trigonometry.py",
    "mathcase/connect/projection.py",
    "requirements-mcp.txt",
    "proofs/first-rung/evidence/prime-sqrt2-model-reuse-r2/MathCaseCandidate.lean",
    "proofs/first-rung/evidence/prime-sqrt2-model-reuse-r2/MathCaseSqrtTwoInfiniteDescent.lean",
    "proofs/r0b/teaching-trace-v1/MathCaseR0b.lean",
    "proofs/r0b/teaching-trace-v1/MathCaseR0b.lean.stdout.jsonl",
    "proofs/r0b/teaching-trace-v1/R0bBroken.lean",
    "proofs/r0b/teaching-trace-v1/R0bBroken.lean.stdout.jsonl",
    "proofs/r0b/teaching-trace-v1/R0bRewrite.lean",
    "proofs/r0b/teaching-trace-v1/R0bRewrite.lean.stdout.jsonl",
    "proofs/r0b/teaching-trace-v1/R0bTrace.lean",
    "proofs/r0b/teaching-trace-v1/R0bTrace.lean.stdout.jsonl",
    "proofs/r0b/teaching-trace-v1/fresh-worker-receipt.json",
    "proofs/r0b/teaching-trace-v1/public-r0b-receipt.json",
    "proofs/r0b/teaching-trace-v1/replay.py",
    "proofs/r0b/teaching-trace-v1/trace-receipt.json",
    "reproduction/CASE_BRIDGE.json",
    "reproduction/CASE_REGISTRY.json",
    "reproduction/ising-d28-transition-v1/README.md",
    "reproduction/ising-d28-transition-v1/receipt.json",
    "reproduction/ising-d28-transition-v1/verify_receipt.py",
    "reproduction/prime-sqrt2-source-replay-v1/README.md",
    "reproduction/prime-sqrt2-source-replay-v1/prime-sqrt2-replay-2026-11-23.json",
    "research/public-question-catalog-v1/catalog.json",
    "schemas/mathcase-exact-case-v1.schema.json",
)


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def json_bytes(value: dict) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=True) + "\n").encode("utf-8")


def _direct_runtime_pins(requirements: list[str]) -> list[str]:
    """Return only package==version entries from a uv hash lock."""
    pins: list[str] = []
    for line in requirements:
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        match = re.fullmatch(r"([A-Za-z0-9_.-]+)==([^\s;]+)(?:\s*;.*)?(?:\s*\\)?", text)
        if match:
            pins.append(f"{match.group(1)}=={match.group(2)}")
    return pins


def _runtime_pins_match(project_dependencies: list[str], requirements: list[str]) -> bool:
    """Ensure each release dependency has the same exact lock pin."""
    locked = set(_direct_runtime_pins(requirements))
    return all(dependency in locked for dependency in project_dependencies)


def build(output: Path) -> dict[str, str]:
    if output.exists():
        raise FileExistsError(f"Choose a new output directory: {output}")
    revision = git("rev-parse", "--verify", "HEAD").decode("ascii").strip()
    manifest_bytes = git("show", f"{revision}:deploy/mcp-bundle/manifest.json")
    manifest = json.loads(manifest_bytes)
    version = manifest["version"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("The bundle version must use MAJOR.MINOR.PATCH")
    tag = f"mathcase-fractions-v{version}"

    buffer = io.BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_STORED) as archive:
        files = {
            "manifest.json": manifest_bytes,
            "server.py": git("show", f"{revision}:deploy/mcp-bundle/server.py"),
            "pyproject.toml": git("show", f"{revision}:deploy/mcp-bundle/pyproject.toml"),
        }
        for name in SOURCES:
            files[name] = git("show", f"{revision}:{name}")
        project = tomllib.loads(files["pyproject.toml"].decode("utf-8"))["project"]
        requirements = files["requirements-mcp.txt"].decode("utf-8").splitlines()
        if project["version"] != version or not _runtime_pins_match(project["dependencies"], requirements):
            raise ValueError("The runtime project and release pins must agree")
        if manifest["server"]["entry_point"] not in files:
            raise ValueError("The bundle entry point is missing")
        for name, data in sorted(files.items()):
            entry = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data)
    bundle_data = buffer.getvalue()
    bundle_hash = sha256(bundle_data).hexdigest()
    server = {
        "$schema": "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
        "name": REGISTRY_NAME,
        "title": manifest["display_name"],
        "description": manifest["description"],
        "version": version,
        "repository": {"url": REPOSITORY, "source": "github"},
        "websiteUrl": manifest["homepage"],
        "icons": [{
            "src": f"https://raw.githubusercontent.com/DarthCeltic/MathCase/{revision}/{manifest['icon']}",
            "mimeType": "image/png",
            "sizes": ["256x256"],
        }],
        "remotes": [{"type": "streamable-http", "url": "https://mathcase-mcp.onrender.com/mcp"}],
        "packages": [
            {
                "registryType": "mcpb",
                "identifier": f"{REPOSITORY}/releases/download/{tag}/{BUNDLE}",
                "fileSha256": bundle_hash,
                "transport": {"type": "stdio"},
            }
        ],
    }
    metadata = json_bytes(server)
    checksums = f"{bundle_hash}  {BUNDLE}\n{sha256(metadata).hexdigest()}  server.json\n"

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".mathcase-mcp-", dir=output.parent) as temp:
        staging = Path(temp) / "release"
        staging.mkdir()
        (staging / BUNDLE).write_bytes(bundle_data)
        (staging / "server.json").write_bytes(metadata)
        (staging / "SHA256SUMS").write_bytes(checksums.encode("ascii"))
        staging.rename(output)
    return {"revision": revision, "tag": tag, "bundle_sha256": bundle_hash, "output": str(output)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for the public artifacts")
    args = parser.parse_args()
    print(json.dumps(build(args.output.resolve()), indent=2))


if __name__ == "__main__":
    main()
