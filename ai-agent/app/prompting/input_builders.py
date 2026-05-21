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
ROUTER_CONTEXT_SUMMARY_MAX_CHARS = 420
FINAL_ANSWER_CONTEXT_SUMMARY_MAX_CHARS = 520
FINAL_ANSWER_SEARCH_SUMMARY_MAX_CHARS = 320
FINAL_ANSWER_RESPONSE_DRAFT_MAX_CHARS = 280
FINAL_ANSWER_UTTERANCE_MAX_CHARS = 420
FINAL_ANSWER_CONTEXT_LIMIT = 4
FINAL_ANSWER_CONTEXT_ITEM_TEXT_MAX_CHARS = 120
FINAL_ANSWER_RESPONSE_GOAL_MAX_CHARS = 240
FINAL_ANSWER_ACTION_SUMMARY_MAX_CHARS = 220
FINAL_ANSWER_CONTEXT_ITEMS_LIMIT = 4
REFERENCE_CONTEXT_ITEMS_LIMIT = 5
METADATA_ITEM_MAX_CHARS = 120
ROUTER_UTTERANCE_MAX_CHARS = 420
REFERENCE_UTTERANCE_MAX_CHARS = 320
ROUTER_NORMALIZED_TEXT_MAX_CHARS = 220
ENTITY_TEXT_MAX_CHARS = 140
FINAL_ANSWER_EXECUTION_BOUNDARY = (
    "Agent는 환자 요청을 이해하고 actionPlan/payload를 준비한다. "
    "DB 저장, 간호사 호출, Control PC 호출, 로봇 실행은 Spring이 수행한다."
)
FINAL_ANSWER_SAFETY_CONSTRAINTS = [
    "실행 완료를 단정하지 말 것",
    "Agent가 직접 DB 저장, 간호사 호출, Control PC 호출, 로봇 실행을 완료했다고 말하지 말 것",
    "로봇이 이미 움직였거나 물품을 가져왔다고 말하지 말 것",
    "저장 완료, 호출 완료, 전달 완료 같은 완료 표현을 쓰지 말 것",
    "의료 판단, 진단, 처치, 치료 조언을 하지 말 것",
]


def build_router_input(state: dict[str, Any]) -> RouterInput:
    context_summary = state.get("context_summary") or summarize_context(state)
    if context_summary:
        context_summary = truncate_text(context_summary, max_chars=ROUTER_CONTEXT_SUMMARY_MAX_CHARS)
    return RouterInput(
        utterance=truncate_text(state.get("utterance", ""), max_chars=ROUTER_UTTERANCE_MAX_CHARS),
        normalized_text=truncate_text(state.get("normalized_text", ""), max_chars=ROUTER_NORMALIZED_TEXT_MAX_CHARS),
        input_type=str(state.get("input_type", "")),
        quick_action_code=state.get("quick_action_code"),
        metadata=_minimal_metadata(state.get("metadata")),
        context_summary=context_summary,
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
        for item in take_recent(state.get("recent_context", []), limit=REFERENCE_CONTEXT_ITEMS_LIMIT)
        if isinstance(item, dict)
    ]
    return ReferenceResolutionInput(
        utterance=truncate_text(state.get("utterance", ""), max_chars=REFERENCE_UTTERANCE_MAX_CHARS),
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
        response_draft=truncate_text(state.get("response_text"), max_chars=220) or None,
        success_criteria=_success_criteria(state),
        loop_count=int(state.get("loop_count", 0) or 0),
        max_loop_count=max_loop_count,
    )


