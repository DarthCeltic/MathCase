"""Opt-in bearer authentication isolates durable pipeline tenants."""

from __future__ import annotations

import json
import hashlib
import os
from contextlib import contextmanager
import socket
from pathlib import Path
import tempfile
from threading import Thread
import time
import unittest
from unittest.mock import patch

if __import__("importlib.util").util.find_spec("httpx2") is None:
    raise unittest.SkipTest("HTTP authentication tests require httpx2")

import anyio
import httpx2 as httpx
import uvicorn

from mathcase.connect.mcp_http import create_app


@contextmanager
def hosted(app):
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="critical"))
    thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.01)
        if not server.started:
            raise RuntimeError("tenant-auth test server did not start")
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(10)
        listener.close()


class TenantAuthTests(unittest.TestCase):
    def test_bearer_tokens_isolate_restartable_tenant_stores(self):
        async def exercise() -> None:
            with tempfile.TemporaryDirectory(prefix="mathcase-tenant-store-") as temporary:
                env = {
                    "MATHCASE_PIPELINE_STORE": temporary,
                    "MATHCASE_PIPELINE_TENANT_TOKENS": json.dumps(
                        {"alpha": "alpha-token-0123456789", "beta": "beta-token-0123456789"}
                    ),
                }
                with patch.dict(os.environ, env, clear=False):
                    app = create_app("", toolset="extended")
                    with hosted(app) as base_url:
                      async with httpx.AsyncClient(base_url=base_url) as client:
                        unauthorized = await client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}, headers={"Accept": "application/json, text/event-stream"})
                        self.assertEqual(unauthorized.status_code, 401)
                        self.assertEqual(unauthorized.json()["error"], "MATHCASE_AUTH_REQUIRED")

                        async def call(token: str, name: str, arguments: dict) -> dict:
                            response = await client.post(
                                "/mcp",
                                json={
                                    "jsonrpc": "2.0",
                                    "id": 1,
                                    "method": "tools/call",
                                    "params": {"name": name, "arguments": arguments},
                                },
                                headers={
                                    "Accept": "application/json, text/event-stream",
                                    "Content-Type": "application/json",
                                    "Authorization": f"Bearer {token}",
                                },
                            )
                            self.assertEqual(response.status_code, 200)
                            return response.json()["result"]["structuredContent"]

                        started = await call("alpha-token-0123456789", "mathcase_start_pipeline", {"claim": "7 + 1 = 8"})
                        pipeline_id = started["data"]["pipeline"]["pipeline_id"]
                        self.assertEqual(
                            (await call("alpha-token-0123456789", "mathcase_pipeline_status", {"pipeline_id": pipeline_id}))
                            ["data"]["pipeline"]["pipeline_id"],
                            pipeline_id,
                        )
                        foreign = await call("beta-token-0123456789", "mathcase_pipeline_status", {"pipeline_id": pipeline_id})
                        self.assertEqual(foreign["code"], "PIPELINE_NOT_FOUND")

                    # A new app/process context still recovers only for alpha's
                    # authenticated namespace; beta cannot see that record.
                    restarted = create_app("", toolset="extended")
                    with hosted(restarted) as base_url:
                      async with httpx.AsyncClient(base_url=base_url) as client:
                        async def call_restarted(token: str, name: str, arguments: dict) -> dict:
                            response = await client.post(
                                "/mcp",
                                json={
                                    "jsonrpc": "2.0",
                                    "id": 1,
                                    "method": "tools/call",
                                    "params": {"name": name, "arguments": arguments},
                                },
                                headers={
                                    "Accept": "application/json, text/event-stream",
                                    "Content-Type": "application/json",
                                    "Authorization": f"Bearer {token}",
                                },
                            )
                            self.assertEqual(response.status_code, 200)
                            return response.json()["result"]["structuredContent"]

                        restored = await call_restarted("alpha-token-0123456789", "mathcase_pipeline_status", {"pipeline_id": pipeline_id})
                        self.assertEqual(restored["data"]["pipeline"]["pipeline_id"], pipeline_id)
                        self.assertEqual(
                            (await call_restarted("beta-token-0123456789", "mathcase_pipeline_status", {"pipeline_id": pipeline_id}))["code"],
                            "PIPELINE_NOT_FOUND",
                        )
                    tenant_root = Path(temporary) / "tenants"
                    alpha_store = tenant_root / hashlib.sha256(b"alpha").hexdigest()
                    beta_store = tenant_root / hashlib.sha256(b"beta").hexdigest()
                    self.assertTrue(alpha_store.is_dir())
                    self.assertEqual(len(list(alpha_store.glob("*.json"))), 1)
                    # A failed lookup may create the tenant directory, but it
                    # must never create or expose a checkpoint in that namespace.
                    self.assertTrue(beta_store.is_dir())
                    self.assertEqual(list(beta_store.glob("*.json")), [])

        anyio.run(exercise)


if __name__ == "__main__":
    unittest.main()
