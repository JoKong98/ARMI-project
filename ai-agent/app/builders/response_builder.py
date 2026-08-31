from __future__ import annotations

import json
import re
from typing import Any

from app.schemas.enums import AgentStateStatus, Intent, SearchFallbackReason
from app.validators.route_guard import is_service_complaint_text

KBO_TEAM_ALIASES: dict[str, tuple[str, ...]] = {
    "LG 트윈스": ("lg트윈스", "엘지트윈스"),
    "KT 위즈": ("kt위즈", "케이티위즈"),
    "SSG 랜더스": ("ssg랜더스", "에스에스지랜더스"),
    "NC 다이노스": ("nc다이노스", "엔씨다이노스"),
    "두산 베어스": ("두산베어스",),
    "KIA 타이거즈": ("kia타이거즈", "기아타이거즈", "기아타이거스"),
    "롯데 자이언츠": ("롯데자이언츠",),
    "삼성 라이온즈": ("삼성라이온즈",),
    "한화 이글스": ("한화이글스",),
    "키움 히어로즈": ("키움히어로즈",),
}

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

SEARCH_UI_ARTIFACT_KEYWORDS = (
    "별표를 누르면",
    "관심지역",
    "등록 또는 삭제",
    "현재위치",
    "바로가기",
    "검색창",
    "자세히 보기",
    "접기",
    "펼치기",
)
SEARCH_SOURCE_ARTIFACT_KEYWORDS = (
    "http://",
    "https://",
    "www.",
    ".com",
    ".co.kr",
    ".kr",
    "뉴스",
    "신문",
    "일보",
    "매일경제",
    "Maeil Business News",
)
WEATHER_QUERY_KEYWORDS = (
    "날씨",
    "기온",
    "최저",
    "최고",
    "비",
    "눈",
    "강수",
    "습도",
    "미세먼지",
)
WEATHER_ANSWER_KEYWORDS = (
    "맑",
    "흐림",
    "구름",
    "비",
    "눈",
    "소나기",
    "기온",
    "최저",
    "최고",
    "강수",
    "습도",
    "미세먼지",
    "체감",
)

BROAD_EXPECTED_ANSWER_TYPES = {
    "current_status",
    "schedule",
    "result",
    "numeric_value",
    "summary",
    "reason",
    "forecast",
    "list",
    "definition",
    "how_to",
}

ANSWER_TYPE_ALIASES = {
    "match_result": "result",
    "weather": "current_status",
    "news_summary": "summary",
    "factual_answer": "summary",
    "price": "numeric_value",
    "stock_price": "numeric_value",
    "finance_quote": "numeric_value",
}

ANSWER_TYPE_TERMS: dict[str, dict[str, tuple[str, ...]]] = {
    "schedule": {
        "prefer": ("일정", "다음 경기", "오늘", "내일", "vs", "상대", "시간", "장소", "방송", "예정", "누구랑", "어느 팀"),
        "avoid": ("경기 결과", "스코어", "득점", "실점", "선수기록", "몇 대 몇"),
    },
    "result": {
        "prefer": ("결과", "승", "패", "스코어", "몇 대 몇", "당선", "수상", "통과", "발표"),
        "avoid": ("예정", "일정", "다음 경기", "방송 예정"),
    },
    "numeric_value": {
        "prefer": ("현재", "지금", "가격", "주가", "환율", "금리", "기온", "%", "원", "달러"),
        "avoid": ("전망", "의견", "커뮤니티", "예상"),
    },
    "forecast": {
        "prefer": ("전망", "예보", "예상", "내일", "이번 주"),
        "avoid": ("결과", "확정", "현재가"),
    },
    "summary": {
        "prefer": ("요약", "이슈", "논란", "상황", "무슨 일"),
        "avoid": (),
    },
    "reason": {
        "prefer": ("왜", "이유", "원인", "배경"),
        "avoid": (),
    },
    "list": {
        "prefer": ("명단", "후보", "출연진", "라인업", "목록"),
        "avoid": (),
    },
}

SCORE_PATTERN_RE = re.compile(r"\b\d+\s*[:\-]\s*\d+\b")
CLOCK_TIME_PATTERN_RE = re.compile(r"\s*(?:[01]?\d|2[0-3])\s*:\s*[0-5]\d\s*")


