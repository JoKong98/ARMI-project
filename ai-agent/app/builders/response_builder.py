from __future__ import annotations

from typing import Any

from app.schemas.enums import Intent


def build_response_text(state: dict[str, Any]) -> str:
    intent = state.get("intent")

    if state.get("agent_state") == "POLICY_BLOCKED":
        return "약은 제가 직접 가져다드릴 수 없어요. 필요하시면 의료진을 호출해드릴게요."

    if state.get("error_code") == "OBJECT_NOT_REGISTERED":
        return (
            "요청하신 물품이 등록된 전달 가능 물품인지 확인이 필요해요. "
            "다른 물건을 말씀해주시거나 의료진에게 요청해드릴게요."
        )

    if intent == Intent.DELIVER_OBJECT.value:
        target_object = state.get("entities", {}).get("target_object", "요청하신 물품")
        return f"{target_object}을 가져다드릴게요."

    if intent == Intent.INFO_REQUEST.value:
        answer = state.get("search_results", {}).get("answer")
        return answer or "요청하신 정보를 확인해서 알려드릴게요."

    if intent == Intent.SAVE_STAFF_MESSAGE.value:
        return "불편하신 내용을 의료진에게 전달할 수 있도록 기록해둘게요."

    if intent == Intent.CALL_NURSE.value:
        return "간호사 호출을 요청할게요. 잠시만 기다려주세요."

    if intent == Intent.EMERGENCY_STOP.value:
        return "멈춤 요청을 전달할게요."

    if intent == Intent.SMALL_TALK.value:
        return "네, 말씀해주세요."

    return "요청을 정확히 이해하지 못했어요. 다시 한 번 말씀해주시겠어요?"

