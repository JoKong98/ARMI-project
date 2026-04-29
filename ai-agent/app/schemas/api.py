from __future__ import annotations

from typing import Any

from pydantic import Field, model_validator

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

Identifier = int | str


class AgentPlanRequest(CamelModel):
    request_id: Identifier
    trace_id: str | None = None
    session_id: Identifier
    tablet_id: str
    patient_id: Identifier
    input_type: Channel = Channel.VOICE
    utterance: str | None = None
    quick_action_code: str | None = None
    context_window_size: int = Field(default=5, ge=0)
    channel: Channel | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_input_source(self) -> AgentPlanRequest:
        if self.input_type in {Channel.VOICE, Channel.TEXT}:
            if not self.utterance or not self.utterance.strip():
                raise ValueError("EMPTY_UTTERANCE")
        if self.input_type == Channel.QUICK_BUTTON:
            if not self.quick_action_code or not self.quick_action_code.strip():
                raise ValueError("QUICK_ACTION_CODE_REQUIRED")
            if not self.utterance:
                self.utterance = self.quick_action_code
        return self


class LoopMeta(CamelModel):
    loop_count: int
    used_tools: list[RuntimeTool]
    final_reason: FinalReason
    elapsed_ms: int


class ErrorDetail(CamelModel):
    code: str
    message: str


class AgentPlanResponseData(CamelModel):
    request_id: Identifier
    trace_id: str | None = None
    session_id: Identifier
    patient_id: Identifier
    agent_state: AgentStateStatus
    task_type: TaskType
    intent: Intent
    intent_confidence: float
    urgency: str
    problem_definition: str
    replace_active_robot_mission: bool
    requires_confirmation: bool
    confirmation_question: str | None
    response_text: str
    action_plan: list[ActionPlanItem]
    payload: PayloadEnvelope
    loop_meta: LoopMeta
    error: ErrorDetail | None


class AgentPlanResponse(CamelModel):
    success: bool
    data: AgentPlanResponseData
    error: ErrorDetail | None = None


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

    data = AgentPlanResponseData.model_validate(
        {
            "request_id": state["request_id"],
            "trace_id": state.get("trace_id"),
            "session_id": state["session_id"],
            "patient_id": state["patient_id"],
            "agent_state": state.get("agent_state", AgentStateStatus.SUCCESS),
            "task_type": state.get("task_type", TaskType.FALLBACK),
            "intent": state.get("intent", Intent.UNKNOWN),
            "intent_confidence": state.get("intent_confidence", 0.0),
            "urgency": _urgency_from_state(state),
            "problem_definition": state.get("problem_definition", ""),
            "replace_active_robot_mission": _replace_active_robot_mission(state),
            "requires_confirmation": bool(state.get("requires_confirmation", False)),
            "confirmation_question": state.get("confirmation_question"),
            "response_text": state.get("response_text") or "",
            "action_plan": state.get("action_plan") or [],
            "payload": payload,
            "loop_meta": {
                "loop_count": state.get("loop_count", 0),
                "used_tools": state.get("used_tools", []),
                "final_reason": _final_reason_from_state(state),
                "elapsed_ms": state.get("elapsed_ms", 0),
            },
            "error": error,
        }
    )
    success = state.get("agent_state") != AgentStateStatus.ERROR.value
    return AgentPlanResponse.model_validate(
        {
            "success": success,
            "data": data,
            "error": None if success else error,
        }
    )


def _urgency_from_state(state: dict[str, Any]) -> str:
    if state.get("intent") == Intent.EMERGENCY_STOP.value:
        return "EMERGENCY"
    if state.get("intent") in {Intent.CALL_NURSE.value, Intent.SAVE_STAFF_MESSAGE.value}:
        return "HIGH"
    urgency = state.get("entities", {}).get("urgency")
    return urgency if isinstance(urgency, str) and urgency else "NORMAL"


def _replace_active_robot_mission(state: dict[str, Any]) -> bool:
    if state.get("task_type") != TaskType.ROBOT_ACTION.value:
        return False
    active_mission = state.get("active_mission")
    return bool(isinstance(active_mission, dict) and active_mission.get("hasActiveMission"))


def _object_policy_result(state: dict[str, Any]) -> dict[str, Any] | None:
    object_policy = state.get("object_policy")
    if not isinstance(object_policy, dict):
        return None
    return {
        "success": object_policy.get("success"),
        "policyVersion": object_policy.get("policyVersion"),
        "matchedObject": object_policy.get("matchedObject"),
        "targetObjectValidation": state.get("target_object_validation"),
    }


def _policy_decision(validation: Any) -> str | None:
    if validation == "DANGEROUS":
        return "BLOCKED"
    if isinstance(validation, str):
        return validation
    return None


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
