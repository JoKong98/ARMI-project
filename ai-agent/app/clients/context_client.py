from __future__ import annotations

from typing import Any, Protocol

import httpx

from app.clients.http_client import AsyncHttpClientPool
from app.monitoring.httpx_client_logging import build_httpx_hooks, log_httpx_error

CONTEXT_TOOL_PATH = "/internal/api/v1/agent-tools/context"


class ContextClient(Protocol):
    async def get_recent_context(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Read recent conversation context from Spring runtime tool."""


class MockContextClient:
    async def get_recent_context(self, payload: dict[str, Any]) -> dict[str, Any]:
        history = [
            {
                "speaker": "USER",
                "text": "아까 리모컨 어디 있어?",
                "createdAt": "2026-04-24T09:58:00+09:00",
            }
        ][: payload.get("contextWindowSize", 5)]
        return {
            "success": True,
            "data": {
                "requestId": payload.get("requestId"),
                "sessionId": payload.get("sessionId"),
                "tabletId": payload.get("tabletId"),
                "patientId": payload.get("patientId"),
                "conversationHistory": history,
                "activeMission": {
                    "hasActiveMission": False,
                    "missionId": None,
                    "taskType": None,
                    "intent": None,
                    "missionStatus": None,
                    "requestedTarget": None,
                },
                "activeNurseCall": {
                    "hasActiveNurseCall": False,
                    "nurseCallId": None,
                    "nurseCallStatus": None,
                    "priority": None,
                },
                "tabletRuntime": {
                    "hasActiveSession": True,
                    "hasActiveMission": False,
                    "hasActiveNurseCall": False,
                    "robotId": "ROBOT-01",
                    "bedStationId": payload.get("metadata", {}).get("bedStationId"),
                    "updatedAt": "2026-04-24T10:30:00+09:00",
                },
            },
            "error": None,
        }


class HttpContextClient:
    def __init__(
        self,
        *,
        spring_base_url: str,
        api_key: str | None,
        api_key_header: str,
        timeout_seconds: float,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = spring_base_url.rstrip("/")
        self._api_key = api_key
        self._api_key_header = api_key_header
        self._timeout_seconds = timeout_seconds
        self._http = AsyncHttpClientPool(
            timeout=self._timeout_seconds,
            transport=transport,
            event_hooks=build_httpx_hooks(
                "spring.context",
                request_body=False,
                response_body=False,
            ),
        )

    async def get_recent_context(self, payload: dict[str, Any]) -> dict[str, Any]:
        client = await self._http.get()
        try:
            response = await client.post(
                f"{self._base_url}{CONTEXT_TOOL_PATH}",
                json=payload,
                headers=self._headers(),
            )
            response.raise_for_status()
            return response.json()
        except Exception as exc:
            log_httpx_error(
                "spring.context",
                exc,
                request=client.build_request(
                    "POST",
                    f"{self._base_url}{CONTEXT_TOOL_PATH}",
                    json=payload,
                    headers=self._headers(),
                ),
            )
            raise

    async def aclose(self) -> None:
        await self._http.aclose()

    def _headers(self) -> dict[str, str]:
        if not self._api_key:
            return {}
        if self._api_key_header.lower() == "authorization":
            return {"Authorization": f"Bearer {self._api_key}"}
        return {self._api_key_header: self._api_key}