def build_response_text(state: dict[str, Any]) -> str:
    if state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value:
        target_object = state.get("entities", {}).get("target_object", "")
        if target_object in {"약", "알약", "진통제", "수면제"}:
            return "약은 제가 직접 가져다드릴 수 없어요. 필요하시면 의료진을 호출해드릴게요."
        return "그 요청은 제가 직접 수행할 수 없어요. 필요하시면 의료진을 호출해드릴게요."

    if state.get("error_code") == "OBJECT_POLICY_LOOKUP_FAILED":
        return "\ubb3c\ud488 \uc815\ucc45\uc744 \ud655\uc778\ud558\uc9c0 \ubabb\ud574 \uc9c0\uae08\uc740 \uc804\ub2ec \uc694\uccad\uc744 \ucc98\ub9ac\ud560 \uc218 \uc5c6\uc5b4\uc694. \uc7a0\uc2dc \ud6c4 \ub2e4\uc2dc \ub9d0\uc500\ud574 \uc8fc\uc138\uc694."

    if state.get("error_code") == "OBJECT_NOT_REGISTERED":
        return (
            "요청하신 물품이 등록된 전달 가능 물품인지 확인이 필요해요. "
            "다른 물건을 말씀해주시거나 의료진에게 요청해드릴게요."
        )
    if state.get("error_code") == "REFERENCE_RESOLUTION_FAILED":
        return "어떤 물건을 말씀하시는 걸까요? 필요한 물건 이름을 다시 말씀해주세요."
    if state.get("error_code") in {"WEB_SEARCH_FAILED", "WEB_SEARCH_NO_RESULT"}:
        return _info_request_error_response(state)

    intent = state.get("intent")
    if intent == Intent.DELIVER_OBJECT.value:
        return _delivery_response_text(state)
    if intent == Intent.SAVE_STAFF_MESSAGE.value:
        return _staff_message_response_text(state)
    if intent == Intent.CALL_NURSE.value:
        return _nurse_call_response_text(state)
    if intent == Intent.DELIVER_OBJECT.value:
        target_object = state.get("entities", {}).get("target_object", "요청하신 물품")
        return f"{target_object} 요청 확인했어요. 가져올 수 있도록 준비할게요."

    if intent == Intent.RETURN_HOME.value:
        return "로봇을 제자리로 돌릴 수 있도록 요청을 전달할게요."

    if intent == Intent.EMERGENCY_STOP.value:
        return "멈춤 요청을 바로 전달할게요."

    if intent == Intent.SAVE_STAFF_MESSAGE.value:
        return "말씀하신 내용을 의료진이 확인할 수 있도록 정리해둘게요."

    if intent == Intent.CALL_NURSE.value:
        return "간호사 호출 요청을 전달할게요. 잠시만 기다려주세요."

    if intent == Intent.INFO_REQUEST.value:
        answer = _search_answer(state.get("search_results"))
        return answer or "검색 결과를 확인하지 못했어요. 다시 한 번 질문해주세요."

    if intent == Intent.SMALL_TALK.value:
        if is_service_complaint_text(str(state.get("utterance") or "")):
            return "답변이 충분하지 않았네요. 다시 확인해서 말씀드릴게요."
        return "네, 말씀해주세요."

    return "요청을 정확히 이해하지 못했어요. 다시 한 번 말씀해주시겠어요?"


def _delivery_response_text(state: dict[str, Any]) -> str:
    entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
    target_object = str(entities.get("target_object") or "물건").strip()
    if target_object == "휴대폰":
        return "휴대폰 요청 확인했어요. 가져올 수 있도록 준비할게요."
    if target_object == "물":
        return "물 요청으로 확인했어요. 전달 준비가 이어질 수 있게 정리할게요."
    variants = (
        f"{target_object} 요청으로 확인했어요. 전달 준비가 이어질 수 있게 정리할게요.",
        f"{target_object} 쪽으로 요청을 넘겨서 다음 진행이 이어질 수 있게 할게요.",
        f"{target_object} 말씀하신 내용 기준으로 전달 절차를 진행할 수 있게 준비할게요.",
    )
    return variants[len(target_object) % len(variants)]


def _staff_message_response_text(state: dict[str, Any]) -> str:
    entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
    target_role = str(entities.get("target_role") or entities.get("targetRole") or "NURSE").upper()
    role_text = "의사 선생님" if target_role == "DOCTOR" else "간호사 선생님"
    utterance = str(state.get("utterance") or "")
    message_type = str(entities.get("message_type") or entities.get("messageType") or "")
    body_part = str(entities.get("body_part") or entities.get("bodyPart") or "").strip()
    if message_type in {"DISCOMFORT_REPORT", "SYMPTOM_REPORT"}:
        if body_part:
            return f"{body_part}가 불편하다고 기록해둘게요. 의료진이 확인할 수 있도록 전달하겠습니다."
        return "불편하신 증상을 기록해둘게요. 의료진이 확인할 수 있도록 전달하겠습니다."
    if any(keyword in utterance for keyword in ("퇴원", "수술", "먹어도", "복용", "검사 결과")):
        return f"{role_text}께 확인이 필요한 내용으로 보고 있어요. 전달할 수 있게 정리해둘게요."
    variants = (
        f"{role_text}께 전달할 내용으로 정리해둘게요.",
        f"{role_text}이 확인할 수 있게 요청 내용을 남길게요.",
        f"{role_text}께 전할 메모로 정리해서 다음 확인이 이어질 수 있게 할게요.",
    )
    return variants[len(utterance) % len(variants)]


