from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any, TypedDict

from app.schemas.api import AgentPlanRequest
from app.schemas.enums import AgentStateStatus, Intent, TaskType
from app.schemas.payloads import empty_payload


class AgentState(TypedDict, total=False):
    request_id: str
    session_id: str
    patient_id: str
    utterance: str
    normalized_text: str
    recent_context: list[dict[str, Any]]
    context_window_size: int
    channel: str
    metadata: dict[str, Any]
    problem_type: str
    problem_definition: str
    task_type: str
    intent: str
    intent_confidence: float
    required_outcome: str
    constraints: list[str]
    entities: dict[str, Any]
    plan: list[str]
    next_action: str
    tool_plan: list[str]
    tool_results: dict[str, Any]
    search_payload: dict[str, Any] | None
    search_results: dict[str, Any] | None
    observations: list[str]
    reflections: list[dict[str, Any]]
    loop_count: int
    continue_loop: bool
    action_plan: list[dict[str, Any]]
    robot_task_payload: dict[str, Any] | None
    request_record_payload: dict[str, Any] | None
    staff_payload: dict[str, Any] | None
    nurse_call_payload: dict[str, Any] | None
    system_control_payload: dict[str, Any] | None
    response_text: str
    agent_state: str
    error_code: str | None
    error_message: str | None
    loop_trace: list[str]
    started_at: str
    elapsed_ms: int
    final_reason: str | None
    object_policy: dict[str, Any] | None
    allowed_objects: list[dict[str, Any]]
    dangerous_objects: list[dict[str, Any]]
    object_aliases: list[str]
    target_object_validation: str | None
    object_policy_loaded: bool
    object_policy_error: str | None
    used_tools: list[str]
    latency: dict[str, Any]
    llm_call_count: int
    runtime_tool_call_count: int
    fast_path_used: bool
    fast_path_reason: str | None
    light_path_used: bool
    light_path_reason: str | None
    reference_resolution_mode: str | None
    response_model_used: str | None
    response_generation_mode: str | None
    response_model_elapsed_ms: int
    response_timeout_fallback_used: bool
    detected_intent: str | None
    context_required: bool
    _started_monotonic: float


def initial_agent_state(request: AgentPlanRequest) -> AgentState:
    payloads = empty_payload()
    return AgentState(
        request_id=request.request_id,
        session_id=request.session_id,
        patient_id=request.patient_id,
        utterance=request.utterance,
        normalized_text=" ".join(request.utterance.strip().split()),
        recent_context=[],
        context_window_size=request.context_window_size,
        channel=request.channel,
        metadata=request.metadata,
        problem_type=TaskType.FALLBACK.value,
        problem_definition="",
        task_type=TaskType.FALLBACK.value,
        intent=Intent.UNKNOWN.value,
        intent_confidence=0.0,
        required_outcome="",
        constraints=[],
        entities={},
        plan=[],
        next_action="",
        tool_plan=[],
        tool_results={},
        search_payload=None,
        search_results=None,
        observations=[],
        reflections=[],
        loop_count=0,
        continue_loop=False,
        action_plan=[],
        robot_task_payload=payloads["robot_task_payload"],
        request_record_payload=payloads["request_record_payload"],
        staff_payload=payloads["staff_payload"],
        nurse_call_payload=payloads["nurse_call_payload"],
        system_control_payload=payloads["system_control_payload"],
        response_text="",
        agent_state=AgentStateStatus.SUCCESS.value,
        error_code=None,
        error_message=None,
        loop_trace=[],
        started_at=datetime.now(UTC).isoformat(),
        elapsed_ms=0,
        final_reason=None,
        object_policy=None,
        allowed_objects=[],
        dangerous_objects=[],
        object_aliases=[],
        target_object_validation=None,
        object_policy_loaded=False,
        object_policy_error=None,
        used_tools=[],
        latency={},
        llm_call_count=0,
        runtime_tool_call_count=0,
        fast_path_used=False,
        fast_path_reason=None,
        light_path_used=False,
        light_path_reason=None,
        reference_resolution_mode=None,
        response_model_used=None,
        response_generation_mode=None,
        response_model_elapsed_ms=0,
        response_timeout_fallback_used=False,
        detected_intent=None,
        context_required=True,
        _started_monotonic=time.perf_counter(),
    )
