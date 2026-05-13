from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Request

from app.config import Settings
from app.security import internal_response_headers, verify_internal_token

router = APIRouter()


@router.get("/health")
def health() -> dict:
    return _health_response(internal=False)


@router.get("/internal/api/v1/agent/memory/health")
def internal_health(request: Request) -> dict:
    settings = Settings()
    verify_internal_token(request.headers, settings)
    response = _health_response(internal=True)
    response["data"]["internalHeaders"] = internal_response_headers(settings)
    return response


def _health_response(internal: bool) -> dict:
    return {
        "success": True,
        "data": {
            "service": "care-memory-worker",
            "status": "READY",
            "ready": True,
            "internal": internal,
            "checkedAt": datetime.now(UTC).isoformat(),
        },
        "error": None,
    }
