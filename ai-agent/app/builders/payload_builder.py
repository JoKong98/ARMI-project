from __future__ import annotations

from typing import Any

from app.robot_objects import canonical_robot_object_name
from app.schemas.enums import AgentStateStatus, Intent, TaskType
from app.schemas.payloads import (
    ALLOWED_HANDOVER_TARGET_LOCATIONS,
    DEFAULT_HANDOVER_TARGET_LOCATION,
    empty_payload,
)
from app.validators.object_policy_validator import get_matched_object
from app.validators.task_intent_validator import guard_task_intent_pair


ALLOWED_URGENCY_VALUES = frozenset({"NORMAL", "HIGH", "EMERGENCY"})


def build_payloads(state: dict[str, Any]) -> dict[str, Any | None]:
    if state.get("agent_state") in {
        AgentStateStatus.FALLBACK.value,
        AgentStateStatus.POLICY_BLOCKED.value,
        AgentStateStatus.ERROR.value,
    }:
        return empty_payload()

    pair_guard = guard_task_intent_pair(state.get("task_type"), state.get("intent"))
    if pair_guard.fallback_required:
        return empty_payload()
    if pair_guard.repaired:
        state = {**state, "task_type": pair_guard.task_type, "intent": pair_guard.intent}

    intent = state.get("intent")
    if intent == Intent.DELIVER_OBJECT.value:
        return _with_delivery_payloads(state)
    if intent == Intent.RETURN_HOME.value:
        return _with_return_home_payload(state)
    if intent == Intent.EMERGENCY_STOP.value:
        return _with_system_control_payload(state)
    if intent == Intent.SAVE_STAFF_MESSAGE.value:
        return _with_staff_payload(state)
    if intent == Intent.CALL_NURSE.value:
        return _with_nurse_call_payload(state)
    return empty_payload()


def _base_payload(state: dict[str, Any]) -> dict[str, Any]:
    return {
        "request_id": state["request_id"],
        "session_id": state["session_id"],
        "patient_id": state["patient_id"],
    }


def _with_delivery_payloads(state: dict[str, Any]) -> dict[str, Any | None]:
    payloads = empty_payload()
    target_object = _robot_target_object(state)
    handover_target_location = _handover_target_location(state)
    payloads["robot_task_payload"] = {
        **_base_payload(state),
        "task_type": TaskType.ROBOT_ACTION.value,
        "intent": Intent.DELIVER_OBJECT.value,
        "target_object": target_object,
        "target_location_hint": None,
        "handover_target_location": handover_target_location,
        "urgency": _urgency(state),
        "metadata": state.get("metadata", {}),
    }
    payloads["request_record_payload"] = _request_record_payload(
        state,
        intent=Intent.DELIVER_OBJECT.value,
        mission_type=Intent.DELIVER_OBJECT.value,
        normalized_target_object=target_object,
    )
    return payloads


def _robot_target_object(state: dict[str, Any]) -> str | None:
    object_policy = state.get("object_policy")
    matched_object = get_matched_object(object_policy) if isinstance(object_policy, dict) else None
    if isinstance(matched_object, dict):
        for key in ("robotObjectName", "robot_object_name", "canonicalName", "canonical_name"):
            canonical = canonical_robot_object_name(matched_object.get(key))
            if canonical:
                return canonical
        canonical = canonical_robot_object_name(matched_object.get("displayName"))
        if canonical:
            return canonical

    entities = state.get("entities", {}) if isinstance(state.get("entities"), dict) else {}
    raw_target = entities.get("target_object") or entities.get("targetObject")
    return canonical_robot_object_name(raw_target) or raw_target


def _with_return_home_payload(state: dict[str, Any]) -> dict[str, Any | None]:
    payloads = empty_payload()
    payloads["robot_task_payload"] = {
        **_base_payload(state),
        "task_type": TaskType.ROBOT_ACTION.value,
        "intent": Intent.RETURN_HOME.value,
        "target_object": None,
        "target_location_hint": None,
        "handover_target_location": None,
        "urgency": _urgency(state),
        "metadata": state.get("metadata", {}),
    }
    payloads["request_record_payload"] = _request_record_payload(
        state,
        intent=Intent.RETURN_HOME.value,
        mission_type=Intent.RETURN_HOME.value,
        normalized_target_object=None,
    )
    return payloads


def _with_system_control_payload(state: dict[str, Any]) -> dict[str, Any | None]:
    payloads = empty_payload()
    payloads["system_control_payload"] = {
        **_base_payload(state),
        "task_type": TaskType.SYSTEM_CONTROL.value,
        "intent": Intent.EMERGENCY_STOP.value,
        "control_type": "EMERGENCY_STOP",
        "reason": "환자가 로봇 동작의 긴급 정지를 요청함",
        "urgency": "EMERGENCY",
        "original_utterance": state["utterance"],
        "metadata": state.get("metadata", {}),
    }
    return payloads


