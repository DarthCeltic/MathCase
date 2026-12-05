FROM gcc:14-bookworm@sha256:5e927c284bf55a7dc796262e311a0703344f62f41f5621eb56843111b1d37e15 AS ising-build
WORKDIR /build
COPY mathcase/connect/ising_low_boundary_transfer.cpp ./low_boundary_transfer.cpp
RUN g++ -std=c++17 -O2 -static -Wall -Wextra -Wpedantic low_boundary_transfer.cpp -o /mathcase-ising-low-boundary-transfer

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
COPY mathcase/connect/catalog.py mathcase/connect/formal_verifier.py mathcase/connect/linear_smt.py mathcase/connect/kit_order.py mathcase/connect/receipt_adapter.py mathcase/connect/calculus.py mathcase/connect/concrete_math.py mathcase/connect/research_evidence.py mathcase/connect/orbital.py mathcase/connect/probability.py mathcase/connect/decimal_arithmetic.py mathcase/connect/decimal_arithmetic_v2.py mathcase/connect/integer_factors.py mathcase/connect/quadratic_roots.py mathcase/connect/unbounded_linear.py mathcase/connect/integer_parity.py mathcase/connect/
COPY mathcase/connect/ising_recount.py mathcase/connect/ising_low_boundary_transfer.cpp mathcase/connect/modular_descent.py mathcase/connect/
COPY --from=ising-build --chmod=0555 /mathcase-ising-low-boundary-transfer /usr/local/bin/mathcase-ising-low-boundary-transfer
COPY mathcase/connect/__init__.py mathcase/connect/fractions.py mathcase/connect/pipeline.py mathcase/connect/projection.py mathcase/connect/mcp_http.py mathcase/connect/http_diagnostics.py mathcase/connect/fraction_server.py mathcase/connect/tool_results.py mathcase/connect/midpoint.py mathcase/connect/receipt_tools.py mathcase/connect/fraction_app.py mathcase/connect/fraction_app.html mathcase/connect/
COPY research/public-question-catalog-v1/catalog.json research/public-question-catalog-v1/
COPY research/public-mcp-evidence-v1/allowlist.json research/public-mcp-evidence-v1/
COPY mathcase/connect/recorded_lean.py mathcase/connect/
COPY proofs/r0b/teaching-trace-v1/MathCaseR0b.lean proofs/r0b/teaching-trace-v1/MathCaseR0b.lean.stdout.jsonl proofs/r0b/teaching-trace-v1/R0bTrace.lean proofs/r0b/teaching-trace-v1/R0bTrace.lean.stdout.jsonl proofs/r0b/teaching-trace-v1/R0bBroken.lean proofs/r0b/teaching-trace-v1/R0bBroken.lean.stdout.jsonl proofs/r0b/teaching-trace-v1/R0bRewrite.lean proofs/r0b/teaching-trace-v1/R0bRewrite.lean.stdout.jsonl proofs/r0b/teaching-trace-v1/fresh-worker-receipt.json proofs/r0b/teaching-trace-v1/public-r0b-receipt.json proofs/r0b/teaching-trace-v1/trace-receipt.json proofs/r0b/teaching-trace-v1/replay.py proofs/r0b/teaching-trace-v1/README.md proofs/r0b/teaching-trace-v1/SHA256SUMS proofs/r0b/teaching-trace-v1/

EXPOSE 7860
USER 1000:1000
CMD ["python", "-m", "uvicorn", "mathcase.connect.mcp_http:app", "--host", "0.0.0.0", "--port", "7860", "--limit-concurrency", "16", "--timeout-keep-alive", "5", "--no-access-log", "--log-config", "/app/http-logging.json"]
