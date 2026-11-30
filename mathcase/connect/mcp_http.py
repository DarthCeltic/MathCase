"""Serve the public MathCase fraction tools through Streamable HTTP."""

from __future__ import annotations

import os
import re
from typing import Any

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecurityMiddleware, TransportSecuritySettings
from mcp.types import ToolAnnotations
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Receive, Scope, Send

from mathcase.connect import fractions, projection
from mathcase.connect.fraction_app import build_fraction_app


MAX_REQUEST_BYTES = 8 * 1024
VERSION = "1.0.0"
READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)


def create_app(public_host: str = "") -> Starlette:
    """Create a fresh, stateless server with three public, read-only tools."""
    if public_host and not re.fullmatch(r"[A-Za-z0-9.-]+(?::[0-9]{1,5})?", public_host):
        raise ValueError("MATHCASE_MCP_PUBLIC_HOST must be a hostname with an optional port.")

    # Keep loopback available for local health checks and add only the actual public host.
    loopbacks = ("127.0.0.1", "localhost", "[::1]")
    allowed_hosts = [value for host in loopbacks for value in (host, f"{host}:*")]
    allowed_origins = [f"http://{host}:*" for host in loopbacks]
    if public_host:
        allowed_hosts.append(public_host)
        allowed_origins.append(f"https://{public_host}")

    def mathcase_find_fraction_case(question: str) -> dict[str, Any]:
        """Find the public unit-fractions case using a question of 1 to 500 characters."""
        try:
            return fractions.find_case(question)
        except projection.ConnectRefusal as refusal:
            return _refusal_result(refusal)

    def mathcase_get_fraction_evidence(case_id: str) -> dict[str, Any]:
        """Read the scope, sample input, and pinned citation for egyptian-fractions."""
        try:
            return fractions.get_evidence(case_id)
        except projection.ConnectRefusal as refusal:
            return _refusal_result(refusal)

    def mathcase_check_fraction(n: str, denominators: list[str]) -> dict[str, Any]:
        """Check 4/n against three distinct positive unit fractions.

        Pass decimal strings of at most 80 digits. For example use n="157"
        and denominators=["40", "2094", "6575160"]. The result includes the
        two cross-products, an exact receipt, and its board link.
        """
        try:
            return fractions.check_fraction(n, denominators)
        except projection.ConnectRefusal as refusal:
            return _refusal_result(refusal)

    mcp = MCPServer(
        name="mathcase-fractions",
        title="MathCase Fractions",
        version=VERSION,
        instructions=(
            "Find public unit-fraction evidence and check a supplied identity exactly. "
            "Report the verdict and source links. Offer board_url unchanged so the "
            "caller can open the same receipt on the MathCase board."
        ),
        extensions=[build_fraction_app(mathcase_check_fraction, annotations=READ_ONLY)],
    )

    mcp.tool(annotations=READ_ONLY)(mathcase_find_fraction_case)
    mcp.tool(annotations=READ_ONLY)(mathcase_get_fraction_evidence)

    @mcp.custom_route("/healthz", methods=["GET"])
    async def health(_request: Request) -> JSONResponse:
        return JSONResponse({"status": "ok"})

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


def _refusal_result(refusal: projection.ConnectRefusal) -> dict[str, Any]:
    return {"contract": projection.CONTRACT, **refusal.as_dict()}


app = create_app(os.environ.get("MATHCASE_MCP_PUBLIC_HOST", ""))
