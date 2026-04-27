from __future__ import annotations

from typing import Any

from app.schemas.enums import Intent
from app.schemas.payloads import empty_payload


def build_payloads(state: dict[str, Any]) -> dict[str, Any | None]:
    payloads = empty_payload()
    intent = state.get("intent")

    if intent == Intent.DELIVER_OBJECT.value:
        target_object = state.get("entities", {}).get("target_object")
        matched_object = state.get("object_policy", {}).get("matchedObject") or {}
        payloads["robot_task_payload"] = {
            "requestId": state["request_id"],
            "sessionId": state["session_id"],
            "patientId": state["patient_id"],
            "taskType": "DELIVER_OBJECT",
            "targetObject": target_object,
            "objectId": matched_object.get("objectId"),
            "policyVersion": state.get("object_policy", {}).get("policyVersion"),
            "metadata": state.get("metadata", {}),
        }
        payloads["request_record_payload"] = {
            "requestId": state["request_id"],
            "sessionId": state["session_id"],
            "patientId": state["patient_id"],
            "utterance": state["utterance"],
            "taskType": state["task_type"],
            "intent": state["intent"],
            "targetObject": target_object,
            "metadata": state.get("metadata", {}),
        }
        return payloads

    if intent == Intent.SAVE_STAFF_MESSAGE.value:
        payloads["staff_payload"] = {
            "requestId": state["request_id"],
            "sessionId": state["session_id"],
            "patientId": state["patient_id"],
            "message": state.get("entities", {}).get("message", state["utterance"]),
            "metadata": state.get("metadata", {}),
        }
        return payloads

    if intent == Intent.CALL_NURSE.value:
        payloads["nurse_call_payload"] = {
            "requestId": state["request_id"],
            "sessionId": state["session_id"],
            "patientId": state["patient_id"],
            "reason": state.get("entities", {}).get("call_reason", state["utterance"]),
            "metadata": state.get("metadata", {}),
        }
        return payloads

    if intent == Intent.EMERGENCY_STOP.value:
        payloads["system_control_payload"] = {
            "requestId": state["request_id"],
            "sessionId": state["session_id"],
            "patientId": state["patient_id"],
            "command": "EMERGENCY_STOP",
            "source": "PATIENT_UTTERANCE",
            "metadata": state.get("metadata", {}),
        }
        return payloads

    return payloads

