"""Serve a selected MathCase tool set through Streamable HTTP."""

from __future__ import annotations

from copy import deepcopy
from functools import wraps
import os
import re
from threading import Lock
from mcp.server.transport_security import TransportSecurityMiddleware, TransportSecuritySettings
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.types import ASGIApp, Receive, Scope, Send

from mathcase.connect import fraction_server, projection
from mathcase.connect.http_diagnostics import HTTPDiagnostics


MAX_REQUEST_BYTES = 8 * 1024
MAX_HTTP_TRANSITIONS = 32
_PIPELINE_LOCK = Lock()


def _serialize_pipeline(tool):
    """Check the history quota and freeze each HTTP response inside the same lock."""
    @wraps(tool)
    def guarded(**arguments):
        with _PIPELINE_LOCK:
            if tool is fraction_server.mathcase_continue_pipeline:
                current = fraction_server.mathcase_pipeline_status(arguments["pipeline_id"])
                if current.get("refused"):
                    return current
                # Intake is the first event. Each successful continuation appends one.
                if len(current["data"]["pipeline"]["events"]) >= MAX_HTTP_TRANSITIONS + 1:
                    refusal = projection.ConnectRefusal(
                        "PIPELINE_HISTORY_LIMIT",
                        f"This HTTP pipeline has reached {MAX_HTTP_TRANSITIONS} transitions. "
                        "Read its status and export the receipt, or start a new pipeline.",
                    )
                    return {"contract": projection.CONTRACT, **refusal.as_dict()}
            result = deepcopy(tool(**arguments))
            if "data" in result:
                data = result["data"]
                used = len(data["pipeline"]["events"]) - 1
                data["http_transitions_remaining"] = MAX_HTTP_TRANSITIONS - used
                if used == MAX_HTTP_TRANSITIONS:
                    data["next_actions"] = []
            return result

    return guarded


def create_app(public_host: str = "", *, toolset: str = "core") -> Starlette:
    """Serve the public catalog or an explicitly selected compatibility surface."""
    if toolset not in {"core", "extended", "legacy-extended"}:
        raise ValueError("MATHCASE_MCP_TOOLSET must be core, extended or legacy-extended.")
    if public_host and not re.fullmatch(r"[A-Za-z0-9.-]+(?::[0-9]{1,5})?", public_host):
        raise ValueError("MATHCASE_MCP_PUBLIC_HOST must be a hostname with an optional port.")

    # Keep loopback available for local health checks and add only the actual public host.
    loopbacks = ("127.0.0.1", "localhost", "[::1]")
    allowed_hosts = [value for host in loopbacks for value in (host, f"{host}:*")]
    allowed_origins = [f"http://{host}:*" for host in loopbacks]
    if public_host:
        allowed_hosts.append(public_host)
        allowed_origins.append(f"https://{public_host}")

    mcp = fraction_server.create_server(include_local=toolset != "core", compact=toolset == "extended",
                                        public_origin=f"https://{public_host}" if public_host else "")
    for tool, annotations in (
        (fraction_server.mathcase_start_pipeline, fraction_server.PIPELINE_ACTION),
        (fraction_server.mathcase_continue_pipeline, fraction_server.PIPELINE_ACTION),
        (fraction_server.mathcase_pipeline_status, fraction_server.READ_ONLY),
    ):
        mcp.remove_tool(tool.__name__)
        mcp.tool(annotations=annotations)(_serialize_pipeline(tool))

    @mcp.custom_route("/healthz", methods=["GET"])
    async def health(_request: Request) -> JSONResponse:
        return JSONResponse({"status": "ok"})

    @mcp.custom_route(fraction_server.ICON_ROUTE, methods=["GET", "HEAD"])
    async def connector_icon(_request: Request) -> FileResponse:
        return FileResponse(fraction_server.BRAND_DIR / "mathcase-icon-256.png", media_type="image/png")

    @mcp.custom_route("/favicon.ico", methods=["GET", "HEAD"])
    async def favicon(_request: Request) -> FileResponse:
        return FileResponse(fraction_server.BRAND_DIR / "favicon.ico", media_type="image/x-icon")

    security = TransportSecuritySettings(
        allowed_hosts=allowed_hosts,
        allowed_origins=allowed_origins,
    )
    http_app = mcp.streamable_http_app(
        json_response=True,
        stateless_http=True,
        max_request_body_size=MAX_REQUEST_BYTES,
        transport_security=security,
    )
    http_app.add_middleware(_PostOnlyMCP, security=security)
    http_app.add_middleware(HTTPDiagnostics, security=security, toolset=toolset,
                            token=os.environ.get("MATHCASE_DEBUG_TOKEN", ""))
    return http_app


class _PostOnlyMCP:
    """Decline optional standalone streams, including for legacy clients."""

    def __init__(self, app: ASGIApp, security: TransportSecuritySettings) -> None:
        self.app = app
        self.security = TransportSecurityMiddleware(security)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"] == "/mcp" and scope["method"] != "POST":
            response = await self.security.validate_request(Request(scope))
            if response is None:
                response = Response(status_code=405, headers={"Allow": "POST"})
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)


app = create_app(
    os.environ.get("MATHCASE_MCP_PUBLIC_HOST", ""),
    toolset=os.environ.get("MATHCASE_MCP_TOOLSET", "extended"),
)
