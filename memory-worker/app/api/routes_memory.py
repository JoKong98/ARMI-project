from __future__ import annotations

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Request, Response, status

logger = logging.getLogger(__name__)

from app.config import Settings
from app.security import internal_response_headers, verify_internal_token
from app.schemas.memory import MemoryAcceptedResponse, MemoryQueryRequest, MemoryQueryResponse, SessionMemoryRequest
from app.services.memory_worker_service import MemoryWorkerService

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
    background_tasks: BackgroundTasks,
) -> MemoryAcceptedResponse:
    settings = Settings()
    verify_internal_token(request.headers, settings)
    for header_name, header_value in internal_response_headers(settings).items():
        response.headers[header_name] = header_value
    memory_worker_service = _memory_worker_service(request)
    background_tasks.add_task(_run_process_session_memory, memory_worker_service, request_body)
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


@router.post(
    "/internal/api/v1/agent/memory/query",
    response_model=MemoryQueryResponse,
    response_model_by_alias=True,
)
def query_memories(
    request_body: MemoryQueryRequest,
    request: Request,
) -> MemoryQueryResponse:
    settings = Settings()
    verify_internal_token(request.headers, settings)
    service = _memory_worker_service(request)
    memories = service.query_memories(request_body)
    logger.info(
        "Memory query completed: patientId=%s topK=%s resultCount=%d",
        request_body.patient_id,
        request_body.top_k,
        len(memories),
    )
    return MemoryQueryResponse(success=True, data=memories)


def _run_process_session_memory(service: MemoryWorkerService, request_body: SessionMemoryRequest) -> None:
    try:
        service.process_session_memory(request_body)
    except Exception:
        logger.exception("Background task failed: sessionId=%s", request_body.session_id)


def _memory_worker_service(request: Request) -> MemoryWorkerService:
    service = getattr(request.app.state, "memory_worker_service", None)
    if service is None:
        raise RuntimeError("Memory worker service is not initialized.")
    return service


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