def _nurse_call_response_text(state: dict[str, Any]) -> str:
    entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
    reason = str(entities.get("call_reason") or state.get("utterance") or "")
    urgency = str(state.get("urgency") or entities.get("urgency") or "HIGH").upper()
    if any(keyword in reason for keyword in ("너무", "심하게", "아파", "통증")):
        return "많이 불편하신 걸로 보여요. 간호사가 빠르게 확인할 수 있게 바로 요청 내용 정리할게요."
    if urgency == "EMERGENCY":
        return "급한 요청으로 보고 있어요. 간호사가 바로 확인할 수 있게 서둘러 넘길게요."
    variants = (
        "간호사가 확인할 수 있게 호출 요청을 바로 정리할게요.",
        "불편하신 내용이 전달될 수 있게 간호사 호출 요청으로 이어갈게요.",
        "간호사가 확인하러 올 수 있게 요청 내용을 곧바로 넘길게요.",
    )
    return variants[len(reason) % len(variants)]


def build_info_answer_draft(
    search_results: Any,
    *,
    expected_answer_type: str | None = None,
) -> str | None:
    answer = _search_answer(search_results, expected_answer_type=expected_answer_type)
    if not answer:
        return None
    return _format_info_answer_for_speech(answer, query=_search_query(search_results))


def validate_polish_preserves_draft_facts(
    draft_text: str, polished_text: str
) -> tuple[bool, str | None]:
    draft_facts = _extract_polish_guard_facts(draft_text)
    polished_facts = _extract_polish_guard_facts(polished_text)

    missing_dates = _missing_full_dates(draft_facts["dates"], polished_facts["dates"])
    if missing_dates:
        return False, f"missing_draft_date:{sorted(missing_dates)[0]}"

    extra_dates = _missing_full_dates(polished_facts["dates"], draft_facts["dates"])
    if extra_dates and _has_full_date(draft_facts["dates"]):
        return False, f"new_polished_date:{sorted(extra_dates)[0]}"

    missing_numbers = draft_facts["numbers"] - polished_facts["numbers"]
    if missing_numbers:
        return False, f"missing_draft_number:{sorted(missing_numbers)[0]}"

    extra_numbers = polished_facts["numbers"] - draft_facts["numbers"]
    if extra_numbers and draft_facts["numbers"]:
        return False, f"new_polished_number:{sorted(extra_numbers)[0]}"

    missing_teams = draft_facts["kbo_teams"] - polished_facts["kbo_teams"]
    if missing_teams:
        return False, f"missing_draft_kbo_team:{sorted(missing_teams)[0]}"

    extra_teams = polished_facts["kbo_teams"] - draft_facts["kbo_teams"]
    if extra_teams and draft_facts["kbo_teams"]:
        return False, f"new_polished_kbo_team:{sorted(extra_teams)[0]}"

    return True, None


def validate_info_answer_matches_expected_type(
    response_text: str,
    *,
    expected_answer_type: str | None = None,
    direct_answer: str | None = None,
) -> tuple[bool, str | None]:
    del direct_answer
    normalized_response = str(response_text or "").strip()
    if normalized_response in {
        _info_response_unavailable_text(),
        _default_info_request_error_text(),
    }:
        return False, "info_answer_unavailable"
    if _still_looks_like_raw_snippet(normalized_response):
        return False, "info_answer_contains_search_artifact"
    answer_type = normalize_expected_answer_type(expected_answer_type)
    text = _normalize_fact_guard_text(normalized_response)
    if answer_type == "schedule":
        if _looks_like_result_text(text):
            return False, "schedule_answer_contains_result_signal"
    if answer_type == "result":
        if _looks_like_schedule_text(text) and not _looks_like_result_text(text):
            return False, "result_answer_contains_schedule_signal"
    return True, None


