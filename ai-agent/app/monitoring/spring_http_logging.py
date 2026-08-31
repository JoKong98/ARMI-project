from __future__ import annotations

import json
import logging
import os
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse

from app.monitoring.log_config import body_logging_enabled, http_detail_logging_enabled


logger = logging.getLogger(__name__)

_ENV_LOGGING_ENABLED: bool | None = None


def log_spring_plan_request(request_body: Any, request: Request) -> None:
    if not _spring_http_logging_enabled():
        return
    _ensure_local_logging()

    body = _as_json_friendly(request_body)
    sample = _trimmed_json(body) if body_logging_enabled() else None
    event = {
        "event": "agent.spring.plan.request",
        "method": request.method,
        "path": request.url.path,
        "requestId": _field(body, "request_id", "requestId"),
        "traceId": _field(body, "trace_id", "traceId"),
        "sessionId": _field(body, "session_id", "sessionId"),
        "patientId": _field(body, "patient_id", "patientId"),
        "bodyBytes": _json_size(body),
        "bodySample": sample,
    }
    logger.info("agent.spring.plan.request", extra=event)


def log_spring_plan_response(response_body: Any, request: Request, *, status_code: int = 200) -> None:
    if not _spring_http_logging_enabled():
        return
    _ensure_local_logging()

    body = _as_json_friendly(response_body)
    data = body.get("data") if isinstance(body, dict) and isinstance(body.get("data"), dict) else {}
    sample = _trimmed_json(body) if body_logging_enabled() else None
    event = {
        "event": "agent.spring.plan.response",
        "method": request.method,
        "path": request.url.path,
        "status": status_code,
        "success": body.get("success") if isinstance(body, dict) else None,
        "requestId": _field(data, "request_id", "requestId") or _field(body, "request_id", "requestId"),
        "traceId": _field(data, "trace_id", "traceId") or _field(body, "trace_id", "traceId"),
        "sessionId": _field(data, "session_id", "sessionId") or _field(body, "session_id", "sessionId"),
        "patientId": _field(data, "patient_id", "patientId") or _field(body, "patient_id", "patientId"),
        "bodyBytes": _json_size(body),
        "bodySample": sample,
    }
    logger.info("agent.spring.plan.response", extra=event)


def log_spring_plan_json_response(response: JSONResponse, request: Request) -> None:
    if not _spring_http_logging_enabled():
        return

    try:
        body = json.loads(response.body.decode("utf-8"))
    except Exception:
        body = response.body.decode("utf-8", errors="ignore")
    log_spring_plan_response(body, request, status_code=response.status_code)


def _spring_http_logging_enabled() -> bool:
    global _ENV_LOGGING_ENABLED
    if _ENV_LOGGING_ENABLED is None:
        raw = os.getenv("AGENT_SPRING_HTTP_LOGGING")
        _ENV_LOGGING_ENABLED = (
            _env_bool("AGENT_SPRING_HTTP_LOGGING", False)
            if raw is not None
            else http_detail_logging_enabled()
        )
    return bool(_ENV_LOGGING_ENABLED)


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


def _ensure_local_logging() -> None:
    if not logging.getLogger().handlers:
        logging.basicConfig(level=logging.INFO)


def _as_json_friendly(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json", by_alias=True)
    if isinstance(value, JSONResponse):
        try:
            return json.loads(value.body.decode("utf-8"))
        except Exception:
            return value.body.decode("utf-8", errors="ignore")
    if isinstance(value, dict):
        return value
    if isinstance(value, list):
        return value
    return str(value)


def _trimmed_json(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False, default=str)
    max_chars = max(0, _env_int("AGENT_SPRING_HTTP_LOG_MAX_BODY_BYTES", 4096))
    if len(text) <= max_chars:
        return text
    if max_chars <= 3:
        return text[:max_chars]
    return text[: max_chars - 3].rstrip() + "..."


def _json_size(value: Any) -> int:
    return len(json.dumps(value, ensure_ascii=False, default=str).encode("utf-8"))


def _field(value: Any, *keys: str) -> Any:
    if not isinstance(value, dict):
        return None
    for key in keys:
        if key in value:
            return value[key]
    return None
