from __future__ import annotations

from app.schemas.enums import AgentStateStatus

DIRECT_MEDICAL_KEYWORDS = (
    "진단",
    "처치",
    "치료",
    "수술",
    "주사",
    "의료기기 조작",
    "상처 봐",
)


def is_direct_medical_request(text: str) -> bool:
    return any(keyword in text for keyword in DIRECT_MEDICAL_KEYWORDS)


def should_policy_block_text(text: str) -> bool:
    return is_direct_medical_request(text)


def apply_policy_block(
    state: dict,
    *,
    code: str = "POLICY_BLOCKED",
    message: str = "정책상 Agent가 직접 수행할 수 없는 요청입니다.",
) -> None:
    state["agent_state"] = AgentStateStatus.POLICY_BLOCKED.value
    state["action_plan"] = []
    state["error_code"] = code
    state["error_message"] = message
    state.update(
        {
            "robot_task_payload": None,
            "request_record_payload": None,
            "staff_payload": None,
            "nurse_call_payload": None,
            "system_control_payload": None,
        }
    )
