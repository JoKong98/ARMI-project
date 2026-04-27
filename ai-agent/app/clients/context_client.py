from __future__ import annotations

from typing import Any, Protocol

import httpx


class ContextClient(Protocol):
    async def get_recent_context(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Read recent conversation context from Spring runtime tool."""


class MockContextClient:
    async def get_recent_context(self, payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "success": True,
            "recentContext": [
                {
                    "role": "user",
                    "text": "아까 리모컨 어디 있어?",
                    "timestamp": "2026-04-24T09:58:00+09:00",
                }
            ][: payload.get("contextWindowSize", 5)],
            "error": None,
        }


class SpringContextClient:
    def __init__(self, *, base_url: str, api_key: str | None, timeout_seconds: float) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds

    async def get_recent_context(self, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
            response = await client.post(
                f"{self._base_url}/agent-tools/context",
                json=payload,
                headers=headers,
            )
            response.raise_for_status()
            return response.json()

