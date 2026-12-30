FROM gcc:14-bookworm AS ising-build
WORKDIR /build
COPY mathcase/connect/ising_low_boundary_transfer.cpp ./ising_low_boundary_transfer.cpp
RUN g++ -std=c++17 -O2 -static -Wall -Wextra -Wpedantic \
    ising_low_boundary_transfer.cpp -o /mathcase-ising-low-boundary-transfer

FROM debian:bookworm-slim AS lean-runtime
ARG LEAN_VERSION=4.33.1
ARG LEAN_ARCHIVE_SHA256=890afd185370f85666025b883914ab4f4b339136f8c96167b69cfb62aecaf235
RUN apt-get update \
    && apt-get install --no-install-recommends -y ca-certificates curl zstd \
    && rm -rf /var/lib/apt/lists/* \
    && curl --fail --location --retry 3 --silent --show-error \
       --output /tmp/lean.tar.zst \
       "https://github.com/leanprover/lean4/releases/download/v${LEAN_VERSION}/lean-${LEAN_VERSION}-linux.tar.zst" \
    && echo "${LEAN_ARCHIVE_SHA256}  /tmp/lean.tar.zst" | sha256sum -c - \
    && mkdir -p /opt \
    && tar --zstd -xf /tmp/lean.tar.zst -C /opt \
    && rm /tmp/lean.tar.zst

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/opt/lean-4.33.1-linux/bin:$PATH
WORKDIR /app

COPY --from=lean-runtime /opt/lean-4.33.1-linux /opt/lean-4.33.1-linux
RUN lean --version | grep -F "Lean (version 4.33.1," \
    && lean --stdin </dev/null >/dev/null

COPY requirements-mcp.txt ./
RUN python -m pip install --no-cache-dir --require-hashes -r requirements-mcp.txt

COPY LICENSE NOTICE SOURCE_NOTICE.md CITATION.cff ./
COPY assets/mathcase-branding-kit/favicon.ico assets/mathcase-branding-kit/mathcase-icon-64.png assets/mathcase-branding-kit/mathcase-icon-256.png assets/mathcase-branding-kit/
COPY deploy/mcp-http/logging.json /app/http-logging.json
COPY --chmod=0555 deploy/mcp-http/start-render.sh /app/start-render.sh
COPY mathcase/ mathcase/
# Fetch the pinned formal index into the image.  The fetch compares each file with
# its pinned SHA-256 and writes nothing on a mismatch or a failed download, so a
# bad fetch fails the build instead of shipping a partial index.
RUN python -c "from pathlib import Path; from mathcase.connect import research_evidence as r; r.fetch_formal_index(Path(r.FORMAL_INDEX_DIRECTORY))" \
    && chmod -R a+rX /app/formal-index
COPY --from=ising-build /mathcase-ising-low-boundary-transfer /usr/local/bin/mathcase-ising-low-boundary-transfer
COPY research/public-question-catalog-v1/catalog.json research/public-question-catalog-v1/
COPY reproduction/CASE_REGISTRY.json reproduction/
COPY reproduction/CASE_BRIDGE.json reproduction/
COPY schemas/mathcase-intake-records-v1.schema.json schemas/
COPY reproduction/intake-antedb-v1/README.md reproduction/intake-antedb-v1/UPSTREAM-LICENSE reproduction/intake-antedb-v1/records.json reproduction/intake-antedb-v1/checks.json reproduction/intake-antedb-v1/
COPY reproduction/intake-equational-theories-v1/README.md reproduction/intake-equational-theories-v1/UPSTREAM-LICENSE reproduction/intake-equational-theories-v1/records.json reproduction/intake-equational-theories-v1/checks.json reproduction/intake-equational-theories-v1/
COPY reproduction/intake-fungrim-v1/README.md reproduction/intake-fungrim-v1/UPSTREAM-LICENSE reproduction/intake-fungrim-v1/records.json reproduction/intake-fungrim-v1/checks.json reproduction/intake-fungrim-v1/
COPY reproduction/intake-leaps-in-bounds-v1/README.md reproduction/intake-leaps-in-bounds-v1/UPSTREAM-LICENSE reproduction/intake-leaps-in-bounds-v1/records.json reproduction/intake-leaps-in-bounds-v1/checks.json reproduction/intake-leaps-in-bounds-v1/mathcase-package.json reproduction/intake-leaps-in-bounds-v1/
COPY reproduction/prime-sqrt2-source-replay-v1/README.md reproduction/prime-sqrt2-source-replay-v1/prime-sqrt2-replay-2026-11-23.json reproduction/prime-sqrt2-source-replay-v1/
COPY proofs/first-rung/evidence/prime-sqrt2-model-reuse-r2/MathCaseCandidate.lean proofs/first-rung/evidence/prime-sqrt2-model-reuse-r2/MathCaseSqrtTwoInfiniteDescent.lean proofs/first-rung/evidence/prime-sqrt2-model-reuse-r2/
COPY reproduction/ising-d28-transition-v1/README.md reproduction/ising-d28-transition-v1/verify_receipt.py reproduction/ising-d28-transition-v1/receipt.json reproduction/ising-d28-transition-v1/
COPY reproduction/ramsey-r66-paley101-v1/README.md reproduction/ramsey-r66-paley101-v1/verify_paley101_independent.py reproduction/ramsey-r66-paley101-v1/graph-certificate.json reproduction/ramsey-r66-paley101-v1/
COPY reproduction/riemann-source-audit-v1/README.md reproduction/riemann-source-audit-v1/check_sources.py reproduction/riemann-source-audit-v1/source-check.json reproduction/riemann-source-audit-v1/
COPY reproduction/ising-fixed-density-log-concavity-v1/README.md reproduction/ising-fixed-density-log-concavity-v1/verify.py reproduction/ising-fixed-density-log-concavity-v1/receipt.json reproduction/ising-fixed-density-log-concavity-v1/
COPY research/public-mcp-evidence-v1/allowlist.json research/public-mcp-evidence-v1/
COPY proofs/r0b/teaching-trace-v1/trace-receipt.json proofs/r0b/teaching-trace-v1/MathCaseR0b.lean proofs/r0b/teaching-trace-v1/MathCaseR0b.lean.stdout.jsonl proofs/r0b/teaching-trace-v1/public-r0b-receipt.json proofs/r0b/teaching-trace-v1/replay.py proofs/r0b/teaching-trace-v1/R0bBroken.lean proofs/r0b/teaching-trace-v1/R0bBroken.lean.stdout.jsonl proofs/r0b/teaching-trace-v1/R0bTrace.lean proofs/r0b/teaching-trace-v1/R0bTrace.lean.stdout.jsonl proofs/r0b/teaching-trace-v1/R0bRewrite.lean proofs/r0b/teaching-trace-v1/R0bRewrite.lean.stdout.jsonl proofs/r0b/teaching-trace-v1/fresh-worker-receipt.json proofs/r0b/teaching-trace-v1/SHA256SUMS proofs/r0b/teaching-trace-v1/

# Empty Docker volumes inherit this directory's ownership.  Keep the bounded
# file-backed store writable by the non-root service user on first mount.
RUN install -d -o 1000 -g 1000 /var/lib/mathcase/pipeline

EXPOSE 7860
USER 1000:1000
CMD ["python", "-m", "uvicorn", "mathcase.connect.mcp_http:app", "--host", "0.0.0.0", "--port", "7860", "--limit-concurrency", "16", "--timeout-keep-alive", "5", "--no-access-log", "--log-config", "/app/http-logging.json"]
