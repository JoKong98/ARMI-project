from __future__ import annotations

import logging
import re
import time
from typing import Any, Protocol

import httpx

from app.monitoring.httpx_client_logging import build_httpx_hooks, log_httpx_error
from app.search_source_policy import merge_domains, normalize_domain

TAVILY_SEARCH_URL = "https://api.tavily.com/search"
TAVILY_CRAWL_URL = "https://api.tavily.com/crawl"
TAVILY_REQUEST_ALLOWED_FIELDS = {
    "query",
    "max_results",
    "search_depth",
    "topic",
    "include_answer",
    "include_raw_content",
    "include_images",
    "include_image_descriptions",
    "time_range",
    "country",
    "include_domains",
    "exclude_domains",
    "chunks_per_source",
}
TAVILY_CRAWL_REQUEST_ALLOWED_FIELDS = {
    "url",
    "instructions",
    "chunks_per_source",
    "max_depth",
    "max_breadth",
    "limit",
    "select_paths",
    "select_domains",
    "exclude_paths",
    "exclude_domains",
    "allow_external",
    "include_images",
    "extract_depth",
    "format",
    "include_favicon",
    "timeout",
    "include_usage",
}
TAVILY_ALLOWED_TOPICS = {"general", "news", "finance"}
TAVILY_ALLOWED_TIME_RANGES = {"day", "week", "month", "year", "d", "w", "m", "y"}
TAVILY_ALLOWED_SEARCH_DEPTHS = {"basic", "advanced", "fast", "ultra-fast"}
TAVILY_ALLOWED_INCLUDE_ANSWERS = {"basic", "advanced"}
TAVILY_ALLOWED_EXTRACT_DEPTHS = {"basic", "advanced"}
TAVILY_ALLOWED_CRAWL_FORMATS = {"markdown", "text"}
TAVILY_DOMAIN_TOPIC_MAP = {
    "sports": "general",
    "esports": "general",
    "news": "general",
    "finance": "finance",
    "politics": "news",
    "social_issue": "news",
    "international_affairs": "news",
    "weather": "general",
    "general": "general",
    "health": "general",
    "unknown": "general",
}
TAVILY_TOPIC_FALLBACK_MAP = {
    "sports": "general",
    "esports": "general",
    "weather": "general",
    "politics": "news",
    "social_issue": "news",
    "international_affairs": "news",
    "health": "general",
    "unknown": "general",
}
TAVILY_FINANCE_HINTS = {
    "finance",
    "stock",
    "stocks",
    "share price",
    "stock price",
    "quote",
    "market",
    "nasdaq",
    "s&p",
    "kospi",
    "kosdaq",
    "exchange rate",
    "주식",
    "주가",
    "현재가",
    "시세",
    "증시",
    "코스피",
    "코스닥",
    "나스닥",
    "경제",
    "환율",
    "금리",
    "삼성전자",
}
TAVILY_GLOBAL_NEWS_HINTS = {
    "global news",
    "world news",
    "international news",
    "international affairs",
    "geopolitics",
    "foreign policy",
    "worldwide",
    "around the world",
    "글로벌",
    "국제",
    "국제 정세",
    "국제정세",
    "세계 정세",
    "세계정세",
    "해외 정세",
    "세계 뉴스",
    "세계뉴스",
    "글로벌 뉴스",
    "글로벌뉴스",
    "전세계 소식",
    "전 세계 소식",
    "국제 뉴스",
    "국제뉴스",
    "해외 뉴스",
    "해외뉴스",
}
TAVILY_COUNTRY_ALIASES = {
    "kr": "south korea",
    "kor": "south korea",
    "korea": "south korea",
    "republic of korea": "south korea",
    "south korea": "south korea",
    "대한민국": "south korea",
    "한국": "south korea",
    "us": "united states",
    "usa": "united states",
    "u.s.": "united states",
    "u.s.a.": "united states",
    "united states": "united states",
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

        search_plan_topic = _clean_text(payload.get("topic")) or self._topic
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
        if looks_like_news and search_plan_topic == "general":
            search_plan_topic = "news"
        include_domains = payload.get("includeDomains")
        if isinstance(include_domains, list) and include_domains:
            include_domains = [str(item) for item in include_domains if str(item).strip()]
        else:
            include_domains = (
                self._news_include_domains if looks_like_news else self._include_domains
            )
        crawl_root_urls = _clean_string_list(
            payload.get("crawlRootUrls") or payload.get("crawl_root_urls")
        )
        exclude_domains = merge_domains(
            payload.get("excludeDomains") or payload.get("exclude_domains") or [],
            self._exclude_domains,
        )
        deterministic_extraction_preferred = _coerce_bool(
            payload.get("deterministicExtractionPreferred")
            or payload.get("deterministic_extraction_preferred"),
            False,
        )
        search_plan = {
            **payload,
            "query": query,
            "topic": search_plan_topic,
            "country": _clean_text(payload.get("country")) or self._country,
            "timeRange": _clean_text(payload.get("timeRange")) or self._time_range,
            "maxResults": _first_present(
                payload,
                ("maxResults", "max_results"),
                self._max_results,
            ),
            "searchDepth": _first_present(
                payload,
                ("searchDepth", "search_depth"),
                self._search_depth,
            ),
            "includeDomains": include_domains,
            "crawlRootUrls": crawl_root_urls,
            "excludeDomains": exclude_domains,
        }
        fallback_search_body, search_request_debug = build_tavily_request(search_plan)
        request_body, request_debug = build_tavily_crawl_request(
            {
                **search_plan,
                "timeoutSeconds": self._timeout_seconds,
            }
        )
        sanitized_body = dict(request_body)
        logger.info("Tavily crawl request body=%s", sanitized_body)

        if not request_body:
            fallback = await self._search_with_search_endpoint(
                fallback_search_body,
                search_request_debug,
                query=query,
                search_plan_topic=search_plan_topic,
                language=language,
                timezone=timezone,
                domain_category=domain_category,
                expected_answer_type=expected_answer_type,
                must_include_concepts=must_include_concepts,
                deterministic_extraction_preferred=deterministic_extraction_preferred,
                fallback_reason="NO_CRAWL_ROOT_URL",
                original_payload=payload,
            )
            return fallback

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
                    TAVILY_CRAWL_URL,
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
                    "Tavily crawl HTTP error status=%s body=%s",
                    exc.response.status_code,
                    exc.response.text,
                )
                log_httpx_error(
                    "web_search.tavily",
                    exc,
                    request=client.build_request(
                        "POST",
                        TAVILY_CRAWL_URL,
                        json=request_body,
                        headers={
                            "Authorization": "Bearer ***",
                            "Content-Type": "application/json",
                        },
                    ),
                )
                return await self._search_with_search_endpoint(
                    fallback_search_body,
                    search_request_debug,
                    query=query,
                    search_plan_topic=search_plan_topic,
                    language=language,
                    timezone=timezone,
                    domain_category=domain_category,
                    expected_answer_type=expected_answer_type,
                    must_include_concepts=must_include_concepts,
                    deterministic_extraction_preferred=deterministic_extraction_preferred,
                    fallback_reason=f"CRAWL_HTTP_{exc.response.status_code}",
                    original_payload=payload,
                )
            except Exception as exc:
                log_httpx_error(
                    "web_search.tavily",
                    exc,
                    request=client.build_request(
                        "POST",
                        TAVILY_CRAWL_URL,
                        json=request_body,
                        headers={
                            "Authorization": "Bearer ***",
                            "Content-Type": "application/json",
                        },
                    ),
                )
                return await self._search_with_search_endpoint(
                    fallback_search_body,
                    search_request_debug,
                    query=query,
                    search_plan_topic=search_plan_topic,
                    language=language,
                    timezone=timezone,
                    domain_category=domain_category,
                    expected_answer_type=expected_answer_type,
                    must_include_concepts=must_include_concepts,
                    deterministic_extraction_preferred=deterministic_extraction_preferred,
                    fallback_reason=f"CRAWL_ERROR_{type(exc).__name__}",
                    original_payload=payload,
                )

        results = [
            _clean_result(
                {
                    "url": item.get("url"),
                    "title": _title_from_crawl_item(item),
                    "snippet": item.get("raw_content"),
                    "rawContent": item.get("raw_content"),
                    "images": item.get("images"),
                    "favicon": item.get("favicon"),
                    "source": "tavily_crawl",
                }
            )
            for item in _list(data.get("results"))
        ]
        results = [
            item for item in results if item.get("title") or item.get("snippet") or item.get("url")
        ]
        if not results:
            fallback = await self._search_with_search_endpoint(
                fallback_search_body,
                search_request_debug,
                query=query,
                search_plan_topic=search_plan_topic,
                language=language,
                timezone=timezone,
                domain_category=domain_category,
                expected_answer_type=expected_answer_type,
                must_include_concepts=must_include_concepts,
                deterministic_extraction_preferred=deterministic_extraction_preferred,
                fallback_reason="CRAWL_EMPTY_RESULTS",
                original_payload=payload,
            )
            return fallback

        snippet_answer = _answer_from_results(results, prefer_korean=_contains_korean(query))
        answer = snippet_answer
        return {
            "success": bool(answer or results),
            "provider": "tavily",
            "query": query,
            "answer": answer,
            "results": results,
            "error": None,
            "metadata": {
                "responseTime": data.get("response_time"),
                "requestId": data.get("request_id"),
                "baseUrl": data.get("base_url"),
                "failedResultCount": len(_list(data.get("failed_results"))),
                "usage": data.get("usage"),
                "providerEndpoint": "crawl",
                "originalTopic": search_plan_topic,
                "executedTopic": search_request_debug["providerTopic"],
                "topicOverrideReason": search_request_debug.get("topicOverrideReason"),
                "countrySkippedReason": search_request_debug.get("countrySkippedReason"),
                "timeRangeSkippedReason": search_request_debug.get("timeRangeSkippedReason"),
                "providerTopic": search_request_debug["providerTopic"],
                "tavilyRequestTopic": search_request_debug["providerTopic"],
                "countryIncludedInRequest": search_request_debug["countryIncludedInRequest"],
                "executedQuery": query,
                "providerRequestBodySanitized": sanitized_body,
                "internalMetadata": {
                    "country": search_request_debug.get("normalizedCountry") or None,
                    "searchPlanTopic": search_request_debug.get("searchPlanTopic"),
                    "searchPlanDomainCategory": search_request_debug.get("searchPlanDomainCategory"),
                    "originalTopic": search_plan_topic,
                    "executedTopic": search_request_debug["providerTopic"],
                    "language": language or None,
                    "timezone": timezone or None,
                    "domainCategory": domain_category or None,
                    "expectedAnswerType": expected_answer_type or None,
                    "mustIncludeConcepts": must_include_concepts or None,
                    "selectedSourcePolicy": payload.get("selectedSourcePolicy") or None,
                    "includeDomainsApplied": payload.get("includeDomainsApplied")
                    or payload.get("includeDomains")
                    or [],
                    "excludeDomainsApplied": payload.get("excludeDomainsApplied")
                    or payload.get("excludeDomains")
                    or [],
                    "sourcePolicyTier": payload.get("sourcePolicyTier") or None,
                    "deterministicExtractionPreferred": deterministic_extraction_preferred,
                    "topicOverrideReason": search_request_debug.get("topicOverrideReason"),
                    "countrySkippedReason": search_request_debug.get("countrySkippedReason"),
                    "timeRangeSkippedReason": search_request_debug.get("timeRangeSkippedReason"),
                    "providerTopic": search_request_debug["providerTopic"],
                    "tavilyRequestTopic": search_request_debug["providerTopic"],
                    "countryIncludedInRequest": search_request_debug["countryIncludedInRequest"],
                    "executedQuery": query,
                    "crawlUrl": request_debug.get("crawlUrl"),
                    "crawlRootSource": request_debug.get("crawlRootSource"),
                    "crawlRootUrlsApplied": crawl_root_urls,
                    "crawlInstructions": request_body.get("instructions"),
                    "providerEndpoint": "crawl",
                    "providerRequestBodySanitized": sanitized_body,
                },
            },
        }

    async def _search_with_search_endpoint(
        self,
        request_body: dict[str, Any],
        request_debug: dict[str, Any],
        *,
        query: str,
        search_plan_topic: str,
        language: str,
        timezone: str,
        domain_category: str,
        expected_answer_type: str,
        must_include_concepts: Any,
        deterministic_extraction_preferred: bool,
        fallback_reason: str,
        original_payload: dict[str, Any],
    ) -> dict[str, Any]:
        sanitized_body = dict(request_body)
        logger.info("Tavily search fallback request body=%s reason=%s", sanitized_body, fallback_reason)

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
                    "rawContent": item.get("raw_content"),
                    "score": item.get("score"),
                    "source": "tavily_search_fallback",
                }
            )
            for item in _list(data.get("results"))
        ]
        results = [
            item for item in results if item.get("title") or item.get("snippet") or item.get("url")
        ]
        provider_answer = _clean_text(data.get("answer"))
        snippet_answer = _answer_from_results(results, prefer_korean=_contains_korean(query))
        answer = snippet_answer if deterministic_extraction_preferred else provider_answer or snippet_answer
        if _contains_korean(query) and provider_answer and not _contains_korean(provider_answer):
            answer = snippet_answer or provider_answer
        if deterministic_extraction_preferred and snippet_answer:
            answer = snippet_answer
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
                "providerEndpoint": "search",
                "fallbackFromCrawlReason": fallback_reason,
                "originalTopic": search_plan_topic,
                "executedTopic": request_debug["providerTopic"],
                "topicOverrideReason": request_debug.get("topicOverrideReason"),
                "countrySkippedReason": request_debug.get("countrySkippedReason"),
                "timeRangeSkippedReason": request_debug.get("timeRangeSkippedReason"),
                "providerTopic": request_debug["providerTopic"],
                "tavilyRequestTopic": request_debug["providerTopic"],
                "countryIncludedInRequest": request_debug["countryIncludedInRequest"],
                "executedQuery": query,
                "providerRequestBodySanitized": sanitized_body,
                "internalMetadata": {
                    "country": request_debug.get("normalizedCountry") or None,
                    "searchPlanTopic": request_debug.get("searchPlanTopic"),
                    "searchPlanDomainCategory": request_debug.get("searchPlanDomainCategory"),
                    "originalTopic": search_plan_topic,
                    "executedTopic": request_debug["providerTopic"],
                    "language": language or None,
                    "timezone": timezone or None,
                    "domainCategory": domain_category or None,
                    "expectedAnswerType": expected_answer_type or None,
                    "mustIncludeConcepts": must_include_concepts or None,
                    "selectedSourcePolicy": original_payload.get("selectedSourcePolicy") or None,
                    "includeDomainsApplied": original_payload.get("includeDomainsApplied")
                    or original_payload.get("includeDomains")
                    or request_body.get("include_domains", []),
                    "excludeDomainsApplied": original_payload.get("excludeDomainsApplied")
                    or original_payload.get("excludeDomains")
                    or request_body.get("exclude_domains", []),
                    "sourcePolicyTier": original_payload.get("sourcePolicyTier") or None,
                    "deterministicExtractionPreferred": deterministic_extraction_preferred,
                    "topicOverrideReason": request_debug.get("topicOverrideReason"),
                    "countrySkippedReason": request_debug.get("countrySkippedReason"),
                    "timeRangeSkippedReason": request_debug.get("timeRangeSkippedReason"),
                    "providerTopic": request_debug["providerTopic"],
                    "tavilyRequestTopic": request_debug["providerTopic"],
                    "countryIncludedInRequest": request_debug["countryIncludedInRequest"],
                    "executedQuery": query,
                    "providerEndpoint": "search",
                    "fallbackFromCrawlReason": fallback_reason,
                    "providerRequestBodySanitized": sanitized_body,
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
        exclude_domains = ";".join(
            sorted(_clean_text(item) for item in (payload.get("excludeDomains") or []))
        ).strip(";")
        crawl_root_urls = ";".join(
            sorted(_clean_text(item) for item in (payload.get("crawlRootUrls") or []))
        ).strip(";")
        request_body_country = country if topic == "general" else ""
        domain_category = _clean_text(
            payload.get("domainCategory") or payload.get("domain_category")
        ).lower()
        key_parts = [
            _query_from_payload(payload).lower(),
            topic,
            f"requestTimeRange={_clean_text(payload.get('timeRange')).lower()}",
            f"requestCountry={request_body_country}",
            f"requestIncludeDomains={include_domains}",
            f"requestExcludeDomains={exclude_domains}",
            f"requestCrawlRootUrls={crawl_root_urls}",
            f"sourcePolicyTier={_clean_text(payload.get('sourcePolicyTier'))}",
            f"metaCountry={country}",
            f"metaLanguage={_clean_text(payload.get('language')).lower()}",
            f"metaDomainCategory={domain_category}",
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
        if key in TAVILY_REQUEST_ALLOWED_FIELDS and _has_tavily_value(value)
    }


def _allowed_tavily_crawl_request_body(body: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in body.items()
        if key in TAVILY_CRAWL_REQUEST_ALLOWED_FIELDS and _has_tavily_value(value)
    }


def build_tavily_crawl_request(search_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    query = _query_from_payload(search_plan)
    include_domains = _clean_string_list(
        search_plan.get("includeDomains") or search_plan.get("include_domains")
    )
    crawl_root_urls = _clean_string_list(
        search_plan.get("crawlRootUrls") or search_plan.get("crawl_root_urls")
    )
    exclude_domains = _clean_string_list(
        search_plan.get("excludeDomains") or search_plan.get("exclude_domains")
    )
    crawl_url, crawl_root_source = _select_crawl_url(
        search_plan,
        crawl_root_urls,
        include_domains,
    )
    debug = {
        "crawlUrl": crawl_url,
        "crawlRootSource": crawl_root_source,
        "crawlRootUrls": crawl_root_urls,
        "includeDomains": include_domains,
        "excludeDomains": exclude_domains,
    }
    if not crawl_url:
        return {}, debug

    limit = _normalize_tavily_crawl_limit(
        _first_present(
            search_plan,
            ("crawlLimit", "crawl_limit", "limit", "maxResults", "max_results"),
            5,
        )
    )
    max_depth = _normalize_tavily_crawl_max_depth(
        _first_present(
            search_plan,
            ("crawlMaxDepth", "crawl_max_depth", "maxDepth", "max_depth"),
            1,
        )
    )
    chunks_per_source = _normalize_tavily_chunks_per_source(
        _first_present(
            search_plan,
            ("chunksPerSource", "chunks_per_source"),
            3,
        )
    )
    extract_depth = _normalize_tavily_extract_depth(
        _first_present(
            search_plan,
            ("extractDepth", "extract_depth", "searchDepth", "search_depth"),
            "basic",
        )
    )
    if _coerce_bool(
        search_plan.get("includeRawContent") or search_plan.get("include_raw_content"),
        False,
    ):
        extract_depth = "advanced"
    timeout = _normalize_tavily_crawl_timeout(
        _first_present(
            search_plan,
            ("crawlTimeoutSeconds", "crawl_timeout_seconds", "timeoutSeconds", "timeout"),
            12,
        )
    )

    body: dict[str, Any] = {
        "url": crawl_url,
        "instructions": _build_tavily_crawl_instructions(search_plan),
        "chunks_per_source": chunks_per_source,
        "max_depth": max_depth,
        "max_breadth": _normalize_tavily_crawl_max_breadth(
            _first_present(
                search_plan,
                ("crawlMaxBreadth", "crawl_max_breadth", "maxBreadth", "max_breadth"),
                min(20, max(5, limit * 4)),
            )
        ),
        "limit": limit,
        "select_domains": _domain_regexes(include_domains),
        "exclude_domains": _domain_regexes(exclude_domains),
        "allow_external": _coerce_bool(
            search_plan.get("allowExternal") or search_plan.get("allow_external"),
            False,
        ),
        "include_images": _coerce_bool(
            search_plan.get("includeImages") or search_plan.get("include_images"),
            False,
        ),
        "extract_depth": extract_depth,
        "format": _normalize_tavily_crawl_format(
            search_plan.get("format") or search_plan.get("crawlFormat") or "markdown"
        ),
        "timeout": timeout,
        "include_usage": True,
    }
    select_paths = _clean_string_list(
        search_plan.get("selectPaths") or search_plan.get("select_paths")
    )
    if select_paths:
        body["select_paths"] = select_paths
    exclude_paths = _clean_string_list(
        search_plan.get("excludePaths") or search_plan.get("exclude_paths")
    )
    if exclude_paths:
        body["exclude_paths"] = exclude_paths
    if search_plan.get("includeFavicon") is not None or search_plan.get("include_favicon") is not None:
        body["include_favicon"] = _coerce_bool(
            search_plan.get("includeFavicon") or search_plan.get("include_favicon"),
            False,
        )
    body = _allowed_tavily_crawl_request_body(body)
    return body, {
        **debug,
        "crawlLimit": body.get("limit"),
        "crawlMaxDepth": body.get("max_depth"),
        "crawlMaxBreadth": body.get("max_breadth"),
        "crawlTimeout": body.get("timeout"),
        "crawlExtractDepth": body.get("extract_depth"),
    }


def build_tavily_request(search_plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    query = _query_from_payload(search_plan)
    search_plan_topic = _clean_text(search_plan.get("topic")).lower()
    domain_category = _clean_text(
        search_plan.get("domainCategory") or search_plan.get("domain_category")
    ).lower()
    expected_answer_type = _clean_text(
        search_plan.get("expectedAnswerType") or search_plan.get("expected_answer_type")
    ).lower()
    search_intent = _clean_text(
        search_plan.get("searchIntent") or search_plan.get("search_intent")
    ).lower()
    provider_topic, topic_override_reason = _normalize_tavily_topic(
        query,
        search_plan_topic,
        domain_category,
        expected_answer_type,
        search_intent,
    )
    raw_time_range = _clean_text(search_plan.get("timeRange") or search_plan.get("time_range"))
    time_range = _normalize_tavily_time_range(raw_time_range)
    time_range_skipped_reason = None
    if _should_omit_time_range_for_event_schedule(
        provider_topic=provider_topic,
        domain_category=domain_category,
        expected_answer_type=expected_answer_type,
        query=query,
        search_intent=search_intent,
    ):
        if time_range:
            time_range_skipped_reason = "sports schedule date belongs in query; Tavily time_range filters publish date"
        time_range = None
    if provider_topic == "news" and not raw_time_range and not time_range:
        time_range = "day"
    search_depth = _normalize_tavily_search_depth(
        search_plan.get("searchDepth") or search_plan.get("search_depth")
    )
    include_images = _coerce_bool(
        search_plan.get("includeImages") or search_plan.get("include_images"),
        False,
    )
    include_answer = _normalize_tavily_include_answer(
        _first_present(
            search_plan,
            ("includeAnswer", "include_answer"),
            None,
        )
    )
    body: dict[str, Any] = {
        "query": query,
        "max_results": _normalize_tavily_max_results(
            search_plan.get("maxResults") or search_plan.get("max_results")
        ),
        "search_depth": search_depth,
        "topic": provider_topic,
        "include_raw_content": _coerce_bool(
            search_plan.get("includeRawContent") or search_plan.get("include_raw_content"),
            False,
        ),
        "include_images": include_images,
        "time_range": time_range,
    }
    if include_answer is not None:
        body["include_answer"] = include_answer
    if include_images:
        image_descriptions = search_plan.get("includeImageDescriptions")
        if image_descriptions is None:
            image_descriptions = search_plan.get("include_image_descriptions")
        if image_descriptions is not None:
            body["include_image_descriptions"] = _coerce_bool(image_descriptions, False)
    country = _normalize_tavily_country(search_plan.get("country"))
    if not country and provider_topic == "general":
        country = "south korea"
    country_skipped_reason = None
    if country and provider_topic == "general":
        body["country"] = country
    elif country:
        country_skipped_reason = "country is only supported when topic=general"
    include_domains = _clean_string_list(
        search_plan.get("includeDomains") or search_plan.get("include_domains")
    )
    if include_domains:
        body["include_domains"] = include_domains
    exclude_domains = _clean_string_list(
        search_plan.get("excludeDomains") or search_plan.get("exclude_domains")
    )
    if exclude_domains:
        body["exclude_domains"] = exclude_domains
    chunks_per_source = _coerce_int(
        search_plan.get("chunksPerSource") or search_plan.get("chunks_per_source")
    )
    if search_depth == "advanced" and chunks_per_source is not None and chunks_per_source > 0:
        body["chunks_per_source"] = chunks_per_source
    body = _allowed_tavily_request_body(body)
    return body, {
        "searchPlanTopic": search_plan_topic or None,
        "searchPlanDomainCategory": domain_category or None,
        "providerTopic": provider_topic,
        "tavilyRequestTopic": provider_topic,
        "topicOverrideReason": topic_override_reason,
        "normalizedCountry": country or None,
        "countryIncludedInRequest": "country" in body,
        "countrySkippedReason": country_skipped_reason,
        "timeRangeSkippedReason": time_range_skipped_reason,
        "executedQuery": query,
        "providerRequestBodySanitized": dict(body),
    }


def _normalize_tavily_topic(
    query: str,
    topic: str,
    domain_category: str,
    expected_answer_type: str = "",
    search_intent: str = "",
) -> tuple[str, str | None]:
    if _looks_like_global_news_request(query):
        return "news", None if topic == "news" else "global news query mapped to Tavily topic"
    if _looks_like_finance_request(query, topic, domain_category, search_intent):
        return "finance", None if topic == "finance" else "finance query mapped to Tavily topic"
    if domain_category in TAVILY_DOMAIN_TOPIC_MAP:
        provider_topic = TAVILY_DOMAIN_TOPIC_MAP[domain_category]
        reason = None if provider_topic == topic else "domainCategory mapped to Tavily topic"
        return provider_topic, reason
    if topic in TAVILY_ALLOWED_TOPICS:
        if topic in {"news", "finance"}:
            return "general", f"non-{topic} query normalized to general"
        return topic, None
    if topic in TAVILY_TOPIC_FALLBACK_MAP:
        return TAVILY_TOPIC_FALLBACK_MAP[topic], "unsupported SearchPlan topic normalized"
    return "general", "unsupported SearchPlan topic normalized" if topic else None


def _looks_like_finance_request(
    query: str,
    topic: str,
    domain_category: str,
    search_intent: str = "",
) -> bool:
    del topic
    if domain_category == "finance":
        return True
    lowered = " ".join(part for part in (query.lower(), search_intent) if part)
    return any(hint in lowered for hint in TAVILY_FINANCE_HINTS)


def _should_omit_time_range_for_event_schedule(
    *,
    provider_topic: str,
    domain_category: str,
    expected_answer_type: str,
    query: str,
    search_intent: str,
) -> bool:
    if provider_topic != "general":
        return False
    if domain_category not in {"sports", "esports"}:
        return False
    lowered = " ".join(part for part in (query.lower(), search_intent) if part)
    if expected_answer_type == "schedule":
        return True
    schedule_hints = {
        "schedule",
        "fixture",
        "fixtures",
        "opponent",
        "vs",
        "경기 일정",
        "일정",
        "상대팀",
        "누구랑",
        "몇 시",
    }
    return any(hint in lowered for hint in schedule_hints)


def _is_numeric_finance_request(
    query: str,
    domain_category: str,
    expected_answer_type: str,
) -> bool:
    if expected_answer_type != "numeric_value":
        return False
    if domain_category == "finance":
        return True
    lowered = query.lower()
    numeric_hints = {
        "stock price",
        "share price",
        "quote",
        "current price",
        "exchange rate",
        "kospi",
        "kosdaq",
        "주가",
        "현재가",
        "시세",
        "코스피",
        "코스닥",
        "환율",
        "지수",
    }
    return any(hint in lowered for hint in numeric_hints)


def _looks_like_finance_news_request(
    query: str,
    topic: str,
    domain_category: str,
    search_intent: str,
) -> bool:
    if not _looks_like_finance_request(query, topic, domain_category, search_intent):
        return False
    lowered = " ".join(part for part in (query.lower(), search_intent) if part)
    news_or_analysis_hints = {
        "news",
        "headline",
        "trend",
        "trends",
        "analysis",
        "market analysis",
        "earnings",
        "issue",
        "뉴스",
        "동향",
        "이슈",
        "시장 분석",
        "실적",
    }
    return any(hint in lowered for hint in news_or_analysis_hints)


def _looks_like_global_news_request(query: str) -> bool:
    lowered = query.lower()
    return any(hint in lowered for hint in TAVILY_GLOBAL_NEWS_HINTS)


def _normalize_tavily_time_range(value: str) -> str | None:
    normalized = _clean_text(value).lower()
    if not normalized:
        return None
    if normalized in TAVILY_ALLOWED_TIME_RANGES:
        return normalized
    if normalized == "today":
        return "day"
    if normalized in {"latest", "recent"}:
        return "week"
    return None


def _normalize_tavily_search_depth(value: Any) -> str:
    normalized = _clean_text(value).lower()
    if normalized in TAVILY_ALLOWED_SEARCH_DEPTHS:
        return normalized
    return "basic"


def _normalize_tavily_extract_depth(value: Any) -> str:
    normalized = _clean_text(value).lower()
    if normalized in TAVILY_ALLOWED_EXTRACT_DEPTHS:
        return normalized
    if normalized in {"advanced", "ultra-fast"}:
        return "advanced"
    return "basic"


def _normalize_tavily_crawl_format(value: Any) -> str:
    normalized = _clean_text(value).lower()
    return normalized if normalized in TAVILY_ALLOWED_CRAWL_FORMATS else "markdown"


def _normalize_tavily_crawl_limit(value: Any) -> int:
    numeric = _coerce_int(value)
    if numeric is None or numeric <= 0:
        return 5
    return max(1, min(numeric, 10))


def _normalize_tavily_crawl_max_depth(value: Any) -> int:
    numeric = _coerce_int(value)
    if numeric is None or numeric <= 0:
        return 1
    return max(1, min(numeric, 5))


def _normalize_tavily_crawl_max_breadth(value: Any) -> int:
    numeric = _coerce_int(value)
    if numeric is None or numeric <= 0:
        return 20
    return max(1, min(numeric, 500))


def _normalize_tavily_chunks_per_source(value: Any) -> int:
    numeric = _coerce_int(value)
    if numeric is None or numeric <= 0:
        return 3
    return max(1, min(numeric, 5))


def _normalize_tavily_crawl_timeout(value: Any) -> float:
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        numeric = 12.0
    return max(10.0, min(numeric, 150.0))


def _normalize_tavily_include_answer(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return "basic" if value else None
    normalized = _clean_text(value).lower()
    if normalized in {"", "none", "false", "0", "no", "n", "off"}:
        return None
    if normalized in {"true", "1", "yes", "y", "on"}:
        return "basic"
    if normalized in TAVILY_ALLOWED_INCLUDE_ANSWERS:
        return normalized
    return None


def _normalize_tavily_max_results(value: Any) -> int:
    numeric = _coerce_int(value)
    if numeric is None or numeric < 0:
        return 5
    return max(0, min(numeric, 20))


def _normalize_tavily_country(value: Any) -> str | None:
    text = _clean_text(value)
    if not text:
        return None
    return TAVILY_COUNTRY_ALIASES.get(text.lower(), text.lower())


def _select_crawl_url(
    search_plan: dict[str, Any],
    crawl_root_urls: list[str],
    include_domains: list[str],
) -> tuple[str | None, str | None]:
    explicit_url = _clean_text(
        _first_present(
            search_plan,
            ("crawlUrl", "crawl_url", "url"),
            "",
        )
    )
    if explicit_url:
        return _normalize_crawl_url(explicit_url), "explicitUrl"

    for root_url in crawl_root_urls:
        url = _normalize_crawl_url(root_url)
        if url:
            return url, "crawlRootUrls"

    for domain in include_domains:
        url = _normalize_crawl_url(domain)
        if url:
            return url, "includeDomains"
    return None, None


def _normalize_crawl_url(value: Any) -> str | None:
    text = _clean_text(value)
    if not text:
        return None
    if "://" in text:
        return text
    domain = normalize_domain(text)
    if not domain:
        return None
    return f"https://{domain}"


def _domain_regexes(domains: list[str]) -> list[str]:
    patterns: list[str] = []
    for domain in domains:
        normalized = normalize_domain(domain)
        if not normalized:
            continue
        escaped = re.escape(normalized)
        patterns.append(rf"(^|\.){escaped}$")
    return patterns


def _build_tavily_crawl_instructions(search_plan: dict[str, Any]) -> str:
    query = _query_from_payload(search_plan)
    expected_answer_type = _clean_text(
        search_plan.get("expectedAnswerType") or search_plan.get("expected_answer_type")
    )
    language = _clean_text(search_plan.get("language"))
    must_include_concepts = search_plan.get("mustIncludeConcepts") or search_plan.get(
        "must_include_concepts"
    )
    pieces = [
        f"Find concise source text that directly answers this question: {query}",
        "Prefer exact dates, numeric values, schedules, official statements, and current status when present.",
        "Ignore navigation, ads, unrelated article lists, and boilerplate.",
    ]
    if expected_answer_type:
        pieces.append(f"The expected answer type is {expected_answer_type}.")
    if language:
        pieces.append(f"Prefer source text in {language} when available.")
    concept_text = _concepts_text(must_include_concepts)
    if concept_text:
        pieces.append(f"Prioritize pages that mention: {concept_text}.")
    return " ".join(pieces)


def _concepts_text(value: Any) -> str:
    if not isinstance(value, list):
        return ""
    concepts: list[str] = []
    for item in value:
        if isinstance(item, list):
            concepts.extend(_clean_text(part) for part in item if _clean_text(part))
        else:
            text = _clean_text(item)
            if text:
                concepts.append(text)
    return ", ".join(concepts[:8])


def _clean_string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [_clean_text(item) for item in value if _clean_text(item)]


def _coerce_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _coerce_bool(value: Any, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    text = _clean_text(value).lower()
    if text in {"true", "1", "yes", "y"}:
        return True
    if text in {"false", "0", "no", "n"}:
        return False
    return default


def _first_present(payload: dict[str, Any], keys: tuple[str, ...], default: Any) -> Any:
    for key in keys:
        if key in payload and payload[key] is not None:
            return payload[key]
    return default


def _has_tavily_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, set, dict)):
        return bool(value)
    return True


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
            if key == "snippet":
                cleaned[key] = _truncate_text(text, max_chars=500)
            elif key == "rawContent":
                cleaned[key] = _truncate_text(text, max_chars=1600)
            else:
                cleaned[key] = text
        else:
            cleaned[key] = value
    return cleaned


def _title_from_crawl_item(item: Any) -> str | None:
    if not isinstance(item, dict):
        return None
    title = _clean_text(item.get("title"))
    if title:
        return title
    raw_content = str(item.get("raw_content") or "")
    for line in raw_content.splitlines():
        first_line = re.sub(r"^#+\s*", "", _clean_text(line)).strip()
        if first_line:
            return _truncate_text(first_line, max_chars=120)
    return None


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
    return _looks_like_global_news_request(query)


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
