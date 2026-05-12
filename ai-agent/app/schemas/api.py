from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import AliasChoices, Field, model_validator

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
    tablet_id: str | None = None
    patient_id: Identifier
    input_type: Channel = Channel.VOICE
    utterance: str | None = None
    text: str | None = None
    quick_action_code: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "quickActionCode",
            "quickButtonCode",
            "quick_action_code",
            "quick_button_code",
        ),
    )
    has_active_mission: bool | None = None
    has_active_nurse_call: bool | None = None
    active_mission_summary: dict[str, Any] | None = None
    conversation_history: list[dict[str, Any]] = Field(default_factory=list)
    context_window_size: int = Field(default=5, ge=0)
    channel: Channel | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_input_source(self) -> AgentPlanRequest:
        if not self.utterance and self.text:
            self.utterance = self.text
        if not self.tablet_id:
            device_id = self.metadata.get("deviceId") or self.metadata.get("tabletId")
            self.tablet_id = str(device_id or "UNKNOWN_TABLET")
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
    loop_trace: list[str] = Field(default_factory=list)
    llm_trace: list[dict[str, Any]] = Field(default_factory=list)
    latency: dict[str, Any] = Field(default_factory=dict)
    llm_call_count: int = 0
    runtime_tool_call_count: int = 0
    fast_path_used: bool = False
    fast_path_reason: str | None = None
    light_path_used: bool = False
    light_path_reason: str | None = None
    reference_resolution_mode: str | None = None
    response_model_used: str | None = None
    response_generation_mode: str | None = None
    response_model_elapsed_ms: int = 0
    response_timeout_fallback_used: bool = False
    response_fallback_reason: str | None = None
    info_polish_used: bool = False
    info_polish_discarded: bool = False
    info_polish_discard_reason: str | None = None
    fallback_to_draft_used: bool = False
    detected_intent: str | None = None
    target_object_validation: str | None = None
    policy_decision: str | None = None
    reflections: list[dict[str, Any]] = Field(default_factory=list)
    search_plan: dict[str, Any] | None = None
    search_debug: list[dict[str, Any]] = Field(default_factory=list)
    search_attempt_count: int = 0
    search_validation: dict[str, Any] | None = None
    info_fallback_reason: str | None = None


class ErrorDetail(CamelModel):
    code: str
    message: str


class AgentHealthData(CamelModel):
    agent_status: str
    ready: bool
    version: str
    model_status: str
    tool_client_status: str
    schema_status: str
    checked_at: datetime


class AgentHealthResponse(CamelModel):
    success: bool
    data: AgentHealthData
    error: ErrorDetail | None = None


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

    is_info_request = state.get("intent") == Intent.INFO_REQUEST.value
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
                "loop_trace": state.get("loop_trace", []),
                "llm_trace": state.get("llm_trace", []),
                "latency": state.get("latency", {}),
                "llm_call_count": state.get("llm_call_count", 0),
                "runtime_tool_call_count": state.get("runtime_tool_call_count", 0),
                "fast_path_used": bool(state.get("fast_path_used", False)),
                "fast_path_reason": state.get("fast_path_reason"),
                "light_path_used": bool(state.get("light_path_used", False)),
                "light_path_reason": state.get("light_path_reason"),
                "reference_resolution_mode": state.get("reference_resolution_mode"),
                "response_model_used": state.get("response_model_used"),
                "response_generation_mode": state.get("response_generation_mode"),
                "response_model_elapsed_ms": state.get("response_model_elapsed_ms", 0),
                "response_timeout_fallback_used": state.get(
                    "response_timeout_fallback_used", False
                ),
                "response_fallback_reason": state.get("response_fallback_reason"),
                "info_polish_used": bool(state.get("info_polish_used", False)),
                "info_polish_discarded": bool(
                    state.get("info_polish_discarded", False)
                ),
                "info_polish_discard_reason": state.get("info_polish_discard_reason"),
                "fallback_to_draft_used": bool(
                    state.get("fallback_to_draft_used", False)
                ),
                "detected_intent": state.get("detected_intent"),
                "target_object_validation": None
                if is_info_request
                else state.get("target_object_validation"),
                "policy_decision": None if is_info_request else _policy_decision(state),
                "reflections": state.get("reflections", []),
                "search_plan": state.get("search_plan"),
                "search_debug": state.get("search_debug", []),
                "search_attempt_count": state.get("search_attempt_count", 0),
                "search_validation": state.get("search_validation"),
                "info_fallback_reason": state.get("info_fallback_reason"),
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
    urgency = state.get("urgency")
    if isinstance(urgency, str) and urgency:
        return urgency
    if state.get("intent") == Intent.EMERGENCY_STOP.value:
        return "EMERGENCY"
    if state.get("intent") in {Intent.CALL_NURSE.value, Intent.SAVE_STAFF_MESSAGE.value}:
        return "HIGH"
    urgency = state.get("entities", {}).get("urgency")
    return urgency if isinstance(urgency, str) and urgency else "NORMAL"


def _replace_active_robot_mission(state: dict[str, Any]) -> bool:
    if "replace_active_robot_mission" in state:
        return bool(state.get("replace_active_robot_mission"))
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


def _policy_decision(state: dict[str, Any]) -> str | None:
    if state.get("intent") == Intent.INFO_REQUEST.value:
        return None
    validation = state.get("target_object_validation")
    object_policy = state.get("object_policy")
    if isinstance(object_policy, dict):
        data = object_policy.get("data") if isinstance(object_policy.get("data"), dict) else {}
        matched = data.get("matchedObject") or object_policy.get("matchedObject")
        if isinstance(matched, dict):
            policy = matched.get("policy")
            if isinstance(policy, str) and policy:
                return "BLOCKED" if policy == "DANGEROUS" else policy
    if validation == "DANGEROUS":
        return "BLOCKED"
    if isinstance(validation, str):
        return validation
    return None


def _final_reason_from_state(state: dict[str, Any]) -> FinalReason:
    if state.get("final_reason"):
        return FinalReason(state["final_reason"])
    error_code = state.get("error_code")
    if error_code in {
        FinalReason.LOW_INTENT_CONFIDENCE.value,
        FinalReason.UNKNOWN_INTENT.value,
        FinalReason.PAYLOAD_BUILD_FAILED.value,
        FinalReason.OBJECT_NOT_REGISTERED.value,
        FinalReason.OBJECT_POLICY_BLOCKED.value,
        FinalReason.OBJECT_POLICY_LOOKUP_FAILED.value,
        FinalReason.OBJECT_POLICY_INVALID_RESPONSE.value,
        FinalReason.TOOL_TIMEOUT.value,
        FinalReason.TOOL_UNAVAILABLE.value,
    }:
        return FinalReason(error_code)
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
