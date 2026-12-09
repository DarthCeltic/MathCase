"""Serve a selected MathCase tool set through Streamable HTTP."""

from __future__ import annotations

from copy import deepcopy
from functools import wraps
import hmac
import json
import os
import re
from threading import Lock
from mcp.server.transport_security import TransportSecurityMiddleware, TransportSecuritySettings
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, Response
from starlette.types import ASGIApp, Receive, Scope, Send

from mathcase.connect import fraction_server, pipeline, research_evidence
from mathcase.connect.answer_printout import BOARD_URL, compact_tool_result
from mathcase.connect.http_diagnostics import HTTPDiagnostics


# The one browser origin allowed to call /mcp: the page that BOARD_URL points at.
BOARD_ORIGIN = "https://" + BOARD_URL.split("//", 1)[1].split("/", 1)[0]
_BOARD_PREFLIGHT_HEADERS = {
    "access-control-allow-origin": BOARD_ORIGIN,
    "access-control-allow-methods": "POST, OPTIONS",
    "access-control-allow-headers": "content-type, accept, mcp-protocol-version",
    "access-control-max-age": "600",
    "vary": "Origin",
}
MAX_REQUEST_BYTES = 8 * 1024
MAX_HTTP_TRANSITIONS = pipeline.MAX_TRANSITIONS
# Room for the saved packet plus fresh tool arguments and JSON-RPC metadata.
MAX_RESUME_REQUEST_BYTES = pipeline.MAX_CHECKPOINT_BYTES + MAX_REQUEST_BYTES * 2
_PIPELINE_LOCK = Lock()
_TENANT_HEADER = "authorization"
_TENANT_TOKENS_ENV = "MATHCASE_PIPELINE_TENANT_TOKENS"
_TENANT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


def _tenant_tokens() -> dict[str, str]:
    """Parse the opt-in tenant -> bearer-token map without exposing secrets."""
    raw = os.environ.get(_TENANT_TOKENS_ENV, "").strip()
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ValueError(f"{_TENANT_TOKENS_ENV} must be a JSON object") from exc
    if not isinstance(value, dict) or not value or len(value) > 64:
        raise ValueError(f"{_TENANT_TOKENS_ENV} must map 1..64 tenants to tokens")
    parsed: dict[str, str] = {}
    seen_tokens: set[str] = set()
    for tenant, token in value.items():
        if not isinstance(tenant, str) or not _TENANT_ID.fullmatch(tenant):
            raise ValueError("tenant IDs must be short alphanumeric names")
        if not isinstance(token, str) or not 16 <= len(token) <= 512:
            raise ValueError("tenant bearer tokens must be 16..512 characters")
        if token in seen_tokens:
            raise ValueError("tenant bearer tokens must be unique")
        seen_tokens.add(token)
        parsed[tenant] = token
    if not os.environ.get("MATHCASE_PIPELINE_STORE", "").strip():
        raise ValueError(f"{_TENANT_TOKENS_ENV} requires MATHCASE_PIPELINE_STORE")
    return parsed


