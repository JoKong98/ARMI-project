from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from app.schemas.enums import Intent

BANNED_COMPLETION_CLAIMS: tuple[str, ...] = (
    "저장 완료",
    "기록 완료",
    "호출 완료",
    "전달 완료",
    "처리가 완료",
    "가져왔어요",
    "가져왔습니다",
    "전달했습니다",
    "실행했습니다",
    "호출했습니다",
)

_SUPPORTED_ANSWER_TYPES = {
    "current_status",
    "definition",
    "forecast",
    "how_to",
    "action_ack",
    "list",
    "numeric_value",
    "reason",
    "result",
    "schedule",
    "sports_opponent",
    "summary",
}

_DOMAIN_REQUIRED_FIELDS: dict[tuple[str, str], tuple[str, ...]] = {
    ("finance", "numeric_value"): ("target", "value", "unit", "asOf", "sourceTitle"),
    ("sports", "sports_opponent"): ("team", "opponent", "matchDate", "sourceTitle"),
    ("sports", "schedule"): ("matchDate", "sourceTitle"),
    ("sports", "result"): ("score", "sourceTitle"),
    ("weather", "forecast"): ("location", "date", "condition", "sourceTitle"),
    ("weather", "current_status"): ("location", "condition", "sourceTitle"),
    ("news", "summary"): ("headline", "summary", "sourceTitle"),
    ("general_knowledge", "definition"): ("term", "definition", "sourceTitle"),
    ("general", "definition"): ("term", "definition", "sourceTitle"),
    ("technical_how_to", "how_to"): ("goal", "steps"),
    ("health_info", "current_status"): ("content",),
    ("robot_action", "action_ack"): ("intent", "policy", "plannedActions"),
}

_UNTRUSTED_NUMERIC_DOMAINS = (
    "instagram.com",
    "threads.net",
    "tiktok.com",
    "facebook.com",
    "blog.naver.com",
    "m.blog.naver.com",
)

_SPORTS_RESULT_WORDS = ("score", "result", "win", "loss", "final", "스코어", "결과", "승", "패")
_SPORTS_SCHEDULE_WORDS = ("schedule", "fixture", "vs", "game", "match", "일정", "경기", "상대", "예정")
_WEATHER_WORDS = ("맑", "흐림", "비", "눈", "기온", "온도", "날씨", "강수", "sunny", "cloud", "rain", "snow")
_NEWS_DOMAINS = ("news", "kbs", "mbc", "sbs", "yna", "ytn", "hani", "joongang", "chosun", "donga")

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
        search_validation = (
            state.get("search_validation") if isinstance(state.get("search_validation"), dict) else {}
        )
        search_plan = state.get("search_plan") if isinstance(state.get("search_plan"), dict) else {}
        search_payload = (
            state.get("search_payload") if isinstance(state.get("search_payload"), dict) else {}
        )
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        answer = build_info_answer_draft(
            state.get("search_results"),
            expected_answer_type=_first_text(
                state.get("expected_answer_type"),
                search_validation.get("expected_answer_type"),
                search_validation.get("expectedAnswerType"),
                search_plan.get("expectedAnswerType"),
                search_plan.get("expected_answer_type"),
                search_payload.get("expectedAnswerType"),
            ),
            query=_first_text(
                state.get("query"),
                entities.get("query"),
                search_payload.get("query"),
                state.get("utterance"),
            ),
            domain_category=_first_text(
                state.get("domain_category"),
                search_validation.get("domain_category"),
                search_validation.get("domainCategory"),
                search_plan.get("domainCategory"),
                search_plan.get("domain_category"),
                search_payload.get("domainCategory"),
            ),
            target=_first_text(
                state.get("target"),
                entities.get("target"),
                search_payload.get("target"),
            ),
            metadata=search_payload.get("metadata") if isinstance(search_payload.get("metadata"), dict) else None,
        )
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
    query: str | None = None,
    domain_category: str | None = None,
    target: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> str | None:
    evidence = None
    normalized_answer_type = normalize_expected_answer_type(expected_answer_type)
    if _should_use_structured_evidence(
        search_results,
        normalized_answer_type,
        domain_category=domain_category,
        query=query,
        target=target,
        metadata=metadata,
    ):
        evidence = build_info_evidence(
            search_results,
            query=query,
            domain_category=domain_category,
            expected_answer_type=normalized_answer_type,
            target=target,
            metadata=metadata,
        )
        evidence_answer = _answer_from_evidence(evidence)
        if evidence_answer:
            return _ensure_info_sentence_ending(evidence_answer)
        if _evidence_requires_fact_only_answer(evidence):
            return None
        if _answer_type_requires_fact_only(normalized_answer_type):
            return None

    answer = _search_answer(search_results)
    return _ensure_info_sentence_ending(answer) if answer else None


