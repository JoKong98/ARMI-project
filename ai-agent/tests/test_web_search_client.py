from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import httpx
import pytest

from app.clients.web_search_client import (
    TAVILY_SEARCH_URL,
    CachingWebSearchClient,
    TavilyWebSearchClient,
    build_tavily_request,
)
from app.config import Settings, _build_web_search_client


def _run(coro: Any) -> Any:
    if hasattr(asyncio, "SelectorEventLoop"):
        try:
            with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
                return runner.run(coro)
        except OSError:
            pass
    return asyncio.run(coro)


def test_tavily_web_search_client_maps_provider_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == TAVILY_SEARCH_URL
        assert request.headers["Authorization"] == "Bearer tvly-test"
        return httpx.Response(
            200,
            json={
                "query": "today seoul weather",
                "answer": "Seoul is clear today.",
                "results": [
                    {
                        "title": "Weather",
                        "url": "https://example.com/weather",
                        "content": "Seoul weather details",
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

    result = _run(client.search({"query": "today seoul weather"}))

    assert result["success"] is True
    assert result["provider"] == "tavily"
    assert result["answer"] == "Seoul weather details"
    assert result["results"][0]["url"] == "https://example.com/weather"
    assert result["metadata"]["requestId"] == "req-1"


def test_tavily_web_search_client_ignores_domain_category_in_request_body() -> None:
    seen_bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_bodies.append(json.loads(request.content))
        assert str(request.url) == TAVILY_SEARCH_URL
        return httpx.Response(
            200,
            json={
                "query": seen_bodies[-1]["query"],
                "results": [{"title": "ok", "url": "https://example.com", "content": "ok"}],
            },
        )

    client = TavilyWebSearchClient(
        api_key="tvly-test",
        timeout_seconds=1,
        transport=httpx.MockTransport(handler),
    )

    result = _run(
        client.search(
            {
                "query": "kbo 경기 결과",
                "topic": "general",
                "country": "KR",
                "language": "en",
                "domainCategory": "korean_baseball",
            }
        )
    )

    assert "domain_category" not in seen_bodies[0]
    assert "domainCategory" not in seen_bodies[0]
    assert "domainCategory" not in result["metadata"]["internalMetadata"]


def test_tavily_web_search_client_ignores_language_in_request_body() -> None:
    seen_bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_bodies.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "query": seen_bodies[-1]["query"],
                "answer": "ok",
                "results": [],
            },
        )

    client = TavilyWebSearchClient(
        api_key="tvly-test",
        timeout_seconds=1,
        transport=httpx.MockTransport(handler),
    )

    _run(
        client.search(
            {
                "query": "kbo 경기 결과",
                "topic": "general",
                "country": "south korea",
                "language": "ko",
                "domainCategory": "general",
            }
        )
    )

    assert "language" not in seen_bodies[0]


def test_tavily_web_search_client_sends_only_allowed_request_body_fields() -> None:
    seen_bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_bodies.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "query": seen_bodies[-1]["query"],
                "answer": "ok",
                "results": [],
            },
        )

    client = TavilyWebSearchClient(
        api_key="tvly-test",
        timeout_seconds=1,
        transport=httpx.MockTransport(handler),
    )

    result = _run(
        client.search(
            {
                "query": "KBO Giants score",
                "topic": "general",
                "country": "south korea",
                "language": "ko",
                "timezone": "Asia/Seoul",
                "domainCategory": "sports",
                "expectedAnswerType": "match_result",
                "mustIncludeConcepts": [["KBO"], ["Lotte Giants"]],
            }
        )
    )

    assert set(seen_bodies[0]).issubset(
        {
            "query",
            "max_results",
            "search_depth",
            "topic",
            "include_answer",
            "include_raw_content",
            "include_images",
            "time_range",
            "country",
            "include_domains",
            "exclude_domains",
        }
    )
    assert "language" not in seen_bodies[0]
    assert "timezone" not in seen_bodies[0]
    assert "domainCategory" not in seen_bodies[0]
    assert "expectedAnswerType" not in seen_bodies[0]
    assert "mustIncludeConcepts" not in seen_bodies[0]
    internal_metadata = result["metadata"]["internalMetadata"]
    assert "language" not in internal_metadata
    assert "timezone" not in internal_metadata
    assert "domainCategory" not in internal_metadata
    assert "expectedAnswerType" not in internal_metadata
    assert "mustIncludeConcepts" not in internal_metadata