def safe_info_answer_fallback(
    *,
    direct_answer: str | None = None,
    grounded_summary: str | None = None,
    draft_text: str | None = None,
    expected_answer_type: str | None = None,
) -> str:
    del direct_answer
    # The deterministic draft has already passed through the speech formatter.
    # Prefer it over raw grounded text so a rejected polish response cannot
    # reintroduce search-result markup or snippet fragments.
    for candidate in (draft_text, grounded_summary):
        if not isinstance(candidate, str) or not candidate.strip():
            continue
        text = _ensure_info_sentence_ending(_limit_info_answer(candidate.strip()))
        valid, _ = validate_info_answer_matches_expected_type(
            text,
            expected_answer_type=expected_answer_type,
        )
        if valid:
            return text
    return _info_response_unavailable_text()


def _extract_polish_guard_facts(text: str) -> dict[str, set[str]]:
    normalized = _normalize_fact_guard_text(text)
    return {
        "numbers": _extract_guard_numbers(normalized),
        "dates": _extract_guard_dates(normalized),
        "kbo_teams": _extract_kbo_teams(normalized),
    }


def _date_key(value: str) -> str | None:
    text = re.sub(r"\s+", "", str(value or ""))
    match = re.fullmatch(r"\d{4}[./-](\d{1,2})[./-](\d{1,2})", text)
    if match:
        return f"{int(match.group(1)):02d}{int(match.group(2)):02d}"
    match = re.fullmatch(r"(\d{1,2})월(\d{1,2})일", text)
    if match:
        return f"{int(match.group(1)):02d}{int(match.group(2)):02d}"
    return None


def _has_full_date(dates: set[str]) -> bool:
    return any(_date_key(date) for date in dates)


def _missing_full_dates(source_dates: set[str], reference_dates: set[str]) -> set[str]:
    reference_keys = {key for date in reference_dates if (key := _date_key(date))}
    missing: set[str] = set()
    for date in source_dates:
        if date in reference_dates:
            continue
        key = _date_key(date)
        if key is None:
            continue
        if key in reference_keys:
            continue
        missing.add(date)
    return missing


