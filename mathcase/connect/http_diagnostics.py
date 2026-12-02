"""Process-local operator metrics for the HTTP adapter."""

from hmac import compare_digest
import json
import logging
import time
from uuid import uuid4

from mcp.server.transport_security import TransportSecurityMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


LOG = logging.getLogger("mathcase.http.diagnostics")
MAX_COUNT = 2**63 - 1
MAX_INSPECT_BYTES = 32 * 1024


def _rpc_outcome(body):
    """Only inspect bounded JSON responses. Return a fixed label, never content."""
    try:
        message = json.loads(body)
    except (ValueError, UnicodeError, RecursionError):
        return "unclassified"
    if not isinstance(message, dict):
        return "unclassified"
    if isinstance(message.get("error"), dict):
        return "rpc_error"
    result = message.get("result")
    if not isinstance(result, dict):
        return "unclassified"
    if result.get("isError") is True:
        return "tool_error"
    structured = result.get("structuredContent")
    if isinstance(structured, dict) and structured.get("refused") is True:
        return "refused"
    return "ok"


def _increment(counts, key):
    counts[key] = min(counts[key] + 1, MAX_COUNT)


class HTTPDiagnostics:
    def __init__(self, app, *, token, toolset, security):
        self.app = app
        self.token = token.encode("utf-8")
        self.toolset = toolset
        self.security = TransportSecurityMiddleware(security)
        self.started = time.monotonic()
        self.statuses = dict.fromkeys(("1xx", "2xx", "3xx", "4xx", "5xx"), 0)
        self.outcomes = dict.fromkeys(
            ("ok", "refused", "rpc_error", "tool_error", "http_error", "server_error", "unclassified"), 0)
        self.latencies = dict.fromkeys(("under_10_ms", "10_to_99_ms", "100_to_999_ms", "1000_ms_or_more"), 0)

    async def operator_response(self, scope):
        headers = {"Cache-Control": "no-store"}
        req = Request(scope)
        rejected = await self.security.validate_request(req)
        if rejected is not None:
            return rejected
        auth = req.headers.getlist("authorization")
        scheme, _, value = auth[0].partition(" ") if len(auth) == 1 else ("", "", "")
        if scheme.lower() != "bearer" or not compare_digest(value.encode("latin-1"), self.token):
            return Response(status_code=401, headers={**headers, "WWW-Authenticate": "Bearer"})
        if req.method != "GET":
            return Response(status_code=405, headers={**headers, "Allow": "GET"})
        return JSONResponse({
            "schema": "mathcase-http-diagnostics-v1",
            "toolset": self.toolset,
            "uptime_seconds": int(time.monotonic() - self.started),
            "requests_total": min(sum(self.statuses.values()), MAX_COUNT),
            "http_status_classes": self.statuses,
            "outcomes": self.outcomes,
            "latency_buckets": self.latencies,
        }, headers=headers)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = uuid4().hex
        path = scope["path"]
        route = path if path in ("/mcp", "/healthz", "/diagnostics") else "other"
        start = time.monotonic()
        status = 500
        started = False
        outcome = "http_error"
        inspect_json = False
        parts = bytearray()

        async def report_send(message):
            nonlocal status, outcome, inspect_json, started
            if message["type"] == "http.response.start":
                started = True
                status = message["status"]
                headers = [(k, v) for k, v in message.get("headers", []) if k.lower() != b"x-request-id"]
                headers.append((b"x-request-id", request_id.encode("ascii")))
                message = {**message, "headers": headers}
                outcome = "http_error" if status >= 400 else "ok"
                inspect_json = bool(self.token) and route == "/mcp" and status == 200 and any(
                    k.lower() == b"content-type" and v.split(b";", 1)[0] == b"application/json" for k, v in headers)
                if inspect_json:
                    outcome = "unclassified"
            elif inspect_json and message["type"] == "http.response.body":
                chunk = message.get("body", b"")
                if len(parts) + len(chunk) > MAX_INSPECT_BYTES:
                    inspect_json = False
                    parts.clear()
                elif not message.get("more_body", False):
                    outcome = _rpc_outcome(parts + chunk)
                    parts.clear()
                else:
                    parts.extend(chunk)
            await send(message)

        try:
            if route == "/diagnostics":
                response = await self.operator_response(scope) if self.token else Response(status_code=404)
                await response(scope, receive, report_send)
            else:
                await self.app(scope, receive, report_send)
        except Exception:
            outcome = "server_error"
            if started:
                raise
            response = JSONResponse({"error": "INTERNAL_ERROR"}, status_code=500)
            await response(scope, receive, report_send)
            outcome = "server_error"
        finally:
            if self.token:
                elapsed_ms = int((time.monotonic() - start) * 1000)
                bucket = ("under_10_ms" if elapsed_ms < 10 else "10_to_99_ms" if elapsed_ms < 100
                          else "100_to_999_ms" if elapsed_ms < 1000 else "1000_ms_or_more")
                # No awaits between updates. All counters belong to one ASGI process.
                _increment(self.statuses, f"{status // 100}xx")
                _increment(self.outcomes, outcome)
                _increment(self.latencies, bucket)
                LOG.info(json.dumps({"event": "mathcase.http", "request_id": request_id, "route": route,
                                     "status": status, "outcome": outcome, "duration_ms": elapsed_ms},
                                    separators=(",", ":")))