def test_tavily_web_search_client_applies_source_policy_domains_and_disables_answer() -> None:
    seen_bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_bodies.append(json.loads(request.content))
        assert str(request.url) == TAVILY_SEARCH_URL
        return httpx.Response(
            200,
            json={
                "query": seen_bodies[-1]["query"],
                "answer": "Provider answer should be ignored",
                "results": [
                    {
                        "title": "Schedule",
                        "url": "https://www.flashscore.co.kr/match/test",
                        "content": "Official schedule snippet",
                        "score": 0.8,
                    }
                ],
            },
        )

    client = TavilyWebSearchClient(
        api_key="tvly-test",
        timeout_seconds=1,
        transport=httpx.MockTransport(handler),
    )

    result = _run(
        client.search(
            {
                "query": "today sports schedule",
                "topic": "general",
                "domainCategory": "sports",
                "expectedAnswerType": "schedule",
                "searchDomain": "SPORTS",
                "includeDomains": ["flashscore.co.kr"],
                "excludeDomains": ["namu.wiki", "blog.naver.com"],
                "selectedSourcePolicy": "sports_flashscore",
                "sourcePolicyTier": 1,
                "deterministicExtractionPreferred": True,
                "includeAnswer": None,
            }
        )
    )

    assert seen_bodies[0]["query"] == "today sports schedule"
    assert seen_bodies[0]["include_domains"] == ["flashscore.co.kr"]
    assert seen_bodies[0]["exclude_domains"] == ["namu.wiki", "blog.naver.com"]
    assert seen_bodies[0]["include_answer"] is False
    assert seen_bodies[0]["include_raw_content"] is False
    assert result["answer"] == "Official schedule snippet"
    assert result["metadata"]["providerEndpoint"] == "search"
    internal_metadata = result["metadata"]["internalMetadata"]
    assert "selectedSourcePolicy" not in internal_metadata
    assert "searchDomain" not in internal_metadata
    assert "queryPrefix" not in internal_metadata
    assert internal_metadata["includeDomainsApplied"] == ["flashscore.co.kr"]
    assert internal_metadata["excludeDomainsApplied"] == ["namu.wiki", "blog.naver.com"]
    assert "sourcePolicyTier" not in internal_metadata
    assert "deterministicExtractionPreferred" not in internal_metadata


def test_tavily_web_search_client_ignores_legacy_query_prefix() -> None:
    seen_bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_bodies.append(json.loads(request.content))
        assert str(request.url) == TAVILY_SEARCH_URL
        return httpx.Response(
            200,
            json={
                "query": seen_bodies[-1]["query"],
                "results": [
                    {
                        "title": "Forecast",
                        "url": "https://www.weather.go.kr/w/weather/forecast/short-term.do",
                        "content": "Seoul forecast details",
                    }
                ],
            },
        )

    client = TavilyWebSearchClient(
        api_key="tvly-test",
        timeout_seconds=12,
        transport=httpx.MockTransport(handler),
    )

    result = _run(
        client.search(
            {
                "query": "today seoul weather",
                "domainCategory": "weather",
                "expectedAnswerType": "forecast",
                "searchDomain": "WEATHER",
                "queryPrefix": "site:weather.go.kr",
                "includeDomains": ["weather.go.kr"],
            }
        )
    )

    assert seen_bodies[0]["query"] == "today seoul weather"
    assert seen_bodies[0]["include_domains"] == ["weather.go.kr"]
    assert "searchDomain" not in result["metadata"]["internalMetadata"]
    assert "queryPrefix" not in result["metadata"]["internalMetadata"]


def test_build_tavily_request_normalizes_include_answer_values() -> None:
    omitted_body, _ = build_tavily_request({"query": "q"})
    none_body, _ = build_tavily_request({"query": "q", "includeAnswer": "none"})
    false_body, _ = build_tavily_request({"query": "q", "includeAnswer": False})
    true_body, _ = build_tavily_request({"query": "q", "includeAnswer": True})
    basic_body, _ = build_tavily_request({"query": "q", "includeAnswer": "basic"})
    advanced_body, _ = build_tavily_request({"query": "q", "includeAnswer": "advanced"})

    assert omitted_body["include_answer"] is False
    assert none_body["include_answer"] is False
    assert false_body["include_answer"] is False
    assert true_body["include_answer"] is False
    assert basic_body["include_answer"] is False
    assert advanced_body["include_answer"] is False