def _normalize_fact_guard_text(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _extract_guard_numbers(text: str) -> set[str]:
    masked = _mask_date_and_time_tokens(text)
    tokens = set()
    for match in re.finditer(r"(?<![\d.])\d+(?:,\d{3})*(?:\.\d+)?(?![\d.])", masked):
        tokens.add(match.group(0).replace(",", ""))
    return tokens


def _mask_date_and_time_tokens(text: str) -> str:
    masked = re.sub(r"\d{4}[./-]\d{1,2}[./-]\d{1,2}", " ", text)
    masked = re.sub(r"\d{1,2}\s*월\s*\d{1,2}\s*일", " ", masked)
    masked = re.sub(r"\d{1,2}\s*월(?!\d)", " ", masked)
    masked = re.sub(r"\d{1,2}\s*일(?!\d)", " ", masked)
    masked = re.sub(r"\d{1,2}\s*시\s*\d{1,2}\s*분", " ", masked)
    masked = re.sub(r"\d{1,2}\s*시(?!\d)", " ", masked)
    masked = re.sub(r"\d{1,2}\s*분(?!\d)", " ", masked)
    masked = re.sub(r"\b\d{1,2}:\d{2}\b", " ", masked)
    masked = re.sub(r"\b\d{4}\s*년", " ", masked)
    return masked


def _extract_guard_dates(text: str) -> set[str]:
    date_patterns = (
        r"\d{4}[./-]\d{1,2}[./-]\d{1,2}",
        r"\d{1,2}\s*월\s*\d{1,2}\s*일",
        r"\d{1,2}\s*월",
        r"\d{1,2}\s*일",
        r"(?:오늘|내일|모레|어제|이번\s*주|다음\s*주|지난\s*주)",
    )
    dates: set[str] = set()
    for pattern in date_patterns:
        for match in re.finditer(pattern, text):
            dates.add(re.sub(r"\s+", "", match.group(0)))
    return dates


def _extract_kbo_teams(text: str) -> set[str]:
    compact = re.sub(r"\s+", "", text).lower()
    teams: set[str] = set()
    for canonical, aliases in KBO_TEAM_ALIASES.items():
        if any(alias.lower() in compact for alias in aliases):
            teams.add(canonical)
    return teams


def _search_answer(
    search_results: Any,
    *,
    expected_answer_type: str | None = None,
) -> str | None:
    if not isinstance(search_results, dict) or not search_results.get("success"):
        return None
    query = _search_query(search_results)
    candidates: list[tuple[str, str]] = []

    direct_answer = _normalize_search_text(
        search_results.get("directAnswer") or search_results.get("direct_answer"),
        query=query,
    )
    if direct_answer:
        candidates.append(("direct", direct_answer))

    grounded_summary = _normalize_search_text(search_results.get("groundedSummary"), query=query)
    if grounded_summary:
        candidates.append(("grounded", grounded_summary))

    answer = _normalize_search_text(search_results.get("answer"), query=query)
    if answer:
        candidates.append(("answer", answer))

    results = search_results.get("results")
    if isinstance(results, list):
        snippet_answer = _best_snippet_answer(
            results,
            query=query,
            expected_answer_type=expected_answer_type,
        )
        if snippet_answer:
            candidates.append(("snippet", snippet_answer))

    if not candidates:
        return None

    best_source, best_text = max(
        candidates,
        key=lambda item: _search_answer_score(
            item[1],
            query=query,
            source=item[0],
            expected_answer_type=expected_answer_type,
        ),
    )
    del best_source
    return _limit_info_answer(best_text, query=query)


def safe_response_text(response_text: Any, fallback_response_text: str) -> str:
    if not isinstance(response_text, str):
        return fallback_response_text
    cleaned = unwrap_response_text(response_text).strip()
    if not cleaned:
        return fallback_response_text
    if any(claim in cleaned for claim in BANNED_COMPLETION_CLAIMS):
        return _replace_completion_claims(cleaned, fallback_response_text)
    return cleaned


def sanitize_info_response_text(
    response_text: Any,
    fallback_response_text: str,
    *,
    query: str = "",
) -> str:
    cleaned = safe_response_text(response_text, fallback_response_text).strip()
    if not cleaned:
        return _info_response_unavailable_text()

    sanitized = _sanitize_info_surface_text(cleaned)
    if not sanitized:
        return _info_response_unavailable_text()

    formatted = (
        _format_info_answer_for_speech(sanitized, query=query)
        if info_answer_needs_polish(sanitized)
        else sanitized
    )
    formatted = _sanitize_info_surface_text(formatted)
    if not formatted:
        return _info_response_unavailable_text()

    limited = _ensure_info_sentence_ending(_limit_info_answer(formatted))
    if _still_looks_like_raw_snippet(limited):
        return _info_response_unavailable_text()
    return limited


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


def _sanitize_info_surface_text(text: str) -> str:
    normalized = unwrap_response_text(text)
    normalized = normalized.replace("\r", " ").replace("\n", " ")
    normalized = re.sub(r"\[\[\s*([^\]]+?)\s*\]\]", r"\1", normalized)
    normalized = re.sub(r"\[!\s*", "", normalized)
    normalized = re.sub(r"^\s*#+\s*", "", normalized)
    normalized = re.sub(r"[|·•]+", " ", normalized)
    normalized = normalized.replace("[", " ").replace("]", " ")
    normalized = re.sub(r"\s+", " ", normalized).strip(" -:;,/")
    if not normalized:
        return ""
    if not _still_looks_like_raw_snippet(normalized) and re.search(r"[.!?](?:\s|$)", normalized):
        return normalized.strip()

    fragments = _split_search_fragments(normalized)
    cleaned_fragments = []
    for fragment in fragments:
        cleaned = _clean_info_response_fragment(fragment)
        if cleaned:
            cleaned_fragments.append(cleaned)
    if not cleaned_fragments:
        return ""
    normalized = " ".join(cleaned_fragments)
    normalized = re.sub(r"\s+", " ", normalized).strip(" -:;,/")
    return normalized


def _clean_info_response_fragment(fragment: str) -> str | None:
    text = re.sub(r"^\s*#+\s*", "", fragment.strip())
    text = re.sub(r"\s+", " ", text).strip(" -:;,./")
    if not text:
        return None
    if any(keyword in text for keyword in SEARCH_UI_ARTIFACT_KEYWORDS):
        return None
    if _looks_like_source_or_url_fragment(text):
        return None
    if _looks_like_ui_fragment(text):
        return None
    return text


def _still_looks_like_raw_snippet(text: str) -> bool:
    normalized = text.strip()
    if not normalized:
        return True
    if any(token in normalized for token in ("[", "]", "[!", "[[")):
        return True
    if normalized.startswith("##"):
        return True
    if any(keyword in normalized for keyword in SEARCH_UI_ARTIFACT_KEYWORDS):
        return True
    if _looks_like_source_or_url_fragment(normalized):
        return True
    if re.search(r"(?:^|\s)(?:클릭|탭|버튼|메뉴|등록|삭제)(?:\s|$)", normalized):
        return True
    return False


def _info_response_unavailable_text() -> str:
    return "확인된 내용이 충분하지 않아 정확히 답하기 어려워요. 다시 말씀해주시면 한 번 더 확인해볼게요."


def _default_info_request_error_text() -> str:
    return "지금은 필요한 정보를 바로 확인하지 못했어요. 다시 한 번 질문해주시겠어요?"


def build_info_request_fallback_text(reason: str | None) -> str:
    if reason == SearchFallbackReason.USER_QUERY_UNCLEAR.value:
        return "질문이 조금 넓어서 바로 답하기 어려워요. 알고 싶은 주제나 범위를 조금만 더 구체적으로 말해주시면 찾아볼게요."
    if reason == SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value:
        return "검색 결과에서 요청하신 정보를 충분히 확인하지 못했어요. 키워드를 조금 더 구체적으로 말해주시면 다시 찾아볼게요."
    if reason == SearchFallbackReason.ANSWER_UNSUPPORTED_BY_RESULTS.value:
        return "검색 결과에 일부 단서는 있었지만 답으로 확정할 만큼 근거가 충분하지 않았어요."
    if reason == SearchFallbackReason.SEARCH_PROVIDER_ERROR.value:
        return "검색 서비스 연결에 문제가 있어서 지금은 정보를 확인하지 못했어요."
    if reason == SearchFallbackReason.SEARCH_TIMEOUT.value:
        return "검색 응답이 늦어져서 지금은 정보를 확인하지 못했어요. 잠시 뒤 다시 시도해주세요."
    return _default_info_request_error_text()


def _ensure_info_sentence_ending(text: str) -> str:
    normalized = text.strip()
    if not normalized:
        return normalized
    if normalized.endswith((".", "!", "?")):
        return normalized
    return normalized + "."


def _info_request_error_response(state: dict[str, Any]) -> str:
    query = _search_query(state.get("search_results")) or _state_query(state)
    if _looks_like_weather_query(query):
        return "날씨 정보를 바로 확인하지 못했어요. 잠시 후 다시 물어봐주세요."
    if any(keyword in query for keyword in ("주식", "주가", "현재가", "시세")):
        return "지금은 해당 종목의 현재가를 정확히 확인하지 못했어요. 종목명을 다시 말씀해주시거나 잠시 후 다시 물어봐주세요."
    return _default_info_request_error_text()


def _best_snippet_answer(
    results: list[dict[str, Any]],
    *,
    query: str,
    expected_answer_type: str | None = None,
) -> str | None:
    snippet_candidates = [
        _normalize_search_text(item.get("snippet"), query=query)
        for item in results
        if isinstance(item, dict)
    ]
    ranked = sorted(
        [text for text in snippet_candidates if text],
        key=lambda text: _search_answer_score(
            text,
            query=query,
            source="snippet",
            expected_answer_type=expected_answer_type,
        ),
        reverse=True,
    )
    if not ranked:
        return None
    selected: list[str] = []
    for text in ranked:
        if any(text in existing or existing in text for existing in selected):
            continue
        selected.append(text)
        if len(selected) == 2:
            break
    return " ".join(selected)


def _normalize_search_text(value: Any, *, query: str) -> str | None:
    if not isinstance(value, str):
        return None
    text = unwrap_response_text(value)
    text = re.sub(r"^#+\s*", "", text.strip())
    text = re.sub(r"\s+", " ", text)
    fragments = _split_search_fragments(text)
    cleaned_fragments = [
        _clean_search_fragment(fragment, query=query)
        for fragment in fragments
        if fragment.strip()
    ]
    filtered = [fragment for fragment in cleaned_fragments if fragment]
    if not filtered:
        return None
    normalized = " ".join(filtered).strip()
    normalized = re.sub(r"\s+", " ", normalized)
    if _is_generic_search_placeholder(normalized):
        return None
    return normalized


def _split_search_fragments(text: str) -> list[str]:
    fragments = re.split(r"(?<=[.!?])\s+|\s*[|•]\s*|\n+", text)
    return [fragment.strip() for fragment in fragments if fragment.strip()]


def _clean_search_fragment(fragment: str, *, query: str) -> str | None:
    text = re.sub(r"^#+\s*", "", fragment.strip())
    text = re.sub(r"\s+", " ", text)
    if not text:
        return None
    if any(keyword in text for keyword in SEARCH_UI_ARTIFACT_KEYWORDS):
        return None
    if _looks_like_source_or_url_fragment(text):
        return None
    if _looks_like_weather_query(query) and text in {"날씨", "날씨.", "weather", "weather."}:
        return None
    if _looks_like_ui_fragment(text):
        return None
    return text


def _looks_like_source_or_url_fragment(text: str) -> bool:
    normalized = str(text or "").strip()
    if not normalized:
        return False
    lowered = normalized.lower()
    if re.search(r"https?://|www\.|[a-z0-9.-]+\.(?:com|co\.kr|kr|net|org)(?:[/\s).]|$)", lowered):
        return True
    if len(normalized) <= 80 and any(
        keyword.lower() in lowered for keyword in SEARCH_SOURCE_ARTIFACT_KEYWORDS
    ):
        has_answer_signal = bool(
            re.search(
                r"(?:상대|상대팀|일정|경기|결과|스코어|예정|시간|장소|날씨|기온|주가|환율|조편성|예선조)",
                normalized,
            )
        )
        if not has_answer_signal:
            return True
    return False


def _looks_like_ui_fragment(text: str) -> bool:
    lowered = text.lower()
    if lowered.startswith("## ") and len(text) < 24:
        return True
    if text.endswith("입니다") and "클릭" in text:
        return True
    if re.fullmatch(r"[#\-\s]*(날씨|weather)[.!]?", lowered):
        return True
    return False


def _is_generic_search_placeholder(text: str) -> bool:
    lowered = text.strip().lower()
    return lowered in {"날씨", "날씨.", "weather", "weather.", "검색 결과"}


def _search_answer_score(
    text: str,
    *,
    query: str,
    source: str,
    expected_answer_type: str | None = None,
) -> int:
    score = min(len(text), 240)
    answer_type = normalize_expected_answer_type(expected_answer_type)
    if source == "direct":
        score += 450 if answer_type == "summary" else 600
    if source == "grounded":
        score += 650 if answer_type == "summary" else 500
    if source == "answer":
        score += 5
    if re.search(r"\d", text):
        score += 8
    if any(punct in text for punct in ".!?"):
        score += 4
    if _looks_like_weather_query(query):
        if any(keyword in text for keyword in WEATHER_ANSWER_KEYWORDS):
            score += 20
        if re.search(r"\d+\s*(?:도|°|%)", text):
            score += 10
    if answer_type:
        terms = ANSWER_TYPE_TERMS.get(answer_type, {})
        for term in terms.get("prefer", ()):
            if term and term in text:
                score += 18
        for term in terms.get("avoid", ()):
            if term and term in text:
                score -= 35
    if answer_type == "schedule" and _looks_like_result_text(text):
        score -= 120
    if answer_type == "result" and _looks_like_schedule_text(text):
        score -= 80
    return score


def normalize_expected_answer_type(value: str | None) -> str | None:
    normalized = str(value or "").strip().lower()
    if not normalized:
        return None
    normalized = ANSWER_TYPE_ALIASES.get(normalized, normalized)
    return normalized if normalized in BROAD_EXPECTED_ANSWER_TYPES else None


def _looks_like_result_text(text: str) -> bool:
    if "경기 결과" in text or "스코어" in text or "몇 대 몇" in text:
        return True
    for match in SCORE_PATTERN_RE.finditer(text):
        if not CLOCK_TIME_PATTERN_RE.fullmatch(match.group(0)):
            return True
    return False


def _looks_like_schedule_text(text: str) -> bool:
    return any(term in text for term in ("다음 경기", "예정", "일정", "방송 예정"))


def _limit_info_answer(text: str, *, query: str = "") -> str:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]
    if not sentences:
        return text.strip()
    if len(sentences) <= 2:
        return " ".join(sentences)

    date_anchors = _info_answer_date_anchors(query)
    if date_anchors:
        for idx, sentence in enumerate(sentences):
            normalized = _normalize_for_anchor_match(sentence)
            if any(anchor and anchor in normalized for anchor in date_anchors):
                window_end = min(len(sentences), idx + 3)
                return " ".join(sentences[idx:window_end])

    return " ".join(sentences[:2])


