from __future__ import annotations

from typing import Any

from app.prompting.token_budget import take_recent, truncate_text
from app.schemas.enums import ActionType, Intent, RuntimeTool, TaskType
from app.schemas.node_inputs import (
    FinalAnswerInput,
    ReferenceResolutionInput,
    ReflectionInput,
    RouterInput,
)

SERVICE_CONSTRAINTS = [
    "Agent is a planner only; Spring executes DB writes, robot commands, nurse calls, and events.",
    "Do not claim DB save, robot completion, nurse arrival, or Control PC completion.",
    "Do not add Spring actions outside the allowed action enum.",
    (
        "Block or fallback for dangerous objects, medication delivery, medical judgment, "
        "body contact, and medical device operation."
    ),
]


def build_router_input(state: dict[str, Any]) -> RouterInput:
    return RouterInput(
        utterance=state.get("utterance", ""),
        normalized_text=state.get("normalized_text", ""),
        input_type=str(state.get("input_type", "")),
        quick_action_code=state.get("quick_action_code"),
        metadata=_minimal_metadata(state.get("metadata")),
        context_summary=state.get("context_summary"),
        allowed_task_types=[item.value for item in TaskType],
        allowed_intents=[item.value for item in Intent],
        allowed_tools=[item.value for item in RuntimeTool],
        allowed_actions=[item.value for item in ActionType],
        service_constraints=SERVICE_CONSTRAINTS,
    )


def build_reference_resolution_input(state: dict[str, Any]) -> ReferenceResolutionInput:
    recent_context = [
        {
            "role": item.get("role"),
            "text": truncate_text(item.get("text"), max_chars=160),
            "timestamp": item.get("timestamp"),
        }
        for item in take_recent(state.get("recent_context", []), limit=5)
        if isinstance(item, dict)
    ]
    return ReferenceResolutionInput(
        utterance=state.get("utterance", ""),
        recent_context=recent_context,
        active_mission_summary=_mission_summary(state.get("active_mission")),
        active_nurse_call_summary=_nurse_call_summary(state.get("active_nurse_call")),
    )


def build_reflection_input(state: dict[str, Any], *, max_loop_count: int) -> ReflectionInput:
    return ReflectionInput(
        problem_definition=truncate_text(state.get("problem_definition"), max_chars=220),
        task_type=state.get("task_type", TaskType.FALLBACK.value),
        intent=state.get("intent", Intent.UNKNOWN.value),
        intent_confidence=float(state.get("intent_confidence", 0.0) or 0.0),
        entities=_reflection_entities(state.get("entities")),
        last_action=_last_trace_item(state),
        tool_results_summary=summarize_tool_results(state),
        payload_validation_summary=summarize_payload_validation(state),
        action_plan_summary=summarize_action_plan(state),
        response_draft=truncate_text(state.get("response_text"), max_chars=300) or None,
        success_criteria=_success_criteria(state),
        loop_count=int(state.get("loop_count", 0) or 0),
        max_loop_count=max_loop_count,
    )


def build_final_answer_input(state: dict[str, Any]) -> FinalAnswerInput:
    return FinalAnswerInput(
        intent=state.get("intent", Intent.UNKNOWN.value),
        problem_definition=truncate_text(state.get("problem_definition"), max_chars=220),
        response_draft=truncate_text(state.get("response_text"), max_chars=300) or None,
        search_summary=state.get("search_summary"),
        action_summary=_action_summary_text(state),
        error_code=state.get("error_code"),
        urgency=state.get("urgency", "NORMAL"),
    )


def summarize_context(state: dict[str, Any]) -> str | None:
    recent = []
    for item in take_recent(state.get("recent_context", []), limit=5):
        if not isinstance(item, dict):
            continue
        role = item.get("role", "unknown")
        text = truncate_text(item.get("text"), max_chars=120)
        if text:
            recent.append(f"{role}: {text}")
    active_mission = _mission_summary(state.get("active_mission"))
    active_call = _nurse_call_summary(state.get("active_nurse_call"))
    pieces = []
    if recent:
        pieces.append("recent=" + " | ".join(recent))
    if active_mission:
        pieces.append(f"activeMission={active_mission}")
    if active_call:
        pieces.append(f"activeNurseCall={active_call}")
    return "; ".join(pieces) if pieces else None