def test_tavily_web_search_client_logs_request_body_and_http_error_body(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": "invalid field"}, request=request)

    client = TavilyWebSearchClient(
        api_key="tvly-test",
        timeout_seconds=1,
        transport=httpx.MockTransport(handler),
    )

    caplog.set_level(logging.INFO, logger="app.clients.web_search_client")

    with pytest.raises(httpx.HTTPStatusError):
        _run(
            client.search(
                {
                    "query": "KBO Giants score",
                    "topic": "general",
                    "language": "ko",
                    "expectedAnswerType": "match_result",
                }
            )
        )

    assert "Tavily request body=" in caplog.text
    assert "language" not in caplog.text
    assert "expectedAnswerType" not in caplog.text
    assert "Tavily HTTP error status=400 body=" in caplog.text
    assert "invalid field" in caplog.text


def test_tavily_web_search_client_adds_country_only_for_general_topic() -> None:
    seen_bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_bodies.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "query": seen_bodies[-1]["query"],
                "answer": "ok",
                "results": [],
            },
        )

    client = TavilyWebSearchClient(
        api_key="tvly-test",
        timeout_seconds=1,
        transport=httpx.MockTransport(handler),
    )

    general_result = _run(
        client.search(
            {
                "query": "lottestats",
                "topic": "general",
                "country": "south korea",
                "timeRange": "day",
                "language": "ko",
            }
        )
    )

    assert seen_bodies[0]["country"] == "south korea"
    assert general_result["metadata"]["countrySkippedReason"] is None

    seen_bodies.clear()
    news_result = _run(
        client.search(
            {
                "query": "today seoul news",
                "topic": "news",
                "country": "south korea",
                "language": "ko",
            }
        )
    )

    assert seen_bodies[0]["topic"] == "general"
    assert seen_bodies[0]["country"] == "south korea"
    assert news_result["metadata"]["countrySkippedReason"] is None


def test_tavily_web_search_client_maps_local_news_to_general_with_country() -> None:
    seen_bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_bodies.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "query": seen_bodies[-1]["query"],
                "answer": "ok",
                "results": [],
            },
        )

    client = TavilyWebSearchClient(
        api_key="tvly-test",
        timeout_seconds=1,
        transport=httpx.MockTransport(handler),
    )

    result = _run(
        client.search(
            {
                "query": "어제 롯데 자이언츠 경기 결과 알려줘",
                "topic": "news",
                "country": "south korea",
                "expectedAnswerType": "match_result",
                "language": "ko",
            }
        )
    )

    assert seen_bodies[0]["topic"] == "general"
    assert seen_bodies[0]["country"] == "south korea"
    assert result["metadata"]["originalTopic"] == "news"
    assert result["metadata"]["executedTopic"] == "general"
    assert (
        result["metadata"]["topicOverrideReason"]
        == "non-news query normalized to general"
    )
    assert result["metadata"]["countrySkippedReason"] is None
    assert result["metadata"]["internalMetadata"]["originalTopic"] == "news"
    assert result["metadata"]["internalMetadata"]["executedTopic"] == "general"
    assert (
        result["metadata"]["internalMetadata"]["topicOverrideReason"]
        == "non-news query normalized to general"
    )
    assert result["metadata"]["internalMetadata"]["countrySkippedReason"] is None


def test_tavily_web_search_client_keeps_news_for_news_summary_expected_type() -> None:
    seen_bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_bodies.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "query": seen_bodies[-1]["query"],
                "answer": "news summary",
                "results": [],
            },
        )

    client = TavilyWebSearchClient(
        api_key="tvly-test",
        timeout_seconds=1,
        transport=httpx.MockTransport(handler),
    )

    result = _run(
        client.search(
            {
                "query": "오늘 한국 주요 뉴스 알려줘",
                "topic": "news",
                "country": "south korea",
                "expectedAnswerType": "news_summary",
                "language": "ko",
            }
        )
    )

    assert seen_bodies[0]["topic"] == "general"
    assert seen_bodies[0]["country"] == "south korea"
    assert result["metadata"]["originalTopic"] == "news"
    assert result["metadata"]["executedTopic"] == "general"
    assert (
        result["metadata"]["topicOverrideReason"]
        == "non-news query normalized to general"
    )
    assert result["metadata"]["countrySkippedReason"] is None