def _info_answer_date_anchors(query: str) -> list[str]:
    if not isinstance(query, str) or not query.strip():
        return []
    normalized_query = re.sub(r"\s+", " ", query.strip())
    anchors: set[str] = set()
    for match in re.finditer(r"(\d{4})[./-](\d{1,2})[./-](\d{1,2})", normalized_query):
        year, month, day = match.group(1), int(match.group(2)), int(match.group(3))
        anchors.add(f"{year}-{month:02d}-{day:02d}")
        anchors.add(f"{month}월{day}일")
    for match in re.finditer(r"(\d{1,2})\s*월\s*(\d{1,2})\s*일", normalized_query):
        month, day = int(match.group(1)), int(match.group(2))
        anchors.add(f"{month}월{day}일")
    return sorted(anchors)


def _normalize_for_anchor_match(text: str) -> str:
    if not isinstance(text, str):
        return ""
    normalized = text.replace(".", "-").replace("/", "-")
    return re.sub(r"\s+", "", normalized)


def info_answer_needs_polish(text: str | None) -> bool:
    if not isinstance(text, str):
        return True
    normalized = text.strip()
    if not normalized:
        return True
    if any(token in normalized for token in ("[", "]", "[!", "[[")):
        return True
    if any(keyword in normalized for keyword in SEARCH_UI_ARTIFACT_KEYWORDS):
        return True
    if re.search(r"(^|[.!?]\s*)(오늘|내일|모레)\s+\S+$", normalized):
        return True
    if not re.search(r"(요|니다|예요|이에요|습니다|와요|내려요|불어요)[.!?]?$", normalized):
        return True
    return False


