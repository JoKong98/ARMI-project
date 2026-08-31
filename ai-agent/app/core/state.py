from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta, timezone
from typing import Any, TypedDict

from app.schemas.api import AgentPlanRequest
from app.schemas.enums import AgentStateStatus, Intent, TaskType
from app.schemas.payloads import empty_payload

KST_TIMEZONE = timezone(timedelta(hours=9), name="KST")
KST_TIMEZONE_NAME = "Asia/Seoul"
KST_LOCALE = "ko-KR"


class AgentState(TypedDict, total=False):
    request_id: int | str
    trace_id: str | None
    session_id: int | str
    tablet_id: str
    patient_id: int | str
    input_type: str
    quick_action_code: str | None
    utterance: str
    normalized_text: str
    recent_context: list[dict[str, Any]]
    active_mission: dict[str, Any] | None
    active_nurse_call: dict[str, Any] | None
    tablet_runtime: dict[str, Any] | None
    context_summary: str | None
    context_window_size: int
    channel: str
    metadata: dict[str, Any]
    problem_type: str
    problem_definition: str
    task_type: str
    intent: str
    intent_confidence: float
    urgency: str
    required_outcome: str
    constraints: list[str]
    entities: dict[str, Any]
    required_tools: list[str]
    required_actions: list[str]
    requires_spring_action: bool
    requires_confirmation: bool
    confirmation_question: str | None
    replace_active_robot_mission: bool
    plan: list[str]
    next_action: str
    tool_plan: list[str]
    tool_results: dict[str, Any]
    search_plan: dict[str, Any] | None
    search_payload: dict[str, Any] | None
    search_results: dict[str, Any] | None
    search_summary: str | None
    search_attempt_count: int
    search_debug: list[dict[str, Any]]
    rewritten_search_query: str | None
    search_queries_tried: list[str]
    search_validation: dict[str, Any] | None
    info_fallback_reason: str | None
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
    llm_trace: list[dict[str, Any]]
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
    pre_policy_guard_applied: bool
    pre_policy_guard_reason: str | None
    route_override_applied: bool
    route_override_reason: str | None
    task_intent_pair_repaired: bool
    task_intent_pair_error: str | None
    payload_validation_summary: dict[str, Any]
    action_plan_summary: dict[str, Any]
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
    response_fallback_reason: str | None
    info_polish_used: bool
    info_polish_discarded: bool
    info_polish_discard_reason: str | None
    fallback_to_draft_used: bool
    final_answer_input: dict[str, Any] | None
    final_answer_prompt: str | None
    final_answer_raw_output: str | None
    post_processed_response_text: str | None
    detected_intent: str | None
    dialogue_act: str | None
    user_goal: str | None
    response_strategy: list[str]
    search_decision: dict[str, Any] | None
    long_term_memories: list[dict[str, Any]]
    context_required: bool
    classification_gate_completed: bool
    slot_fill_completed: bool
    planning_required: bool
    candidate_next_actions: list[str]
    llm_action_selection_required: bool
    progress_state: str | None
    interim_response_text: str | None
    _started_monotonic: float


