from __future__ import annotations

from typing import Any

from app.builders.action_plan_builder import build_action_plan
from app.builders.payload_builder import build_payloads
from app.builders.response_builder import build_response_text
from app.schemas.enums import AgentStateStatus, Intent, TaskType
from app.schemas.payloads import empty_payload
from app.validators.action_validator import validate_action_plan
from app.validators.object_policy_validator import get_policy_data
from app.validators.schema_validator import validate_payload_schema


def build_robot_delivery_response(
    state: dict[str, Any],
    *,
    target_object: str,
    object_policy: dict[str, Any],
) -> dict[str, Any]:
    policy_data = get_policy_data(object_policy)
    matched_object = policy_data.get("matchedObject") or policy_data.get("matched_object") or {}
    normalized_target = matched_object.get("displayName", target_object)
    delivery_state = {
        **state,
        "agent_state": AgentStateStatus.SUCCESS.value,
        "task_type": TaskType.ROBOT_ACTION.value,
        "intent": Intent.DELIVER_OBJECT.value,
        "intent_confidence": 0.94 if normalized_target != target_object else 0.95,
        "problem_type": TaskType.ROBOT_ACTION.value,
        "problem_definition": "명확한 물품 전달 요청이 Fast Path에서 처리되었다.",
        "required_outcome": "Spring이 로봇 물품 전달 mission을 실행할 수 있는 payload 생성",
        "entities": {
            **state.get("entities", {}),
            "target_object": normalized_target,
            "target_object_id": matched_object.get("objectId"),
        },
        "object_policy": object_policy,
        "target_object_validation": "ALLOWED",
    }
    return _success_update(delivery_state)


def build_policy_blocked_response(
    state: dict[str, Any],
    *,
    target_object: str | None = None,
    code: str = "POLICY_BLOCKED",
) -> dict[str, Any]:
    entities = {
        **state.get("entities", {}),
        **({"target_object": target_object} if target_object else {}),
    }
    return _build_error_response(
        state,
        agent_status=AgentStateStatus.POLICY_BLOCKED,
        problem_definition="위험 물품 직접 전달 요청이 Fast Path 정책 가드에서 차단되었다.",
        required_outcome="Spring actionPlan 생성 없이 환자 안내",
        error_code=code,
        error_message="정책상 Agent가 직접 수행할 수 없는 요청입니다.",
        intent_confidence=0.95,
        entities=entities,
    )


def build_object_not_registered_response(
    state: dict[str, Any],
    *,
    target_object: str,
) -> dict[str, Any]:
    entities = {**state.get("entities", {}), "target_object": target_object}
    return _build_error_response(
        state,
        agent_status=AgentStateStatus.FALLBACK,
        problem_definition="요청 물품이 등록된 전달 가능 물품이 아니어서 Fast Path에서 중단되었다.",
        required_outcome="등록되지 않은 물품 안내",
        error_code="OBJECT_NOT_REGISTERED",
        error_message="등록된 전달 가능 물품인지 확인이 필요합니다.",
        intent_confidence=0.8,
        entities=entities,
        extra_fields={
            "task_type": TaskType.ROBOT_ACTION.value,
            "intent": Intent.DELIVER_OBJECT.value,
            "problem_type": TaskType.ROBOT_ACTION.value,
            "detected_intent": Intent.DELIVER_OBJECT.value,
            "target_object_validation": "NOT_REGISTERED",
        },
    )


def build_staff_message_response(state: dict[str, Any]) -> dict[str, Any]:
    staff_state = {
        **state,
        "agent_state": AgentStateStatus.SUCCESS.value,
        "task_type": TaskType.STAFF_MESSAGE.value,
        "intent": Intent.SAVE_STAFF_MESSAGE.value,
        "intent_confidence": 0.92,
        "problem_type": TaskType.STAFF_MESSAGE.value,
        "problem_definition": "명확한 기록/전달 요청이 Fast Path에서 처리되었다.",
        "required_outcome": "Spring이 staff message를 저장할 수 있는 payload 생성",
        "entities": {**state.get("entities", {}), "message": state["utterance"]},
    }
    return _success_update(staff_state)