def search_results_need_polish(search_results: Any) -> bool:
    if not isinstance(search_results, dict):
        return False
    answer = search_results.get("answer")
    if isinstance(answer, str):
        normalized = answer.strip()
        if any(token in normalized for token in ("[", "]", "[!", "[[")):
            return True
        if any(keyword in normalized for keyword in SEARCH_UI_ARTIFACT_KEYWORDS):
            return True
        if normalized.startswith("##"):
            return True
    return False


def _search_query(search_results: Any) -> str:
    if not isinstance(search_results, dict):
        return ""
    query = search_results.get("query")
    return query.strip() if isinstance(query, str) else ""


def _state_query(state: dict[str, Any]) -> str:
    entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
    query = entities.get("query")
    if isinstance(query, str) and query.strip():
        return query.strip()
    utterance = state.get("utterance")
    return utterance.strip() if isinstance(utterance, str) else ""


def _looks_like_weather_query(query: str) -> bool:
    lowered = query.lower()
    return any(keyword in query for keyword in WEATHER_QUERY_KEYWORDS) or "weather" in lowered


def _format_info_answer_for_speech(text: str, *, query: str) -> str:
    normalized = text.strip()
    if _looks_like_weather_query(query):
        return _format_weather_answer(normalized)
    return _format_general_info_answer(normalized)


