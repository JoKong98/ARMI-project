from __future__ import annotations

import re
import time
from typing import Any, Protocol

import httpx

TAVILY_SEARCH_URL = "https://api.tavily.com/search"
BRAVE_WEB_SEARCH_URL = "https://api.search.brave.com/res/v1/web/search"
GOOGLE_CUSTOM_SEARCH_URL = "https://www.googleapis.com/customsearch/v1"

import httpx

TAVILY_SEARCH_URL = "https://api.tavily.com/search"
BRAVE_WEB_SEARCH_URL = "https://api.search.brave.com/res/v1/web/search"
GOOGLE_CUSTOM_SEARCH_URL = "https://www.googleapis.com/customsearch/v1"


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
            "provider": "mock",
            "query": query,
            "answer": answer,
            "results": [{"title": "Mock Search Result", "snippet": answer}],
            "error": None,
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
        self._include_domains = include_domains or []
        self._news_include_domains = news_include_domains or []
        self._exclude_domains = exclude_domains or []
        self._transport = transport

    async def search(self, payload: dict[str, Any]) -> dict[str, Any]:
        query = _query_from_payload(payload)
        if not query:
            return _empty_query_result("tavily")

        topic = _clean_text(payload.get("topic")) or self._topic
        looks_like_news = _looks_like_news_query(query)
        if looks_like_news and topic == "general":
            topic = "news"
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
        if (
            topic == "general"
            and self._country
            and self._search_depth not in {"fast", "ultra-fast"}
        ):
            request_body["country"] = self._country
        if time_range:
            request_body["time_range"] = time_range
        include_domains = self._news_include_domains if looks_like_news else self._include_domains
        if include_domains:
            request_body["include_domains"] = include_domains
        if self._exclude_domains:
            request_body["exclude_domains"] = self._exclude_domains

        async with httpx.AsyncClient(
            timeout=self._timeout_seconds,
            transport=self._transport,
        ) as client:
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
            },
        }


class BraveWebSearchClient:
    def __init__(
        self,
        *,
        api_key: str,
        timeout_seconds: float,
        max_results: int = 5,
        country: str = "KR",
        search_lang: str = "ko",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds
        self._max_results = max(1, min(max_results, 20))
        self._country = country
        self._search_lang = search_lang
        self._transport = transport

    async def search(self, payload: dict[str, Any]) -> dict[str, Any]:
        query = _query_from_payload(payload)
        if not query:
            return _empty_query_result("brave")

        params = {
            "q": query,
            "count": self._max_results,
            "country": _clean_text(payload.get("country")) or self._country,
            "search_lang": _clean_text(payload.get("searchLang")) or self._search_lang,
        }
        async with httpx.AsyncClient(
            timeout=self._timeout_seconds,
            transport=self._transport,
        ) as client:
            response = await client.get(
                BRAVE_WEB_SEARCH_URL,
                params=params,
                headers={
                    "Accept": "application/json",
                    "Accept-Encoding": "gzip",
                    "X-Subscription-Token": self._api_key,
                },
            )
            response.raise_for_status()
            data = response.json()

        web_data = data.get("web") if isinstance(data.get("web"), dict) else {}
        results = [
            _clean_result(
                {
                    "title": item.get("title"),
                    "url": item.get("url"),
                    "snippet": item.get("description"),
                    "age": item.get("age"),
                    "source": "brave",
                }
            )
            for item in _list(web_data.get("results"))
        ]
        results = [item for item in results if item["title"] or item["snippet"] or item["url"]]
        return {
            "success": bool(results),
            "provider": "brave",
            "query": query,
            "answer": _answer_from_results(results),
            "results": results,
            "error": None,
            "metadata": {"type": data.get("type")},
        }


class GoogleCustomSearchClient:
    def __init__(
        self,
        *,
        api_key: str,
        search_engine_id: str,
        timeout_seconds: float,
        max_results: int = 5,
        language_restrict: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._search_engine_id = search_engine_id
        self._timeout_seconds = timeout_seconds
        self._max_results = max(1, min(max_results, 10))
        self._language_restrict = language_restrict
        self._transport = transport

    async def search(self, payload: dict[str, Any]) -> dict[str, Any]:
        query = _query_from_payload(payload)
        if not query:
            return _empty_query_result("google")

        params: dict[str, Any] = {
            "key": self._api_key,
            "cx": self._search_engine_id,
            "q": query,
            "num": self._max_results,
        }
        if self._language_restrict:
            params["lr"] = self._language_restrict

        async with httpx.AsyncClient(
            timeout=self._timeout_seconds,
            transport=self._transport,
        ) as client:
            response = await client.get(GOOGLE_CUSTOM_SEARCH_URL, params=params)
            response.raise_for_status()
            data = response.json()

        results = [
            _clean_result(
                {
                    "title": item.get("title"),
                    "url": item.get("link"),
                    "snippet": item.get("snippet"),
                    "displayLink": item.get("displayLink"),
                    "source": "google",
                }
            )
            for item in _list(data.get("items"))
        ]
        results = [item for item in results if item["title"] or item["snippet"] or item["url"]]
        return {
            "success": bool(results),
            "provider": "google",
            "query": query,
            "answer": _answer_from_results(results),
            "results": results,
            "error": None,
            "metadata": {
                "searchTime": (data.get("searchInformation") or {}).get("searchTime")
                if isinstance(data.get("searchInformation"), dict)
                else None,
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
        key_parts = [
            _query_from_payload(payload).lower(),
            str(metadata.get("locale") or ""),
            str(metadata.get("roomId") or ""),
            str(metadata.get("bedId") or ""),
        ]
        return "\x1f".join(key_parts)


def _query_from_payload(payload: dict[str, Any]) -> str:
    return _clean_text(payload.get("query"))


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
