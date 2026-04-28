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
                "오늘 날씨는 병원 시스템에서 확인한 뒤 안내가 필요해요. "
                "현재는 테스트 응답으로 맑음으로 안내할게요."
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
