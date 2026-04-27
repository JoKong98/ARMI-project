from __future__ import annotations

from typing import Any

from app.schemas.enums import ActionType, RuntimeTool


def validate_action_plan(action_plan: list[dict[str, Any]], payload: dict[str, Any]) -> None:
    runtime_tools = {tool.value for tool in RuntimeTool}
    allowed_actions = {action.value for action in ActionType}
    for item in action_plan:
        action_type = item.get("action_type") or item.get("actionType")
        if action_type in runtime_tools:
            raise ValueError(f"Runtime tool must not be in actionPlan: {action_type}")
        if action_type not in allowed_actions:
            raise ValueError(f"Unsupported actionType: {action_type}")

        payload_ref = item.get("payload_ref") or item.get("payloadRef")
        snake_ref = _payload_ref_to_snake(payload_ref)
        if snake_ref not in payload or payload[snake_ref] is None:
            raise ValueError(f"payloadRef does not match a populated payload: {payload_ref}")


def _payload_ref_to_snake(payload_ref: str) -> str:
    mapping = {
        "robotTaskPayload": "robot_task_payload",
        "requestRecordPayload": "request_record_payload",
        "staffPayload": "staff_payload",
        "nurseCallPayload": "nurse_call_payload",
        "systemControlPayload": "system_control_payload",
    }
    return mapping.get(payload_ref, payload_ref)

