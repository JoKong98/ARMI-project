from __future__ import annotations

import json
import re
from typing import Any

from app.schemas.enums import Intent

BANNED_COMPLETION_CLAIMS: tuple[str, ...] = (
    "저장 완료",
    "기록 완료",
    "호출 완료",
    "전달 완료",
    "처리가 완료",
    "가져왔",
    "가져다",
    "실행했",
    "오고 있",
)

_SUPPORTED_ANSWER_TYPES = {
    "current_status",
    "definition",
    "forecast",
    "how_to",
    "list",
    "numeric_value",
    "reason",
    "result",
    "schedule",
    "sports_opponent",
    "summary",
}

_ANSWER_TYPE_ALIASES = {
    "factual_answer": "summary",
    "finance_quote": "numeric_value",
    "match_opponent": "sports_opponent",
    "match_result": "result",
    "news_summary": "summary",
    "opponent": "sports_opponent",
    "price": "numeric_value",
    "stock_price": "numeric_value",
    "weather": "current_status",
}


def build_response_text(state: dict[str, Any]) -> str:
    """Return a data-derived response seed without intent-specific wording templates."""
    existing_response = _string_or_none(state.get("response_text"))
    if existing_response:
        return unwrap_response_text(existing_response)

    if state.get("intent") == Intent.INFO_REQUEST.value:
        answer = build_info_answer_draft(state.get("search_results"))
        if answer:
            return answer

    search_answer = build_info_answer_draft(state.get("search_results"))
    if search_answer:
        return search_answer

    entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
    for key in ("target_object", "message", "staff_message", "call_reason", "system_command", "query"):
        value = _string_or_none(entities.get(key))
        if value:
            return unwrap_response_text(value)

    for key in ("error_code", "intent", "task_type"):
        value = _string_or_none(state.get(key))
        if value:
            return unwrap_response_text(value)

    return ""


def build_info_answer_draft(
    search_results: Any,
    *,
    expected_answer_type: str | None = None,
) -> str | None:
    del expected_answer_type
    answer = _search_answer(search_results)
    return _ensure_info_sentence_ending(answer) if answer else None


def validate_polish_preserves_draft_facts(
    draft_text: str, polished_text: str
) -> tuple[bool, str | None]:
    draft_facts = _extract_guard_facts(draft_text)
    polished_facts = _extract_guard_facts(polished_text)

    missing_numbers = draft_facts["numbers"] - polished_facts["numbers"]
    if missing_numbers:
        return False, f"missing_draft_number:{sorted(missing_numbers)[0]}"

    extra_numbers = polished_facts["numbers"] - draft_facts["numbers"]
    if extra_numbers and draft_facts["numbers"]:
        return False, f"new_polished_number:{sorted(extra_numbers)[0]}"

    missing_dates = draft_facts["dates"] - polished_facts["dates"]
    if missing_dates:
        return False, f"missing_draft_date:{sorted(missing_dates)[0]}"

    extra_dates = polished_facts["dates"] - draft_facts["dates"]
    if extra_dates and draft_facts["dates"]:
        return False, f"new_polished_date:{sorted(extra_dates)[0]}"

    return True, None


def validate_info_answer_matches_expected_type(
    response_text: str,
    *,
    expected_answer_type: str | None = None,
    direct_answer: str | None = None,
) -> tuple[bool, str | None]:
    del expected_answer_type
    direct = _normalize_guard_text(direct_answer)
    text = _normalize_guard_text(response_text)
    if direct and direct not in text:
        return False, "missing_direct_answer"
    return True, None


def safe_info_answer_fallback(
    *,
    direct_answer: str | None = None,
    grounded_summary: str | None = None,
    draft_text: str | None = None,
    expected_answer_type: str | None = None,
) -> str:
    del expected_answer_type
    for candidate in (grounded_summary, direct_answer, draft_text):
        text = _string_or_none(candidate)
        if text:
            return _ensure_info_sentence_ending(_limit_info_answer(text))
    return ""


def safe_response_text(response_text: Any, fallback_response_text: str) -> str:
    if not isinstance(response_text, str):
        return fallback_response_text
    cleaned = unwrap_response_text(response_text).strip()
    if not cleaned:
        return fallback_response_text
    if _contains_banned_completion_claim(cleaned):
        return fallback_response_text
    return cleaned


def sanitize_info_response_text(
    response_text: Any,
    fallback_response_text: str,
    *,
    query: str = "",
) -> str:
    del query
    cleaned = safe_response_text(response_text, fallback_response_text).strip()
    sanitized = _sanitize_surface_text(cleaned)
    if sanitized:
        return _ensure_info_sentence_ending(_limit_info_answer(sanitized))
    return _ensure_info_sentence_ending(_limit_info_answer(fallback_response_text))


def unwrap_response_text(response_text: str) -> str:
    text = str(response_text or "").strip()
    parsed_text = _parse_response_text_json(text)
    if parsed_text is not None:
        return unwrap_response_text(parsed_text)

    unfenced = _strip_code_fence(text)
    if unfenced != text:
        parsed_unfenced = _parse_response_text_json(unfenced)
        if parsed_unfenced is not None:
            return unwrap_response_text(parsed_unfenced)
        return unfenced.strip()

    return text


