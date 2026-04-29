from __future__ import annotations

from fastapi import APIRouter, Request

from app.core.state import initial_agent_state
from app.schemas.api import AgentPlanRequest, AgentPlanResponse, response_from_state
from app.schemas.enums import AgentStateStatus, FinalReason, Intent, TaskType
from app.schemas.payloads import empty_payload

router = APIRouter(prefix="/internal/api/v1")


@router.post(
    "/agent/plan",
    response_model=AgentPlanResponse,
    response_model_by_alias=True,
)
def plan_agent(request_body: AgentPlanRequest, request: Request) -> AgentPlanResponse:
    try:
        graph = request.app.state.agent_graph
        initial_state = initial_agent_state(request_body)
        result_state = graph.invoke(initial_state)
        return response_from_state(result_state)
    except Exception:
        return _internal_error_response(request_body)


def _internal_error_response(request_body: AgentPlanRequest) -> AgentPlanResponse:
    return AgentPlanResponse.model_validate(
        {
            "request_id": request_body.request_id,
            "session_id": request_body.session_id,
            "patient_id": request_body.patient_id,
            "agent_state": AgentStateStatus.ERROR,
            "task_type": TaskType.FALLBACK,
            "intent": Intent.UNKNOWN,
            "intent_confidence": 0.0,
            "problem_definition": "Agent 내부 오류로 요청을 처리하지 못했다.",
            "response_text": (
                "요청을 처리하는 중 문제가 발생했어요. "
                "잠시 후 다시 요청해주시거나 의료진에게 말씀해주세요."
            ),
            "action_plan": [],
            "payload": empty_payload(),
            "loop_meta": {
                "loop_count": 0,
                "used_tools": [],
                "final_reason": FinalReason.ERROR,
                "elapsed_ms": 0,
            },
            "error": {
                "code": "AGENT_INTERNAL_ERROR",
                "message": "Agent 내부 오류가 발생했습니다.",
            },
        }
    )
