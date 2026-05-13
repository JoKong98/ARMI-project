from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Request, Response, status

from app.config import Settings
from app.security import internal_response_headers, verify_internal_token
from app.schemas.memory import MemoryAcceptedResponse, SessionMemoryRequest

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


@router.post(
    "/internal/api/v1/agent/memory/session",
    response_model=MemoryAcceptedResponse,
    response_model_by_alias=True,
    status_code=status.HTTP_202_ACCEPTED,
)
def accept_session_memory(
    request_body: SessionMemoryRequest,
    request: Request,
    response: Response,
) -> MemoryAcceptedResponse:
    settings = Settings()
    verify_internal_token(request.headers, settings)
    for header_name, header_value in internal_response_headers(settings).items():
        response.headers[header_name] = header_value
    return MemoryAcceptedResponse.model_validate(
        {
            "success": True,
            "data": {
                "accepted": True,
                "sessionId": request_body.session_id,
                "patientId": request_body.patient_id,
                "messageCount": len(request_body.messages),
            },
            "error": None,
        }
    )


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