def test_tavily_web_search_client_uses_news_domains_only_for_global_news_query() -> None:
    seen_bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_bodies.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "query": seen_bodies[-1]["query"],
                "answer": "news summary",
                "results": [
                    {
                        "title": "News",
                        "url": "https://www.yna.co.kr/view/test",
                        "content": "news snippet",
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
        await client.search({"query": "today seoul weather"})
        await client.search({"query": "latest international news"})

    _run(run_queries())

    assert "include_domains" not in seen_bodies[0]
    assert seen_bodies[1]["include_domains"] == ["yna.co.kr", "kbs.co.kr"]
    assert "country" not in seen_bodies[1]
    assert seen_bodies[1]["query"] == "latest international news"


def test_tavily_web_search_client_uses_payload_topic_and_time_range() -> None:
    seen_bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_bodies.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "query": seen_bodies[-1]["query"],
                "answer": "news summary",
                "results": [],
            },
        )

    client = TavilyWebSearchClient(
        api_key="tvly-test",
        timeout_seconds=1,
        transport=httpx.MockTransport(handler),
    )

    _run(
        client.search(
            {
                "query": "OpenAI pricing changes",
                "topic": "news",
                "timeRange": "month",
            }
        )
    )

    assert seen_bodies[0]["topic"] == "general"
    assert seen_bodies[0]["country"] == "south korea"
    assert seen_bodies[0]["time_range"] == "month"


def test_build_tavily_request_maps_sports_domain_to_general_with_country() -> None:
    body, debug = build_tavily_request(
        {
            "query": "오늘 롯데 자이언츠 경기 누구랑 해",
            "topic": "sports",
            "domainCategory": "sports",
            "country": "KR",
            "timeRange": "today",
        }
    )

    assert debug["searchPlanDomainCategory"] == "sports"
    assert debug["providerTopic"] == "general"
    assert body["topic"] == "general"
    assert "time_range" not in body
    assert debug["timeRangeSkippedReason"] is not None
    assert body.get("topic") != "sports"
    assert body["country"] == "south korea"
    assert debug["countrySkippedReason"] is None


def test_build_tavily_request_maps_esports_domain_to_general_with_country() -> None:
    body, debug = build_tavily_request(
        {
            "query": "티원이랑 디케이 가장 최근 경기 결과 알려줘",
            "topic": "esports",
            "domainCategory": "esports",
            "country": "KR",
            "timeRange": "recent",
        }
    )

    assert debug["searchPlanDomainCategory"] == "esports"
    assert debug["providerTopic"] == "general"
    assert body["topic"] == "general"
    assert body["time_range"] == "week"
    assert body.get("topic") != "esports"
    assert body["country"] == "south korea"


def test_build_tavily_request_keeps_country_for_general_weather() -> None:
    body, debug = build_tavily_request(
        {
            "query": "오늘 서울 날씨 알려줘",
            "topic": "weather",
            "domainCategory": "weather",
            "country": "KR",
            "timeRange": "today",
        }
    )

    assert debug["searchPlanDomainCategory"] == "weather"
    assert debug["providerTopic"] == "general"
    assert body["topic"] == "general"
    assert body["country"] == "south korea"
    assert body["time_range"] == "day"


def test_build_tavily_request_maps_domestic_news_to_general_and_finance_without_country() -> None:
    news_body, news_debug = build_tavily_request(
        {
            "query": "오늘 주요 뉴스 알려줘",
            "topic": "news",
            "domainCategory": "news",
            "country": "KR",
        }
    )
    finance_body, finance_debug = build_tavily_request(
        {
            "query": "삼성전자 오늘 주가 알려줘",
            "topic": "finance",
            "domainCategory": "finance",
            "country": "KR",
        }
    )

    assert news_debug["providerTopic"] == "general"
    assert news_body["topic"] == "general"
    assert news_body["country"] == "south korea"
    assert finance_debug["providerTopic"] == "finance"
    assert finance_body["topic"] == "finance"
    assert "country" not in finance_body


def test_build_tavily_request_routes_finance_numeric_values_to_finance_without_country() -> None:
    body, debug = build_tavily_request(
        {
            "query": "엔비디아 주가 알려줘",
            "topic": "finance",
            "domainCategory": "finance",
            "expectedAnswerType": "numeric_value",
        }
    )

    assert debug["searchPlanDomainCategory"] == "finance"
    assert debug["providerTopic"] == "finance"
    assert body["topic"] == "finance"
    assert "country" not in body


def test_build_tavily_request_keeps_finance_topic_for_market_news() -> None:
    body, debug = build_tavily_request(
        {
            "query": "오늘 주요 경제 뉴스 알려줘",
            "topic": "finance",
            "domainCategory": "finance",
            "expectedAnswerType": "summary",
            "searchIntent": "경제 뉴스",
            "country": "KR",
        }
    )

    assert debug["providerTopic"] == "finance"
    assert body["topic"] == "finance"
    assert "country" not in body


