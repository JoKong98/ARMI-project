from __future__ import annotations

import asyncio

import httpx

from app.clients.http_client import AsyncHttpClientPool


def test_http_client_pool_reuses_client_on_same_event_loop() -> None:
    request_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal request_count
        request_count += 1
        return httpx.Response(200, json={"ok": True}, request=request)

    pool = AsyncHttpClientPool(
        transport=httpx.MockTransport(handler),
        timeout=1.0,
    )

    async def exercise_pool() -> None:
        first = await pool.get()
        second = await pool.get()

        assert first is second
        assert pool.active_pool_count == 1
        await first.get("https://example.test/one")
        await second.get("https://example.test/two")
        await pool.aclose()

    asyncio.run(exercise_pool())

    assert request_count == 2
    assert pool.active_pool_count == 0
