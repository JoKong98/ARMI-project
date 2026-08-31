from __future__ import annotations

import asyncio
import atexit
import concurrent.futures
import threading
from collections.abc import Awaitable
from typing import TypeVar

T = TypeVar("T")


class AsyncRuntime:
    """Run async provider calls on one reusable background event loop."""

    def __init__(self) -> None:
        self._loop = asyncio.new_event_loop()
        self._ready = threading.Event()
        self._closed = False
        self._thread = threading.Thread(
            target=self._run_loop,
            name="agent-async-runtime",
            daemon=True,
        )
        self._thread.start()
        self._ready.wait()

    def run(self, awaitable: Awaitable[T], *, timeout_seconds: float | None = None) -> T:
        if self._closed:
            raise RuntimeError("Agent async runtime is closed.")
        future = asyncio.run_coroutine_threadsafe(awaitable, self._loop)
        try:
            return future.result(timeout=timeout_seconds)
        except concurrent.futures.TimeoutError as exc:
            future.cancel()
            raise TimeoutError("Async provider call timed out.") from exc

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=2.0)

    def _run_loop(self) -> None:
        asyncio.set_event_loop(self._loop)
        self._ready.set()
        self._loop.run_forever()
        pending = asyncio.all_tasks(self._loop)
        for task in pending:
            task.cancel()
        if pending:
            self._loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
        self._loop.run_until_complete(self._loop.shutdown_asyncgens())
        self._loop.close()


_runtime: AsyncRuntime | None = None
_runtime_lock = threading.Lock()


def get_async_runtime() -> AsyncRuntime:
    global _runtime
    with _runtime_lock:
        if _runtime is None or _runtime._closed:
            _runtime = AsyncRuntime()
        return _runtime


def close_async_runtime() -> None:
    global _runtime
    with _runtime_lock:
        runtime = _runtime
        _runtime = None
    if runtime is not None:
        runtime.close()


atexit.register(close_async_runtime)