def _with_staff_payload(state: dict[str, Any]) -> dict[str, Any | None]:
    payloads = empty_payload()
    entities = state.get("entities", {}) if isinstance(state.get("entities"), dict) else {}
    message = entities.get("message", state["utterance"])
    message_type = entities.get("message_type") or _classify_staff_message(message)
    target_role = entities.get("target_role") or entities.get("targetRole") or "NURSE"
    body_part = entities.get("body_part") or entities.get("bodyPart") or _extract_body_part(message)
    urgency = (
        _urgency_value(entities.get("urgency"))
        if entities.get("urgency")
        else _staff_urgency(message, message_type)
    )
    payloads["request_record_payload"] = _request_record_payload(
        state,
        intent=Intent.SAVE_STAFF_MESSAGE.value,
        mission_type=Intent.SAVE_STAFF_MESSAGE.value,
        normalized_target_object=None,
    )
    payloads["staff_payload"] = {
        **_base_payload(state),
        "task_type": TaskType.STAFF_MESSAGE.value,
        "intent": Intent.SAVE_STAFF_MESSAGE.value,
        "message_type": message_type,
        "category": _staff_category(message, message_type),
        "raw_text": state["utterance"],
        "content": _staff_content(message),
        "body_part": body_part,
        "urgency": urgency,
        "original_utterance": state["utterance"],
        "target_role": target_role,
        "metadata": state.get("metadata", {}),
    }
    return payloads


def _with_nurse_call_payload(state: dict[str, Any]) -> dict[str, Any | None]:
    payloads = empty_payload()
    payloads["request_record_payload"] = _request_record_payload(
        state,
        intent=Intent.CALL_NURSE.value,
        mission_type=Intent.CALL_NURSE.value,
        normalized_target_object=None,
    )
    payloads["nurse_call_payload"] = {
        **_base_payload(state),
        "task_type": TaskType.NURSE_CALL.value,
        "intent": Intent.CALL_NURSE.value,
        "call_type": "NURSE_CALL",
        "reason": "환자가 간호사 호출을 요청함",
        "urgency": _urgency(state),
        "original_utterance": state["utterance"],
        "metadata": state.get("metadata", {}),
    }
    return payloads


def _request_record_payload(
    state: dict[str, Any],
    *,
    intent: str,
    mission_type: str,
    normalized_target_object: str | None,
) -> dict[str, Any]:
    return {
        **_base_payload(state),
        "task_type": state.get("task_type", TaskType.ROBOT_ACTION.value),
        "intent": intent,
        "mission_type": mission_type,
        "original_utterance": state["utterance"],
        "normalized_target_object": normalized_target_object,
        "urgency": _urgency(state),
        "metadata": state.get("metadata", {}),
    }


def _urgency(state: dict[str, Any]) -> str:
    state_urgency = state.get("urgency")
    if isinstance(state_urgency, str) and state_urgency:
        return _urgency_value(state_urgency)
    urgency = state.get("entities", {}).get("urgency")
    return _urgency_value(urgency) if isinstance(urgency, str) and urgency else "NORMAL"


def _urgency_value(value: Any) -> str:
    if not isinstance(value, str):
        return "NORMAL"
    normalized = value.strip().upper()
    return normalized if normalized in ALLOWED_URGENCY_VALUES else "NORMAL"


def _handover_target_location(state: dict[str, Any]) -> str:
    location = state.get("entities", {}).get("handover_target_location")
    if isinstance(location, str):
        normalized = location.strip()
        if normalized in ALLOWED_HANDOVER_TARGET_LOCATIONS:
            return normalized
    return DEFAULT_HANDOVER_TARGET_LOCATION


def _classify_staff_message(text: str) -> str:
    if "?" in text or any(keyword in text for keyword in ("궁금", "물어", "질문")):
        return "PATIENT_QUESTION"
    symptom_keywords = ("아파", "통증", "열", "어지", "속이 안", "메스꺼", "토할")
    if any(keyword in text for keyword in symptom_keywords):
        return "SYMPTOM_REPORT"
    if any(keyword in text for keyword in ("불편", "힘들", "저려", "답답")):
        return "DISCOMFORT_REPORT"
    if any(keyword in text for keyword in ("도와", "갈아", "부축", "물", "화장실")):
        return "CARE_REQUEST"
    return "OTHER"


def _staff_category(text: str, message_type: str) -> str:
    body_part = _extract_body_part(text)
    if body_part:
        normalized = body_part.replace(" ", "_").upper()
        return f"{normalized}_DISCOMFORT"
    if "속" in text:
        return "NAUSEA_OR_ABDOMINAL_DISCOMFORT"
    return message_type


def _staff_content(text: str) -> str:
    content = text
    for token in ("기록해줘", "기록해", "전달해줘", "전달해", "라고"):
        content = content.replace(token, " ")
    return " ".join(content.split()).strip() or text


def _staff_urgency(text: str, message_type: str) -> str:
    if any(keyword in text for keyword in ("심하게", "너무", "많이", "통증", "아파", "속이 안")):
        return "HIGH"
    if message_type == "SYMPTOM_REPORT":
        return "HIGH"
    return "NORMAL"


def _extract_body_part(text: str) -> str | None:
    body_parts = (
        "오른쪽 팔",
        "왼쪽 팔",
        "오른팔",
        "왼팔",
        "팔",
        "다리",
        "어깨",
        "손",
        "허리",
        "목",
    )
    for body_part in body_parts:
        if body_part in text:
            return body_part
    return None
