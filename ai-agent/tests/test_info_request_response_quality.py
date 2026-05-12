from __future__ import annotations

from pathlib import Path

from app.builders.response_builder import (
    BANNED_COMPLETION_CLAIMS,
    build_info_evidence,
    build_info_answer_draft,
    build_response_text,
    info_answer_needs_polish,
    normalize_expected_answer_type,
    safe_info_answer_fallback,
    safe_response_text,
    sanitize_info_response_text,
    search_results_need_polish,
    unwrap_response_text,
    validate_info_answer_matches_expected_type,
    validate_polish_preserves_draft_facts,
)


def test_response_builder_source_has_no_mojibake_or_unicode_escaped_korean() -> None:
    source = (Path(__file__).parents[1] / "app/builders/response_builder.py").read_text(
        encoding="utf-8"
    )

    mojibake_tokens = tuple(
        chr(code) for code in (0x00EC, 0x00EB, 0x00ED, 0x00EA, 0x00C2, 0x00C3, 0xFFFD)
    )
    for token in mojibake_tokens:
        assert token not in source
    assert (chr(92) + "u") not in source


def test_banned_completion_claims_are_readable_korean() -> None:
    assert "저장 완료" in BANNED_COMPLETION_CLAIMS
    assert "호출 완료" in BANNED_COMPLETION_CLAIMS
    assert "전달 완료" in BANNED_COMPLETION_CLAIMS
    assert "가져왔습니다" in BANNED_COMPLETION_CLAIMS
    assert "가져다" not in BANNED_COMPLETION_CLAIMS


def test_unwrap_response_text_accepts_plain_json_and_fenced_json() -> None:
    assert unwrap_response_text('{"responseText": "검색 결과입니다."}') == "검색 결과입니다."
    assert unwrap_response_text("```json\n{\"response_text\": \"정리된 답변입니다.\"}\n```") == (
        "정리된 답변입니다."
    )


def test_build_response_text_prefers_existing_response_text_without_template_generation() -> None:
    response_text = build_response_text(
        {
            "intent": "DELIVER_OBJECT",
            "response_text": '{"responseText": "물 요청을 접수할게요."}',
            "entities": {"target_object": "물"},
        }
    )

    assert response_text == "물 요청을 접수할게요."


def test_build_response_text_uses_structured_entity_as_seed_when_no_response_exists() -> None:
    response_text = build_response_text(
        {
            "intent": "DELIVER_OBJECT",
            "entities": {"target_object": "휴대폰"},
            "required_outcome": "이 값은 템플릿으로 쓰면 안 됩니다.",
        }
    )

    assert response_text == "휴대폰"
    assert "요청 확인" not in response_text
    assert "준비할게요" not in response_text


def test_build_info_answer_draft_prefers_supported_direct_answer() -> None:
    draft = build_info_answer_draft(
        {
            "success": True,
            "directAnswer": "서울은 현재 23도입니다.",
            "answer": "다른 요약입니다.",
            "results": [{"snippet": "스니펫입니다."}],
        }
    )

    assert draft == "서울은 현재 23도입니다."


def test_build_info_answer_draft_falls_back_to_result_snippets() -> None:
    draft = build_info_answer_draft(
        {
            "success": True,
            "results": [
                {"snippet": "첫 번째 근거 문장입니다."},
                {"snippet": "두 번째 근거 문장입니다."},
            ],
        }
    )

    assert draft == "첫 번째 근거 문장입니다. 두 번째 근거 문장입니다."


def test_search_result_polish_detection_flags_raw_markup() -> None:
    assert search_results_need_polish({"answer": "[[날씨]] | 현재 23도"})
    assert info_answer_needs_polish("[[날씨]] | 현재 23도")
    assert not info_answer_needs_polish("현재 23도입니다.")


def test_sanitize_info_response_text_removes_markup_without_inventing_wording() -> None:
    sanitized = sanitize_info_response_text(
        "[[날씨]] | 현재 23도",
        "대체 답변",
        query="오늘 날씨",
    )

    assert sanitized == "날씨 현재 23도."
    assert "[[" not in sanitized
    assert "|" not in sanitized


def test_safe_response_text_rejects_completion_claims_and_uses_fallback() -> None:
    response_text = safe_response_text(
        "호출 완료했습니다.",
        "간호사 호출 요청",
    )

    assert response_text == "간호사 호출 요청"


def test_safe_info_answer_fallback_uses_available_evidence_without_fixed_message() -> None:
    response_text = safe_info_answer_fallback(
        direct_answer=None,
        grounded_summary="검색 결과에서 확인된 요약입니다.",
        draft_text="초안입니다.",
    )

    assert response_text == "검색 결과에서 확인된 요약입니다."


def test_fact_guard_rejects_changed_numbers_but_allows_style_changes() -> None:
    assert validate_polish_preserves_draft_facts(
        "현재 가격은 225.64달러입니다.",
        "현재 가격은 225.64달러예요.",
    ) == (True, None)

    assert validate_polish_preserves_draft_facts(
        "현재 가격은 225.64달러입니다.",
        "현재 가격은 980달러입니다.",
    ) == (False, "missing_draft_number:225.64")


