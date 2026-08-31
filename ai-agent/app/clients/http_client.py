from __future__ import annotations

import asyncio
import threading
from typing import Any

import httpx


class AsyncHttpClientPool:
    """Keep one httpx connection pool per event loop for a provider client."""

    def __init__(self, **client_kwargs: Any) -> None:
        client_kwargs.setdefault(
            "limits",
            httpx.Limits(
                max_connections=100,
                max_keepalive_connections=20,
                keepalive_expiry=30.0,
            ),
        )
        self._client_kwargs = client_kwargs
        self._clients: dict[asyncio.AbstractEventLoop, httpx.AsyncClient] = {}
        self._lock = threading.Lock()

    async def get(self) -> httpx.AsyncClient:
        loop = asyncio.get_running_loop()
        with self._lock:
            client = self._clients.get(loop)
            if client is None or client.is_closed:
                client = httpx.AsyncClient(**self._client_kwargs)
                self._clients[loop] = client
        return client

    async def aclose(self) -> None:
        loop = asyncio.get_running_loop()
        with self._lock:
            client = self._clients.pop(loop, None)
        if client is not None and not client.is_closed:
            await client.aclose()

    @property
    def active_pool_count(self) -> int:
        with self._lock:
            return sum(not client.is_closed for client in self._clients.values())
