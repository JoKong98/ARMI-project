from __future__ import annotations

from app.schemas.search_plan import SearchPlan


def test_search_plan_schema_parses_extended_fields() -> None:
    raw = {
        "primaryQuery": "KBO 롯데 자이언츠 경기 결과",
        "backupQueries": ["롯데 자이언츠 경기", "Lotte Giants match result"],
        "exactTerms": ["KBO"],
        "aliasTerms": ["Lotte Giants"],
        "queries": ["KBO 롯데 자이언츠 경기 결과", "롯데 자이언츠 스코어"],
        "topic": "news",
        "timeRange": "day",
        "searchIntent": "sports_schedule",
        "domainCategory": "korean_baseball",
        "country": "south korea",
        "language": "ko",
        "expectedAnswerType": "match_result",
        "mustIncludeConcepts": [["KBO", "프로야구"], ["롯데 자이언츠", "Lotte Giants"]],
        "avoidConcepts": [["MLB", "San Francisco Giants"], ["Dodgers"]],
        "preferredDomains": ["www.koreabaseball.com", "sports.daum.net"],
        "absoluteDateHint": "2026-05-10T00:00:00+09:00",
        "timezone": "Asia/Seoul",
    }

    plan = SearchPlan.model_validate(raw)

    assert plan.primary_query == "KBO 롯데 자이언츠 경기 결과"
    assert plan.search_intent == "sports_schedule"
    assert plan.domain_category == "korean_baseball"
    assert plan.must_include_concepts[0] == ["KBO", "프로야구"]
    assert plan.preferred_domains == ["www.koreabaseball.com", "sports.daum.net"]


def test_search_plan_schema_parses_mock_llm_output_with_new_fields() -> None:
    raw = {
        "primary_query": "OpenAI 뉴스",
        "backup_queries": ["OpenAI latest"],
        "exact_terms": ["OpenAI"],
        "alias_terms": ["OpenAI Inc."],
        "queries": ["OpenAI 뉴스", "OpenAI latest"],
        "topic": "general",
        "timeRange": None,
        "search_intent": "factual_answer",
        "domain_category": "general_news",
        "country": "south korea",
        "language": "en",
        "expected_answer_type": "news_summary",
        "must_include_concepts": [["OpenAI", "AI"]],
        "avoid_concepts": [],
        "preferred_domains": ["news.ycombinator.com"],
        "absolute_date_hint": None,
        "timezone": "Asia/Seoul",
    }
    plan = SearchPlan.model_validate(raw)

    assert plan.search_intent == "factual_answer"
    assert plan.country == "south korea"
    assert plan.language == "en"
    assert plan.must_include_concepts == [["OpenAI", "AI"]]


def test_search_plan_schema_backward_compatible_with_old_output() -> None:
    legacy_raw = {
        "primaryQuery": "오늘 날씨",
        "backupQueries": [],
        "exactTerms": [],
        "aliasTerms": [],
        "queries": ["오늘 날씨"],
        "topic": "general",
        "timeRange": "day",
    }

    plan = SearchPlan.model_validate(legacy_raw)

    assert plan.primary_query == "오늘 날씨"
    assert plan.search_intent is None
    assert plan.domain_category is None
    assert plan.preferred_domains == []