class _TenantAuth:
    """Optional bearer authentication and tenant context for /mcp only."""

    def __init__(self, app: ASGIApp, tenants: dict[str, str]) -> None:
        self.app = app
        self.tenants = tenants

    @staticmethod
    def _token(scope: Scope) -> str:
        for name, value in scope.get("headers", []):
            if name.decode("latin-1").casefold() == _TENANT_HEADER:
                text = value.decode("latin-1")
                scheme, separator, token = text.partition(" ")
                if separator and scheme.casefold() == "bearer":
                    return token.strip()
        return ""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] != "/mcp":
            await self.app(scope, receive, send)
            return
        supplied = self._token(scope)
        tenant = next(
            (name for name, expected in self.tenants.items() if hmac.compare_digest(supplied, expected)),
            None,
        )
        if tenant is None:
            response = JSONResponse(
                {"error": "MATHCASE_AUTH_REQUIRED", "message": "Use the configured tenant bearer token."},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await response(scope, receive, send)
            return
        context = pipeline.set_tenant_context(tenant)
        try:
            await self.app(scope, receive, send)
        finally:
            pipeline.reset_tenant_context(context)


def _serialize_pipeline(tool, *, guided_enabled: bool = True):
    """Check the history quota and freeze each HTTP response inside the same lock."""
    @wraps(tool)
    def guarded(**arguments):
        with _PIPELINE_LOCK:
            token = pipeline.set_guided_actions_enabled(guided_enabled)
            try:
                result = deepcopy(tool(**arguments))
            finally:
                pipeline.reset_guided_actions_enabled(token)
            if "data" in result:
                data = result["data"]
                used = len(data["pipeline"]["events"]) - 1
                data["http_transitions_remaining"] = MAX_HTTP_TRANSITIONS - used
                if used == MAX_HTTP_TRANSITIONS:
                    data["next_actions"] = []
            return result

    return guarded


def create_app(public_host: str = "", *, toolset: str = "core") -> Starlette:
    """Serve the selected surface with optional operator-owned persistence.

    ``MATHCASE_PIPELINE_STORE`` is read by the pipeline only when explicitly
    configured. The default HTTP service remains stateless and checkpoint
    portable; the optional directory is not an account or tenant store.
    """
    if toolset not in {"core", "extended", "legacy-extended"}:
        raise ValueError("MATHCASE_MCP_TOOLSET must be core, extended or legacy-extended.")
    if public_host and not re.fullmatch(r"[A-Za-z0-9.-]+(?::[0-9]{1,5})?", public_host):
        raise ValueError("MATHCASE_MCP_PUBLIC_HOST must be a hostname with an optional port.")

    tenant_tokens = _tenant_tokens()
    # Read once at start: the image fetches the pinned index at build time, so a
    # file changing while the service runs is not something /healthz should chase.
    formal_index = research_evidence.formal_index_status()

    # Keep loopback available for local health checks and add only the actual public host.
    loopbacks = ("127.0.0.1", "localhost", "[::1]")
    allowed_hosts = [value for host in loopbacks for value in (host, f"{host}:*")]
    allowed_origins = [f"http://{host}:*" for host in loopbacks] + [BOARD_ORIGIN]
    if public_host:
        allowed_hosts.append(public_host)
        allowed_origins.append(f"https://{public_host}")

    mcp = fraction_server.create_server(include_local=toolset != "core", compact=toolset == "extended",
                                        public_origin=f"https://{public_host}" if public_host else "")
    guided_enabled = toolset != "extended"
    for tool, annotations in (
        (fraction_server.mathcase_start_pipeline, fraction_server.PIPELINE_ACTION),
        (fraction_server.mathcase_continue_pipeline, fraction_server.PIPELINE_ACTION),
        (fraction_server.mathcase_pipeline_status, fraction_server.READ_ONLY),
    ):
        mcp.remove_tool(tool.__name__)
        mcp.tool(title=fraction_server.TOOL_TITLES[tool.__name__], annotations=annotations)(
            compact_tool_result(_serialize_pipeline(tool, guided_enabled=guided_enabled))
        )

    @mcp.custom_route("/healthz", methods=["GET"])
    async def health(_request: Request) -> JSONResponse:
        commit = os.environ.get("RENDER_GIT_COMMIT", "").strip()
        if not re.fullmatch(r"[0-9a-fA-F]{40}", commit):
            commit = ""
        return JSONResponse({
            "status": "ok",
            "version": fraction_server.VERSION,
            "commit": commit,
            "formal_index": formal_index,
        })

    @mcp.custom_route("/", methods=["GET", "HEAD"])
    async def root(_request: Request) -> HTMLResponse:
        return HTMLResponse(
            "<!doctype html>"
            "<html lang='en'><head><meta charset='utf-8'><title>MathCase</title>"
            "<link rel='icon' href='/favicon.ico'>"
            "<link rel='icon' type='image/png' sizes='256x256' href='/mathcase-icon.png'>"
            "<link rel='apple-touch-icon' href='/mathcase-icon.png'></head>"
            "<body><p>This is the MathCase MCP endpoint at <a href='/mcp'>/mcp</a>.</p>"
            "<p><a href='https://darthceltic.github.io/mathcase/'>Visit MathCase</a></p></body></html>"
        )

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
        max_request_body_size=MAX_RESUME_REQUEST_BYTES,
        transport_security=security,
    )
    http_app.add_middleware(_PostOnlyMCP, security=security)
    if tenant_tokens:
        http_app.add_middleware(_TenantAuth, tenants=tenant_tokens)
    http_app.add_middleware(HTTPDiagnostics, security=security, toolset=toolset,
                            token=os.environ.get("MATHCASE_DEBUG_TOKEN", ""))
    http_app.add_middleware(_BoardOrigin)
    return http_app


