from __future__ import annotations

from typing import Any

from pydantic import Field

from app.schemas.actions import ActionPlanItem
from app.schemas.base import CamelModel
from app.schemas.enums import (
    AgentStateStatus,
    Channel,
    FinalReason,
    Intent,
    RuntimeTool,
    TaskType,
)
from app.schemas.payloads import PayloadEnvelope, empty_payload


class AgentPlanRequest(CamelModel):
    request_id: str
    session_id: str
    patient_id: str
    utterance: str
    context_window_size: int = Field(default=5, ge=0)
    channel: Channel = Channel.VOICE
    metadata: dict[str, Any] = Field(default_factory=dict)


class LoopMeta(CamelModel):
    loop_count: int
    used_tools: list[RuntimeTool]
    final_reason: FinalReason
    elapsed_ms: int
    latency: dict[str, Any] = Field(default_factory=dict)
    llm_call_count: int = 0
    runtime_tool_call_count: int = 0
    fast_path_used: bool = False
    fast_path_reason: str | None = None
    light_path_used: bool = False
    light_path_reason: str | None = None


class ErrorDetail(CamelModel):
    code: str
    message: str


class AgentPlanResponse(CamelModel):
    request_id: str
    session_id: str
    patient_id: str
    agent_state: AgentStateStatus
    task_type: TaskType
    intent: Intent
    intent_confidence: float
    problem_definition: str
    response_text: str
    action_plan: list[ActionPlanItem]
    payload: PayloadEnvelope
    loop_meta: LoopMeta
    error: ErrorDetail | None


def response_from_state(state: dict[str, Any]) -> AgentPlanResponse:
    payload = {
        **empty_payload(),
        "robot_task_payload": state.get("robot_task_payload"),
        "request_record_payload": state.get("request_record_payload"),
        "staff_payload": state.get("staff_payload"),
        "nurse_call_payload": state.get("nurse_call_payload"),
        "system_control_payload": state.get("system_control_payload"),
    }
    error = None
    if state.get("error_code"):
        error = {
            "code": state["error_code"],
            "message": state.get("error_message") or state["error_code"],
        }

    return AgentPlanResponse.model_validate(
        {
            "request_id": state["request_id"],
            "session_id": state["session_id"],
            "patient_id": state["patient_id"],
            "agent_state": state.get("agent_state", AgentStateStatus.SUCCESS),
            "task_type": state.get("task_type", TaskType.FALLBACK),
            "intent": state.get("intent", Intent.UNKNOWN),
            "intent_confidence": state.get("intent_confidence", 0.0),
            "problem_definition": state.get("problem_definition", ""),
            "response_text": state.get("response_text") or "",
            "action_plan": state.get("action_plan") or [],
            "payload": payload,
            "loop_meta": {
                "loop_count": state.get("loop_count", 0),
                "used_tools": state.get("used_tools", []),
                "final_reason": _final_reason_from_state(state),
                "elapsed_ms": state.get("elapsed_ms", 0),
                "latency": state.get("latency", {}),
                "llm_call_count": state.get("llm_call_count", 0),
                "runtime_tool_call_count": state.get("runtime_tool_call_count", 0),
                "fast_path_used": state.get("fast_path_used", False),
                "fast_path_reason": state.get("fast_path_reason"),
                "light_path_used": state.get("light_path_used", False),
                "light_path_reason": state.get("light_path_reason"),
            },
            "error": error,
        }
    )


def _final_reason_from_state(state: dict[str, Any]) -> FinalReason:
    if state.get("final_reason"):
        return FinalReason(state["final_reason"])
    if state.get("loop_count", 0) >= 3 and state.get("agent_state") == AgentStateStatus.FALLBACK:
        return FinalReason.LOOP_LIMIT

    agent_state = state.get("agent_state", AgentStateStatus.SUCCESS)
    if agent_state == AgentStateStatus.POLICY_BLOCKED.value:
        return FinalReason.POLICY_BLOCKED
    if agent_state == AgentStateStatus.FALLBACK.value:
        return FinalReason.FALLBACK
    if agent_state == AgentStateStatus.ERROR.value:
        return FinalReason.ERROR
    if agent_state == AgentStateStatus.PARTIAL_SUCCESS.value:
        return FinalReason.PARTIAL_SUCCESS
    return FinalReason.SUCCESS
