from __future__ import annotations

from typing import Any, Protocol

import httpx

from app.clients.http_client import AsyncHttpClientPool
from app.monitoring.httpx_client_logging import build_httpx_hooks, log_httpx_error

MEMORY_QUERY_PATH = "/internal/api/v1/agent/memory/query"


class MemoryClient(Protocol):
    async def query(
        self,
        query_text: str,
        patient_id: int,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Query long-term memories by semantic similarity."""


class MockMemoryClient:
    async def query(
        self,
        query_text: str,
        patient_id: int,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        return []


class HttpMemoryClient:
    def __init__(
        self,
        *,
        memory_worker_base_url: str,
        api_key: str | None,
        api_key_header: str,
        timeout_seconds: float,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = memory_worker_base_url.rstrip("/")
        self._api_key = api_key
        self._api_key_header = api_key_header
        self._timeout_seconds = timeout_seconds
        self._http = AsyncHttpClientPool(
            timeout=self._timeout_seconds,
            transport=transport,
            event_hooks=build_httpx_hooks(
                "memory.query",
                request_body=False,
                response_body=False,
            ),
        )

    async def query(
        self,
        query_text: str,
        patient_id: int,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        payload = {
            "queryText": query_text,
            "patientId": patient_id,
            "topK": top_k,
        }
        client = await self._http.get()
        try:
            response = await client.post(
                f"{self._base_url}{MEMORY_QUERY_PATH}",
                json=payload,
                headers=self._headers(),
            )
            response.raise_for_status()
            body = response.json()
            return body.get("data", [])
        except Exception as exc:
            log_httpx_error(
                "memory.query",
                exc,
                request=client.build_request(
                    "POST",
                    f"{self._base_url}{MEMORY_QUERY_PATH}",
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
