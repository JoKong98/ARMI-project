from __future__ import annotations

import hmac
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from app.monitoring.spring_http_logging import (
    log_spring_plan_json_response,
    log_spring_plan_request,
    log_spring_plan_response,
)
from app.schemas.api import AgentHealthResponse, AgentPlanRequest, AgentPlanResponse
from app.schemas.enums import AgentStateStatus, FinalReason, Intent, TaskType
from app.schemas.payloads import empty_payload
from app.services.agent_plan_service import run_agent_plan_async

router = APIRouter()
READY = "READY"
NOT_READY = "NOT_READY"
INTERNAL_TOKEN_NOT_CONFIGURED = "INTERNAL_TOKEN_NOT_CONFIGURED"
INVALID_INTERNAL_TOKEN = "INVALID_INTERNAL_TOKEN"


@router.get(
    "/internal/api/v1/agent/health",
    response_model=AgentHealthResponse,
    response_model_by_alias=True,
)
def health_agent(request: Request, response: Response) -> AgentHealthResponse | JSONResponse:
    _verify_internal_token(request)
    return _agent_health_response(request, response)


@router.get(
    "/health",
    response_model=AgentHealthResponse,
    response_model_by_alias=True,
)
def health(request: Request, response: Response) -> AgentHealthResponse | JSONResponse:
    return _agent_health_response(request, response)


def _agent_health_response(
    request: Request,
    response: Response,
) -> AgentHealthResponse | JSONResponse:
    internal_headers = _internal_response_headers(request)
    graph_ready = getattr(request.app.state, "agent_graph", None) is not None
    dependencies = getattr(request.app.state, "agent_dependencies", None)
    model_ready = dependencies is not None and getattr(dependencies, "llm_client", None) is not None
    tool_client_ready = (
        dependencies is not None
        and getattr(dependencies, "context_client", None) is not None
        and getattr(dependencies, "object_policy_client", None) is not None
    )
    schema_ready = True
    ready = graph_ready and model_ready and tool_client_ready and schema_ready

    health_response = AgentHealthResponse.model_validate(
        {
            "success": ready,
            "data": {
                "agent_status": READY if ready else NOT_READY,
                "ready": ready,
                "version": request.app.version,
                "model_status": READY if model_ready else NOT_READY,
                "tool_client_status": READY if tool_client_ready else NOT_READY,
                "schema_status": READY if schema_ready else NOT_READY,
                "checked_at": datetime.now(UTC),
            },
            "error": None
            if ready
            else {
                "code": "AGENT_NOT_READY",
                "message": "Agent is not ready.",
            },
        }
    )
    if ready:
        _set_response_headers(response, internal_headers)
        return health_response
    return JSONResponse(
        status_code=503,
        content=health_response.model_dump(mode="json", by_alias=True),
        headers=internal_headers,
    )


@router.post(
    "/agent/plan",
    response_model=AgentPlanResponse,
    response_model_by_alias=True,
)
@router.post(
    "/internal/api/v1/agent/plan",
    response_model=AgentPlanResponse,
    response_model_by_alias=True,
)
async def plan_agent(
    request_body: AgentPlanRequest,
    request: Request,
    response: Response,
) -> AgentPlanResponse:
    _verify_internal_token(request)
    log_spring_plan_request(request_body, request)
    try:
        graph = getattr(request.app.state, "agent_graph", None)
        if graph is None:
            raise RuntimeError("Agent graph is not initialized.")
        dependencies = getattr(request.app.state, "agent_dependencies", None)
        plan_response = await run_agent_plan_async(request_body, graph, dependencies)
        _set_response_headers(response, _internal_response_headers(request))
        log_spring_plan_response(plan_response, request)
        return plan_response
    except Exception:
        error_response = _internal_error_response(request_body, request)
        log_spring_plan_json_response(error_response, request)
        return error_response


def _verify_internal_token(request: Request) -> None:
    dependencies = getattr(request.app.state, "agent_dependencies", None)
    settings = getattr(dependencies, "settings", None)
    expected_token = getattr(settings, "spring_to_agent_token", None)
    if not expected_token:
        raise HTTPException(status_code=503, detail=INTERNAL_TOKEN_NOT_CONFIGURED)

    header_name = getattr(settings, "internal_api_token_header", "X-Internal-Token")
    actual_token = _extract_internal_token(header_name, request.headers.get(header_name))
    if not actual_token or not hmac.compare_digest(actual_token, expected_token):
        raise HTTPException(status_code=401, detail=INVALID_INTERNAL_TOKEN)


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


def _internal_error_response(request_body: AgentPlanRequest, request: Request) -> JSONResponse:
    error = {
        "code": "AGENT_INTERNAL_ERROR",
        "message": "Agent internal error occurred.",
    }
    response = AgentPlanResponse.model_validate(
        {
            "success": False,
            "data": {
                "request_id": request_body.request_id,
                "trace_id": request_body.trace_id,
                "session_id": request_body.session_id,
                "patient_id": request_body.patient_id,
                "agent_state": AgentStateStatus.ERROR,
                "task_type": TaskType.FALLBACK,
                "intent": Intent.UNKNOWN,
                "intent_confidence": 0.0,
                "urgency": "NORMAL",
                "problem_definition": (
                    "Agent could not process the request because of an internal error."
                ),
                "replace_active_robot_mission": False,
                "requires_confirmation": False,
                "confirmation_question": None,
                "response_text": (
                    "요청을 처리하는 중 문제가 발생했어요. "
                    "잠시 후 다시 요청하시거나 의료진에게 말씀해주세요."
                ),
                "action_plan": [],
                "payload": empty_payload(),
                "loop_meta": {
                    "loop_count": 0,
                    "used_tools": [],
                    "final_reason": FinalReason.ERROR,
                    "elapsed_ms": 0,
                },
                "error": error,
            },
            "error": error,
        }
    )
    return JSONResponse(
        status_code=200,
        content=response.model_dump(mode="json", by_alias=True),
        headers=_internal_response_headers(request),
    )


def _internal_response_headers(request: Request) -> dict[str, str]:
    path = str(getattr(getattr(request, "url", None), "path", ""))
    if not path.startswith("/internal/api/v1/agent"):
        return {}

    dependencies = getattr(request.app.state, "agent_dependencies", None)
    settings = getattr(dependencies, "settings", None)
    if settings is None:
        return {}

    header_name = getattr(settings, "internal_api_token_header", "X-Internal-Token")
    response_token = getattr(settings, "agent_to_spring_token", None) or getattr(
        settings, "spring_to_agent_token", None
    )
    if not response_token:
        return {}
    return {header_name: _format_internal_token_header(header_name, response_token)}


def _format_internal_token_header(header_name: str, token: str) -> str:
    if header_name.lower() == "authorization":
        return f"Bearer {token}"
    return token


def _set_response_headers(response: Response, headers: dict[str, str]) -> None:
    for key, value in headers.items():
        response.headers[key] = value
