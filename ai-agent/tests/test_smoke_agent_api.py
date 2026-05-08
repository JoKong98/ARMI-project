from __future__ import annotations

from types import SimpleNamespace

import pytest

from scripts.smoke_agent_plan_api import _build_headers


def test_build_headers_uses_default_internal_header() -> None:
    settings = SimpleNamespace(
        internal_api_token_header="X-Internal-Token",
        spring_to_agent_token="spring-to-agent",
    )

    headers = _build_headers(settings)

    assert headers == {
        "Content-Type": "application/json",
        "X-Internal-Token": "spring-to-agent",
    }


def test_build_headers_formats_authorization_bearer() -> None:
    settings = SimpleNamespace(
        internal_api_token_header="Authorization",
        spring_to_agent_token="spring-to-agent",
    )

    headers = _build_headers(settings)

    assert headers == {
        "Content-Type": "application/json",
        "Authorization": "Bearer spring-to-agent",
    }


def test_build_headers_requires_internal_token() -> None:
    settings = SimpleNamespace(
        internal_api_token_header="X-Internal-Token",
        spring_to_agent_token=None,
    )

    with pytest.raises(SystemExit) as exc_info:
        _build_headers(settings)

    assert "Missing internal API token" in str(exc_info.value)