def test_build_tavily_request_routes_kospi_numeric_value_to_finance_without_country() -> None:
    body, debug = build_tavily_request(
        {
            "query": "코스피 지수 알려줘",
            "domainCategory": "finance",
            "expectedAnswerType": "numeric_value",
        }
    )

    assert debug["providerTopic"] == "finance"
    assert body["topic"] == "finance"
    assert "country" not in body


def test_build_tavily_request_normalizes_non_finance_topic_to_general() -> None:
    body, debug = build_tavily_request(
        {
            "query": "오늘 롯데 자이언츠 경기 상대팀",
            "topic": "finance",
            "domainCategory": "sports",
            "country": "KR",
        }
    )

    assert debug["providerTopic"] == "general"
    assert body["topic"] == "general"
    assert body["country"] == "south korea"


def test_build_tavily_request_maps_global_news_to_news_without_country() -> None:
    body, debug = build_tavily_request(
        {
            "query": "오늘 글로벌 뉴스 알려줘",
            "topic": "news",
            "domainCategory": "news",
            "country": "KR",
        }
    )

    assert debug["providerTopic"] == "news"
    assert body["topic"] == "news"
    assert "country" not in body


def test_build_tavily_request_sanitizes_invalid_controls() -> None:
    body, debug = build_tavily_request(
        {
            "query": "bad controls",
            "topic": "sports",
            "country": "KR",
            "timeRange": "unsupported",
            "searchDepth": "deep",
            "chunksPerSource": 3,
            "maxResults": -1,
            "includeDomains": [],
            "excludeDomains": [""],
            "includeImages": False,
            "includeImageDescriptions": True,
            "safe_search": True,
        }
    )

    assert debug["providerTopic"] in {"general", "news", "finance"}
    assert body["topic"] == "general"
    assert body["country"] == "south korea"
    assert body["search_depth"] == "basic"
    assert body["max_results"] == 5
    assert "time_range" not in body
    assert "chunks_per_source" not in body
    assert "include_domains" not in body
    assert "exclude_domains" not in body
    assert "include_image_descriptions" not in body
    assert "safe_search" not in body


def test_build_tavily_request_passes_quality_controls_for_general_search() -> None:
    body, debug = build_tavily_request(
        {
            "query": "서울 주말 행사",
            "topic": "general",
            "country": "KR",
            "maxResults": 12,
            "searchDepth": "advanced",
            "includeImages": True,
            "includeImageDescriptions": True,
            "chunksPerSource": 3,
            "includeDomains": ["visitseoul.net"],
        }
    )

    assert body["query"] == "서울 주말 행사"
    assert body["topic"] == "general"
    assert body["country"] == "south korea"
    assert body["max_results"] == 12
    assert body["search_depth"] == "advanced"
    assert body["include_images"] is True
    assert body["include_image_descriptions"] is True
    assert body["chunks_per_source"] == 3
    assert body["include_domains"] == ["visitseoul.net"]
    assert debug["countryIncludedInRequest"] is True
    assert debug["countrySkippedReason"] is None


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

    first, second = _run(run_queries())

    assert base_client.calls == 1
    assert first["cached"] is False
    assert second["cached"] is True
    assert second["answer"] == "answer-1"


def test_caching_web_search_client_separates_topic_specific_queries() -> None:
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
        first_result = await client.search({"query": "same", "topic": "general"})
        second_result = await client.search({"query": "same", "topic": "news"})
        return first_result, second_result

    first, second = _run(run_queries())

    assert base_client.calls == 2
    assert first["cached"] is False
    assert second["cached"] is False


def test_auto_provider_prefers_tavily_only_when_tavily_key_exists(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WEB_SEARCH_PROVIDER", "auto")
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.delenv("USE_MOCK_CLIENTS", raising=False)

    settings = Settings()

    client = _build_web_search_client(settings)

    assert type(client).__name__ == "DisabledWebSearchClient"


def test_auto_provider_selects_tavily_when_tavily_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WEB_SEARCH_PROVIDER", "auto")
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-key")
    monkeypatch.delenv("USE_MOCK_CLIENTS", raising=False)

    settings = Settings()

    client = _build_web_search_client(settings)

    assert type(client).__name__ == "CachingWebSearchClient"


def test_tavily_provider_without_key_returns_disabled_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WEB_SEARCH_PROVIDER", "tavily")
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.delenv("USE_MOCK_CLIENTS", raising=False)

    settings = Settings()

    client = _build_web_search_client(settings)

    assert type(client).__name__ == "DisabledWebSearchClient"