def build_final_answer_input(state: dict[str, Any]) -> FinalAnswerInput:
    entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
    recent_context = _recent_context_for_final_answer(state)
    last_user_utterance = _last_context_utterance(recent_context, role="user")
    last_assistant_utterance = _last_context_utterance(recent_context, role="assistant")
    return FinalAnswerInput(
        utterance=truncate_text(state.get("utterance", ""), max_chars=FINAL_ANSWER_UTTERANCE_MAX_CHARS),
        task_type=state.get("task_type", TaskType.FALLBACK.value),
        intent=state.get("intent", Intent.UNKNOWN.value),
        agent_state=state.get("agent_state", "SUCCESS"),
        problem_definition=truncate_text(state.get("problem_definition"), max_chars=220),
        context_summary=truncate_text(
            state.get("context_summary") or summarize_context(state),
            max_chars=FINAL_ANSWER_CONTEXT_SUMMARY_MAX_CHARS,
        ),
        recent_context=recent_context,
        last_user_utterance=last_user_utterance,
        last_assistant_utterance=last_assistant_utterance,
        dialogue_act=truncate_text(state.get("dialogue_act"), max_chars=80) or None,
        user_goal=truncate_text(state.get("user_goal"), max_chars=ENTITY_TEXT_MAX_CHARS) or None,
        response_strategy=_response_strategy(state),
        search_decision=_search_decision_summary(state),
        target_object=_entity_text(entities, "target_object"),
        staff_message=_entity_text(entities, "staff_message")
        or _entity_text(entities, "message"),
        call_reason=_entity_text(entities, "call_reason"),
        system_command=_entity_text(entities, "system_command"),
        search_summary=truncate_text(
            state.get("search_summary"),
            max_chars=FINAL_ANSWER_SEARCH_SUMMARY_MAX_CHARS,
        ),
        action_summary=_action_summary_text(state),
        action_plan_summary=summarize_action_plan(state),
        payload_summary=_payload_summary(state),
        draft_response_text=truncate_text(
            _draft_response_text(state),
            max_chars=FINAL_ANSWER_RESPONSE_DRAFT_MAX_CHARS,
        ),
        response_goal=truncate_text(_response_goal(state), max_chars=FINAL_ANSWER_RESPONSE_GOAL_MAX_CHARS),
        execution_boundary=FINAL_ANSWER_EXECUTION_BOUNDARY,
        safety_constraints=FINAL_ANSWER_SAFETY_CONSTRAINTS,
        error_code=state.get("error_code"),
        urgency=state.get("urgency", "NORMAL"),
        long_term_memories=_format_long_term_memories(state.get("long_term_memories", [])),
    )


def summarize_context(state: dict[str, Any]) -> str | None:
    recent = []
    for item in take_recent(state.get("recent_context", []), limit=FINAL_ANSWER_CONTEXT_ITEMS_LIMIT):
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
    context = "; ".join(pieces) if pieces else None
    return truncate_text(context, max_chars=ROUTER_CONTEXT_SUMMARY_MAX_CHARS) if context else None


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
    summary = " ".join(snippets) if snippets else None
    return truncate_text(summary, max_chars=220) if summary else None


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
    return {
        key: truncate_text(metadata.get(key), max_chars=METADATA_ITEM_MAX_CHARS)
        for key in allowed
        if metadata.get(key) is not None
    }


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
    return {
        key: truncate_text(active_mission.get(key), max_chars=120)
        for key in keys
        if key in active_mission
    }


def _nurse_call_summary(active_nurse_call: Any) -> dict[str, Any] | None:
    if not isinstance(active_nurse_call, dict) or not active_nurse_call:
        return None
    keys = ["hasActiveNurseCall", "nurseCallId", "nurseCallStatus", "priority"]
    return {
        key: truncate_text(active_nurse_call.get(key), max_chars=120)
        for key in keys
        if key in active_nurse_call
    }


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
        "info_kind",
        "call_reason",
        "system_command",
        "urgency",
    }
    return {
        key: truncate_text(value, max_chars=ENTITY_TEXT_MAX_CHARS)
        for key, value in entities.items()
        if key in allowed
    }


