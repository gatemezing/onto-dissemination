"""Rate limits on tool calls, per client, over Streamable HTTP.

A client is the verified subject of its bearer token (issuer, subject, client), else its remote address.
Behind a reverse proxy the remote address is the proxy's unless uvicorn is told to trust it: set
``FORWARDED_ALLOW_IPS`` to the proxy's address, and uvicorn takes the client's from ``X-Forwarded-For``.

Each client has a token bucket: ``ERA_RATE_LIMIT`` calls at once, refilled at ``ERA_RATE_LIMIT`` per
``ERA_RATE_WINDOW_S`` seconds. A refused call is answered with a tool error that says when to try
again; it never reaches an endpoint.

The buckets are in memory, in one process: each replica counts on its own, and a restart forgets
them. Several replicas need a shared store (Redis, or the reverse proxy's own limit) to hold one limit.
"""
from __future__ import annotations

import json
import math
import threading
import time
from collections import OrderedDict
from typing import Any

from mcp.server import MethodMiddleware
from mcp.server.auth.provider import principal_components
from mcp_types import CallToolResult, TextContent

from era_mcp import auth


class RateLimiter:
    """Token buckets by key, with at most ``max_keys`` kept (full buckets go first, then the oldest)."""

    def __init__(self, calls: int, window_s: float, *, max_keys: int = 10_000, clock=time.monotonic):
        if calls < 1 or window_s <= 0:
            raise ValueError("a rate limit needs at least 1 call in a positive window")
        self.calls = calls
        self.window_s = window_s
        self.rate = calls / window_s
        self.max_keys = max_keys
        self._clock = clock
        self._buckets: OrderedDict[str, tuple[float, float]] = OrderedDict()  # key -> (tokens, updated)
        self._lock = threading.Lock()

    def check(self, key: str) -> float | None:
        """Take one call for `key`: None if allowed, else the seconds until the next call is allowed."""
        with self._lock:
            now = self._clock()
            tokens, updated = self._buckets.pop(key, (float(self.calls), now))
            tokens = min(float(self.calls), tokens + (now - updated) * self.rate)
            if tokens >= 1:
                self._buckets[key] = (tokens - 1, now)
                self._evict(now)
                return None
            self._buckets[key] = (tokens, now)
            return (1 - tokens) / self.rate

    def _evict(self, now: float) -> None:
        if len(self._buckets) <= self.max_keys:
            return
        for k, (tokens, updated) in list(self._buckets.items()):
            if tokens + (now - updated) * self.rate >= self.calls:  # full again: same as forgotten
                del self._buckets[k]
        while len(self._buckets) > self.max_keys:
            self._buckets.popitem(last=False)


def client_key(request: Any) -> str:
    """Who is calling: the verified token's principal, else the remote address."""
    token = auth.principal(request)
    if token is not None:
        client_id, issuer, subject = principal_components(token)
        return "token:" + json.dumps([issuer, subject, client_id])
    client = getattr(request, "client", None)
    return "addr:" + (client.host if client and client.host else "unknown")


class ToolCallLimit(MethodMiddleware):
    """Server middleware: refuse a tool call over the client's limit with a clear error."""

    def __init__(self, limiter: RateLimiter):
        self.limiter = limiter

    async def on_call_tool(self, ctx, params, call_next):
        wait = self.limiter.check(client_key(ctx.request))
        if wait is None:
            return await call_next(ctx, params)
        retry = max(1, math.ceil(wait))
        answer = {"gap": "not_reachable", "reason": "rate_limited",
                  "message": (f"Rate limit: {self.limiter.calls} tool calls per {self.limiter.window_s:g} s per "
                              f"client. Try again in {retry} s."),
                  "retry_after_s": retry}
        return CallToolResult(content=[TextContent(type="text", text=json.dumps(answer))], is_error=True)