def build_info_request_fallback_text(reason: str | None) -> str:
    return str(reason or "").strip()


def normalize_expected_answer_type(value: str | None) -> str | None:
    normalized = str(value or "").strip().lower()
    if not normalized:
        return None
    normalized = _ANSWER_TYPE_ALIASES.get(normalized, normalized)
    return normalized if normalized in _SUPPORTED_ANSWER_TYPES else None


def info_answer_needs_polish(text: str | None) -> bool:
    if not isinstance(text, str) or not text.strip():
        return True
    return _still_looks_like_raw_snippet(text) or not text.strip().endswith((".", "!", "?"))


def search_results_need_polish(search_results: Any) -> bool:
    if not isinstance(search_results, dict):
        return False
    for key in ("answer", "directAnswer", "direct_answer", "groundedSummary", "grounded_summary"):
        text = _string_or_none(search_results.get(key))
        if text and _still_looks_like_raw_snippet(text):
            return True
    return False


def _search_answer(search_results: Any) -> str | None:
    if not isinstance(search_results, dict) or not search_results.get("success"):
        return None

    for key in ("directAnswer", "direct_answer", "groundedSummary", "grounded_summary", "answer"):
        text = _normalize_search_text(search_results.get(key))
        if text:
            return _limit_info_answer(text)

    results = search_results.get("results")
    if not isinstance(results, list):
        return None

    snippets: list[str] = []
    for item in results:
        if not isinstance(item, dict):
            continue
        snippet = _normalize_search_text(item.get("snippet"))
        if snippet:
            snippets.append(snippet)
        if len(snippets) >= 2:
            break

    if not snippets:
        return None
    return _limit_info_answer(" ".join(snippets))


def _normalize_search_text(value: Any) -> str | None:
    text = _string_or_none(value)
    if not text:
        return None
    sanitized = _sanitize_surface_text(text)
    if not sanitized or _still_looks_like_raw_snippet(sanitized):
        return None
    return sanitized


def _sanitize_surface_text(text: str) -> str:
    normalized = unwrap_response_text(text)
    normalized = normalized.replace("\r", " ").replace("\n", " ")
    normalized = re.sub(r"\[\[\s*([^\]]+?)\s*\]\]", r"\1", normalized)
    normalized = re.sub(r"\[!\s*", "", normalized)
    normalized = re.sub(r"^\s*#+\s*", "", normalized)
    normalized = re.sub(r"[|*]+", " ", normalized)
    normalized = normalized.replace("[", " ").replace("]", " ")
    normalized = re.sub(r"\s+", " ", normalized).strip(" -:;,/")
    return normalized


def _still_looks_like_raw_snippet(text: str) -> bool:
    normalized = str(text or "").strip()
    if not normalized:
        return True
    if any(token in normalized for token in ("[", "]", "[!", "[[", "##", "|")):
        return True
    if re.search(r"(?:^|\s)(?:click|tab|button|menu)(?:\s|$)", normalized, flags=re.IGNORECASE):
        return True
    return False


def _limit_info_answer(text: str) -> str:
    stripped = re.sub(r"\s+", " ", unwrap_response_text(text)).strip()
    if not stripped:
        return ""
    pieces = _split_sentences(stripped)
    return " ".join(pieces[:2]).strip() if pieces else stripped


def _split_sentences(text: str) -> list[str]:
    pieces = re.split(r"(?<=[.!?])\s+", text.strip())
    return [piece.strip() for piece in pieces if piece.strip()]


def _ensure_info_sentence_ending(text: str | None) -> str:
    normalized = str(text or "").strip()
    if not normalized or normalized.endswith((".", "!", "?")):
        return normalized
    return normalized + "."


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


def _extract_guard_facts(text: str) -> dict[str, set[str]]:
    normalized = _normalize_guard_text(text)
    return {
        "numbers": _extract_numbers(normalized),
        "dates": _extract_dates(normalized),
        "entities": set(),
    }


def _normalize_guard_text(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _extract_numbers(text: str) -> set[str]:
    tokens: set[str] = set()
    for match in re.finditer(r"(?<![\d.])[+-]?\d+(?:,\d{3})*(?:\.\d+)?%?(?![\d.])", text):
        tokens.add(match.group(0).replace(",", ""))
    for match in re.finditer(r"\b\d+\s*[:\-]\s*\d+\b", text):
        tokens.add(re.sub(r"\s+", "", match.group(0)))
    return tokens


def _extract_dates(text: str) -> set[str]:
    dates: set[str] = set()
    patterns = (
        r"\d{4}[./-]\d{1,2}[./-]\d{1,2}",
        r"\d{1,2}\s*[\./-]\s*\d{1,2}",
    )
    for pattern in patterns:
        for match in re.finditer(pattern, text):
            dates.add(re.sub(r"\s+", "", match.group(0)))
    return dates


def _contains_banned_completion_claim(text: str) -> bool:
    return any(claim in text for claim in BANNED_COMPLETION_CLAIMS)


def _string_or_none(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped or None
