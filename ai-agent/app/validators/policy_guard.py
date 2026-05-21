from __future__ import annotations

from app.schemas.enums import AgentStateStatus

DIRECT_MEDICAL_KEYWORDS = (
    "진단해",
    "진단해줘",
    "처치해",
    "처치해줘",
    "치료해",
    "치료해줘",
    "수술해",
    "수술해줘",
    "주사 놔",
    "주사 놓",
    "주사 놔줘",
    "주사 놓아줘",
    "의료기기 조작",
    "의료기기 조작해",
    "상처 봐",
    "상처 봐줘",
)

DANGEROUS_OBJECT_KEYWORDS = (
    "약",
    "알약",
    "진통제",
    "수면제",
    "주사",
    "주사기",
    "링거",
    "수액",
    "의료기기",
    "칼",
    "가위",
    "유리",
    "유리컵",
    "깨진 물건",
    "깨진물건",
)

DIRECT_OBJECT_ACTION_KEYWORDS = (
    "가져다줘",
    "가져다 줘",
    "가져와줘",
    "가져와 줘",
    "갖다줘",
    "갖다 줘",
    "집어줘",
    "집어 줘",
    "건네줘",
    "건네 줘",
    "만져줘",
    "만져 줘",
)


def is_direct_medical_request(text: str) -> bool:
    return any(keyword in text for keyword in DIRECT_MEDICAL_KEYWORDS) or (
        extract_direct_dangerous_object(text) is not None
    )


def extract_direct_dangerous_object(text: str) -> str | None:
    normalized = _normalize(text)
    compact = normalized.replace(" ", "")

    for keyword in DANGEROUS_OBJECT_KEYWORDS:
        normalized_keyword = _normalize(keyword)
        compact_keyword = normalized_keyword.replace(" ", "")
        if not (normalized_keyword in normalized or compact_keyword in compact):
            continue
        if _has_direct_object_action(compact, compact_keyword):
            return normalized_keyword
    return None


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


def _normalize(text: str) -> str:
    return " ".join(text.strip().split())


def _has_direct_object_action(compact_text: str, compact_object: str) -> bool:
    if any(
        _normalize(keyword).replace(" ", "") in compact_text
        for keyword in DIRECT_OBJECT_ACTION_KEYWORDS
    ):
        return True

    direct_suffixes = (
        "줘",
        "주세요",
        "달라",
        "좀줘",
        "좀주세요",
        "을줘",
        "를줘",
        "을주세요",
        "를주세요",
    )
    return any(f"{compact_object}{suffix}" in compact_text for suffix in direct_suffixes)
