from __future__ import annotations

from app.validators.route_guard import (
    info_search_follow_up_decision,
    is_info_request_text,
    is_small_talk_text,
    needs_recent_context,
    recent_context_indicates_info_search,
)


def test_short_info_queries_are_treated_as_info_requests() -> None:
    for text in ("오늘 날씨", "최신 뉴스", "시간", "날씨 어때", "날씨", "오늘 기아타이거즈 경기 누구랑 해"):
        assert is_info_request_text(text) is True


def test_non_question_comment_is_not_forced_into_info_request() -> None:
    assert is_info_request_text("오늘 날씨 좋다") is False


def test_team_name_does_not_trigger_false_context_reference() -> None:
    assert needs_recent_context("오늘 기아타이거즈 경기 누구랑 해") is False


def test_public_information_domains_route_to_info_request() -> None:
    for text in (
        "오늘 정치 이슈 알려줘",
        "최근 국제 정세 알려줘",
        "코스피 지수 알려줘",
        "오늘 LCK 경기 결과 알려줘",
    ):
        assert is_info_request_text(text) is True


def test_opinion_and_recommendation_requests_stay_small_talk() -> None:
    for text in ("심심해", "뭐 할까 추천해줘", "이 이슈에 대한 네 생각은 어때"):
        assert is_small_talk_text(text) is True
        assert is_info_request_text(text) is False


def test_search_retry_follow_up_uses_recent_info_context() -> None:
    context = [
        {"role": "user", "text": "5월 17일 삼성과 기아 경기에서 누가 잘했어"},
        {"role": "assistant", "text": "검색 서비스 연결에 문제가 있어서 지금은 정보를 확인하지 못했어요."},
    ]

    assert recent_context_indicates_info_search(context) is True
    decision = info_search_follow_up_decision("아니 네가 찾아 달라고", context)

    assert decision is not None
    assert decision.task_type == "INFO_REQUEST"
    assert decision.intent == "INFO_REQUEST"


def test_search_retry_follow_up_without_context_is_not_forced() -> None:
    assert info_search_follow_up_decision("아니 네가 찾아 달라고", []) is None
