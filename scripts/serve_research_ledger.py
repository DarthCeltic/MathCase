from __future__ import annotations

import argparse
import ipaddress
import json
import os
from pathlib import Path
import re
import stat
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


ROOT = Path(__file__).resolve().parents[1]
MAX_EXPORT_BYTES = 8 * 1024 * 1024
MAX_CASES = 10_000
CASE_ID = re.compile(r"^mc-[0-9a-f]{64}$")
ASSETS = {
    "/": ("ui/prototype/research-ledger.html", "text/html; charset=utf-8"),
    "/ui/prototype/research-ledger.html": ("ui/prototype/research-ledger.html", "text/html; charset=utf-8"),
    "/research-ledger.js": ("ui/prototype/research-ledger.js", "application/javascript; charset=utf-8"),
    "/research-ledger-integrity.js": ("ui/prototype/research-ledger-integrity.js", "application/javascript; charset=utf-8"),
    "/ui/prototype/research-ledger.js": ("ui/prototype/research-ledger.js", "application/javascript; charset=utf-8"),
    "/ui/prototype/research-ledger-integrity.js": ("ui/prototype/research-ledger-integrity.js", "application/javascript; charset=utf-8"),
}
LEDGER_PAGE = "ui/prototype/research-ledger.html"
# The standalone ledger serves no Case Desk, so its copy of the page omits the
# navigation link that only resolves inside the full Case Desk preview.
CASE_DESK_BACK_LINK = b'<a class="back" href="index.html">Back to the Case Desk</a>'


def validate_evidence_root(value: str) -> Path:
    candidate = Path(value).expanduser()
    if not candidate.is_absolute():
        raise ValueError("evidence root must be an absolute path")
    try:
        info = candidate.lstat()
    except OSError as exc:
        raise ValueError("evidence root must already exist") from exc
    if candidate.is_symlink() or not stat.S_ISDIR(info.st_mode):
        raise ValueError("evidence root must be an existing regular directory, not a symlink")
    return candidate.resolve(strict=True)