def _format_weather_answer(text: str) -> str:
    normalized = text.strip()
    normalized = re.sub(r"^\[+!*\s*", "", normalized)
    normalized = re.sub(r"^\[+[^]]+\]+\s*", "", normalized)
    normalized = re.sub(r"^날씨\s*[:\-]?\s*", "", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"\s+", " ", normalized).strip(" .")
    if normalized.startswith("오늘 ") and not re.match(r"오늘\s+\S+은\b", normalized):
        normalized = "오늘은 " + normalized[len("오늘 ") :]
    region_pattern = (
        r"(전국|중부|남부|수도권|서울|경기|강원|충청|호남|영남|제주)(?:에는|에)?\s*"
        r"(약한\s*)?(비|눈)"
    )
    normalized = re.sub(
        region_pattern,
        lambda match: (
            f"{match.group(1)}에는 "
            f"{(match.group(2) or '').strip() + ' ' if match.group(2) else ''}"
            f"{match.group(3)}가 와요"
        ).replace("  ", " "),
        normalized,
    )
    normalized = re.sub(r"(약한\s*비|비)(?!가|가\s|가와|가 와|가와요|가 와요)", r"\1가 와요", normalized)
    normalized = re.sub(r"(약한\s*눈|눈)(?!이|이\s|이와|이 와|이와요|이 와요)", r"\1이 와요", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip(" .")
    if not normalized:
        return "날씨 정보를 다시 확인해서 알려드릴게요."
    if re.search(r"(요|니다|예요|이에요|습니다|와요|내려요|불어요)$", normalized):
        return normalized + "."
    if any(keyword in normalized for keyword in WEATHER_ANSWER_KEYWORDS):
        return normalized + "예요."
    return "오늘 날씨 정보를 확인해보니 " + normalized + "예요."


def _format_general_info_answer(text: str) -> str:
    normalized = re.sub(r"\s+", " ", text).strip(" .")
    if not normalized:
        return "지금은 필요한 정보를 바로 확인하지 못했어요."
    if re.search(r"(요|니다|예요|이에요|습니다|와요|내려요|불어요)$", normalized):
        return normalized + "."
    if re.search(r"(이다|합니다|됩니다|있습니다|없습니다)$", normalized):
        return normalized + "."
    if len(normalized) <= 36:
        return normalized + "예요."
    return normalized + "라고 해요."