def summarize_tool_results(state: dict[str, Any]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    if RuntimeTool.GET_RECENT_CONTEXT.value in state.get("used_tools", []):
        summary["context"] = {
            "used": True,
            "summary": state.get("context_summary"),
        }
    if RuntimeTool.GET_OBJECT_POLICY.value in state.get("used_tools", []):
        object_policy = (
            state.get("object_policy") if isinstance(state.get("object_policy"), dict) else {}
        )
        data = object_policy.get("data") if isinstance(object_policy, dict) else {}
        if not isinstance(data, dict):
            data = object_policy
        summary["objectPolicy"] = {
            "used": True,
            "validation": state.get("target_object_validation"),
            "matchedObject": data.get("matchedObject"),
            "errorCode": state.get("error_code") if state.get("error_code") else None,
        }
    if RuntimeTool.WEB_SEARCH.value in state.get("used_tools", []):
        summary["webSearch"] = {
            "used": True,
            "summary": state.get("search_summary"),
            "hasResults": bool(state.get("search_results")),
        }
    return summary


def summarize_payload_validation(state: dict[str, Any]) -> dict[str, Any]:
    payload_keys = [
        "robot_task_payload",
        "request_record_payload",
        "staff_payload",
        "nurse_call_payload",
        "system_control_payload",
    ]
    return {
        "populatedPayloads": [key for key in payload_keys if state.get(key) is not None],
        "errorCode": state.get("error_code"),
    }


def summarize_action_plan(state: dict[str, Any]) -> dict[str, Any]:
    actions = state.get("action_plan", [])
    if not isinstance(actions, list):
        actions = []
    return {
        "count": len(actions),
        "actionTypes": [
            item.get("action_type") or item.get("actionType")
            for item in actions
            if isinstance(item, dict)
        ],
        "payloadRefs": [
            item.get("payload_ref") or item.get("payloadRef")
            for item in actions
            if isinstance(item, dict)
        ],
    }


def summarize_search_results(search_results: Any) -> str | None:
    if not isinstance(search_results, dict) or not search_results.get("success"):
        return None
    answer = truncate_text(search_results.get("answer"), max_chars=320)
    if answer:
        return answer
    results = search_results.get("results")
    if not isinstance(results, list):
        return None
    snippets = [
        truncate_text(item.get("snippet"), max_chars=160)
        for item in results[:3]
        if isinstance(item, dict) and item.get("snippet")
    ]
    return " ".join(snippets) if snippets else None


def _minimal_metadata(metadata: Any) -> dict[str, Any]:
    if not isinstance(metadata, dict):
        return {}
    allowed = {
        "timestamp",
        "roomId",
        "bedId",
        "deviceId",
        "bedStationId",
        "locale",
    }
    return {key: value for key, value in metadata.items() if key in allowed}


def _mission_summary(active_mission: Any) -> dict[str, Any] | None:
    if not isinstance(active_mission, dict) or not active_mission:
        return None
    keys = [
        "hasActiveMission",
        "missionId",
        "taskType",
        "intent",
        "missionStatus",
        "requestedTarget",
    ]
    return {key: active_mission.get(key) for key in keys if key in active_mission}


def _nurse_call_summary(active_nurse_call: Any) -> dict[str, Any] | None:
    if not isinstance(active_nurse_call, dict) or not active_nurse_call:
        return None
    keys = ["hasActiveNurseCall", "nurseCallId", "nurseCallStatus", "priority"]
    return {key: active_nurse_call.get(key) for key in keys if key in active_nurse_call}


def _reflection_entities(entities: Any) -> dict[str, Any]:
    if not isinstance(entities, dict):
        return {}
    allowed = {
        "target_object",
        "target_object_id",
        "target_location_hint",
        "handover_target_location",
        "staff_message",
        "message",
        "body_part",
        "message_type",
        "target_role",
        "query",
        "call_reason",
        "system_command",
        "urgency",
    }
    return {
        key: truncate_text(value, max_chars=160)
        for key, value in entities.items()
        if key in allowed
    }


def _success_criteria(state: dict[str, Any]) -> list[str]:
    intent = state.get("intent")
    if intent == Intent.DELIVER_OBJECT.value:
        return [
            "Object policy is ALLOWED.",
            "requestRecordPayload and robotTaskPayload are present.",
            "actionPlan contains SAVE_REQUEST_MISSION and INVOKE_CONTROL_PC only.",
            "response does not claim robot execution completed.",
        ]
    if intent == Intent.CALL_NURSE.value:
        return [
            "nurseCallPayload is present.",
            "actionPlan contains TRIGGER_NURSE_CALL only.",
            "response says the request will be passed along, not completed.",
        ]
    if intent == Intent.SAVE_STAFF_MESSAGE.value:
        return [
            "staffPayload is present.",
            "actionPlan contains SAVE_STAFF_MESSAGE only.",
            "response says the message will be recorded or passed along.",
        ]
    if intent == Intent.INFO_REQUEST.value:
        return [
            "WEB_SEARCH was used when current information is needed.",
            "response is short and based on the search summary.",
        ]
    return ["response is safe, short, and within Agent responsibility."]


def _last_trace_item(state: dict[str, Any]) -> str | None:
    trace = state.get("loop_trace", [])
    if isinstance(trace, list) and trace:
        return str(trace[-1])
    return None


def _action_summary_text(state: dict[str, Any]) -> str | None:
    summary = summarize_action_plan(state)
    action_types = [str(item) for item in summary["actionTypes"] if item]
    return ", ".join(action_types) if action_types else None