def build_nurse_call_response(state: dict[str, Any]) -> dict[str, Any]:
    nurse_state = {
        **state,
        "agent_state": AgentStateStatus.SUCCESS.value,
        "task_type": TaskType.NURSE_CALL.value,
        "intent": Intent.CALL_NURSE.value,
        "intent_confidence": 0.93 if "호출벨" in state["utterance"] else 0.95,
        "problem_type": TaskType.NURSE_CALL.value,
        "problem_definition": "명확한 간호사 호출 요청이 Fast Path에서 처리되었다.",
        "required_outcome": "Spring이 간호사 호출 이벤트를 생성할 수 있는 payload 생성",
        "entities": {**state.get("entities", {}), "call_reason": state["utterance"]},
    }
    return _success_update(nurse_state)


def build_emergency_stop_response(state: dict[str, Any]) -> dict[str, Any]:
    stop_state = {
        **state,
        "agent_state": AgentStateStatus.SUCCESS.value,
        "task_type": TaskType.SYSTEM_CONTROL.value,
        "intent": Intent.EMERGENCY_STOP.value,
        "intent_confidence": 0.98,
        "problem_type": TaskType.SYSTEM_CONTROL.value,
        "problem_definition": "명확한 긴급 정지 요청이 Fast Path에서 처리되었다.",
        "required_outcome": "Spring이 Control PC 중지 명령을 실행할 수 있는 payload 생성",
        "entities": {**state.get("entities", {}), "system_command": "EMERGENCY_STOP"},
    }
    return _success_update(stop_state)


def build_info_request_skeleton(state: dict[str, Any]) -> dict[str, Any]:
    return {
        "task_type": TaskType.INFO_REQUEST.value,
        "intent": Intent.INFO_REQUEST.value,
        "entities": {**state.get("entities", {}), "query": state["utterance"]},
    }


def build_small_talk_skeleton(state: dict[str, Any]) -> dict[str, Any]:
    return {
        "task_type": TaskType.SMALL_TALK.value,
        "intent": Intent.SMALL_TALK.value,
        "entities": state.get("entities", {}),
    }


def _success_update(state: dict[str, Any]) -> dict[str, Any]:
    payloads = build_payloads(state)
    validate_payload_schema(payloads)
    action_plan = build_action_plan(state)
    validate_action_plan(action_plan, payloads)
    return {
        **payloads,
        "action_plan": action_plan,
        "response_text": build_response_text({**state, **payloads, "action_plan": action_plan}),
        "agent_state": AgentStateStatus.SUCCESS.value,
        "task_type": state["task_type"],
        "intent": state["intent"],
        "intent_confidence": state["intent_confidence"],
        "problem_type": state["problem_type"],
        "problem_definition": state["problem_definition"],
        "required_outcome": state["required_outcome"],
        "entities": state["entities"],
        "error_code": None,
        "error_message": None,
    }


def _empty_execution_update() -> dict[str, Any]:
    return {**empty_payload(), "action_plan": []}


def _build_error_response(
    state: dict[str, Any],
    *,
    agent_status: AgentStateStatus,
    problem_definition: str,
    required_outcome: str,
    error_code: str,
    error_message: str,
    intent_confidence: float,
    entities: dict[str, Any],
    extra_fields: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """에러 또는 폴백 응답을 생성하는 헬퍼 함수"""
    error_state = {
        **state,
        "agent_state": agent_status.value,
        "task_type": TaskType.FALLBACK.value,
        "intent": Intent.UNKNOWN.value,
        "problem_definition": problem_definition,
        "required_outcome": required_outcome,
        "entities": entities,
        "error_code": error_code,
        **(extra_fields or {}),
    }
    return {
        **_empty_execution_update(),
        "agent_state": agent_status.value,
        "task_type": TaskType.FALLBACK.value,
        "intent": Intent.UNKNOWN.value,
        "intent_confidence": intent_confidence,
        "problem_type": TaskType.FALLBACK.value,
        "problem_definition": problem_definition,
        "required_outcome": required_outcome,
        "entities": entities,
        "error_code": error_code,
        "error_message": error_message,
        "response_text": build_response_text(error_state),
        **(extra_fields or {}), # extra_fields는 error_state와 최종 반환 딕셔너리 모두에 적용
    }
