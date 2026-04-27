from __future__ import annotations

from typing import Any

from app.schemas.enums import (
    ActionCategory,
    ActionType,
    ExecutionMode,
    Intent,
    PayloadRef,
)


def build_action_plan(state: dict[str, Any]) -> list[dict[str, Any]]:
    intent = state.get("intent")
    if intent == Intent.DELIVER_OBJECT.value:
        return [
            {
                "action_type": ActionType.SAVE_REQUEST_MISSION.value,
                "action_category": ActionCategory.SAVE.value,
                "execution_mode": ExecutionMode.SYNC.value,
                "payload_ref": PayloadRef.REQUEST_RECORD_PAYLOAD.value,
            },
            {
                "action_type": ActionType.INVOKE_CONTROL_PC.value,
                "action_category": ActionCategory.COMMAND.value,
                "execution_mode": ExecutionMode.ASYNC.value,
                "payload_ref": PayloadRef.ROBOT_TASK_PAYLOAD.value,
            },
        ]

    if intent == Intent.SAVE_STAFF_MESSAGE.value:
        return [
            {
                "action_type": ActionType.SAVE_STAFF_MESSAGE.value,
                "action_category": ActionCategory.SAVE.value,
                "execution_mode": ExecutionMode.SYNC.value,
                "payload_ref": PayloadRef.STAFF_PAYLOAD.value,
            }
        ]

    if intent == Intent.CALL_NURSE.value:
        return [
            {
                "action_type": ActionType.TRIGGER_NURSE_CALL.value,
                "action_category": ActionCategory.EVENT.value,
                "execution_mode": ExecutionMode.SYNC.value,
                "payload_ref": PayloadRef.NURSE_CALL_PAYLOAD.value,
            }
        ]

    if intent == Intent.EMERGENCY_STOP.value:
        return [
            {
                "action_type": ActionType.INVOKE_CONTROL_PC.value,
                "action_category": ActionCategory.COMMAND.value,
                "execution_mode": ExecutionMode.SYNC.value,
                "payload_ref": PayloadRef.SYSTEM_CONTROL_PAYLOAD.value,
                "timeout_ms": 1000,
                "retry_policy": {"retryable": False, "max_retry": 0},
            }
        ]

    return []