def test_direct_answer_guard_requires_direct_answer_to_survive() -> None:
    assert validate_info_answer_matches_expected_type(
        "서울은 현재 23도입니다.",
        direct_answer="서울은 현재 23도입니다.",
    ) == (True, None)

    assert validate_info_answer_matches_expected_type(
        "서울 날씨를 확인했습니다.",
        direct_answer="서울은 현재 23도입니다.",
    ) == (False, "missing_direct_answer")


def test_evidence_guard_rejects_new_numbers_dates_and_entities() -> None:
    evidence = {
        "domain": "finance",
        "answerType": "numeric_value",
        "target": "Samsung Electronics",
        "facts": [
            {
                "target": "Samsung Electronics",
                "value": "276,000",
                "unit": "원",
                "asOf": "2026-05-12 10:33",
                "sourceTitle": "Samsung Electronics stock price",
            }
        ],
        "validation": {"hasRequiredFacts": True},
    }

    assert validate_info_answer_matches_expected_type(
        "Samsung Electronics 276,000원 2026-05-12 10:33.",
        expected_answer_type="numeric_value",
        evidence=evidence,
    ) == (True, None)
    assert validate_info_answer_matches_expected_type(
        "Samsung Electronics 999,999원 2026-05-12 10:33.",
        expected_answer_type="numeric_value",
        evidence=evidence,
    )[0] is False
    assert validate_info_answer_matches_expected_type(
        "Samsung Electronics Preferred 276,000원 2026-05-12 10:33.",
        expected_answer_type="numeric_value",
        evidence=evidence,
    )[0] is False


def test_safe_info_answer_fallback_blocks_strict_provider_answer_without_facts() -> None:
    assert (
        safe_info_answer_fallback(
            direct_answer="Samsung Electronics 276,000원.",
            grounded_summary="Samsung Electronics stock was 276,000원.",
            expected_answer_type="numeric_value",
        )
        == ""
    )


def test_expected_answer_type_aliases_are_normalized_without_domain_logic() -> None:
    assert normalize_expected_answer_type("weather") == "current_status"
    assert normalize_expected_answer_type("stock_price") == "numeric_value"
    assert normalize_expected_answer_type("unknown_type") is None


def test_finance_evidence_uses_matching_trusted_numeric_source_only() -> None:
    evidence = build_info_evidence(
        {
            "success": True,
            "query": "today Samsung Electronics stock price",
            "results": [
                {
                    "title": "Samsung Electronics Reels",
                    "snippet": "Samsung Electronics 999,999 KRW",
                    "url": "https://www.instagram.com/reel/example",
                },
                {
                    "title": "Samsung Electronics Preferred stock price",
                    "snippet": "Samsung Electronics Preferred current price 123,000 KRW.",
                    "url": "https://finance.example.com/005935",
                },
                {
                    "title": "Samsung Electronics stock price",
                    "snippet": "Samsung Electronics current price 276,000 KRW, -3.33%, 2026-05-12 10:33.",
                    "url": "https://finance.example.com/005930",
                },
            ],
        },
        domain_category="finance",
        expected_answer_type="numeric_value",
        target="Samsung Electronics",
        metadata={"timestamp": "2026-05-12T10:35:00+09:00"},
    )

    assert evidence is not None
    assert evidence["validation"]["hasRequiredFacts"] is True
    assert evidence["facts"][0]["value"] == "276,000"
    assert evidence["facts"][0]["unit"] == "원"
    assert evidence["facts"][0]["sourceUrl"] == "https://finance.example.com/005930"


def test_today_sports_evidence_rejects_old_schedule_fact() -> None:
    search_results = {
        "success": True,
        "query": "today Lotte Giants opponent",
        "results": [
            {
                "title": "KBO Lotte Giants schedule",
                "snippet": "2026-05-10 Lotte Giants vs KIA Tigers 18:30 scheduled.",
                "url": "https://sports.example.com/lotte",
            }
        ],
    }
    evidence = build_info_evidence(
        search_results,
        domain_category="sports",
        expected_answer_type="sports_opponent",
        target="Lotte Giants",
        metadata={"timestamp": "2026-05-12T10:35:00+09:00"},
    )

    assert evidence is not None
    assert evidence["facts"] == []
    assert evidence["validation"]["hasRequiredFacts"] is False
    assert build_info_answer_draft(
        {
            **search_results,
            "domainCategory": "sports",
            "expectedAnswerType": "sports_opponent",
            "evidence": evidence,
        },
        expected_answer_type="sports_opponent",
    ) is None


def test_broad_news_summary_requires_multiple_article_facts() -> None:
    evidence = build_info_evidence(
        {
            "success": True,
            "query": "today major news summary",
            "answer": "Provider summary mentions an unsupported second event.",
            "results": [
                {
                    "title": "First headline",
                    "snippet": "The first article summary is supported by this snippet.",
                    "url": "https://news.example.com/first",
                    "publishedAt": "2026-05-12",
                }
            ],
        },
        domain_category="news",
        expected_answer_type="summary",
        target="today major news",
        metadata={"timestamp": "2026-05-12T10:35:00+09:00"},
    )

    assert evidence is not None
    assert len(evidence["facts"]) == 1
    assert evidence["validation"]["hasRequiredFacts"] is False
    assert "multiple_article_sources" in evidence["validation"]["missingFields"]
