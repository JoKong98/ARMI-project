from __future__ import annotations

from typing import Any

from app.schemas.enums import (
    ActionCategory,
    ActionType,
    AgentStateStatus,
    ExecutionMode,
    Intent,
    PayloadRef,
)
from app.validators.task_intent_validator import guard_task_intent_pair


def build_action_plan(state: dict[str, Any]) -> list[dict[str, Any]]:
    if state.get("agent_state") in {
        AgentStateStatus.FALLBACK.value,
        AgentStateStatus.POLICY_BLOCKED.value,
        AgentStateStatus.ERROR.value,
    }:
        return []

    pair_guard = guard_task_intent_pair(state.get("task_type"), state.get("intent"))
    if pair_guard.fallback_required:
        return []
    if pair_guard.repaired:
        state = {**state, "task_type": pair_guard.task_type, "intent": pair_guard.intent}

    intent = state.get("intent")
    if intent == Intent.DELIVER_OBJECT.value:
        return _numbered_actions(
            state,
            [
                _action(
                    action_type=ActionType.SAVE_REQUEST_MISSION,
                    category=ActionCategory.SAVE,
                    execution_mode=ExecutionMode.SYNC,
                    payload_ref=PayloadRef.REQUEST_RECORD_PAYLOAD,
                    timeout_ms=3000,
                    retry_policy={"retryable": True, "max_retry": 1},
                ),
                _action(
                    action_type=ActionType.INVOKE_CONTROL_PC,
                    category=ActionCategory.COMMAND,
                    execution_mode=ExecutionMode.ASYNC,
                    payload_ref=PayloadRef.ROBOT_TASK_PAYLOAD,
                    timeout_ms=200000,
                    retry_policy={"retryable": True, "max_retry": 1},
                ),
            ],
        )

    if intent == Intent.RETURN_HOME.value:
        return _numbered_actions(
            state,
            [
                _action(
                    action_type=ActionType.SAVE_REQUEST_MISSION,
                    category=ActionCategory.SAVE,
                    execution_mode=ExecutionMode.SYNC,
                    payload_ref=PayloadRef.REQUEST_RECORD_PAYLOAD,
                    timeout_ms=3000,
                    retry_policy={"retryable": True, "max_retry": 1},
                ),
                _action(
                    action_type=ActionType.INVOKE_CONTROL_PC,
                    category=ActionCategory.COMMAND,
                    execution_mode=ExecutionMode.ASYNC,
                    payload_ref=PayloadRef.ROBOT_TASK_PAYLOAD,
                    timeout_ms=200000,
                    retry_policy={"retryable": True, "max_retry": 1},
                )
            ],
        )

    if intent == Intent.EMERGENCY_STOP.value:
        return _numbered_actions(
            state,
            [
                _action(
                    action_type=ActionType.INVOKE_CONTROL_PC,
                    category=ActionCategory.COMMAND,
                    execution_mode=ExecutionMode.SYNC,
                    payload_ref=PayloadRef.SYSTEM_CONTROL_PAYLOAD,
                    timeout_ms=1000,
                    retry_policy={"retryable": False, "max_retry": 0},
                )
            ],
        )

    if intent == Intent.SAVE_STAFF_MESSAGE.value:
        return _numbered_actions(
            state,
            [
                _action(
                    action_type=ActionType.SAVE_REQUEST_MISSION,
                    category=ActionCategory.SAVE,
                    execution_mode=ExecutionMode.SYNC,
                    payload_ref=PayloadRef.REQUEST_RECORD_PAYLOAD,
                    timeout_ms=3000,
                    retry_policy={"retryable": True, "max_retry": 1},
                ),
                _action(
                    action_type=ActionType.SAVE_STAFF_MESSAGE,
                    category=ActionCategory.SAVE,
                    execution_mode=ExecutionMode.SYNC,
                    payload_ref=PayloadRef.STAFF_PAYLOAD,
                    timeout_ms=3000,
                    retry_policy={"retryable": True, "max_retry": 1},
                )
            ],
        )

    if intent == Intent.CALL_NURSE.value:
        return _numbered_actions(
            state,
            [
                _action(
                    action_type=ActionType.SAVE_REQUEST_MISSION,
                    category=ActionCategory.SAVE,
                    execution_mode=ExecutionMode.SYNC,
                    payload_ref=PayloadRef.REQUEST_RECORD_PAYLOAD,
                    timeout_ms=3000,
                    retry_policy={"retryable": True, "max_retry": 1},
                ),
                _action(
                    action_type=ActionType.TRIGGER_NURSE_CALL,
                    category=ActionCategory.EVENT,
                    execution_mode=ExecutionMode.SYNC,
                    payload_ref=PayloadRef.NURSE_CALL_PAYLOAD,
                    timeout_ms=3000,
                    retry_policy={"retryable": True, "max_retry": 1},
                )
            ],
        )

    return []


def _action(
    *,
    action_type: ActionType,
    category: ActionCategory,
    execution_mode: ExecutionMode,
    payload_ref: PayloadRef,
    timeout_ms: int | None = None,
    retry_policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "action_type": action_type.value,
        "action_category": category.value,
        "execution_mode": execution_mode.value,
        "payload_ref": payload_ref.value,
        "required": True,
        "timeout_ms": timeout_ms,
        "retry_policy": retry_policy,
        "audit_log_required": True,
    }


def _numbered_actions(
    state: dict[str, Any],
    actions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    request_id = state["request_id"]
    return [
        {
            "action_id": f"ACT-{index:03d}",
            **action,
            "idempotency_key": f"{request_id}:{action['action_type']}",
        }
        for index, action in enumerate(actions, start=1)
    ]
