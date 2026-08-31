from __future__ import annotations

import asyncio

import httpx
import pytest

from app.monitoring import httpx_client_logging


class _StreamingBody(httpx.AsyncByteStream):
    async def __aiter__(self):
        yield b'{"ok":true}'


def test_response_hook_reads_real_stream_before_logging(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(httpx_client_logging, "_ENV_LOGGING_ENABLED", True)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, stream=_StreamingBody(), request=request)

    async def request_once() -> dict[str, bool]:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            event_hooks=httpx_client_logging.build_httpx_hooks("test.streaming"),
        ) as client:
            response = await client.get("https://example.test/stream")
            return response.json()

    assert asyncio.run(request_once()) == {"ok": True}
