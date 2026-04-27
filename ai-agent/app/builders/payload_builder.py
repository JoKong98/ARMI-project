from __future__ import annotations

from typing import Any

from app.schemas.enums import AgentStateStatus, Intent, TaskType
from app.schemas.payloads import empty_payload


def build_payloads(state: dict[str, Any]) -> dict[str, Any | None]:
    if state.get("agent_state") in {
        AgentStateStatus.FALLBACK.value,
        AgentStateStatus.POLICY_BLOCKED.value,
        AgentStateStatus.ERROR.value,
    }:
        return empty_payload()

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
    target_object = state.get("entities", {}).get("target_object")
    matched_object = state.get("object_policy", {}).get("matchedObject") or {}
    policy_version = state.get("object_policy", {}).get("policyVersion")

    payloads["robot_task_payload"] = {
        **_base_payload(state),
        "task_type": "DELIVER_OBJECT",
        "target_object": target_object,
        "object_id": matched_object.get("objectId"),
        "policy_version": policy_version,
        "metadata": state.get("metadata", {}),
    }
    payloads["request_record_payload"] = {
        **_base_payload(state),
        "utterance": state["utterance"],
        "task_type": state.get("task_type", TaskType.ROBOT_ACTION.value),
        "intent": Intent.DELIVER_OBJECT.value,
        "target_object": target_object,
        "metadata": state.get("metadata", {}),
    }
    return payloads


def _with_return_home_payload(state: dict[str, Any]) -> dict[str, Any | None]:
    payloads = empty_payload()
    payloads["robot_task_payload"] = {
        **_base_payload(state),
        "task_type": "RETURN_HOME",
        "command": "RETURN_HOME",
        "target_object": None,
        "metadata": state.get("metadata", {}),
    }
    return payloads


def _with_system_control_payload(state: dict[str, Any]) -> dict[str, Any | None]:
    payloads = empty_payload()
    payloads["system_control_payload"] = {
        **_base_payload(state),
        "command": "EMERGENCY_STOP",
        "source": "PATIENT_UTTERANCE",
        "metadata": state.get("metadata", {}),
    }
    return payloads


def _with_staff_payload(state: dict[str, Any]) -> dict[str, Any | None]:
    payloads = empty_payload()
    payloads["staff_payload"] = {
        **_base_payload(state),
        "message": state.get("entities", {}).get("message", state["utterance"]),
        "metadata": state.get("metadata", {}),
    }
    return payloads


def _with_nurse_call_payload(state: dict[str, Any]) -> dict[str, Any | None]:
    payloads = empty_payload()
    payloads["nurse_call_payload"] = {
        **_base_payload(state),
        "reason": state.get("entities", {}).get("call_reason", state["utterance"]),
        "metadata": state.get("metadata", {}),
    }
    return payloads