def _success_criteria(state: dict[str, Any]) -> list[str]:
    intent = state.get("intent")
    if intent == Intent.DELIVER_OBJECT.value:
        return [
            "Object policy is ALLOWED.",
            "requestRecordPayload and robotTaskPayload are present.",
            "robotTaskPayload.handoverTargetLocation is present.",
            "actionPlan contains SAVE_REQUEST_MISSION and INVOKE_CONTROL_PC only.",
            "response does not claim robot execution completed.",
        ]
    if intent == Intent.RETURN_HOME.value:
        return [
            "requestRecordPayload and robotTaskPayload are present.",
            "actionPlan contains SAVE_REQUEST_MISSION and INVOKE_CONTROL_PC only.",
            "robotTaskPayload does not include missionId.",
            "response does not claim robot execution completed.",
        ]
    if intent == Intent.EMERGENCY_STOP.value:
        return [
            "systemControlPayload is present.",
            "systemControlPayload controlType is EMERGENCY_STOP and urgency is EMERGENCY.",
            "actionPlan contains INVOKE_CONTROL_PC only.",
            "systemControlPayload does not include missionId.",
        ]
    if intent == Intent.CALL_NURSE.value:
        return [
            "nurseCallPayload is present.",
            "actionPlan contains SAVE_REQUEST_MISSION and TRIGGER_NURSE_CALL in order.",
            "response says the request will be passed along, not completed.",
        ]
    if intent == Intent.SAVE_STAFF_MESSAGE.value:
        return [
            "staffPayload is present.",
            "actionPlan contains SAVE_REQUEST_MISSION and SAVE_STAFF_MESSAGE in order.",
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
    return (
        truncate_text(", ".join(action_types), max_chars=FINAL_ANSWER_ACTION_SUMMARY_MAX_CHARS)
        if action_types
        else None
    )


def _payload_summary(state: dict[str, Any]) -> dict[str, Any]:
    payloads = summarize_payload_validation(state)
    entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
    summary: dict[str, Any] = {
        "populatedPayloads": payloads["populatedPayloads"],
        "errorCode": payloads["errorCode"],
    }
    target_object = _entity_text(entities, "target_object")
    if target_object:
        summary["targetObject"] = target_object
    if state.get("target_object_validation"):
        summary["targetObjectValidation"] = state.get("target_object_validation")
    if state.get("replace_active_robot_mission"):
        summary["replaceActiveRobotMission"] = True
    summary["actionPlanSize"] = len(state.get("action_plan", []) or [])
    return summary


def _recent_context_for_final_answer(state: dict[str, Any]) -> list[dict[str, Any]]:
    if not _should_include_recent_context_in_final_answer(state):
        return []
    recent_context: list[dict[str, Any]] = []
    for item in take_recent(state.get("recent_context", []), limit=FINAL_ANSWER_CONTEXT_LIMIT):
        if not isinstance(item, dict):
            continue
        text = truncate_text(item.get("text"), max_chars=FINAL_ANSWER_CONTEXT_ITEM_TEXT_MAX_CHARS)
        if not text:
            continue
        role = item.get("role")
        if role not in {"user", "assistant"}:
            continue
        recent_context.append({"role": str(role), "text": text})
    return recent_context


def _should_include_recent_context_in_final_answer(state: dict[str, Any]) -> bool:
    dialogue_act = state.get("dialogue_act")
    if dialogue_act in {"CONVERSATION_REPAIR", "TOPIC_SUGGESTION_REQUEST"}:
        return True
    search_decision = state.get("search_decision")
    if isinstance(search_decision, dict) and search_decision.get("needs_recent_context"):
        return True
    return bool(state.get("context_required"))


def _last_context_utterance(recent_context: list[dict[str, Any]], *, role: str) -> str | None:
    for item in reversed(recent_context):
        if str(item.get("role") or "") != role:
            continue
        text = truncate_text(item.get("text"), max_chars=120)
        if text:
            return text
    return None


def _response_strategy(state: dict[str, Any]) -> list[str]:
    strategy = state.get("response_strategy")
    if not isinstance(strategy, list):
        return []
    normalized: list[str] = []
    for item in strategy:
        text = truncate_text(item, max_chars=120)
        if text:
            normalized.append(text)
    return normalized


def _search_decision_summary(state: dict[str, Any]) -> dict[str, Any] | None:
    decision = state.get("search_decision")
    if not isinstance(decision, dict):
        return None
    summary: dict[str, Any] = {}
    if "should_search" in decision:
        summary["shouldSearch"] = bool(decision.get("should_search"))
    if "needs_recent_context" in decision:
        summary["needsRecentContext"] = bool(decision.get("needs_recent_context"))
    reason = truncate_text(decision.get("reason"), max_chars=160)
    if reason:
        summary["reason"] = reason
    return summary or None


def _draft_response_text(state: dict[str, Any]) -> str:
    intent = state.get("intent")
    if intent == Intent.DELIVER_OBJECT.value:
        target_object = _entity_text(state.get("entities"), "target_object") or "요청한 물품"
        return f"{target_object} 요청을 이해했고 처리 준비를 안내한다."
    if intent == Intent.SAVE_STAFF_MESSAGE.value:
        return "환자가 말한 내용을 의료진이 확인할 수 있도록 정리하겠다고 안내한다."
    if intent == Intent.CALL_NURSE.value:
        return "간호사 호출 요청을 전달하겠다고 짧게 안내한다."
    if intent == Intent.EMERGENCY_STOP.value:
        return "멈춤 요청을 즉시 전달하겠다고 안내한다."
    if intent == Intent.RETURN_HOME.value:
        return "로봇 복귀 요청을 전달하겠다고 안내한다."
    if intent == Intent.INFO_REQUEST.value:
        return "검색 또는 확인된 정보만 짧게 답한다."
    if intent == Intent.SMALL_TALK.value:
        return "환자의 말에 짧고 부드럽게 응답한다."
    return "요청을 이해한 범위 안에서 짧고 안전하게 안내한다."


def _response_goal(state: dict[str, Any]) -> str:
    intent = state.get("intent")
    if intent == Intent.DELIVER_OBJECT.value:
        return (
            "환자에게 대상 물품 요청을 이해했고 처리 준비를 하겠다는 점을 "
            "짧고 자연스럽게 안내한다."
        )
    if intent == Intent.SAVE_STAFF_MESSAGE.value:
        return "의료진이 확인할 수 있도록 환자의 말을 정리하겠다고 안내한다."
    if intent == Intent.CALL_NURSE.value:
        return "간호사 호출 요청을 전달하겠다고 안내하고 잠시 기다려 달라고 말한다."
    if intent == Intent.EMERGENCY_STOP.value:
        return "멈춤 요청을 바로 전달하겠다고 긴급하지만 차분하게 안내한다."
    if intent == Intent.RETURN_HOME.value:
        return "로봇팔 복귀 요청을 전달하겠다고 안내한다."
    if intent == Intent.INFO_REQUEST.value:
        return "확인된 정보만 환자에게 짧게 설명한다."
    if intent == Intent.SMALL_TALK.value:
        return "환자에게 말하듯 짧고 부드럽게 응답한다."
    return "환자 요청에 대해 짧고 안전한 안내 문장을 작성한다."


def _entity_text(entities: Any, key: str) -> str | None:
    if not isinstance(entities, dict):
        return None
    value = entities.get(key)
    if value is None:
        camel_key = "".join(
            part if index == 0 else part[:1].upper() + part[1:]
            for index, part in enumerate(key.split("_"))
        )
        value = entities.get(camel_key)
    text = truncate_text(value, max_chars=160)
    return text or None


LONG_TERM_MEMORY_CONTENT_MAX_CHARS = 120


def _format_long_term_memories(memories: list[Any]) -> list[dict[str, Any]]:
    if not memories:
        return []
    result = []
    for m in memories:
        if not isinstance(m, dict):
            continue
        content = truncate_text(
            m.get("content") or m.get("memoryContent", ""),
            max_chars=LONG_TERM_MEMORY_CONTENT_MAX_CHARS,
        )
        if not content:
            continue
        result.append({
            "category": m.get("memoryCategory") or m.get("memory_category", ""),
            "type": m.get("memoryType") or m.get("memory_type", ""),
            "content": content,
            "importance": m.get("importance", 0),
        })
    return result
