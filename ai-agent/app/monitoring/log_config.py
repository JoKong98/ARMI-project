from __future__ import annotations

import os

LOG_PROFILE_DEV = "dev"
LOG_PROFILE_PROD = "prod"
LOG_PROFILE_OFF = "off"
_VALID_LOG_PROFILES = {LOG_PROFILE_DEV, LOG_PROFILE_PROD, LOG_PROFILE_OFF}
_LEGACY_LOOP_LOGGING_ENV = "AGENT_LOOP_MONITORING"


def log_profile() -> str:
    """Return the runtime logging profile.

    Local development is intentionally the default. Deployments should set
    ``AGENT_LOG_PROFILE=prod`` to emit only request summaries and failures.
    """

    value = os.getenv("AGENT_LOG_PROFILE", LOG_PROFILE_DEV).strip().lower()
    return value if value in _VALID_LOG_PROFILES else LOG_PROFILE_DEV


def logging_enabled() -> bool:
    legacy_override = _legacy_loop_logging_override()
    if legacy_override is not None:
        return legacy_override
    return log_profile() != LOG_PROFILE_OFF


def detailed_node_logging_enabled() -> bool:
    explicit = _optional_bool("AGENT_LOG_NODE_EVENTS")
    if explicit is not None:
        return explicit
    legacy_override = _legacy_loop_logging_override()
    if legacy_override is not None:
        return legacy_override
    return log_profile() == LOG_PROFILE_DEV


def llm_detail_logging_enabled() -> bool:
    explicit = _optional_bool("AGENT_LOG_LLM_DETAILS")
    if explicit is not None:
        return explicit
    return log_profile() == LOG_PROFILE_DEV


def http_detail_logging_enabled() -> bool:
    explicit = _optional_bool("AGENT_LOG_HTTP_DETAILS")
    if explicit is not None:
        return explicit
    return log_profile() == LOG_PROFILE_DEV


def body_logging_enabled() -> bool:
    return bool(_optional_bool("AGENT_LOG_BODY"))


def slow_request_ms() -> int:
    raw = os.getenv("AGENT_SLOW_REQUEST_MS", "3000")
    try:
        return max(0, int(raw))
    except ValueError:
        return 3000


def _legacy_loop_logging_override() -> bool | None:
    """Keep the former switch at one explicit compatibility boundary."""

    return _optional_bool(_LEGACY_LOOP_LOGGING_ENV)


def _optional_bool(name: str) -> bool | None:
    raw = os.getenv(name)
    if raw is None:
        return None
    return raw.strip().lower() in {"1", "true", "yes", "on"}
