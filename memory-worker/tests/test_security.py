from __future__ import annotations

import pytest
from fastapi import HTTPException
from starlette.datastructures import Headers

from app.config import Settings
from app.security import internal_response_headers, verify_internal_token


def test_verify_internal_token_accepts_authorization_bearer() -> None:
    settings = Settings(
        spring_to_agent_token="spring-to-agent",
        internal_api_token_header="Authorization",
    )
    headers = Headers({"Authorization": "Bearer spring-to-agent"})

    verify_internal_token(headers, settings)


def test_verify_internal_token_rejects_missing_header() -> None:
    settings = Settings(
        spring_to_agent_token="spring-to-agent",
        internal_api_token_header="X-Internal-Token",
    )

    with pytest.raises(HTTPException) as exc_info:
        verify_internal_token(Headers({}), settings)

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "INVALID_INTERNAL_TOKEN"


def test_internal_response_headers_formats_authorization_bearer() -> None:
    settings = Settings(
        spring_to_agent_token="spring-to-agent",
        agent_to_spring_token="agent-to-spring",
        internal_api_token_header="Authorization",
    )

    assert internal_response_headers(settings) == {"Authorization": "Bearer agent-to-spring"}