def build_info_evidence(
    search_results: Any,
    *,
    query: str | None = None,
    domain_category: str | None = None,
    expected_answer_type: str | None = None,
    target: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Build a compact evidence object from search result titles/snippets."""
    if not isinstance(search_results, dict) or not search_results.get("success"):
        return None

    existing = search_results.get("evidence")
    if isinstance(existing, dict) and existing.get("facts") is not None:
        return existing

    query_text = _first_text(query, search_results.get("query"))
    metadata = _merged_metadata(search_results, metadata)
    answer_type = normalize_expected_answer_type(
        _first_text(
            expected_answer_type,
            search_results.get("expectedAnswerType"),
            search_results.get("expected_answer_type"),
            _metadata_value(metadata, "expectedAnswerType", "expected_answer_type"),
        )
    ) or _infer_answer_type(query_text, search_results)
    domain = _normalize_domain(
        _first_text(
            domain_category,
            search_results.get("domainCategory"),
            search_results.get("domain_category"),
            _metadata_value(metadata, "domainCategory", "domain_category"),
        )
    ) or _infer_domain(query_text, answer_type, search_results)
    target_text = _first_text(
        target,
        search_results.get("target"),
        _metadata_value(metadata, "target"),
        _infer_target(query_text, domain=domain, answer_type=answer_type),
    )

    sources = _build_sources(search_results, metadata=metadata)
    facts = _extract_facts(
        domain=domain,
        answer_type=answer_type,
        query=query_text,
        target=target_text,
        sources=sources,
        metadata=metadata,
    )
    validation = _validate_evidence(
        domain=domain,
        answer_type=answer_type,
        query=query_text,
        target=target_text,
        facts=facts,
        sources=sources,
        metadata=metadata,
    )
    return {
        "answerType": answer_type,
        "domain": domain,
        "query": query_text,
        "target": target_text,
        "facts": facts,
        "sources": sources,
        "validation": validation,
    }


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
    evidence: dict[str, Any] | None = None,
) -> tuple[bool, str | None]:
    normalized_answer_type = normalize_expected_answer_type(expected_answer_type)
    direct = _normalize_guard_text(direct_answer)
    text = _normalize_guard_text(response_text)
    evidence_domain = str(evidence.get("domain") or "") if isinstance(evidence, dict) else ""
    broad_summary = normalized_answer_type == "summary" and evidence_domain not in {
        "finance",
        "sports",
        "weather",
    }
    if direct and not broad_summary and direct not in text:
        return False, "missing_direct_answer"
    if evidence is not None:
        evidence_valid, evidence_reason = _response_uses_only_evidence_facts(text, evidence)
        if not evidence_valid:
            return False, evidence_reason
    if normalized_answer_type == "numeric_value" and not _has_required_numeric_answer(text):
        return False, "missing_numeric_value"
    if normalized_answer_type in {"schedule", "sports_opponent"} and not _has_required_schedule_answer(text):
        return False, "missing_schedule_evidence"
    return True, None


def safe_info_answer_fallback(
    *,
    direct_answer: str | None = None,
    grounded_summary: str | None = None,
    draft_text: str | None = None,
    expected_answer_type: str | None = None,
    evidence: dict[str, Any] | None = None,
) -> str:
    normalized_answer_type = normalize_expected_answer_type(expected_answer_type)
    evidence_answer = _answer_from_evidence(evidence)
    if evidence_answer:
        return _ensure_info_sentence_ending(_limit_info_answer(evidence_answer))
    if _evidence_requires_fact_only_answer(evidence):
        return ""
    if _answer_type_requires_fact_only(normalized_answer_type):
        return ""
    candidates = (
        (draft_text, grounded_summary, direct_answer)
        if normalized_answer_type == "summary"
        else (grounded_summary, direct_answer, draft_text)
    )
    for candidate in candidates:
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
    normalized = str(reason or "").strip()
    messages = {
        "SEARCH_NO_RELEVANT_RESULTS": "I found search results, but not enough reliable information to answer that clearly.",
        "SEARCH_PROVIDER_ERROR": "I could not complete the web search because the search provider returned an error.",
        "SEARCH_TIMEOUT": "The web search took too long, so I could not confirm the answer in time.",
        "USER_QUERY_UNCLEAR": "I need a little more detail to answer that accurately.",
        "ANSWER_UNSUPPORTED_BY_RESULTS": "I found search results, but they do not support a reliable answer yet.",
    }
    return messages.get(normalized, normalized)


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


def _build_sources(
    search_results: dict[str, Any],
    *,
    metadata: dict[str, Any],
) -> list[dict[str, Any]]:
    results = search_results.get("results")
    if not isinstance(results, list):
        return []
    retrieved_at = _metadata_value(metadata, "retrievedAt", "requestedAt", "timestamp") or _now_iso()
    sources: list[dict[str, Any]] = []
    for item in results:
        if not isinstance(item, dict):
            continue
        title = _normalize_search_text(item.get("title")) or _string_or_none(item.get("title")) or ""
        snippet = _normalize_search_text(item.get("snippet")) or _string_or_none(item.get("snippet")) or ""
        url = _string_or_none(item.get("url")) or ""
        if not any((title, snippet, url)):
            continue
        domain = _source_domain(url)
        sources.append(
            {
                "title": title,
                "url": url,
                "domain": domain,
                "snippet": snippet,
                "publishedAt": _first_text(
                    item.get("publishedAt"),
                    item.get("published_at"),
                    item.get("publishedDate"),
                    item.get("date"),
                ),
                "retrievedAt": retrieved_at,
            }
        )
    return sources


def _extract_facts(
    *,
    domain: str,
    answer_type: str,
    query: str,
    target: str,
    sources: list[dict[str, Any]],
    metadata: dict[str, Any],
) -> list[dict[str, Any]]:
    if domain == "finance" and answer_type == "numeric_value":
        return _extract_finance_facts(query=query, target=target, sources=sources, metadata=metadata)
    if domain == "sports" and answer_type in {"sports_opponent", "schedule", "result"}:
        return _extract_sports_facts(
            answer_type=answer_type,
            query=query,
            target=target,
            sources=sources,
            metadata=metadata,
        )
    if domain == "weather" and answer_type in {"forecast", "current_status"}:
        return _extract_weather_facts(
            answer_type=answer_type,
            query=query,
            target=target,
            sources=sources,
            metadata=metadata,
        )
    if domain == "news" and answer_type == "summary":
        return _extract_news_facts(query=query, target=target, sources=sources, metadata=metadata)
    if answer_type == "definition":
        return _extract_definition_facts(query=query, target=target, sources=sources)
    if answer_type == "how_to":
        return _extract_how_to_facts(query=query, target=target, sources=sources)
    return _extract_summary_facts(query=query, target=target, sources=sources)


def _extract_finance_facts(
    *,
    query: str,
    target: str,
    sources: list[dict[str, Any]],
    metadata: dict[str, Any],
) -> list[dict[str, Any]]:
    facts: list[dict[str, Any]] = []
    request_date = _request_date(metadata)
    for source in sources:
        if _is_untrusted_numeric_source(source):
            continue
        text = _source_text(source)
        if target and not _target_matches_text(target, text):
            continue
        value, unit = _extract_money_or_numeric_value(text)
        if not value or not unit:
            continue
        if _is_today_query(query) and request_date and not _text_mentions_date(text, request_date):
            published_date = _date_part(source.get("publishedAt"))
            if published_date and published_date != request_date:
                continue
        fact = {
            "label": "current_price",
            "target": target or _infer_target(query, domain="finance", answer_type="numeric_value"),
            "value": value,
            "unit": unit,
            "asOf": _extract_as_of(text, metadata),
            "change": _extract_change(text),
            "sourceTitle": source.get("title"),
            "sourceUrl": source.get("url"),
        }
        facts.append({key: value for key, value in fact.items() if value})
        break
    return facts


def _extract_sports_facts(
    *,
    answer_type: str,
    query: str,
    target: str,
    sources: list[dict[str, Any]],
    metadata: dict[str, Any],
) -> list[dict[str, Any]]:
    request_date = _request_date(metadata)
    facts: list[dict[str, Any]] = []
    for source in sources:
        text = _source_text(source)
        detail_text = str(source.get("snippet") or "").strip() or text
        score = _extract_score(text)
        if target and not _target_matches_text(target, text) and not (answer_type == "result" and score):
            continue
        match_date = _extract_date(detail_text, default_year=request_date[:4] if request_date else None)
        if match_date is None:
            match_date = _extract_date(text, default_year=request_date[:4] if request_date else None)
        if _is_today_query(query) and request_date and match_date and match_date != request_date:
            continue
        match_time = _extract_time(detail_text) or _extract_time(text)
        league = _extract_league(text)
        opponent = _extract_opponent(text, target)
        if opponent is None:
            opponent = _extract_opponent(detail_text, target)
        if answer_type == "result":
            if not score:
                continue
            fact = {
                "league": league,
                "team": target,
                "score": score,
                "matchDate": match_date,
                "status": "finished",
                "sourceTitle": source.get("title"),
                "sourceUrl": source.get("url"),
            }
        elif answer_type in {"sports_opponent", "schedule"}:
            if not (opponent or match_date or match_time):
                continue
            fact = {
                "league": league,
                "team": target,
                "opponent": opponent,
                "matchDate": match_date or (request_date if _is_today_query(query) else None),
                "matchTime": match_time,
                "status": "scheduled" if not score else None,
                "sourceTitle": source.get("title"),
                "sourceUrl": source.get("url"),
            }
        else:
            continue
        facts.append({key: value for key, value in fact.items() if value})
        if len(facts) >= 3:
            break
    return facts


def _extract_weather_facts(
    *,
    answer_type: str,
    query: str,
    target: str,
    sources: list[dict[str, Any]],
    metadata: dict[str, Any],
) -> list[dict[str, Any]]:
    del answer_type
    request_date = _request_date(metadata)
    facts: list[dict[str, Any]] = []
    for source in sources:
        text = _source_text(source)
        if target and not _target_matches_text(target, text):
            continue
        condition = _extract_weather_condition(text)
        temperature = _extract_temperature(text)
        precipitation = _extract_precipitation(text)
        if _asks_precipitation(query) and not precipitation and "비" not in text and "눈" not in text:
            continue
        if not (condition or temperature):
            continue
        fact = {
            "location": target or _infer_target(query, domain="weather", answer_type="forecast"),
            "date": _extract_date(text, default_year=request_date[:4] if request_date else None)
            or request_date,
            "condition": condition,
            "temperature": temperature,
            "unit": "C" if temperature else None,
            "high": _extract_high_low(text, "high"),
            "low": _extract_high_low(text, "low"),
            "precipitationProbability": precipitation,
            "asOf": _extract_as_of(text, metadata),
            "sourceTitle": source.get("title"),
            "sourceUrl": source.get("url"),
        }
        facts.append({key: value for key, value in fact.items() if value})
        break
    return facts


def _extract_news_facts(
    *,
    query: str,
    target: str,
    sources: list[dict[str, Any]],
    metadata: dict[str, Any],
) -> list[dict[str, Any]]:
    del target
    request_date = _request_date(metadata)
    facts: list[dict[str, Any]] = []
    seen: set[str] = set()
    for source in sources:
        title = str(source.get("title") or "").strip()
        snippet = str(source.get("snippet") or "").strip()
        if not title or not snippet:
            continue
        key = _dedupe_key(title)
        if key in seen:
            continue
        if _is_today_query(query) and request_date:
            published_date = _date_part(source.get("publishedAt"))
            if published_date and published_date != request_date:
                continue
        seen.add(key)
        facts.append(
            {
                "headline": title,
                "summary": _limit_info_answer(snippet),
                "publishedAt": source.get("publishedAt"),
                "sourceTitle": title,
                "sourceUrl": source.get("url"),
                "duplicateGroup": key,
            }
        )
        if len(facts) >= 5:
            break
    return facts


def _extract_definition_facts(
    *,
    query: str,
    target: str,
    sources: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    term = target or _infer_target(query, domain="general", answer_type="definition")
    for source in sources:
        text = _source_text(source)
        if term and not _target_matches_text(term, text):
            continue
        definition = _first_sentence(source.get("snippet"))
        if not definition:
            continue
        return [
            {
                "term": term,
                "definition": definition,
                "keyPoints": _key_points_from_text(source.get("snippet")),
                "sourceTitle": source.get("title"),
                "sourceUrl": source.get("url"),
            }
        ]
    return []


def _extract_how_to_facts(
    *,
    query: str,
    target: str,
    sources: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    steps: list[str] = []
    cautions: list[str] = []
    for source in sources:
        text = _source_text(source)
        commands = re.findall(r"\b(?:git|zip|tar|npm|pnpm|yarn|python|pip)\s+[^\.;\n]+", text)
        steps.extend(command.strip() for command in commands)
        if any(token in text.lower() for token in ("reset --hard", "force", "rm ", "delete")):
            cautions.append("destructive_command_requires_confirmation")
        if steps:
            return [
                {
                    "goal": target or query,
                    "environment": None,
                    "steps": steps[:5],
                    "cautions": cautions,
                    "sourceTitle": source.get("title"),
                    "sourceUrl": source.get("url"),
                }
            ]
    return []


def _extract_summary_facts(
    *,
    query: str,
    target: str,
    sources: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    del query
    facts: list[dict[str, Any]] = []
    for source in sources:
        snippet = _first_sentence(source.get("snippet"))
        if not snippet:
            continue
        facts.append(
            {
                "target": target,
                "summary": snippet,
                "sourceTitle": source.get("title"),
                "sourceUrl": source.get("url"),
            }
        )
        if len(facts) >= 2:
            break
    return facts


def _validate_evidence(
    *,
    domain: str,
    answer_type: str,
    query: str,
    target: str,
    facts: list[dict[str, Any]],
    sources: list[dict[str, Any]],
    metadata: dict[str, Any],
) -> dict[str, Any]:
    missing: list[str] = []
    rejected: list[str] = []
    required = _DOMAIN_REQUIRED_FIELDS.get((domain, answer_type), ())
    if not facts:
        missing.append("facts")
    for field in required:
        if not any(_fact_has_field(fact, field) for fact in facts):
            missing.append(field)
    if domain == "finance" and answer_type == "numeric_value":
        if target and not any(_target_matches_text(target, _source_text(source)) for source in sources):
            rejected.append("target_not_found_in_sources")
    if domain == "sports" and answer_type in {"sports_opponent", "schedule", "result"} and _is_today_query(query):
        request_date = _request_date(metadata)
        if request_date and facts and not any(fact.get("matchDate") == request_date for fact in facts):
            rejected.append("today_date_mismatch")
    if domain == "news" and answer_type == "summary" and len(facts) < 2 and _looks_like_broad_news_query(query):
        missing.append("multiple_article_sources")
    return {
        "hasRequiredFacts": not missing and not rejected,
        "missingFields": sorted(set(missing)),
        "rejectedReasons": sorted(set(rejected)),
    }


def _answer_from_evidence(evidence: dict[str, Any] | None) -> str | None:
    if not isinstance(evidence, dict):
        return None
    validation = evidence.get("validation") if isinstance(evidence.get("validation"), dict) else {}
    if validation.get("hasRequiredFacts") is False:
        return None
    facts = evidence.get("facts")
    if not isinstance(facts, list) or not facts:
        return None
    answer_type = str(evidence.get("answerType") or "")
    domain = str(evidence.get("domain") or "")
    if domain == "finance" and answer_type == "numeric_value":
        fact = facts[0]
        parts = [_join_value_unit(fact.get("value"), fact.get("unit"))]
        if fact.get("change"):
            parts.append(f"change {fact['change']}")
        if fact.get("asOf"):
            parts.append(f"as of {fact['asOf']}")
        target = fact.get("target") or evidence.get("target")
        return " ".join(str(part) for part in ([target] + parts) if part)
    if domain == "sports":
        fact = facts[0]
        if answer_type == "result":
            return " ".join(
                str(part)
                for part in (fact.get("team"), fact.get("score"), fact.get("matchDate"))
                if part
            )
        return " ".join(
            str(part)
            for part in (
                fact.get("matchDate"),
                fact.get("matchTime"),
                fact.get("team"),
                "vs" if fact.get("opponent") else None,
                fact.get("opponent"),
            )
            if part
        )
    if domain == "weather":
        fact = facts[0]
        return " ".join(
            str(part)
            for part in (
                fact.get("date"),
                fact.get("location"),
                fact.get("condition"),
                _join_value_unit(fact.get("temperature"), fact.get("unit")),
                fact.get("precipitationProbability"),
            )
            if part
        )
    if domain == "news" and answer_type == "summary":
        return " ".join(
            f"{fact.get('headline')}: {fact.get('summary')}"
            for fact in facts[:3]
            if fact.get("headline") and fact.get("summary")
        )
    if answer_type == "definition":
        fact = facts[0]
        return " ".join(str(part) for part in (fact.get("term"), fact.get("definition")) if part)
    if answer_type == "how_to":
        fact = facts[0]
        steps = fact.get("steps") if isinstance(fact.get("steps"), list) else []
        return " ".join(str(step) for step in steps[:4])
    return " ".join(
        str(fact.get("summary") or fact.get("content") or "")
        for fact in facts[:2]
        if fact.get("summary") or fact.get("content")
    ).strip() or None


def _evidence_requires_fact_only_answer(evidence: dict[str, Any] | None) -> bool:
    if not isinstance(evidence, dict):
        return False
    domain = str(evidence.get("domain") or "")
    answer_type = str(evidence.get("answerType") or "")
    return (domain, answer_type) in _DOMAIN_REQUIRED_FIELDS


def _answer_type_requires_fact_only(expected_answer_type: str | None) -> bool:
    return expected_answer_type in {"numeric_value", "schedule", "sports_opponent", "result", "forecast"}


def _response_uses_only_evidence_facts(
    response_text: str,
    evidence: dict[str, Any],
) -> tuple[bool, str | None]:
    if not isinstance(evidence, dict):
        return True, None
    facts = evidence.get("facts")
    if not isinstance(facts, list) or not facts:
        if _evidence_requires_fact_only_answer(evidence):
            return False, "missing_evidence_facts"
        return True, None

    fact_tokens = _evidence_fact_tokens(evidence)
    text = _normalize_guard_text(response_text)
    response_numbers = _extract_numbers(text)
    extra_numbers = response_numbers - fact_tokens["numbers"]
    if extra_numbers:
        return False, f"new_response_number:{sorted(extra_numbers)[0]}"

    response_dates = _extract_dates(text)
    extra_dates = response_dates - fact_tokens["dates"]
    if extra_dates:
        return False, f"new_response_date:{sorted(extra_dates)[0]}"

    response_terms = _extract_core_fact_terms(text)
    extra_terms = response_terms - fact_tokens["terms"]
    if extra_terms:
        return False, f"new_response_entity:{sorted(extra_terms)[0]}"

    return True, None


def _has_required_numeric_answer(response_text: str) -> bool:
    text = _normalize_guard_text(response_text)
    return bool(
        re.search(
            r"(?<![\d.])[+-]?\d+(?:,\d{3})*(?:\.\d+)?\s*(?:원|달러|포인트|pt|p|usd|krw|%|\$|℃|도)",
            text,
            flags=re.IGNORECASE,
        )
    )


def _has_required_schedule_answer(response_text: str) -> bool:
    text = _normalize_guard_text(response_text)
    has_date_or_time = bool(_extract_dates(text)) or bool(
        re.search(r"\b\d{1,2}\s*(?::|시)\s*\d{0,2}\b", text)
    )
    has_match_marker = bool(
        re.search(r"\bvs\.?\b|대|상대|경기|match|game|opponent|against", text, flags=re.IGNORECASE)
    )
    return has_date_or_time and has_match_marker


def _evidence_fact_tokens(evidence: dict[str, Any]) -> dict[str, set[str]]:
    facts = evidence.get("facts") if isinstance(evidence.get("facts"), list) else []
    texts: list[str] = []
    terms: set[str] = set()
    for value in (evidence.get("target"), evidence.get("query")):
        if isinstance(value, str) and value.strip():
            texts.append(value)
    for fact in facts:
        if not isinstance(fact, dict):
            continue
        for key, value in fact.items():
            if isinstance(value, (str, int, float)):
                text_value = str(value)
                texts.append(text_value)
                terms.update(_extract_core_fact_terms(text_value))
            elif isinstance(value, list):
                texts.extend(str(item) for item in value if isinstance(item, (str, int, float)))
    joined = " ".join(texts)
    return {
        "numbers": _extract_numbers(joined),
        "dates": _extract_dates(joined),
        "terms": terms,
    }


def _extract_core_fact_terms(text: str) -> set[str]:
    terms: set[str] = set()
    normalized = _normalize_guard_text(text)
    for match in re.finditer(r"\b[A-Z][A-Za-z0-9]*(?:\s+[A-Z][A-Za-z0-9]*){0,3}\b", normalized):
        token = match.group(0).strip()
        if " " in token and token.lower() not in {"vs", "usd", "krw"}:
            terms.add(token.lower())
    for match in re.finditer(r"\b[A-Z]{2,6}\b", normalized):
        token = match.group(0).strip()
        if token.lower() not in {"usd", "krw"}:
            terms.add(token.lower())
    return terms


def _should_use_structured_evidence(
    search_results: Any,
    expected_answer_type: str | None,
    *,
    domain_category: str | None = None,
    query: str | None = None,
    target: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> bool:
    if not isinstance(search_results, dict):
        return False
    if isinstance(search_results.get("evidence"), dict):
        return True
    if expected_answer_type:
        return True
    if any(_string_or_none(value) for value in (domain_category, query, target)):
        return True
    if metadata:
        return True
    return any(
        search_results.get(key)
        for key in (
            "expectedAnswerType",
            "expected_answer_type",
            "domainCategory",
            "domain_category",
        )
    )


def _first_text(*values: Any) -> str:
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _metadata_value(metadata: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = metadata.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    internal = metadata.get("internalMetadata")
    if isinstance(internal, dict):
        for key in keys:
            value = internal.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return ""


def _merged_metadata(search_results: dict[str, Any], metadata: dict[str, Any] | None) -> dict[str, Any]:
    result_metadata = search_results.get("metadata") if isinstance(search_results.get("metadata"), dict) else {}
    return {**result_metadata, **(metadata or {})}


def _normalize_domain(value: str) -> str:
    normalized = str(value or "").strip().lower()
    aliases = {
        "health": "health_info",
        "medical": "health_info",
        "technical": "technical_how_to",
        "how_to": "technical_how_to",
        "robot": "robot_action",
        "staff": "robot_action",
    }
    return aliases.get(normalized, normalized)


def _infer_domain(query: str, answer_type: str, search_results: dict[str, Any]) -> str:
    lowered = query.lower()
    corpus = f"{query} {_search_result_corpus(search_results)}".lower()
    if answer_type == "numeric_value" or any(token in lowered for token in ("stock", "price", "kospi", "kosdaq", "환율", "주가", "코스피", "코스닥", "비트코인")):
        return "finance"
    if answer_type in {"schedule", "sports_opponent", "result"} or any(token in lowered for token in ("kbo", "mlb", "epl", "월드컵", "경기", "야구", "축구")):
        return "sports"
    if answer_type in {"forecast", "current_status"} and any(token in corpus for token in _WEATHER_WORDS):
        return "weather"
    if answer_type == "summary" and (_looks_like_broad_news_query(query) or any(token in corpus for token in _NEWS_DOMAINS)):
        return "news"
    if answer_type == "how_to":
        return "technical_how_to"
    if answer_type == "definition":
        return "general_knowledge"
    return "general"


def _infer_answer_type(query: str, search_results: dict[str, Any]) -> str:
    lowered = query.lower()
    if any(token in lowered for token in ("how ", "방법", "어떻게", "명령어")):
        return "how_to"
    if any(token in lowered for token in ("뭐야", "무엇", "정의", "뜻", "what is")):
        return "definition"
    if any(token in lowered for token in ("주가", "가격", "환율", "얼마", "price", "rate", "kospi", "kosdaq", "비트코인")):
        return "numeric_value"
    if any(token in lowered for token in ("날씨", "비 와", "춥", "forecast", "weather")):
        return "forecast"
    if any(token in lowered for token in ("누구랑", "상대")):
        return "sports_opponent"
    if any(token in lowered for token in ("일정", "schedule")):
        return "schedule"
    if any(token in lowered for token in ("결과", "스코어", "score", "result")):
        return "result"
    if _looks_like_broad_news_query(query):
        return "summary"
    if _search_result_corpus(search_results):
        return "summary"
    return "summary"


def _infer_target(query: str, *, domain: str, answer_type: str) -> str:
    text = str(query or "").strip()
    if not text:
        return ""
    ticker = re.search(r"\b[A-Z]{1,6}\b", text)
    if ticker and domain == "finance":
        return ticker.group(0)
    stripped = re.sub(
        r"\b(today|current|latest|price|stock|schedule|result|score|weather|forecast|what|is|how|to)\b",
        " ",
        text,
        flags=re.IGNORECASE,
    )
    stripped = re.sub(
        r"(오늘|내일|이번 주|현재|지금|주가|가격|얼마|알려줘|어때|누구랑|경기|야구|축구|농구|어느|팀|일정|결과|날씨|요약|정의|뭐야|방법|사용법)",
        " ",
        stripped,
    )
    stripped = re.sub(r"\b(?:해|해줘|알려줘)\b", " ", stripped)
    tokens = [token.strip(" ?!,.:;") for token in stripped.split() if token.strip(" ?!,.:;")]
    if not tokens:
        return ""
    if domain == "sports" and len(tokens) >= 2:
        return " ".join(tokens[:2])
    if answer_type == "definition":
        return tokens[0]
    if domain == "weather" and len(tokens) >= 2:
        return tokens[0]
    return tokens[0]


def _source_domain(url: str) -> str:
    if not url:
        return ""
    parsed = urlparse(url)
    return (parsed.netloc or "").lower().removeprefix("www.")


def _source_text(source: dict[str, Any]) -> str:
    return " ".join(
        str(source.get(key) or "").strip()
        for key in ("title", "snippet")
        if str(source.get(key) or "").strip()
    )


def _search_result_corpus(search_results: dict[str, Any]) -> str:
    results = search_results.get("results")
    if not isinstance(results, list):
        return ""
    return " ".join(_source_text(item) for item in results if isinstance(item, dict))


def _is_untrusted_numeric_source(source: dict[str, Any]) -> bool:
    domain = str(source.get("domain") or "").lower()
    return any(domain == bad or domain.endswith("." + bad) for bad in _UNTRUSTED_NUMERIC_DOMAINS)


def _target_matches_text(target: str, text: str) -> bool:
    target = str(target or "").strip()
    text = str(text or "")
    if not target:
        return True
    if " " in target:
        phrase = re.escape(target)
        if re.search(rf"\b{phrase}\s+(?:preferred|pref)\b", text, flags=re.IGNORECASE):
            return False
        if re.search(rf"\b{phrase}\b", text, flags=re.IGNORECASE):
            return True
    if re.search(re.escape(target) + r"(?:은|는|이|가|을|를|와|과|의)", text):
        return True
    compact_target = re.sub(r"\s+", "", target).lower()
    compact_text = re.sub(r"\s+", "", text).lower()
    if compact_target not in compact_text:
        return False
    after_match = re.search(re.escape(compact_target) + r"([a-z0-9가-힣])", compact_text)
    if after_match:
        return False
    return True


def _extract_money_or_numeric_value(text: str) -> tuple[str | None, str | None]:
    patterns = (
        r"([+-]?\d+(?:,\d{3})*(?:\.\d+)?)\s*(원|달러|포인트|pt|p|usd|krw|%|₩|\$)",
        r"(?:현재가|가격|price|rate|index)[^\d]{0,16}([+-]?\d+(?:,\d{3})*(?:\.\d+)?)\s*([A-Za-z$₩%원달러포인트]*)",
    )
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if not match:
            continue
        value = match.group(1)
        unit = match.group(2).strip() if len(match.groups()) >= 2 else ""
        return value, _normalize_unit(unit)
    return None, None


def _normalize_unit(unit: str) -> str:
    lowered = str(unit or "").strip().lower()
    if lowered in {"$", "usd", "dollar", "dollars", "달러"}:
        return "USD"
    if lowered in {"₩", "krw", "원"}:
        return "원"
    if lowered in {"pt", "p", "point", "points", "포인트"}:
        return "포인트"
    return unit.strip()


def _extract_change(text: str) -> str | None:
    match = re.search(r"([+-]?\d+(?:\.\d+)?\s*%)", text)
    return match.group(1).replace(" ", "") if match else None


def _extract_as_of(text: str, metadata: dict[str, Any]) -> str:
    date = _extract_date(text) or _request_date(metadata)
    time_text = _extract_time(text)
    if date and time_text:
        return f"{date} {time_text}"
    return _metadata_value(metadata, "timestamp", "requestedAt") or date or ""


def _extract_date(text: str, *, default_year: str | None = None) -> str | None:
    match = re.search(r"(\d{4})[./-](\d{1,2})[./-](\d{1,2})", text)
    if match:
        return f"{int(match.group(1)):04d}-{int(match.group(2)):02d}-{int(match.group(3)):02d}"
    match = re.search(r"(\d{1,2})\s*[./-]\s*(\d{1,2})", text)
    if match and default_year:
        return f"{int(default_year):04d}-{int(match.group(1)):02d}-{int(match.group(2)):02d}"
    match = re.search(r"(\d{1,2})\s*월\s*(\d{1,2})\s*일", text)
    if match and default_year:
        return f"{int(default_year):04d}-{int(match.group(1)):02d}-{int(match.group(2)):02d}"
    return None


def _extract_time(text: str) -> str | None:
    match = re.search(r"(\d{1,2})\s*[:시]\s*(\d{2})?", text)
    if not match:
        return None
    hour = int(match.group(1))
    minute = int(match.group(2) or 0)
    if hour > 24 or minute > 59:
        return None
    return f"{hour:02d}:{minute:02d}"


def _extract_league(text: str) -> str | None:
    for league in ("KBO", "MLB", "EPL", "NBA", "K리그", "월드컵", "FIFA"):
        if league.lower() in text.lower():
            return league
    return None


def _extract_score(text: str) -> str | None:
    match = re.search(r"\b\d{1,3}\s*[:\-]\s*\d{1,3}\b", text)
    return re.sub(r"\s+", "", match.group(0)) if match else None


def _extract_opponent(text: str, target: str) -> str | None:
    patterns = (
        r"(?:vs\.?|VS|상대는|상대팀은|against)\s*([A-Za-z가-힣0-9 .]+)",
        r"([A-Za-z가-힣0-9 .]+)\s*(?:vs\.?|VS|대)\s*" + re.escape(target) if target else "",
        re.escape(target) + r"\s*(?:vs\.?|VS|대)\s*([A-Za-z가-힣0-9 .]+)" if target else "",
        re.escape(target) + r"(?:은|는)?(?:\s*오늘)?\s*([A-Za-z가-힣0-9 .]+?)(?:와|과)\s*경기" if target else "",
    )
    for pattern in patterns:
        if not pattern:
            continue
        match = re.search(pattern, text)
        if match:
            opponent = match.group(1).strip(" .,:;")
            if opponent and not _target_matches_text(target, opponent):
                return opponent[:40]
    return None


def _extract_weather_condition(text: str) -> str | None:
    for word in ("맑음", "맑", "흐림", "흐리", "비", "눈", "구름", "소나기", "sunny", "cloudy", "rain", "snow"):
        if word.lower() in text.lower():
            return word
    return None


def _extract_temperature(text: str) -> str | None:
    match = re.search(r"([+-]?\d+(?:\.\d+)?)\s*(?:°?\s*C|도|℃)", text, flags=re.IGNORECASE)
    return match.group(1) if match else None


def _extract_precipitation(text: str) -> str | None:
    match = re.search(r"(?:강수확률|강수 확률|precipitation)[^\d]{0,12}(\d{1,3}\s*%)", text, flags=re.IGNORECASE)
    return match.group(1).replace(" ", "") if match else None


def _extract_high_low(text: str, kind: str) -> str | None:
    labels = ("최고|high" if kind == "high" else "최저|low")
    match = re.search(rf"(?:{labels})[^\d+-]{{0,12}}([+-]?\d+(?:\.\d+)?\s*(?:°?\s*C|도|℃))", text, flags=re.IGNORECASE)
    return match.group(1).replace(" ", "") if match else None


def _asks_precipitation(query: str) -> bool:
    lowered = query.lower()
    return any(token in lowered for token in ("비", "눈", "rain", "snow", "강수"))


def _looks_like_broad_news_query(query: str) -> bool:
    lowered = query.lower()
    return any(token in lowered for token in ("뉴스", "news", "헤드라인", "최신", "주요"))


def _is_today_query(query: str) -> bool:
    lowered = query.lower()
    return "오늘" in query or "today" in lowered


def _request_date(metadata: dict[str, Any]) -> str:
    raw = _metadata_value(metadata, "timestamp", "requestedAt", "retrievedAt")
    return _date_part(raw)


def _date_part(value: Any) -> str:
    text = str(value or "")
    match = re.search(r"\d{4}-\d{2}-\d{2}", text)
    return match.group(0) if match else ""


def _text_mentions_date(text: str, request_date: str) -> bool:
    if not request_date:
        return False
    if request_date in text or request_date.replace("-", ".") in text:
        return True
    month = int(request_date[5:7])
    day = int(request_date[8:10])
    return bool(re.search(rf"{month}\s*월\s*{day}\s*일", text))


def _dedupe_key(text: str) -> str:
    normalized = re.sub(r"\W+", "", text.lower())
    return normalized[:60]


def _first_sentence(value: Any) -> str:
    text = _normalize_search_text(value) or ""
    if not text:
        return ""
    pieces = _split_sentences(text)
    return pieces[0] if pieces else text


def _key_points_from_text(value: Any) -> list[str]:
    text = _normalize_search_text(value) or ""
    pieces = _split_sentences(text)
    return pieces[1:4] if len(pieces) > 1 else []


def _fact_has_field(fact: dict[str, Any], field: str) -> bool:
    value = fact.get(field)
    if isinstance(value, list):
        return bool(value)
    return value is not None and str(value).strip() != ""


def _join_value_unit(value: Any, unit: Any) -> str:
    if value is None:
        return ""
    return f"{value}{unit}" if unit else str(value)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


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
        r"\d{1,2}\s*월\s*\d{1,2}\s*일",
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