def initial_agent_state(request: AgentPlanRequest) -> AgentState:
    payloads = empty_payload()
    utterance = request.utterance or request.quick_action_code or ""
    recent_context = _recent_context_from_request(request.conversation_history)
    active_mission = _active_mission_from_request(request)
    active_nurse_call = _active_nurse_call_from_request(request)
    metadata = _metadata_with_kst_defaults(request.metadata)
    return AgentState(
        request_id=request.request_id,
        trace_id=request.trace_id,
        session_id=request.session_id,
        tablet_id=request.tablet_id,
        patient_id=request.patient_id,
        input_type=request.input_type,
        quick_action_code=request.quick_action_code,
        utterance=utterance,
        normalized_text=" ".join(utterance.strip().split()),
        recent_context=recent_context,
        active_mission=active_mission,
        active_nurse_call=active_nurse_call,
        tablet_runtime=None,
        context_summary=None,
        context_window_size=request.context_window_size,
        channel=request.channel or request.input_type,
        metadata=metadata,
        problem_type=TaskType.FALLBACK.value,
        problem_definition="",
        task_type=TaskType.FALLBACK.value,
        intent=Intent.UNKNOWN.value,
        intent_confidence=0.0,
        urgency="NORMAL",
        required_outcome="",
        constraints=[],
        entities={},
        required_tools=[],
        required_actions=[],
        requires_spring_action=False,
        requires_confirmation=False,
        confirmation_question=None,
        replace_active_robot_mission=False,
        plan=[],
        next_action="",
        tool_plan=[],
        tool_results={},
        search_plan=None,
        search_payload=None,
        search_results=None,
        search_summary=None,
        search_attempt_count=0,
        search_debug=[],
        rewritten_search_query=None,
        search_queries_tried=[],
        search_validation=None,
        info_fallback_reason=None,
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
        llm_trace=[],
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
        pre_policy_guard_applied=False,
        pre_policy_guard_reason=None,
        route_override_applied=False,
        route_override_reason=None,
        task_intent_pair_repaired=False,
        task_intent_pair_error=None,
        payload_validation_summary={},
        action_plan_summary={},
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
        response_fallback_reason=None,
        info_polish_used=False,
        info_polish_discarded=False,
        info_polish_discard_reason=None,
        fallback_to_draft_used=False,
        final_answer_input=None,
        final_answer_prompt=None,
        final_answer_raw_output=None,
        post_processed_response_text=None,
        detected_intent=None,
        dialogue_act=None,
        user_goal=None,
        response_strategy=[],
        search_decision=None,
        long_term_memories=[],
        context_required=True,
        classification_gate_completed=False,
        slot_fill_completed=False,
        planning_required=False,
        candidate_next_actions=[],
        llm_action_selection_required=False,
        progress_state=None,
        interim_response_text=None,
        _started_monotonic=time.perf_counter(),
    )


def _metadata_with_kst_defaults(metadata: dict[str, Any] | None) -> dict[str, Any]:
    normalized = dict(metadata) if isinstance(metadata, dict) else {}
    normalized["timeZone"] = str(
        normalized.get("timeZone") or normalized.get("timezone") or KST_TIMEZONE_NAME
    )
    normalized["locale"] = str(normalized.get("locale") or KST_LOCALE)

    timestamp_keys = ("requestedAt", "timestamp")
    for key in timestamp_keys:
        raw_value = normalized.get(key)
        if not isinstance(raw_value, str) or not raw_value.strip():
            continue
        try:
            parsed = datetime.fromisoformat(raw_value.strip().replace("Z", "+00:00"))
        except ValueError:
            continue
        normalized[key] = parsed.astimezone(KST_TIMEZONE).isoformat()

    if not normalized.get("requestedAt") and isinstance(normalized.get("timestamp"), str):
        normalized["requestedAt"] = normalized["timestamp"]
    if not normalized.get("timestamp") and isinstance(normalized.get("requestedAt"), str):
        normalized["timestamp"] = normalized["requestedAt"]
    return normalized


def _recent_context_from_request(history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for item in history:
        if not isinstance(item, dict):
            continue
        speaker = str(item.get("speaker", "")).upper()
        role = "assistant" if speaker == "AI" else "user"
        normalized.append(
            {
                "role": role,
                "text": item.get("text", ""),
                "timestamp": item.get("createdAt"),
            }
        )
    return normalized


def _active_mission_from_request(request: AgentPlanRequest) -> dict[str, Any] | None:
    if isinstance(request.active_mission_summary, dict):
        active_mission = dict(request.active_mission_summary)
        active_mission.setdefault("hasActiveMission", bool(request.has_active_mission))
        return active_mission
    if request.has_active_mission is not None:
        return {"hasActiveMission": bool(request.has_active_mission)}
    return None


def _active_nurse_call_from_request(request: AgentPlanRequest) -> dict[str, Any] | None:
    if request.has_active_nurse_call is not None:
        return {"hasActiveNurseCall": bool(request.has_active_nurse_call)}
    return None
