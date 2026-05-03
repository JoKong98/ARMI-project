from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.schemas.api import AgentPlanRequest, AgentPlanResponse
from app.schemas.enums import AgentStateStatus, FinalReason, Intent, TaskType
from app.schemas.payloads import empty_payload
from app.services.agent_plan_service import run_agent_plan

router = APIRouter()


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
def plan_agent(request_body: AgentPlanRequest, request: Request) -> AgentPlanResponse:
    _verify_internal_token(request)
    try:
        graph = getattr(request.app.state, "agent_graph", None)
        if graph is None:
            raise RuntimeError("Agent graph is not initialized.")
        return run_agent_plan(request_body, graph)
    except Exception:
        return _internal_error_response(request_body)


def _verify_internal_token(request: Request) -> None:
    dependencies = getattr(request.app.state, "agent_dependencies", None)
    settings = getattr(dependencies, "settings", None)
    expected_token = getattr(settings, "spring_api_key", None)
    if not expected_token:
        return

    header_name = getattr(settings, "spring_api_key_header", "X-Internal-Token")
    actual_token = request.headers.get(header_name)
    if header_name.lower() == "authorization" and actual_token:
        actual_token = actual_token.removeprefix("Bearer ").strip()
    if actual_token != expected_token:
        raise HTTPException(status_code=401, detail="INVALID_INTERNAL_TOKEN")


def _internal_error_response(request_body: AgentPlanRequest) -> AgentPlanResponse:
    error = {
        "code": "AGENT_INTERNAL_ERROR",
        "message": "Agent internal error occurred.",
    }
    return AgentPlanResponse.model_validate(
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
                    "잠시 후 다시 요청하시거나 의료진에게 말씀해 주세요."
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
