from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx

from app.clients.web_search_client import (
    BRAVE_WEB_SEARCH_URL,
    GOOGLE_CUSTOM_SEARCH_URL,
    TAVILY_SEARCH_URL,
    BraveWebSearchClient,
    CachingWebSearchClient,
    GoogleCustomSearchClient,
    TavilyWebSearchClient,
)


def test_tavily_web_search_client_maps_provider_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == TAVILY_SEARCH_URL
        assert request.headers["Authorization"] == "Bearer tvly-test"
        return httpx.Response(
            200,
            json={
                "query": "오늘 날씨",
                "answer": "오늘은 맑습니다.",
                "results": [
                    {
                        "title": "Weather",
                        "url": "https://example.com/weather",
                        "content": "서울 날씨 요약",
                        "score": 0.9,
                    }
                ],
                "response_time": "0.42",
                "request_id": "req-1",
            },
        )

    client = TavilyWebSearchClient(
        api_key="tvly-test",
        timeout_seconds=1,
        transport=httpx.MockTransport(handler),
    )

    result = asyncio.run(client.search({"query": "오늘 날씨"}))

    assert result["success"] is True
    assert result["provider"] == "tavily"
    assert result["answer"] == "오늘은 맑습니다."
    assert result["results"][0]["url"] == "https://example.com/weather"
    assert result["metadata"]["requestId"] == "req-1"


def test_tavily_web_search_client_prefers_korean_snippet_for_korean_query() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "query": "오늘 서울 날씨",
                "answer": "Today in Seoul, expect partly cloudy skies.",
                "results": [
                    {
                        "title": "Mixed",
                        "url": "https://example.com/mixed",
                        "content": "Seoul Weather Conditions. 서울 날씨 일부 정보.",
                    },
                    {
                        "title": "서울 날씨",
                        "url": "https://example.com/weather",
                        "content": "서울은 오늘 구름이 많고 최고기온은 25도입니다.",
                    }
                ],
            },
        )

    client = TavilyWebSearchClient(
        api_key="tvly-test",
        timeout_seconds=1,
        transport=httpx.MockTransport(handler),
    )

    result = asyncio.run(client.search({"query": "오늘 서울 날씨"}))

    assert result["answer"].startswith("서울은 오늘 구름이 많고")


def test_tavily_web_search_client_uses_news_domains_only_for_news_query() -> None:
    seen_bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_bodies.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "query": seen_bodies[-1]["query"],
                "answer": "뉴스 요약",
                "results": [
                    {
                        "title": "뉴스",
                        "url": "https://www.yna.co.kr/view/test",
                        "content": "한국 뉴스 요약",
                    }
                ],
            },
        )

    client = TavilyWebSearchClient(
        api_key="tvly-test",
        timeout_seconds=1,
        news_include_domains=["yna.co.kr", "kbs.co.kr"],
        transport=httpx.MockTransport(handler),
    )

    async def run_queries() -> None:
        await client.search({"query": "오늘 서울 날씨"})
        await client.search({"query": "오늘 한국 주요 뉴스"})

    asyncio.run(run_queries())

    assert "include_domains" not in seen_bodies[0]
    assert seen_bodies[1]["topic"] == "news"
    assert seen_bodies[1]["include_domains"] == ["yna.co.kr", "kbs.co.kr"]


def test_brave_web_search_client_maps_provider_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url).startswith(BRAVE_WEB_SEARCH_URL)
        assert request.headers["X-Subscription-Token"] == "brave-test"
        return httpx.Response(
            200,
            json={
                "type": "search",
                "web": {
                    "results": [
                        {
                            "title": "<b>News</b>",
                            "url": "https://example.com/news",
                            "description": "최신 <strong>뉴스</strong> 요약",
                        }
                    ]
                },
            },
        )

    client = BraveWebSearchClient(
        api_key="brave-test",
        timeout_seconds=1,
        transport=httpx.MockTransport(handler),
    )

    result = asyncio.run(client.search({"query": "뉴스"}))

    assert result["success"] is True
    assert result["provider"] == "brave"
    assert result["results"][0]["title"] == "News"
    assert result["answer"] == "최신 뉴스 요약"


def test_google_custom_search_client_maps_provider_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url).startswith(GOOGLE_CUSTOM_SEARCH_URL)
        assert request.url.params["key"] == "google-test"
        assert request.url.params["cx"] == "cx-test"
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "title": "Result",
                        "link": "https://example.com/result",
                        "snippet": "검색 결과 요약",
                        "displayLink": "example.com",
                    }
                ],
                "searchInformation": {"searchTime": 0.3},
            },
        )

    client = GoogleCustomSearchClient(
        api_key="google-test",
        search_engine_id="cx-test",
        timeout_seconds=1,
        transport=httpx.MockTransport(handler),
    )

    result = asyncio.run(client.search({"query": "검색"}))

    assert result["success"] is True
    assert result["provider"] == "google"
    assert result["answer"] == "검색 결과 요약"
    assert result["results"][0]["displayLink"] == "example.com"


def test_caching_web_search_client_reuses_successful_result() -> None:
    class CountingClient:
        def __init__(self) -> None:
            self.calls = 0

        async def search(self, payload: dict[str, Any]) -> dict[str, Any]:
            self.calls += 1
            return {
                "success": True,
                "provider": "counting",
                "query": payload["query"],
                "answer": f"answer-{self.calls}",
                "results": [],
                "error": None,
            }

    base_client = CountingClient()
    client = CachingWebSearchClient(base_client, ttl_seconds=60)

    async def run_queries() -> tuple[dict[str, Any], dict[str, Any]]:
        first_result = await client.search({"query": "same"})
        second_result = await client.search({"query": "same"})
        return first_result, second_result

    first, second = asyncio.run(run_queries())

    assert base_client.calls == 1
    assert first["cached"] is False
    assert second["cached"] is True
    assert second["answer"] == "answer-1"