def make_handler(evidence_root: Path, runner=subprocess.run):
    evidence_root = validate_evidence_root(str(evidence_root))

    class ResearchLedgerHandler(BaseHTTPRequestHandler):
        server_version = "MathCaseResearchLedger/1"
        sys_version = ""

        def log_message(self, _format: str, *_args: object) -> None:
            return

        def _respond(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
            )
            self.end_headers()
            if self.command != "HEAD" and body:
                self.wfile.write(body)

        def _require_loopback(self) -> None:
            try:
                peer = ipaddress.ip_address(self.client_address[0])
            except ValueError as exc:
                raise PermissionError("local research ledger accepts loopback clients only") from exc
            expected_host = "127.0.0.1:" + str(self.server.server_port)
            if not peer.is_loopback or self.headers.get("Host") != expected_host:
                raise PermissionError("local research ledger accepts its exact loopback host only")
            origin = self.headers.get("Origin")
            if origin is not None and origin != "http://" + expected_host:
                raise PermissionError("cross-origin local research ledger requests are refused")

        def _run_cli(self, action: str, case_id: str | None = None) -> bytes:
            command = ["go", "run", "-mod=readonly", "./cmd/mathcase", "research-case", action, "--evidence-root", str(evidence_root)]
            if case_id is not None:
                command.extend(["--case-id", case_id])
            allowed_environment = {
                "PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR",
                "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "HOME", "LOCALAPPDATA",
                "APPDATA", "GOCACHE", "GOMODCACHE", "GOPATH", "GOROOT",
                "GOOS", "GOARCH", "CGO_ENABLED", "LANG", "LC_ALL",
            }
            env = {name: value for name, value in os.environ.items() if name in allowed_environment}
            env.update({"GOPROXY": "off", "GOSUMDB": "off", "GOTOOLCHAIN": "local"})
            try:
                completed = runner(
                    command,
                    cwd=ROOT,
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=30,
                    env=env,
                )
            except (OSError, subprocess.SubprocessError) as exc:
                raise RuntimeError("local MathCase CLI did not finish within its bounded offline call") from exc
            if completed.returncode != 0:
                detail = (completed.stderr or completed.stdout or "command refused").strip()
                detail = detail.replace(str(evidence_root), "[configured evidence root]")
                raise RuntimeError("local MathCase CLI refused: " + detail[:1200])
            raw = completed.stdout.encode("utf-8")
            if len(raw) > MAX_EXPORT_BYTES:
                raise RuntimeError("local MathCase CLI response exceeds the 8 MiB browser limit")
            return raw

        def do_GET(self) -> None:
            try:
                self._require_loopback()
                if len(self.path) > 2048:
                    raise ValueError("request path exceeds the local ledger limit")
                parsed = urlsplit(self.path)
                asset = ASSETS.get(parsed.path)
                if asset is not None:
                    relative, media_type = asset
                    body = (ROOT / relative).read_bytes()
                    if relative == LEDGER_PAGE:
                        body = body.replace(CASE_DESK_BACK_LINK, b"")
                    self._respond(200, body, media_type)
                    return
                if parsed.path == "/api/research-cases":
                    if parsed.query:
                        raise ValueError("case listing does not accept query parameters")
                    raw = self._run_cli("list")
                    payload = json.loads(raw)
                    if (
                        not isinstance(payload, dict)
                        or payload.get("schema_version") != "mathcase-research-case-cli-v1"
                        or payload.get("action") != "LIST"
                        or not isinstance(payload.get("cases"), list)
                        or payload.get("count") != len(payload["cases"])
                        or len(payload["cases"]) > MAX_CASES
                    ):
                        raise RuntimeError("local MathCase CLI returned an unsupported case listing")
                    self._respond(200, raw, "application/json; charset=utf-8")
                    return
                if parsed.path == "/api/research-case-export":
                    query = parse_qs(parsed.query, strict_parsing=True) if parsed.query else {}
                    if set(query) != {"case_id"} or len(query["case_id"]) != 1 or not CASE_ID.fullmatch(query["case_id"][0]):
                        raise ValueError("case export requires one canonical case_id")
                    raw = self._run_cli("export", query["case_id"][0])
                    payload = json.loads(raw)
                    if (
                        not isinstance(payload, dict)
                        or payload.get("schema_version") != "mathcase-research-case-export-v1"
                        or payload.get("action") != "EXPORT"
                    ):
                        raise RuntimeError("local MathCase CLI returned an unsupported case export")
                    self._respond(200, raw, "application/json; charset=utf-8")
                    return
                self._respond(404, b"not available\n", "text/plain; charset=utf-8")
            except PermissionError as exc:
                self._respond(403, (str(exc) + "\n").encode("utf-8"), "text/plain; charset=utf-8")
            except (ValueError, RuntimeError, OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
                self._respond(400, (str(exc) + "\n").encode("utf-8"), "text/plain; charset=utf-8")

        def do_HEAD(self) -> None:
            self._respond(405, b"read-only local ledger\n", "text/plain; charset=utf-8")

        def _deny_write(self) -> None:
            self.close_connection = True
            self._respond(405, b"read-only local ledger\n", "text/plain; charset=utf-8")

        do_POST = _deny_write
        do_PUT = _deny_write
        do_PATCH = _deny_write
        do_DELETE = _deny_write

    return ResearchLedgerHandler


def make_server(evidence_root: Path, port: int = 8766, runner=subprocess.run) -> ThreadingHTTPServer:
    if not 0 <= port <= 65535:
        raise ValueError("port must be between 0 and 65535")
    handler = make_handler(evidence_root, runner=runner)
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    server.daemon_threads = True
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the read-only local MathCase research ledger.")
    parser.add_argument("--evidence-root", required=True, help="explicit existing private research evidence directory")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("port must be between 0 and 65535")
    try:
        evidence_root = validate_evidence_root(args.evidence_root)
        server = make_server(evidence_root, args.port)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print("MathCase local research ledger: http://127.0.0.1:" + str(server.server_port) + "/")
    print("Read-only; evidence root was explicitly selected; Go module network access is disabled.")
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
