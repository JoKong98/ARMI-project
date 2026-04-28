from __future__ import annotations

from typing import Any, Protocol


class WebSearchClient(Protocol):
    async def search(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Search read-only information for answer generation."""


class MockWebSearchClient:
    async def search(self, payload: dict[str, Any]) -> dict[str, Any]:
        query = payload.get("query", "")
        if "날씨" in query:
            answer = (
                "Mock 검색 결과 기준으로 오늘 날씨는 맑음이고, 낮 동안 큰 비 예보는 없어요."
            )
        else:
            answer = "요청하신 정보를 확인했어요. 현재는 Mock 검색 결과를 바탕으로 안내드려요."
        return {
            "success": True,
            "query": query,
            "answer": answer,
            "results": [{"title": "Mock Search Result", "snippet": answer}],
            "error": None,
        }
