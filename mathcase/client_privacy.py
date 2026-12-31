"""Fail-closed transport for private mathematical work.

Private mode rejects every remote request, including derived fragments. The
optional smoke test has a fixed payload and runs at most once per connection.
No URLs, arguments, responses or exception messages are logged here.
"""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from mathcase.client import ClientRefusal


class PrivacyTransport:
    def __init__(self, call_tool: Callable[..., Awaitable], *, local: bool = False,
                 competitive: bool = True, allow_remote: bool = False):
        self._send = call_tool
        self.local = local
        self.competitive = competitive
        self.allow_remote = allow_remote
        self._smoke_lock = asyncio.Lock()
        self._smoke_result = None
        self._smoke_started = False

    async def __call__(self, name: str, arguments: dict):
        if not self.local and (self.competitive or not self.allow_remote):
            raise ClientRefusal("PRIVATE_REMOTE_BLOCKED", "Use the local checker.", "transport")
        try:
            return await self._send(name, arguments)
        except Exception:
            # SDK exceptions may contain request bodies, URLs or credentials.
            raise ClientRefusal("TRANSPORT_FAILED", "Inspect the local connection and retry.", "transport") from None

    async def smoke_test(self) -> bool:
        """Send one unrelated fixed expression, never any case data."""
        async with self._smoke_lock:
            if self._smoke_started:
                return self._smoke_result is True
            self._smoke_started = True
            try:
                result = await self._send("mathcase_check_math",
                                          {"kind": "evaluate", "problem": "1+1", "answer": "2"})
                value = result.get("structuredContent") if isinstance(result, dict) else getattr(result, "structured_content", None)
                self._smoke_result = isinstance(value, dict) and value.get("data", {}).get("verdict") == "STRUCTURED_TRUE"
            except Exception:
                self._smoke_result = False
            return self._smoke_result
