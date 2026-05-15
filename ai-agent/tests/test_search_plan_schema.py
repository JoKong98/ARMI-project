from __future__ import annotations

from app.schemas.search_plan import SearchPlan, SearchValidation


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
        "searchDomain": "SPORTS",
        "queryPrefix": "site:flashscore.co.kr",
        "absoluteDateHint": "2026-05-10T00:00:00+09:00",
        "timezone": "Asia/Seoul",
    }

    plan = SearchPlan.model_validate(raw)

    assert plan.primary_query == "KBO 롯데 자이언츠 경기 결과"
    assert plan.search_intent == "sports_schedule"
    assert plan.domain_category == "korean_baseball"
    assert plan.must_include_concepts[0] == ["KBO", "프로야구"]
    assert plan.preferred_domains == ["www.koreabaseball.com", "sports.daum.net"]
    assert plan.search_domain == "SPORTS"
    assert plan.query_prefix == "site:flashscore.co.kr"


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


def test_search_plan_schema_accepts_esports_domain_category() -> None:
    plan = SearchPlan.model_validate(
        {
            "primaryQuery": "T1 DK latest match result",
            "domainCategory": "esports",
        }
    )

    assert plan.domain_category == "esports"


def test_search_validation_schema_parses_existing_output() -> None:
    raw = {
        "isRelevant": True,
        "isAnswerable": True,
        "needsClarification": False,
        "needsContext": False,
        "clarificationQuestion": None,
        "rewriteQuery": None,
        "reason": "search results are sufficient",
    }
    validation = SearchValidation.model_validate(raw)

    assert validation.is_relevant is True
    assert validation.is_answerable is True
    assert validation.should_retry is False
    assert validation.failure_type is None
    assert validation.recovery_search_plan is None
    assert validation.missing_concepts == []
    assert validation.bad_matches == []


def test_search_validation_schema_parses_new_fields() -> None:
    raw = {
        "decisive": False,
        "isRelevant": False,
        "isAnswerable": False,
        "needsClarification": False,
        "needsContext": False,
        "clarificationQuestion": None,
        "rewriteQuery": "KBO 2026-05-12 Lotte Giants result",
        "failureType": "WRONG_DOMAIN",
        "missingConcepts": ["KBO", "롯데 자이언츠"],
        "badMatches": ["MLB", "IPL"],
        "shouldRetry": True,
        "recoverySearchPlan": {
            "country": "south korea",
            "language": "ko",
            "domainCategory": "sports",
            "expectedAnswerType": "match_result",
            "mustIncludeConcepts": [["KBO"], ["롯데 자이언츠"]],
            "avoidConcepts": [["MLB"]],
        },
        "finalFallbackReason": "SEARCH_NO_RELEVANT_RESULTS",
        "reason": "results come from unrelated sports league",
    }

    validation = SearchValidation.model_validate(raw)

    assert validation.failure_type == "WRONG_DOMAIN"
    assert validation.should_retry is True
    assert validation.recovery_search_plan is not None
    assert validation.recovery_search_plan.country == "south korea"
    assert validation.recovery_search_plan.language == "ko"
    assert validation.recovery_search_plan.domain_category == "sports"
    assert validation.recovery_search_plan.expected_answer_type == "match_result"
    assert validation.missing_concepts == ["KBO", "롯데 자이언츠"]
    assert validation.bad_matches == ["MLB", "IPL"]
