from __future__ import annotations

from typing import Any

from app.schemas.actions import ActionPlanItem
from app.schemas.enums import ActionType, PayloadRef, RuntimeTool

PAYLOAD_REF_TO_KEY = {
    PayloadRef.ROBOT_TASK_PAYLOAD.value: "robot_task_payload",
    PayloadRef.REQUEST_RECORD_PAYLOAD.value: "request_record_payload",
    PayloadRef.STAFF_PAYLOAD.value: "staff_payload",
    PayloadRef.NURSE_CALL_PAYLOAD.value: "nurse_call_payload",
    PayloadRef.SYSTEM_CONTROL_PAYLOAD.value: "system_control_payload",
}


def validate_action_plan(action_plan: list[dict[str, Any]], payload: dict[str, Any]) -> None:
    runtime_tools = {tool.value for tool in RuntimeTool}
    allowed_actions = {action.value for action in ActionType}

    for raw_item in action_plan:
        item = ActionPlanItem.model_validate(raw_item)
        if item.action_type in runtime_tools:
            raise ValueError(f"Runtime tool must not be in actionPlan: {item.action_type}")
        if item.action_type not in allowed_actions:
            raise ValueError(f"Unsupported actionType: {item.action_type}")

        payload_key = payload_key_for_ref(item.payload_ref)
        if payload_key not in payload:
            raise ValueError(f"payloadRef does not exist in payload: {item.payload_ref}")
        if payload[payload_key] is None:
            raise ValueError(f"payloadRef does not match a populated payload: {item.payload_ref}")


def assert_no_runtime_tools(action_plan: list[dict[str, Any]]) -> None:
    runtime_tools = {tool.value for tool in RuntimeTool}
    for item in action_plan:
        action_type = item.get("action_type") or item.get("actionType")
        if action_type in runtime_tools:
            raise ValueError(f"Runtime tool must not be in actionPlan: {action_type}")


def payload_key_for_ref(payload_ref: PayloadRef | str) -> str:
    ref_value = payload_ref.value if isinstance(payload_ref, PayloadRef) else payload_ref
    try:
        return PAYLOAD_REF_TO_KEY[ref_value]
    except KeyError as exc:
        raise ValueError(f"Unsupported payloadRef: {payload_ref}") from exc
