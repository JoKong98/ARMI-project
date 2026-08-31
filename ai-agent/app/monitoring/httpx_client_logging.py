from __future__ import annotations

import json
import logging
import os
import time
from typing import Any

import httpx

from app.monitoring.log_config import body_logging_enabled, http_detail_logging_enabled

logger = logging.getLogger(__name__)

_ENV_LOGGING_ENABLED: bool | None = None
_ENV_REQUEST_BODY: bool | None = None
_ENV_RESPONSE_BODY: bool | None = None


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


def _httpx_logging_enabled() -> bool:
    global _ENV_LOGGING_ENABLED
    if _ENV_LOGGING_ENABLED is None:
        raw = os.getenv("HTTPX_LOGGING_ENABLED")
        _ENV_LOGGING_ENABLED = (
            _env_bool("HTTPX_LOGGING_ENABLED", False)
            if raw is not None
            else http_detail_logging_enabled()
        )
    return bool(_ENV_LOGGING_ENABLED)


def _httpx_request_body_enabled() -> bool:
    global _ENV_REQUEST_BODY
    if _ENV_REQUEST_BODY is None:
        _ENV_REQUEST_BODY = _env_bool("HTTPX_LOG_REQUEST_BODY", body_logging_enabled())
    return bool(_ENV_REQUEST_BODY)


def _httpx_response_body_enabled() -> bool:
    global _ENV_RESPONSE_BODY
    if _ENV_RESPONSE_BODY is None:
        _ENV_RESPONSE_BODY = _env_bool("HTTPX_LOG_RESPONSE_BODY", body_logging_enabled())
    return bool(_ENV_RESPONSE_BODY)


def build_httpx_hooks(
    service: str,
    *,
    request_body: bool | None = None,
    response_body: bool | None = None,
) -> dict[str, list[Any]]:
    if not _httpx_logging_enabled():
        return {}
    return {
        "request": [_make_request_hook(service, request_body=request_body)],
        "response": [_make_response_hook(service, response_body=response_body)],
    }


def log_httpx_error(
    service: str,
    exc: Exception,
    *,
    request: httpx.Request | None = None,
) -> None:
    if not _httpx_logging_enabled():
        return
    request_id = None
    trace_id = None
    if request is not None:
        request_id, trace_id = _ids_from_request_content(request)

    event = {
        "event": "agent.httpx.error",
        "service": service,
        "requestId": request_id,
        "traceId": trace_id,
        "method": request.method if request is not None else None,
        "url": str(request.url) if request is not None else None,
        "errorType": type(exc).__name__,
        "errorMessage": str(exc),
    }
    logger.error("agent.httpx.error", extra=event)


def _make_request_hook(service: str, request_body: bool | None):
    async def _hook(request: httpx.Request) -> None:
        if not _httpx_logging_enabled():
            return

        request.extensions["agent_request_start_at"] = time.perf_counter()

        request_id, trace_id = _ids_from_request_content(request)
        body_sample = None
        if request_body if request_body is not None else _httpx_request_body_enabled():
            body_sample = _trimmed_body(request.content)

        event = {
            "event": "agent.httpx.request",
            "service": service,
            "requestId": request_id,
            "traceId": trace_id,
            "method": request.method,
            "url": str(request.url),
            "query": str(request.url.query),
            "headers": _safe_headers(request.headers),
            "bodyBytes": len(request.content or b""),
            "bodySample": body_sample,
        }
        logger.info("agent.httpx.request", extra=event)

    return _hook


def _make_response_hook(service: str, response_body: bool | None):
    async def _hook(response: httpx.Response) -> None:
        if not _httpx_logging_enabled():
            return

        # httpx invokes response hooks after headers arrive but before the body is read.
        # Reading response.content here without aread() breaks real network responses
        # with ResponseNotRead, even though MockTransport responses often hide it.
        content = await response.aread()
        request = response.request
        started_at = request.extensions.get("agent_request_start_at")
        elapsed_ms = int((time.perf_counter() - started_at) * 1000) if isinstance(started_at, float) else None

        request_id, trace_id = _ids_from_request_content(request)
        if response_body if response_body is not None else _httpx_response_body_enabled():
            response_body_sample = _trimmed_body(content)
        else:
            response_body_sample = None

        event = {
            "event": "agent.httpx.response",
            "service": service,
            "requestId": request_id,
            "traceId": trace_id,
            "method": request.method,
            "url": str(request.url),
            "status": response.status_code,
            "success": 200 <= response.status_code < 400,
            "responseBytes": len(content),
            "responseBodySample": response_body_sample,
            "elapsedMs": elapsed_ms,
        }

        if 200 <= response.status_code < 400:
            logger.info("agent.httpx.response", extra=event)
        elif 400 <= response.status_code < 500:
            logger.warning("agent.httpx.warning", extra=event)
        else:
            logger.error("agent.httpx.error", extra=event)

    return _hook


def _ids_from_request_content(request: httpx.Request) -> tuple[str | None, str | None]:
    request_id = None
    trace_id = None

    if not request.content:
        return request_id, trace_id

    try:
        payload = json.loads(request.content.decode("utf-8"))
    except Exception:
        return request_id, trace_id

    if not isinstance(payload, dict):
        return request_id, trace_id

    request_id = _coerce_string(payload.get("requestId") or payload.get("request_id"))
    trace_id = _coerce_string(payload.get("traceId") or payload.get("trace_id"))
    return request_id, trace_id


def _safe_headers(headers: httpx.Headers) -> dict[str, str]:
    sensitive = {
        "authorization",
        "x-internal-token",
        "api-key",
        "x-api-key",
        "cookie",
    }
    result: dict[str, str] = {}
    for key, value in headers.multi_items():
        if key.lower() in sensitive:
            result[key] = "***"
        else:
            result[key] = value
    return result


def _trimmed_body(payload: bytes | None) -> str | None:
    if payload is None:
        return None
    try:
        text = payload.decode("utf-8")
    except Exception:
        text = payload.decode("utf-8", errors="ignore")
        if not text:
            return None

    max_chars = _env_int("HTTPX_LOG_MAX_BODY_BYTES", 2048)
    max_chars = max(0, max_chars)
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1] + "…"


def _coerce_string(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
