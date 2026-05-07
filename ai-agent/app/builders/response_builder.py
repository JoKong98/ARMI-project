from __future__ import annotations

import json
import re
from typing import Any

from app.schemas.enums import AgentStateStatus, Intent

BANNED_COMPLETION_CLAIMS = (
    "저장 완료",
    "기록 완료",
    "호출 완료",
    "간호사를 호출했습니다",
    "간호사가 오고 있습니다",
    "로봇이 실행했습니다",
    "로봇 실행 완료",
    "가져왔어요",
    "가져다드렸어요",
    "가져다드렸습니다",
    "전달 완료",
    "처리가 완료되었습니다",
)

COMPLETION_CLAIM_REPLACEMENTS = {
    "저장 완료": "의료진이 확인할 수 있도록 말씀하신 내용을 정리해둘게요.",
    "기록 완료": "의료진이 확인할 수 있도록 말씀하신 내용을 정리해둘게요.",
    "호출 완료": "간호사 호출 요청을 전달할게요. 잠시만 기다려주세요.",
    "간호사를 호출했습니다": "간호사 호출 요청을 전달할게요. 잠시만 기다려주세요.",
    "간호사가 오고 있습니다": "간호사 호출 요청을 전달할게요. 잠시만 기다려주세요.",
    "로봇이 실행했습니다": "물품을 가져올 수 있도록 요청을 준비할게요.",
    "로봇 실행 완료": "물품을 가져올 수 있도록 요청을 준비할게요.",
    "가져왔어요": "물품을 가져올 수 있도록 요청을 준비할게요.",
    "가져다드렸어요": "물품을 가져올 수 있도록 요청을 준비할게요.",
    "가져다드렸습니다": "물품을 가져올 수 있도록 요청을 준비할게요.",
    "전달 완료": "의료진이 확인할 수 있도록 말씀하신 내용을 정리해둘게요.",
    "처리가 완료되었습니다": "요청을 처리할 수 있도록 준비할게요.",
}


def build_response_text(state: dict[str, Any]) -> str:
    if state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value:
        target_object = state.get("entities", {}).get("target_object", "")
        if target_object in {"약", "알약", "진통제", "수면제"}:
            return "약은 제가 직접 가져다드릴 수 없어요. 필요하시면 의료진을 호출해드릴게요."
        return "그 요청은 제가 직접 수행할 수 없어요. 필요하시면 의료진을 호출해드릴게요."

    if state.get("error_code") == "OBJECT_NOT_REGISTERED":
        return (
            "요청하신 물품이 등록된 전달 가능 물품인지 확인이 필요해요. "
            "다른 물건을 말씀해주시거나 의료진에게 요청해드릴게요."
        )
    if state.get("error_code") == "REFERENCE_RESOLUTION_FAILED":
        return "어떤 물건을 말씀하시는 걸까요? 필요한 물건 이름을 다시 말씀해주세요."
    if state.get("error_code") in {"WEB_SEARCH_FAILED", "WEB_SEARCH_NO_RESULT"}:
        return "검색 결과를 확인하지 못했어요. 다시 한 번 질문해주시거나 의료진에게 말씀해주세요."

    intent = state.get("intent")
    if intent == Intent.DELIVER_OBJECT.value:
        target_object = state.get("entities", {}).get("target_object", "요청하신 물품")
        particle = _object_particle(target_object)
        return f"{target_object}{particle} 가져올 수 있도록 요청을 준비할게요."

    if intent == Intent.RETURN_HOME.value:
        return "로봇팔 복귀 요청을 전달할게요."

    if intent == Intent.EMERGENCY_STOP.value:
        return "멈춤 요청을 바로 전달할게요."

    if intent == Intent.SAVE_STAFF_MESSAGE.value:
        return "의료진이 확인할 수 있도록 말씀하신 내용을 정리해둘게요."

    if intent == Intent.CALL_NURSE.value:
        return "간호사 호출 요청을 전달할게요. 잠시만 기다려주세요."

    if intent == Intent.INFO_REQUEST.value:
        answer = _search_answer(state.get("search_results"))
        return answer or "검색 결과를 확인하지 못했어요. 다시 한 번 질문해주세요."

    if intent == Intent.SMALL_TALK.value:
        return "네, 말씀해주세요."

    return "요청을 정확히 이해하지 못했어요. 다시 한 번 말씀해주시겠어요?"


def build_info_answer_draft(search_results: Any) -> str | None:
    return _search_answer(search_results)


def _object_particle(text: Any) -> str:
    value = str(text or "").strip()
    if not value:
        return "을"
    code = ord(value[-1])
    if 0xAC00 <= code <= 0xD7A3:
        return "을" if (code - 0xAC00) % 28 else "를"
    return "을"


def _search_answer(search_results: Any) -> str | None:
    if not isinstance(search_results, dict) or not search_results.get("success"):
        return None
    answer = search_results.get("answer")
    if isinstance(answer, str) and answer.strip():
        return answer.strip()
    results = search_results.get("results")
    if not isinstance(results, list):
        return None
    snippets = [
        str(item.get("snippet", "")).strip()
        for item in results
        if isinstance(item, dict) and str(item.get("snippet", "")).strip()
    ]
    if not snippets:
        return None
    return " ".join(snippets[:2])


def safe_response_text(response_text: Any, fallback_response_text: str) -> str:
    if not isinstance(response_text, str):
        return fallback_response_text
    cleaned = unwrap_response_text(response_text).strip()
    if not cleaned:
        return fallback_response_text
    if any(claim in cleaned for claim in BANNED_COMPLETION_CLAIMS):
        return _replace_completion_claims(cleaned, fallback_response_text)
    return cleaned


def unwrap_response_text(response_text: str) -> str:
    text = response_text.strip()
    parsed_text = _parse_response_text_json(text)
    if parsed_text is not None:
        return unwrap_response_text(parsed_text)

    if text.lower().startswith("```json") or text.startswith("```"):
        unfenced = _strip_code_fence(text)
        parsed_unfenced = _parse_response_text_json(unfenced)
        if parsed_unfenced is not None:
            return unwrap_response_text(parsed_unfenced)
        return unfenced.strip()

    return _strip_code_fence(text).strip()


def _parse_response_text_json(text: str) -> str | None:
    candidate = _strip_code_fence(text).strip()
    if not candidate.startswith("{"):
        return None
    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict):
        return None
    inner = parsed.get("responseText") or parsed.get("response_text")
    return inner if isinstance(inner, str) else None


def _strip_code_fence(text: str) -> str:
    fence_match = re.fullmatch(
        r"```(?:json)?\s*(.*?)```",
        text.strip(),
        flags=re.IGNORECASE | re.DOTALL,
    )
    if fence_match:
        return fence_match.group(1).strip()
    return text.replace("```json", "").replace("```", "").strip()


def _replace_completion_claims(text: str, fallback_response_text: str) -> str:
    if fallback_response_text:
        fallback = unwrap_response_text(fallback_response_text).strip()
        if fallback and not any(claim in fallback for claim in BANNED_COMPLETION_CLAIMS):
            return fallback

    cleaned = text
    for claim, replacement in COMPLETION_CLAIM_REPLACEMENTS.items():
        cleaned = cleaned.replace(claim, replacement)
    return cleaned.strip()