class _BoardOrigin:
    """Let the visitor board, and only it, call POST /mcp from a browser.

    The allowed origin is never a wildcard and no credentials are allowed: a
    page on any other origin gets no CORS header (and the transport check still
    refuses its Origin).  The browser's preflight is answered before
    authentication so it can ask; the call itself is checked as before.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] != "/mcp":
            await self.app(scope, receive, send)
            return
        headers = {key.lower(): value for key, value in scope["headers"]}
        if headers.get(b"origin") != BOARD_ORIGIN.encode("ascii"):
            await self.app(scope, receive, send)
            return
        if scope["method"] == "OPTIONS" and b"access-control-request-method" in headers:
            await Response(status_code=204, headers=_BOARD_PREFLIGHT_HEADERS)(scope, receive, send)
            return

        async def send_with_origin(message) -> None:
            if message["type"] == "http.response.start":
                message = dict(message)
                message["headers"] = [
                    *message.get("headers", []),
                    (b"access-control-allow-origin", BOARD_ORIGIN.encode("ascii")),
                    (b"vary", b"Origin"),
                ]
            await send(message)

        await self.app(scope, receive, send_with_origin)


class _PostOnlyMCP:
    """Decline optional standalone streams, including for legacy clients."""

    def __init__(self, app: ASGIApp, security: TransportSecuritySettings) -> None:
        self.app = app
        self.security = TransportSecurityMiddleware(security)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] != "/mcp":
            await self.app(scope, receive, send)
            return
        post = scope["method"] == "POST"
        request = Request(scope, receive)
        response = await self.security.validate_request(request, is_post=post)
        if response is not None or not post:
            response = response or Response(status_code=405, headers={"Allow": "POST"})
            await response(scope, receive, send)
            return
        body = bytearray()
        async for chunk in request.stream():
            if len(chunk) > MAX_RESUME_REQUEST_BYTES - len(body):
                await Response(status_code=413)(scope, receive, send)
                return
            body.extend(chunk)
        if len(body) > MAX_REQUEST_BYTES and not _is_checkpoint_request(body):
            await Response(status_code=413)(scope, receive, send)
            return
        replay_body = bytes(body)

        async def replay_receive():
            nonlocal replay_body
            if replay_body is not None:
                payload, replay_body = replay_body, None
                return {"type": "http.request", "body": payload, "more_body": False}
            return await receive()

        await self.app(scope, replay_receive, send)


def _is_checkpoint_request(body: bytearray) -> bool:
    try:
        message = json.loads(body)
    except (UnicodeError, ValueError, RecursionError):
        return False
    if not isinstance(message, dict) or message.get("method") != "tools/call":
        return False
    params = message.get("params")
    if not isinstance(params, dict) or params.get("name") not in ("mathcase_continue_pipeline", "mathcase_pipeline_status"):
        return False
    arguments = params.get("arguments")
    return isinstance(arguments, dict) and isinstance(arguments.get("checkpoint"), dict)


app = create_app(
    os.environ.get("MATHCASE_MCP_PUBLIC_HOST", ""),
    toolset=os.environ.get("MATHCASE_MCP_TOOLSET", "extended"),
)
