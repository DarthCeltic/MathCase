#!/bin/sh
set -eu

export MATHCASE_MCP_PUBLIC_HOST="${RENDER_EXTERNAL_HOSTNAME:?missing Render hostname}"
exec python -m uvicorn mathcase.connect.mcp_http:app \
    --host 0.0.0.0 --port "${PORT:-10000}" --workers 1 \
    --limit-concurrency 16 --timeout-keep-alive 5 \
    --no-access-log --log-config /app/http-logging.json
