from __future__ import annotations

import hmac

from fastapi import HTTPException
from starlette.datastructures import Headers

from app.config import Settings

INTERNAL_TOKEN_NOT_CONFIGURED = "INTERNAL_TOKEN_NOT_CONFIGURED"
INVALID_INTERNAL_TOKEN = "INVALID_INTERNAL_TOKEN"


def verify_internal_token(headers: Headers, settings: Settings) -> None:
    expected_token = settings.spring_to_agent_token
    if not expected_token:
        raise HTTPException(status_code=503, detail=INTERNAL_TOKEN_NOT_CONFIGURED)

    header_name = settings.internal_api_token_header
    actual_token = _extract_internal_token(header_name, headers.get(header_name))
    if not actual_token or not hmac.compare_digest(actual_token, expected_token):
        raise HTTPException(status_code=401, detail=INVALID_INTERNAL_TOKEN)


def internal_response_headers(settings: Settings) -> dict[str, str]:
    response_token = settings.agent_to_spring_token or settings.spring_to_agent_token
    if not response_token:
        return {}
    return {
        settings.internal_api_token_header: _format_internal_token_header(
            settings.internal_api_token_header,
            response_token,
        )
    }


def _extract_internal_token(header_name: str, header_value: str | None) -> str | None:
    if not header_value:
        return None

    token = header_value.strip()
    if header_name.lower() != "authorization":
        return token

    scheme, separator, credential = token.partition(" ")
    if separator and scheme.lower() == "bearer":
        return credential.strip()
    return token


def _format_internal_token_header(header_name: str, token: str) -> str:
    if header_name.lower() == "authorization":
        return f"Bearer {token}"
    return token
