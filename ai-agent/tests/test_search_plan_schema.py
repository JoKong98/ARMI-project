from __future__ import annotations

from app.schemas.search_plan import SearchPlan, SearchValidation


def test_search_plan_schema_parses_tavily_request_fields() -> None:
    raw = {
        "query": "KBO Lotte Giants result",
        "primaryQuery": "KBO Lotte Giants result",
        "backupQueries": ["Lotte Giants score"],
        "queries": ["KBO Lotte Giants result", "Lotte Giants score"],
        "topic": "general",
        "timeRange": "day",
        "country": "south korea",
        "maxResults": 8,
        "searchDepth": "advanced",
        "includeImages": True,
        "includeImageDescriptions": True,
        "chunksPerSource": 3,
        "includeDomains": ["koreabaseball.com"],
        "excludeDomains": ["example.com", "example.com"],
    }

    plan = SearchPlan.model_validate(raw)

    assert plan.query == "KBO Lotte Giants result"
    assert plan.primary_query == "KBO Lotte Giants result"
    assert plan.backup_queries == ["Lotte Giants score"]
    assert plan.queries == ["KBO Lotte Giants result", "Lotte Giants score"]
    assert plan.topic == "general"
    assert plan.time_range == "day"
    assert plan.country == "south korea"
    assert plan.max_results == 8
    assert plan.search_depth == "advanced"
    assert plan.include_images is True
    assert plan.include_image_descriptions is True
    assert plan.chunks_per_source == 3
    assert plan.include_domains == ["koreabaseball.com"]
    assert plan.exclude_domains == ["example.com"]


def test_search_plan_schema_ignores_legacy_constraint_fields() -> None:
    raw = {
        "primaryQuery": "OpenAI news",
        "topic": "news",
        "searchIntent": "factual_answer",
        "domainCategory": "general_news",
        "language": "en",
        "expectedAnswerType": "news_summary",
        "mustIncludeConcepts": [["OpenAI", "AI"]],
        "avoidConcepts": [["rumor"]],
        "preferredDomains": ["news.example.com"],
        "searchDomain": "NEWS",
        "queryPrefix": "site:news.example.com",
        "sourcePolicyTier": 1,
    }

    plan = SearchPlan.model_validate(raw)
    dumped = plan.model_dump(by_alias=True)

    assert plan.primary_query == "OpenAI news"
    assert plan.topic == "news"
    assert "domainCategory" not in dumped
    assert "mustIncludeConcepts" not in dumped
    assert "queryPrefix" not in dumped
    assert "sourcePolicyTier" not in dumped


def test_search_plan_schema_backward_compatible_with_old_minimal_output() -> None:
    legacy_raw = {
        "primaryQuery": "weather today",
        "backupQueries": [],
        "exactTerms": [],
        "aliasTerms": [],
        "queries": ["weather today"],
        "topic": "general",
        "timeRange": "day",
    }

    plan = SearchPlan.model_validate(legacy_raw)

    assert plan.primary_query == "weather today"
    assert plan.queries == ["weather today"]
    assert plan.topic == "general"
    assert plan.time_range == "day"


def test_search_plan_schema_normalizes_invalid_recovery_controls() -> None:
    plan = SearchPlan.model_validate(
        {
            "query": "KBO Lotte Giants schedule",
            "topic": "KBO Lotte Giants schedule",
            "timeRange": "2026-05-15",
            "searchDepth": "deep",
        }
    )

    assert plan.topic == "general"
    assert plan.time_range is None
    assert plan.search_depth == "basic"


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


def test_search_validation_recovery_plan_uses_tavily_fields() -> None:
    raw = {
        "isRelevant": False,
        "isAnswerable": False,
        "rewriteQuery": "KBO Lotte Giants result",
        "failureType": "WRONG_DOMAIN",
        "missingConcepts": ["KBO"],
        "badMatches": ["MLB"],
        "shouldRetry": True,
        "recoverySearchPlan": {
            "query": "KBO Lotte Giants result",
            "topic": "general",
            "timeRange": "day",
            "country": "south korea",
            "maxResults": 8,
            "searchDepth": "advanced",
            "domainCategory": "sports",
            "mustIncludeConcepts": [["KBO"]],
        },
        "finalFallbackReason": "SEARCH_NO_RELEVANT_RESULTS",
        "reason": "results come from unrelated sports league",
    }

    validation = SearchValidation.model_validate(raw)

    assert validation.failure_type == "WRONG_DOMAIN"
    assert validation.should_retry is True
    assert validation.recovery_search_plan is not None
    assert validation.recovery_search_plan.query == "KBO Lotte Giants result"
    assert validation.recovery_search_plan.topic == "general"
    assert validation.recovery_search_plan.time_range == "day"
    assert validation.recovery_search_plan.country == "south korea"
    assert validation.recovery_search_plan.max_results == 8
    assert validation.recovery_search_plan.search_depth == "advanced"
    assert validation.missing_concepts == ["KBO"]
    assert validation.bad_matches == ["MLB"]


def test_search_validation_recovery_plan_normalizes_invalid_controls() -> None:
    validation = SearchValidation.model_validate(
        {
            "isRelevant": False,
            "isAnswerable": False,
            "shouldRetry": True,
            "recoverySearchPlan": {
                "queries": ["KBO 롯데 자이언츠 경기 일정 2026-05-15"],
                "topic": "KBO 롯데 자이언츠 경기 일정",
                "timeRange": "2026-05-15",
                "country": "한국",
                "searchDepth": "deep",
                "maxResults": 5,
            },
        }
    )

    assert validation.recovery_search_plan is not None
    assert validation.recovery_search_plan.topic == "general"
    assert validation.recovery_search_plan.time_range is None
    assert validation.recovery_search_plan.search_depth == "basic"
