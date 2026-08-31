from __future__ import annotations

import asyncio

import pytest

from app.core.async_runtime import get_async_runtime


def test_async_runtime_reuses_one_background_event_loop() -> None:
    runtime = get_async_runtime()

    async def current_loop_id() -> int:
        return id(asyncio.get_running_loop())

    first_loop_id = runtime.run(current_loop_id())
    second_loop_id = runtime.run(current_loop_id())

    assert first_loop_id == second_loop_id


def test_async_runtime_cancels_provider_call_at_timeout() -> None:
    runtime = get_async_runtime()

    async def slow_call() -> None:
        await asyncio.sleep(1)

    with pytest.raises(TimeoutError, match="Async provider call timed out"):
        runtime.run(slow_call(), timeout_seconds=0.01)
