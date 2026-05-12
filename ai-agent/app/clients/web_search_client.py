from __future__ import annotations

import logging
import re
import time
from typing import Any, Protocol

import httpx

from app.monitoring.httpx_client_logging import build_httpx_hooks, log_httpx_error

TAVILY_SEARCH_URL = "https://api.tavily.com/search"
TAVILY_REQUEST_ALLOWED_FIELDS = {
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

logger = logging.getLogger(__name__)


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
            "provider": "mock",
            "query": query,
            "answer": answer,
            "results": [{"title": "Mock Search Result", "snippet": answer}],
            "error": None,
        }


class DisabledWebSearchClient:
    def __init__(self, reason: str) -> None:
        self._reason = reason

    async def search(self, payload: dict[str, Any]) -> dict[str, Any]:
        query = _query_from_payload(payload)
        return {
            "success": False,
            "provider": "disabled",
            "query": query,
            "answer": None,
            "results": [],
            "error": self._reason,
        }


class TavilyWebSearchClient:
    def __init__(
        self,
        *,
        api_key: str,
        timeout_seconds: float,
        max_results: int = 5,
        search_depth: str = "basic",
        topic: str = "general",
        time_range: str | None = None,
        country: str | None = None,
        language: str | None = None,
        include_domains: list[str] | None = None,
        news_include_domains: list[str] | None = None,
        exclude_domains: list[str] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds
        self._max_results = max(1, min(max_results, 20))
        self._search_depth = search_depth
        self._topic = topic
        self._time_range = time_range
        self._country = country
        self._language = language
        self._include_domains = include_domains or []
        self._news_include_domains = news_include_domains or []
        self._exclude_domains = exclude_domains or []
        self._transport = transport

    async def search(self, payload: dict[str, Any]) -> dict[str, Any]:
        query = _query_from_payload(payload)
        if not query:
            return _empty_query_result("tavily")

        topic = _clean_text(payload.get("topic")) or self._topic
        original_topic = topic
        country = _clean_text(payload.get("country")) or self._country
        language = _clean_text(payload.get("language"))
        expected_answer_type = _clean_text(
            payload.get("expectedAnswerType") or payload.get("expected_answer_type")
        )
        timezone = _clean_text(payload.get("timezone"))
        domain_category = _clean_text(
            payload.get("domainCategory") or payload.get("domain_category")
        )
        must_include_concepts = payload.get("mustIncludeConcepts") or payload.get(
            "must_include_concepts"
        )
        looks_like_news = _looks_like_news_query(query)
        if looks_like_news and topic == "general":
            topic = "news"
        topic_override_reason = None
        expected_answer_type_normalized = expected_answer_type.lower()
        if (
            country
            and topic == "news"
            and expected_answer_type_normalized
            in {"match_result", "schedule", "weather", "factual_answer"}
        ):
            topic = "general"
            topic_override_reason = "country requires topic=general for Tavily search"
        time_range = _clean_text(payload.get("timeRange")) or self._time_range
        if topic == "news" and not time_range:
            time_range = "day"
        request_body: dict[str, Any] = {
            "query": query,
            "max_results": self._max_results,
            "search_depth": self._search_depth,
            "topic": topic,
            "include_answer": "basic",
            "include_raw_content": False,
            "include_images": False,
        }
        country_skipped_reason = None
        if country:
            if topic == "general":
                request_body["country"] = country
            else:
                country_skipped_reason = "country is only supported when topic=general"
        if time_range:
            request_body["time_range"] = time_range
        include_domains = payload.get("includeDomains")
        if isinstance(include_domains, list) and include_domains:
            include_domains = [str(item) for item in include_domains if str(item).strip()]
        else:
            include_domains = self._news_include_domains if looks_like_news else self._include_domains
        if include_domains:
            request_body["include_domains"] = include_domains
        if self._exclude_domains:
            request_body["exclude_domains"] = self._exclude_domains
        request_body = _allowed_tavily_request_body(request_body)
        sanitized_body = dict(request_body)
        logger.info("Tavily request body=%s", sanitized_body)

        async with httpx.AsyncClient(
            timeout=self._timeout_seconds,
            transport=self._transport,
            event_hooks=build_httpx_hooks(
                "web_search.tavily",
                request_body=False,
                response_body=False,
            ),
        ) as client:
            try:
                response = await client.post(
                    TAVILY_SEARCH_URL,
                    json=request_body,
                    headers={
                        "Authorization": f"Bearer {self._api_key}",
                        "Content-Type": "application/json",
                    },
                )
                response.raise_for_status()
                data = response.json()
            except httpx.HTTPStatusError as exc:
                logger.exception(
                    "Tavily HTTP error status=%s body=%s",
                    exc.response.status_code,
                    exc.response.text,
                )
                log_httpx_error(
                    "web_search.tavily",
                    exc,
                    request=client.build_request(
                        "POST",
                        TAVILY_SEARCH_URL,
                        json=request_body,
                        headers={
                            "Authorization": "Bearer ***",
                            "Content-Type": "application/json",
                        },
                    ),
                )
                raise
            except Exception as exc:
                log_httpx_error(
                    "web_search.tavily",
                    exc,
                    request=client.build_request(
                        "POST",
                        TAVILY_SEARCH_URL,
                        json=request_body,
                        headers={
                            "Authorization": "Bearer ***",
                            "Content-Type": "application/json",
                        },
                    ),
                )
                raise

        results = [
            _clean_result(
                {
                    "title": item.get("title"),
                    "url": item.get("url"),
                    "snippet": item.get("content"),
                    "score": item.get("score"),
                    "source": "tavily",
                }
            )
            for item in _list(data.get("results"))
        ]
        results = [item for item in results if item["title"] or item["snippet"] or item["url"]]
        provider_answer = _clean_text(data.get("answer"))
        snippet_answer = _answer_from_results(results, prefer_korean=_contains_korean(query))
        answer = provider_answer or snippet_answer
        if _contains_korean(query) and provider_answer and not _contains_korean(provider_answer):
            answer = snippet_answer or provider_answer
        return {
            "success": bool(answer or results),
            "provider": "tavily",
            "query": _clean_text(data.get("query")) or query,
            "answer": answer,
            "results": results,
            "error": None,
            "metadata": {
                "responseTime": data.get("response_time"),
                "requestId": data.get("request_id"),
                "originalTopic": original_topic,
                "executedTopic": topic,
                "topicOverrideReason": topic_override_reason,
                "countrySkippedReason": country_skipped_reason,
                "internalMetadata": {
                    "country": country or None,
                    "originalTopic": original_topic,
                    "executedTopic": topic,
                    "language": language or None,
                    "timezone": timezone or None,
                    "domainCategory": domain_category or None,
                    "expectedAnswerType": expected_answer_type or None,
                    "mustIncludeConcepts": must_include_concepts or None,
                    "topicOverrideReason": topic_override_reason,
                    "countrySkippedReason": country_skipped_reason,
                },
            },
        }

class CachingWebSearchClient:
    def __init__(
        self,
        client: WebSearchClient,
        *,
        ttl_seconds: float,
        max_entries: int = 128,
    ) -> None:
        self._client = client
        self._ttl_seconds = max(0.0, ttl_seconds)
        self._max_entries = max(1, max_entries)
        self._cache: dict[str, tuple[float, dict[str, Any]]] = {}

    async def search(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self._ttl_seconds <= 0:
            return await self._client.search(payload)

        cache_key = self._cache_key(payload)
        now = time.monotonic()
        cached = self._cache.get(cache_key)
        if cached and cached[0] > now:
            return {**cached[1], "cached": True}

        result = await self._client.search(payload)
        if result.get("success"):
            if len(self._cache) >= self._max_entries:
                oldest_key = min(self._cache, key=lambda key: self._cache[key][0])
                self._cache.pop(oldest_key, None)
            self._cache[cache_key] = (now + self._ttl_seconds, dict(result))
        return {**result, "cached": False}

    @staticmethod
    def _cache_key(payload: dict[str, Any]) -> str:
        metadata = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
        topic = _clean_text(payload.get("topic")).lower()
        country = _clean_text(payload.get("country")).lower()
        include_domains = ";".join(
            sorted(_clean_text(item) for item in (payload.get("includeDomains") or []))
        ).strip(";")
        request_body_country = country if topic == "general" else ""
        key_parts = [
            _query_from_payload(payload).lower(),
            topic,
            f"requestTimeRange={_clean_text(payload.get('timeRange')).lower()}",
            f"requestCountry={request_body_country}",
            f"requestIncludeDomains={include_domains}",
            f"metaCountry={country}",
            f"metaLanguage={_clean_text(payload.get('language')).lower()}",
            f"metaDomainCategory={_clean_text(payload.get('domainCategory') or payload.get('domain_category')).lower()}",
            f"requestTopic={topic}",
            str(metadata.get("locale") or ""),
            str(metadata.get("roomId") or ""),
            str(metadata.get("bedId") or ""),
        ]
        return "\x1f".join(key_parts)


def _query_from_payload(payload: dict[str, Any]) -> str:
    return _clean_text(payload.get("query"))


def _allowed_tavily_request_body(body: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in body.items()
        if key in TAVILY_REQUEST_ALLOWED_FIELDS and value is not None
    }


def _empty_query_result(provider: str) -> dict[str, Any]:
    return {
        "success": False,
        "provider": provider,
        "query": "",
        "answer": None,
        "results": [],
        "error": "EMPTY_QUERY",
    }


def _answer_from_results(
    results: list[dict[str, Any]],
    *,
    prefer_korean: bool = False,
) -> str | None:
    snippets = [item["snippet"] for item in results if item.get("snippet")]
    if not snippets:
        return None
    if prefer_korean:
        korean_snippets = [snippet for snippet in snippets if _contains_korean(snippet)]
        if korean_snippets:
            snippets = sorted(korean_snippets, key=_korean_density, reverse=True)
    return " ".join(_truncate_text(snippet, max_chars=280) for snippet in snippets[:2])


def _clean_result(item: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for key, value in item.items():
        if value is None:
            continue
        if isinstance(value, str):
            text = _clean_text(value)
            cleaned[key] = _truncate_text(text, max_chars=500) if key == "snippet" else text
        else:
            cleaned[key] = value
    return cleaned


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _looks_like_news_query(query: str) -> bool:
    lowered = query.lower()
    return any(keyword in lowered for keyword in ("뉴스", "주요 뉴스", "속보", "news"))


def _contains_korean(text: str | None) -> bool:
    return bool(text and re.search(r"[가-힣]", text))


def _truncate_text(text: str, *, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1].rstrip() + "…"


def _korean_density(text: str) -> float:
    if not text:
        return 0.0
    korean_count = len(re.findall(r"[가-힣]", text))
    return korean_count / max(1, len(text))
