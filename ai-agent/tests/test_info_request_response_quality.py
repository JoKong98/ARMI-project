from __future__ import annotations

from pathlib import Path

from app.builders.response_builder import (
    BANNED_COMPLETION_CLAIMS,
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


def test_expected_answer_type_aliases_are_normalized_without_domain_logic() -> None:
    assert normalize_expected_answer_type("weather") == "current_status"
    assert normalize_expected_answer_type("stock_price") == "numeric_value"
    assert normalize_expected_answer_type("unknown_type") is None
