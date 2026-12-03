FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements-mcp.txt ./
RUN python -m pip install --no-cache-dir -r requirements-mcp.txt

COPY LICENSE NOTICE SOURCE_NOTICE.md CITATION.cff ./
COPY assets/mathcase-branding-kit/favicon.ico assets/mathcase-branding-kit/mathcase-icon-64.png assets/mathcase-branding-kit/mathcase-icon-256.png assets/mathcase-branding-kit/
COPY deploy/mcp-http/logging.json /app/http-logging.json
COPY --chmod=0555 deploy/mcp-http/start-render.sh /app/start-render.sh
COPY mathcase/__init__.py mathcase/case.py mathcase/
COPY mathcase/connect/catalog.py mathcase/connect/formal_verifier.py mathcase/connect/linear_smt.py mathcase/connect/kit_order.py mathcase/connect/receipt_adapter.py mathcase/connect/calculus.py mathcase/connect/orbital.py mathcase/connect/probability.py mathcase/connect/prime_sqrt2.py mathcase/connect/registered_replay.py mathcase/connect/registry.py mathcase/connect/pipeline_store.py mathcase/connect/integer_factors.py mathcase/connect/quadratic_roots.py mathcase/connect/decimal_arithmetic.py mathcase/connect/
COPY mathcase/connect/__init__.py mathcase/connect/fractions.py mathcase/connect/pipeline.py mathcase/connect/projection.py mathcase/connect/mcp_http.py mathcase/connect/http_diagnostics.py mathcase/connect/fraction_server.py mathcase/connect/tool_results.py mathcase/connect/midpoint.py mathcase/connect/receipt_tools.py mathcase/connect/fraction_app.py mathcase/connect/fraction_app.html mathcase/connect/
COPY research/public-question-catalog-v1/catalog.json research/public-question-catalog-v1/
COPY reproduction/CASE_REGISTRY.json reproduction/
COPY reproduction/CASE_BRIDGE.json reproduction/
COPY reproduction/prime-sqrt2-source-replay-v1/README.md reproduction/prime-sqrt2-source-replay-v1/prime-sqrt2-replay-2026-11-23.json reproduction/prime-sqrt2-source-replay-v1/
COPY proofs/first-rung/evidence/prime-sqrt2-model-reuse-r2/MathCaseCandidate.lean proofs/first-rung/evidence/prime-sqrt2-model-reuse-r2/MathCaseSqrtTwoInfiniteDescent.lean proofs/first-rung/evidence/prime-sqrt2-model-reuse-r2/
COPY reproduction/ising-d28-transition-v1/README.md reproduction/ising-d28-transition-v1/verify_receipt.py reproduction/ising-d28-transition-v1/receipt.json reproduction/ising-d28-transition-v1/

# Empty Docker volumes inherit this directory's ownership.  Keep the bounded
# file-backed store writable by the non-root service user on first mount.
RUN install -d -o 1000 -g 1000 /var/lib/mathcase/pipeline

EXPOSE 7860
USER 1000:1000
CMD ["python", "-m", "uvicorn", "mathcase.connect.mcp_http:app", "--host", "0.0.0.0", "--port", "7860", "--limit-concurrency", "16", "--timeout-keep-alive", "5", "--no-access-log", "--log-config", "/app/http-logging.json"]
