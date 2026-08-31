from __future__ import annotations

from typing import Any

from app.clients.context_client import MockContextClient
from app.clients.llm_client import MockLLMClient
from app.clients.object_policy_client import MockObjectPolicyClient
from app.config import AgentDependencies, Settings
from app.core.graph import compile_graph
from app.core.nodes import GraphNodes
from app.core.state import initial_agent_state
from app.schemas.api import AgentPlanRequest, response_from_state
from app.schemas.enums import SearchFallbackReason
from tests.test_agent_plan_delivery import base_request


def test_info_query_normalization_preserves_korean_result_keyword() -> None:
    query = GraphNodes._normalize_info_request_query(
        "T1이랑 DK 최근 경기 결과 알려줘",
        info_kind="GENERAL",
    )

    assert query == "T1 DK 최근 경기 결과"
    assert not query.endswith("경기 결")


def test_info_query_normalization_preserves_korean_opponent_question() -> None:
    query = GraphNodes._normalize_info_request_query(
        "KIA 타이거즈 경기 오늘 누구랑 해",
        info_kind="GENERAL",
    )

    assert query == "KIA 타이거즈 경기 오늘 누구랑 해"
    assert "누구랑" in query


def test_info_query_normalization_does_not_strip_protected_final_gwa_words() -> None:
    for utterance in ("결과 알려줘", "효과 알려줘", "성과 알려줘", "인과 설명해줘"):
        query = GraphNodes._normalize_info_request_query(utterance, info_kind="GENERAL")

        assert utterance.split()[0] in query


def test_info_query_normalization_restores_missing_protected_keyword() -> None:
    restored = GraphNodes._restore_protected_search_keywords("최근 경기 결과 알려줘", "최근 경기 결")

    assert restored == "최근 경기 결과"


def test_unrelated_search_result_is_not_returned_as_success() -> None:
    state = _invoke_state(
        "부산 날씨 알려줘",
        reasoning_client=MockLLMClient(),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "query": "부산 날씨 알려줘",
                "answer": "서울은 대체로 맑고 최고 23도예요.",
                "results": [
                    {
                        "title": "서울 날씨",
                        "snippet": "서울은 대체로 맑고 최고 23도예요.",
                    }
                ],
                "error": None,
            }
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["agentState"] == "FALLBACK"
    assert data["intent"] == "INFO_REQUEST"
    assert "서울은 대체로 맑고" not in data["responseText"]


def test_insufficient_search_result_is_not_treated_as_success() -> None:
    state = _invoke_state(
        "오늘 날씨 알려줘",
        reasoning_client=MockLLMClient(),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "query": "오늘 날씨 알려줘",
                "answer": "날씨 홈",
                "results": [{"title": "날씨", "snippet": "오늘 날씨 페이지입니다."}],
                "error": None,
            }
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["agentState"] == "FALLBACK"
    assert data["intent"] == "INFO_REQUEST"
    assert data["taskType"] == "INFO_REQUEST"


def test_follow_up_info_question_without_context_asks_for_clarification() -> None:
    state = _invoke_state(
        "그거 날씨 어때?",
        reasoning_client=FollowUpInfoReasoningClient(),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "query": "그거 날씨 어때?",
                "answer": "이 답은 사용되면 안 됩니다.",
                "results": [{"title": "unused", "snippet": "unused"}],
                "error": None,
            }
        ),
        context_client=EmptyContextClient(),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["agentState"] == "FALLBACK"
    assert data["intent"] == "INFO_REQUEST"
    assert "GET_RECENT_CONTEXT" in data["loopMeta"]["usedTools"]
    assert "WEB_SEARCH" not in data["loopMeta"]["usedTools"]
    assert data["loopMeta"]["infoFallbackReason"] is None
    assert "조금 더 구체적으로" in data["responseText"]


def test_info_request_rewrites_query_once_before_success() -> None:
    reasoning_client = RewriteValidationReasoningClient()
    state = _invoke_state(
        "서울 날씨 알려줘",
        reasoning_client=reasoning_client,
        web_search_client=SequentialSearchClient(
            [
                {
                    "success": True,
                    "provider": "test",
                    "query": "서울 날씨 알려줘",
                    "answer": "부산은 흐리고 비가 와요.",
                    "results": [{"title": "부산 날씨", "snippet": "부산은 흐리고 비가 와요."}],
                    "error": None,
                },
                {
                    "success": True,
                    "provider": "test",
                    "query": "서울 오늘 날씨",
                    "answer": "서울은 대체로 맑고 최고 24도예요.",
                    "results": [{"title": "서울 날씨", "snippet": "서울은 대체로 맑고 최고 24도예요."}],
                    "error": None,
                },
            ]
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["agentState"] == "SUCCESS"
    assert data["intent"] == "INFO_REQUEST"
    assert "서울은 대체로 맑고" in data["responseText"]
    assert state["search_attempt_count"] == 2
    assert state["rewritten_search_query"] == "서울 오늘 날씨"


def test_external_knowledge_question_does_not_route_to_small_talk() -> None:
    state = _invoke_state(
        "알잘딱깔센이 뭐야",
        reasoning_client=MockLLMClient(),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "query": "알잘딱깔센이 뭐야",
                "answer": "알아서 잘 딱 깔끔하고 센스 있게의 줄임말이에요.",
                "results": [
                    {
                        "title": "신조어 설명",
                        "snippet": "알아서 잘 딱 깔끔하고 센스 있게의 줄임말이에요.",
                    }
                ],
                "error": None,
            }
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["taskType"] == "INFO_REQUEST"
    assert data["intent"] == "INFO_REQUEST"
    assert "WEB_SEARCH" in data["loopMeta"]["usedTools"]


def test_web_search_tries_backup_query_after_no_results_even_without_retry_flag() -> None:
    reasoning_client = ValidationSequenceReasoningClient(
        router_response=INFO_REQUEST_ROUTER_RESPONSE,
        info_slots={
            "query": "롯데 자이언츠 오늘 경기 상대팀",
            "infoKind": "SPORTS",
            "searchTopic": "sports",
            "searchTimeRange": "day",
            "backupQueries": ["KBO 롯데 자이언츠 경기 일정"],
            "country": "south korea",
            "language": "ko",
            "domainCategory": "sports",
            "expectedAnswerType": "schedule",
            "requiresWebSearch": True,
            "missingFields": [],
        },
        validation_results=[
            {
                "isRelevant": False,
                "isAnswerable": False,
                "needsClarification": False,
                "needsContext": False,
                "failureType": "NO_RESULTS",
                "shouldRetry": False,
                "finalFallbackReason": "SEARCH_NO_RELEVANT_RESULTS",
                "reason": "검색 결과가 없음",
            },
            {
                "isRelevant": True,
                "isAnswerable": True,
                "needsClarification": False,
                "needsContext": False,
                "shouldRetry": False,
                "expectedAnswerType": "schedule",
                "directAnswer": "상대팀은 한화 이글스",
                "groundedSummary": "롯데 자이언츠는 오늘 한화 이글스와 경기한다.",
                "reason": "backup query found the schedule",
            },
        ],
    )
    search_client = CapturingSequentialSearchClient(
        [
            {
                "success": False,
                "provider": "test",
                "answer": None,
                "results": [],
                "error": None,
            },
            {
                "success": True,
                "provider": "test",
                "answer": "롯데 자이언츠는 오늘 한화 이글스와 경기한다.",
                "results": [
                    {
                        "title": "KBO 경기 일정",
                        "snippet": "롯데 자이언츠는 오늘 한화 이글스와 경기한다.",
                    }
                ],
                "error": None,
            },
        ]
    )

    state = _invoke_state(
        "오늘 롯데 자이언츠 경기 누구랑 해",
        reasoning_client=reasoning_client,
        web_search_client=search_client,
    )

    assert state["search_attempt_count"] == 2
    assert search_client.payloads[1]["query"] != search_client.payloads[0]["query"]
    assert state["search_validation"]["direct_answer"] == "상대팀은 한화 이글스"


def test_info_search_payload_does_not_pass_sports_as_tavily_topic() -> None:
    search_client = CapturingSearchClient(
        {
            "success": True,
            "provider": "test",
            "answer": "KIA 타이거즈는 두산 베어스와 경기한다.",
            "results": [
                {
                    "title": "KBO 일정",
                    "snippet": "KIA 타이거즈는 두산 베어스와 경기한다.",
                }
            ],
            "error": None,
        }
    )
    state = _invoke_state(
        "오늘 기아 타이거즈 경기 누구랑 해",
        reasoning_client=ValidationSequenceReasoningClient(
            router_response=INFO_REQUEST_ROUTER_RESPONSE,
            info_slots={
                "query": "기아 타이거즈 오늘 경기 상대팀",
                "infoKind": "SPORTS",
                "searchTopic": "sports",
                "searchTimeRange": "day",
                "country": "south korea",
                "language": "ko",
                "domainCategory": "sports",
                "expectedAnswerType": "schedule",
                "requiresWebSearch": True,
                "missingFields": [],
            },
            validation_results=[
                {
                    "isRelevant": True,
                    "isAnswerable": True,
                    "needsClarification": False,
                    "needsContext": False,
                    "shouldRetry": False,
                    "expectedAnswerType": "schedule",
                    "reason": "sports schedule is answerable",
                }
            ],
        ),
        web_search_client=search_client,
    )

    assert "domainCategory" not in state["search_plan"]
    assert state["search_plan"].get("topic") == "general"
    assert search_client.payloads[0].get("topic") != "sports"


def test_info_search_validation_builds_recovery_plan_when_results_are_out_of_domain() -> None:
    state = _invoke_state(
        "롯데 자이언츠 2026년 5월 12일 경기 결과",
        reasoning_client=WrongDomainValidationReasoningClient(),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "query": "롯데 자이언츠 2026년 5월 12일 경기 결과",
                "answer": "Search completed",
                "results": [
                    {
                        "title": "IPL fixture roundup",
                        "snippet": "IPL 2026 season match: teams and updates from Mumbai Indians.",
                    }
                ],
                "error": None,
            }
        ),
    )
    validation = state["search_validation"]

    assert validation["failure_type"] in {"WRONG_DOMAIN", "TOO_BROAD_QUERY"}
    assert validation["should_retry"] is True
    assert validation["final_fallback_reason"] != "USER_QUERY_UNCLEAR"
    assert isinstance(validation["recovery_search_plan"], dict)
    assert validation["recovery_search_plan"]["country"] == "south korea"
    assert "language" not in validation["recovery_search_plan"]
    assert "domain_category" not in validation["recovery_search_plan"]
    assert "expected_answer_type" not in validation["recovery_search_plan"]
    


def test_web_search_retries_with_recovery_search_plan_primary_query() -> None:
    reasoning_client = ValidationSequenceReasoningClient(
        router_response=INFO_REQUEST_ROUTER_RESPONSE,
        validation_results=[
            {
                "isRelevant": False,
                "isAnswerable": False,
                "needsClarification": False,
                "needsContext": False,
                "clarificationQuestion": None,
                "failureType": "WRONG_DOMAIN",
                "shouldRetry": True,
                "recoverySearchPlan": {
                    "primary_query": "KBO Giants vs Lotte today",
                    "backupQueries": ["KBO Giants scores today"],
                    "country": "south korea",
                    "language": "ko",
                    "domainCategory": "sports",
                    "expectedAnswerType": "match_result",
                    "mustIncludeConcepts": [["KBO"], ["KBO giants"]],
                    "avoidConcepts": [["IPL"]],
                },
                "reason": "search was from wrong sport",
            },
            {
                "isRelevant": True,
                "isAnswerable": True,
                "needsClarification": False,
                "needsContext": False,
                "clarificationQuestion": None,
                "rewriteQuery": None,
                "reason": "search results are now relevant",
            },
        ],
        info_slots={
            "query": "KBO schedule for Giants",
            "infoKind": "SPORTS",
            "searchTopic": "sports",
            "searchTimeRange": "day",
            "backupQueries": ["KBO schedule 2026-05-12"],
            "country": "south korea",
            "language": "ko",
            "domainCategory": "sports",
            "expectedAnswerType": "match_result",
            "mustIncludeConcepts": [["KBO"]],
            "avoidConcepts": [["IPL"]],
            "requiresWebSearch": True,
            "missingFields": [],
        },
    )
    search_client = CapturingSequentialSearchClient(
        [
            {
                "success": True,
                "provider": "test",
                "query": "",
                "answer": "This is MLB highlights.",
                "results": [{"title": "MLB", "snippet": "MLB highlights and scores"}],
                "error": None,
            },
            {
                "success": True,
                "provider": "test",
                "query": "",
                "answer": "KBO Giants beat Lotte 4-3.",
                "results": [
                    {
                        "title": "KBO recap",
                        "snippet": "KBO Giants beat Lotte 4-3 with a close result.",
                    }
                ],
                "error": None,
            },
        ]
    )
    state = _invoke_state(
        "KBO schedule for Giants",
        reasoning_client=reasoning_client,
        web_search_client=search_client,
    )

    assert state["search_attempt_count"] == 2
    assert state["search_queries_tried"][1] == "KBO Giants vs Lotte today"
    assert state["search_debug"][1]["internalMetadata"]["retrySource"] == "recoverySearchPlan"


def test_web_search_recovery_search_plan_preserves_metadata_into_payload_and_debug() -> None:
    reasoning_client = ValidationSequenceReasoningClient(
        router_response=INFO_REQUEST_ROUTER_RESPONSE,
        validation_results=[
            {
                "isRelevant": False,
                "isAnswerable": False,
                "needsClarification": False,
                "needsContext": False,
                "clarificationQuestion": None,
                "failureType": "WRONG_DOMAIN",
                "shouldRetry": True,
                "recoverySearchPlan": {
                    "primary_query": "KBO Giants vs Lotte today",
                    "backupQueries": ["KBO Giants scores today"],
                    "country": "south korea",
                    "language": "ko",
                    "domainCategory": "sports",
                    "expectedAnswerType": "match_result",
                    "mustIncludeConcepts": [["KBO"], ["KBO giants"]],
                    "avoidConcepts": [["IPL"], ["baseball"]],
                },
                "reason": "search was from wrong sport",
            },
            {
                "isRelevant": True,
                "isAnswerable": True,
                "needsClarification": False,
                "needsContext": False,
                "clarificationQuestion": None,
                "rewriteQuery": None,
                "reason": "search results are now relevant",
            },
        ],
        info_slots={
            "query": "KBO schedule for Giants",
            "infoKind": "SPORTS",
            "searchTopic": "sports",
            "searchTimeRange": "day",
            "country": "south korea",
            "language": "ko",
            "domainCategory": "sports",
            "expectedAnswerType": "match_result",
            "requiresWebSearch": True,
            "mustIncludeConcepts": [["KBO"]],
            "avoidConcepts": [["MLB"]],
            "missingFields": [],
        },
    )
    search_client = CapturingSequentialSearchClient(
        [
            {
                "success": True,
                "provider": "test",
                "query": "",
                "answer": "This is MLB highlights.",
                "results": [{"title": "MLB", "snippet": "MLB highlights and scores"}],
                "error": None,
            },
            {
                "success": True,
                "provider": "test",
                "query": "",
                "answer": "KBO Giants beat Lotte 4-3.",
                "results": [
                    {
                        "title": "KBO recap",
                        "snippet": "KBO Giants beat Lotte 4-3 with a close result.",
                    }
                ],
                "error": None,
            },
        ]
    )
    state = _invoke_state(
        "KBO schedule for Giants",
        reasoning_client=reasoning_client,
        web_search_client=search_client,
    )
    second_payload = search_client.payloads[1]

    assert second_payload["country"] == "south korea"
    assert "language" not in second_payload
    assert "domainCategory" not in second_payload
    assert "expectedAnswerType" not in second_payload
    assert "mustIncludeConcepts" not in second_payload
    assert "avoidConcepts" not in second_payload
    assert state["search_debug"][1]["internalMetadata"]["country"] == "south korea"
    assert "language" not in state["search_debug"][1]["internalMetadata"]
    assert "domainCategory" not in state["search_debug"][1]["internalMetadata"]


def test_web_search_debug_separates_agent_search_and_validation_timeouts() -> None:
    reasoning_client = ValidationSequenceReasoningClient(
        router_response=INFO_REQUEST_ROUTER_RESPONSE,
        validation_results=[
            {
                "isRelevant": True,
                "isAnswerable": True,
                "needsClarification": False,
                "needsContext": False,
                "clarificationQuestion": None,
                "rewriteQuery": None,
                "reason": "search results are relevant",
            }
        ],
        info_slots={
            "query": "KBO schedule for Giants",
            "infoKind": "SPORTS",
            "searchTopic": "sports",
            "searchTimeRange": "day",
            "country": "south korea",
            "language": "ko",
            "domainCategory": "sports",
            "expectedAnswerType": "match_result",
            "requiresWebSearch": True,
            "missingFields": [],
        },
    )
    state = _invoke_state(
        "KBO schedule for Giants",
        reasoning_client=reasoning_client,
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "query": "",
                "answer": "KBO Giants beat Lotte 4-3.",
                "results": [{"title": "KBO recap", "snippet": "KBO Giants beat Lotte 4-3."}],
                "error": None,
            }
        ),
        settings=Settings(
            llm_provider="mock",
            agent_total_timeout_seconds=42,
            web_search_timeout_seconds=7,
            validation_timeout_seconds=11,
        ),
    )

    timeout_budget = state["search_debug"][0]["timeout_budget"]
    assert timeout_budget["agent_total_timeout_seconds"] == 42
    assert timeout_budget["web_search_timeout_seconds"] == 7
    assert timeout_budget["validation_timeout_seconds"] == 11
    assert isinstance(timeout_budget["agent_elapsed_ms"], int)
    assert isinstance(timeout_budget["agent_remaining_ms"], int)


def test_web_search_skips_recovery_primary_if_already_executed_query() -> None:
    reasoning_client = ValidationSequenceReasoningClient(
        router_response=INFO_REQUEST_ROUTER_RESPONSE,
        validation_results=[
            {
                "isRelevant": False,
                "isAnswerable": False,
                "needsClarification": False,
                "needsContext": False,
                "clarificationQuestion": None,
                "failureType": "WRONG_DOMAIN",
                "shouldRetry": True,
                "recoverySearchPlan": {
                    "primary_query": "KBO Giants schedule",
                    "backupQueries": ["KBO Giants backup search"],
                    "country": "south korea",
                    "language": "ko",
                    "domainCategory": "sports",
                    "expectedAnswerType": "match_result",
                },
                "reason": "search was from wrong sport",
            },
            {
                "isRelevant": True,
                "isAnswerable": True,
                "needsClarification": False,
                "needsContext": False,
                "clarificationQuestion": None,
                "rewriteQuery": None,
                "reason": "search results are now relevant",
            },
        ],
        info_slots={
            "query": "KBO Giants schedule",
            "infoKind": "SPORTS",
            "searchTopic": "sports",
            "searchTimeRange": "day",
            "backupQueries": ["KBO Giants backup query"],
            "country": "south korea",
            "language": "ko",
            "domainCategory": "sports",
            "requiresWebSearch": True,
            "missingFields": [],
        },
    )
    search_client = CapturingSequentialSearchClient(
        [
            {
                "success": True,
                "provider": "test",
                "query": "",
                "answer": "This is MLB highlights.",
                "results": [{"title": "MLB", "snippet": "MLB highlights and scores"}],
                "error": None,
            },
            {
                "success": True,
                "provider": "test",
                "query": "",
                "answer": "KBO Giants beat Lotte 4-3.",
                "results": [
                    {
                        "title": "KBO recap",
                        "snippet": "KBO Giants beat Lotte 4-3 with a close result.",
                    }
                ],
                "error": None,
            },
        ]
    )
    state = _invoke_state(
        "KBO Giants schedule",
        reasoning_client=reasoning_client,
        web_search_client=search_client,
    )

    assert state["search_queries_tried"][0] == "KBO Giants schedule"
    assert state["search_queries_tried"][1] == "KBO Giants backup search"


def test_web_search_without_recovery_plan_uses_rewrite_and_backup_queries() -> None:
    reasoning_client = ValidationSequenceReasoningClient(
        router_response=INFO_REQUEST_ROUTER_RESPONSE,
        validation_results=[
            {
                "isRelevant": False,
                "isAnswerable": False,
                "needsClarification": False,
                "needsContext": False,
                "clarificationQuestion": None,
                "shouldRetry": True,
                "rewriteQuery": "KBO Giants revised query",
                "reason": "rewrite needed for reliable result",
            },
            {
                "isRelevant": True,
                "isAnswerable": True,
                "needsClarification": False,
                "needsContext": False,
                "clarificationQuestion": None,
                "rewriteQuery": None,
                "reason": "search results are now relevant",
            },
        ],
        info_slots={
            "query": "KBO schedule for Giants",
            "infoKind": "SPORTS",
            "searchTopic": "sports",
            "searchTimeRange": "day",
            "backupQueries": ["KBO schedule backup query"],
            "country": "south korea",
            "language": "ko",
            "domainCategory": "sports",
            "requiresWebSearch": True,
            "missingFields": [],
        },
    )
    search_client = CapturingSequentialSearchClient(
        [
            {
                "success": True,
                "provider": "test",
                "query": "",
                "answer": "This is MLB highlights.",
                "results": [{"title": "MLB", "snippet": "MLB highlights and scores"}],
                "error": None,
            },
            {
                "success": True,
                "provider": "test",
                "query": "",
                "answer": "KBO Giants beat Lotte 4-3.",
                "results": [
                    {
                        "title": "KBO recap",
                        "snippet": "KBO Giants beat Lotte 4-3 with a close result.",
                    }
                ],
                "error": None,
            },
        ]
    )
    state = _invoke_state(
        "KBO schedule for Giants",
        reasoning_client=reasoning_client,
        web_search_client=search_client,
    )

    assert state["search_queries_tried"][1] == "KBO Giants revised query"


def test_web_search_does_not_retry_when_should_retry_is_false_even_with_recovery_plan() -> None:
    reasoning_client = ValidationSequenceReasoningClient(
        router_response=INFO_REQUEST_ROUTER_RESPONSE,
        validation_results=[
            {
                "isRelevant": False,
                "isAnswerable": False,
                "needsClarification": False,
                "needsContext": False,
                "clarificationQuestion": None,
                "shouldRetry": False,
                "recoverySearchPlan": {
                    "primary_query": "KBO Giants fallback",
                    "country": "south korea",
                    "language": "ko",
                    "domainCategory": "sports",
                },
                "finalFallbackReason": "SEARCH_NO_RELEVANT_RESULTS",
                "failureType": "NO_RESULTS",
                "reason": "no answerable result",
            },
        ],
        info_slots={
            "query": "KBO schedule for Giants",
            "infoKind": "SPORTS",
            "searchTopic": "sports",
            "searchTimeRange": "day",
            "backupQueries": ["KBO schedule backup query"],
            "country": "south korea",
            "language": "ko",
            "domainCategory": "sports",
            "requiresWebSearch": True,
            "missingFields": [],
        },
    )
    search_client = CapturingSequentialSearchClient(
        [
            {
                "success": True,
                "provider": "test",
                "query": "",
                "answer": "This is MLB highlights.",
                "results": [{"title": "MLB", "snippet": "MLB highlights and scores"}],
                "error": None,
            }
        ]
    )
    state = _invoke_state(
        "KBO schedule for Giants",
        reasoning_client=reasoning_client,
        web_search_client=search_client,
    )

    assert state["search_attempt_count"] == 1
    assert state["search_queries_tried"] == ["KBO schedule for Giants"]
    assert len(search_client.payloads) == 1


def test_info_request_preserves_validation_final_fallback_reason_in_state_and_loop_meta() -> None:
    reasoning_client = ValidationSequenceReasoningClient(
        router_response=INFO_REQUEST_ROUTER_RESPONSE,
        validation_results=[
            {
                "isRelevant": False,
                "isAnswerable": False,
                "needsClarification": False,
                "needsContext": False,
                "clarificationQuestion": None,
                "shouldRetry": False,
                "finalFallbackReason": SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value,
                "failureType": "NO_RESULTS",
                "reason": "no answerable result",
            },
        ],
        info_slots={
            "query": "KBO schedule for Giants",
            "infoKind": "SPORTS",
            "searchTopic": "sports",
            "searchTimeRange": "day",
            "requiresWebSearch": True,
            "missingFields": [],
        },
    )
    state = _invoke_state(
        "KBO schedule for Giants",
        reasoning_client=reasoning_client,
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "query": "",
                "answer": "This is MLB highlights.",
                "results": [{"title": "MLB", "snippet": "MLB highlights and scores"}],
                "error": None,
            }
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert (
        state["search_validation"]["final_fallback_reason"]
        == SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value
    )
    assert state["info_fallback_reason"] == SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value
    assert (
        data["loopMeta"]["searchValidation"]["final_fallback_reason"]
        == SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value
    )
    assert (
        data["loopMeta"]["infoFallbackReason"]
        == SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value
    )
    assert (
        data["loopMeta"]["searchDebug"][-1]["validation"]["final_fallback_reason"]
        == SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value
    )
    assert (
        data["responseText"]
        == "검색 결과에서 요청하신 정보를 충분히 확인하지 못했어요. 키워드를 조금 더 구체적으로 말해주시면 다시 찾아볼게요."
    )


def test_info_request_uses_answer_unsupported_fallback_text_when_reason_is_explicit() -> None:
    reasoning_client = ValidationSequenceReasoningClient(
        router_response=INFO_REQUEST_ROUTER_RESPONSE,
        validation_results=[
            {
                "isRelevant": True,
                "isAnswerable": False,
                "needsClarification": False,
                "needsContext": False,
                "clarificationQuestion": None,
                "shouldRetry": False,
                "finalFallbackReason": SearchFallbackReason.ANSWER_UNSUPPORTED_BY_RESULTS.value,
                "reason": "results are related but not grounded enough",
            },
        ],
        info_slots={
            "query": "OpenAI pricing changes",
            "infoKind": "GENERAL",
            "searchTopic": "news",
            "searchTimeRange": "day",
            "requiresWebSearch": True,
            "missingFields": [],
        },
    )
    state = _invoke_state(
        "OpenAI pricing changes",
        reasoning_client=reasoning_client,
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "query": "",
                "answer": "OpenAI pricing changes were mentioned in several reports.",
                "results": [
                    {
                        "title": "OpenAI pricing changes",
                        "snippet": "OpenAI pricing changes were mentioned in several reports.",
                    }
                ],
                "error": None,
            }
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert (
        state["search_validation"]["final_fallback_reason"]
        == SearchFallbackReason.ANSWER_UNSUPPORTED_BY_RESULTS.value
    )
    assert (
        data["loopMeta"]["infoFallbackReason"]
        == SearchFallbackReason.ANSWER_UNSUPPORTED_BY_RESULTS.value
    )
    assert (
        data["responseText"]
        == "검색 결과에 일부 단서는 있었지만 답으로 확정할 만큼 근거가 충분하지 않았어요."
    )


def test_info_request_keeps_clarification_text_when_reason_is_user_query_unclear() -> None:
    reasoning_client = ValidationSequenceReasoningClient(
        router_response=INFO_REQUEST_ROUTER_RESPONSE,
        validation_results=[
            {
                "isRelevant": False,
                "isAnswerable": False,
                "needsClarification": True,
                "needsContext": False,
                "clarificationQuestion": None,
                "shouldRetry": False,
                "finalFallbackReason": SearchFallbackReason.USER_QUERY_UNCLEAR.value,
                "reason": "query is too ambiguous",
            },
        ],
        info_slots={
            "query": "경기 결과 알려줘",
            "infoKind": "GENERAL",
            "searchTopic": "general",
            "requiresWebSearch": True,
            "missingFields": [],
        },
    )
    state = _invoke_state(
        "경기 결과 알려줘",
        reasoning_client=reasoning_client,
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "query": "",
                "answer": "generic search result",
                "results": [{"title": "generic", "snippet": "generic search result"}],
                "error": None,
            }
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert state["info_fallback_reason"] == SearchFallbackReason.USER_QUERY_UNCLEAR.value
    assert data["loopMeta"]["infoFallbackReason"] == SearchFallbackReason.USER_QUERY_UNCLEAR.value
    assert (
        data["responseText"]
        == "질문이 조금 넓어서 바로 답하기 어려워요. 알고 싶은 주제나 범위를 조금만 더 구체적으로 말해주시면 찾아볼게요."
    )


def test_info_request_records_no_relevant_results_when_answerable_false_without_final_reason() -> None:
    reasoning_client = ValidationSequenceReasoningClient(
        router_response=INFO_REQUEST_ROUTER_RESPONSE,
        validation_results=[
            {
                "isRelevant": True,
                "isAnswerable": False,
                "needsClarification": False,
                "needsContext": False,
                "clarificationQuestion": None,
                "shouldRetry": False,
                "reason": "results are too weak to answer confidently",
            },
        ],
        info_slots={
            "query": "오늘 서울 날씨",
            "infoKind": "WEATHER",
            "searchTopic": "general",
            "searchTimeRange": "day",
            "requiresWebSearch": True,
            "missingFields": [],
        },
    )
    state = _invoke_state(
        "오늘 서울 날씨",
        reasoning_client=reasoning_client,
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "query": "",
                "answer": "날씨",
                "results": [{"title": "서울 날씨", "snippet": "날씨"}],
                "error": None,
            }
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert (
        state["search_validation"]["final_fallback_reason"]
        == SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value
    )
    assert state["info_fallback_reason"] == SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value
    assert (
        data["loopMeta"]["searchValidation"]["final_fallback_reason"]
        == SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value
    )
    assert (
        data["loopMeta"]["infoFallbackReason"]
        == SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value
    )
    assert (
        data["responseText"]
        == "검색 결과에서 요청하신 정보를 충분히 확인하지 못했어요. 키워드를 조금 더 구체적으로 말해주시면 다시 찾아볼게요."
    )


def test_web_search_success_does_not_emit_raw_snippet_as_response() -> None:
    state = _invoke_state(
        "오늘 날씨 알려줘",
        reasoning_client=MockLLMClient(),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "query": "오늘 날씨 알려줘",
                "answer": "[! [[날씨] 오늘 흐리고 중부 약한 비.",
                "results": [],
                "error": None,
            }
        ),
        info_answer_client=PolishingInfoClient("오늘은 흐리고 중부에는 약한 비가 와요."),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["agentState"] == "SUCCESS"
    assert data["responseText"] == "오늘은 흐리고 중부에는 약한 비가 와요."
    assert data["responseText"] != "[! [[날씨] 오늘 흐리고 중부 약한 비."
    assert data["loopMeta"]["latency"]["infoFinalAnswerLlmMs"] >= 1


def test_weather_query_still_uses_web_search_when_slot_fill_disables_it() -> None:
    state = _invoke_state(
        "오늘 서울 날씨는 어때",
        reasoning_client=WeatherFalseSlotReasoningClient(),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "query": "오늘 서울 날씨는 어때",
                "answer": "서울은 오늘 대체로 흐리고 낮 기온은 18도 안팎입니다.",
                "results": [
                    {
                        "title": "서울 날씨",
                        "snippet": "서울은 오늘 대체로 흐리고 낮 기온은 18도 안팎입니다.",
                    }
                ],
                "error": None,
            }
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["taskType"] == "INFO_REQUEST"
    assert data["intent"] == "INFO_REQUEST"
    assert data["agentState"] == "SUCCESS"
    assert "WEB_SEARCH" in data["loopMeta"]["usedTools"]
    assert "internal_tool_execution" in data["loopMeta"]["loopTrace"]
    assert "18" in data["responseText"]
    assert data["loopMeta"]["responseGenerationMode"] == "DETERMINISTIC"
    assert data["loopMeta"]["latency"]["infoFinalAnswerLlmMs"] == 0


def test_current_sports_schedule_query_uses_web_search_without_context_dependency() -> None:
    state = _invoke_state(
        "오늘 기아타이거즈 경기 누구랑 해",
        reasoning_client=MockLLMClient(),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "query": "오늘 기아타이거즈 경기 누구랑 해",
                "answer": "기아타이거즈는 오늘 두산 베어스와 경기합니다.",
                "results": [
                    {
                        "title": "기아타이거즈 오늘 경기 일정",
                        "snippet": "기아타이거즈는 오늘 두산 베어스와 경기합니다.",
                    }
                ],
                "error": None,
            }
        ),
        context_client=EmptyContextClient(),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "INFO_REQUEST"
    assert data["intent"] == "INFO_REQUEST"
    assert data["actionPlan"] == []
    assert all(value is None for value in data["payload"].values())
    assert "WEB_SEARCH" in data["loopMeta"]["usedTools"]
    assert state["search_plan"] is not None
    assert any(query.startswith("2026-04-24 ") for query in state["search_plan"]["backupQueries"])
    assert state["search_payload"] is not None
    assert state["search_payload"]["metadata"]["timeZone"] == "Asia/Seoul"
    assert state["search_payload"]["metadata"]["locale"] == "ko-KR"
    assert state["search_payload"]["metadata"]["requestedAt"].endswith("+09:00")
    assert state["search_queries_tried"]
    assert data["responseText"]


def test_world_cup_korea_first_match_query_builds_fixture_backups() -> None:
    state = _invoke_state(
        "월드컵 한국 첫 경기 누구랑 해",
        reasoning_client=MockLLMClient(),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "answer": (
                    "대한민국의 2026 월드컵 첫 경기 상대는 "
                    "아직 검색 결과에서 확인되지 않았습니다."
                ),
                "results": [
                    {
                        "title": "2026 월드컵 경기 일정",
                        "snippet": "대한민국 월드컵 경기 일정 정보입니다.",
                    }
                ],
                "error": None,
            }
        ),
        context_client=EmptyContextClient(),
    )

    assert "domainCategory" not in state["search_plan"]
    assert "expectedAnswerType" not in state["search_plan"]
    assert "2026 FIFA World Cup South Korea fixtures" in state["search_plan"]["backupQueries"]
    assert "2026 월드컵 한국 첫 경기 상대" in state["search_plan"]["backupQueries"]


def test_compound_term_query_is_preserved_for_search() -> None:
    search_client = StaticSearchClient(
        {
            "success": True,
            "provider": "test",
            "query": "알잘딱깔센이 뭐야",
            "answer": "알아서 잘 딱 깔끔하고 센스 있게의 줄임말이에요.",
            "results": [
                {
                    "title": "신조어 설명",
                    "snippet": "알아서 잘 딱 깔끔하고 센스 있게의 줄임말이에요.",
                }
            ],
            "error": None,
        }
    )
    state = _invoke_state(
        "알잘딱깔센이 뭐야",
        reasoning_client=MockLLMClient(),
        web_search_client=search_client,
    )

    assert state["search_payload"]["query"] == "알잘딱깔센이 뭐야"


def test_service_complaint_small_talk_response_is_not_playful() -> None:
    state = _invoke_state(
        "답변 퀄리티 왜 이래",
        reasoning_client=MockLLMClient(),
        response_client=FailingTextClient(),
        web_search_client=StaticSearchClient(
            {
                "success": False,
                "provider": "unused",
                "query": "",
                "answer": None,
                "results": [],
                "error": "unused",
            }
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["intent"] == "SMALL_TALK"
    assert "이야기" not in data["responseText"]
    assert "다시 확인" in data["responseText"]


def test_staff_message_request_beats_info_request_and_skips_web_search() -> None:
    state = _invoke_state(
        "나 멜론 먹어도 되나? 의사선생님께 물어보고 싶은데",
        reasoning_client=MockLLMClient(),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "unused",
                "query": "",
                "answer": "unused",
                "results": [],
                "error": None,
            }
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["taskType"] == "STAFF_MESSAGE"
    assert data["intent"] == "SAVE_STAFF_MESSAGE"
    assert "WEB_SEARCH" not in data["loopMeta"]["usedTools"]
    assert data["payload"]["staffPayload"] is not None
    assert data["payload"]["staffPayload"]["targetRole"] == "DOCTOR"


def test_personal_medical_question_routes_to_staff_message_without_web_search() -> None:
    state = _invoke_state(
        "나 언제 퇴원할 수 있어?",
        reasoning_client=MockLLMClient(),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "unused",
                "query": "",
                "answer": "unused",
                "results": [],
                "error": None,
            }
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["intent"] == "SAVE_STAFF_MESSAGE"
    assert "WEB_SEARCH" not in data["loopMeta"]["usedTools"]
    assert any(keyword in data["responseText"] for keyword in ("의료진", "의사", "확인"))


def test_context_reference_medication_question_routes_to_staff_message() -> None:
    state = _invoke_state(
        "이거 약 언제까지 먹어야해?",
        reasoning_client=MockLLMClient(),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "unused",
                "query": "",
                "answer": "unused",
                "results": [],
                "error": None,
            }
        ),
        context_client=EmptyContextClient(),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["taskType"] == "STAFF_MESSAGE"
    assert data["intent"] == "SAVE_STAFF_MESSAGE"
    assert "WEB_SEARCH" not in data["loopMeta"]["usedTools"]
    assert "GET_RECENT_CONTEXT" not in data["loopMeta"]["usedTools"]
    assert data["payload"]["staffPayload"] is not None


def test_finance_quote_query_keeps_symbol_and_rejects_missing_price() -> None:
    state = _invoke_state(
        "오늘 삼성전자 주식 얼마야?",
        reasoning_client=MockLLMClient(),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "query": "오늘 삼성전자 주식 얼마야?",
                "answer": "삼성전자 관련 최신 뉴스입니다.",
                "results": [{"title": "삼성전자 뉴스", "snippet": "삼성전자 관련 최신 뉴스입니다."}],
                "error": None,
            }
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["intent"] == "INFO_REQUEST"
    assert state["entities"]["info_kind"] == "FINANCE_QUOTE"
    assert "삼성전자" in state["search_payload"]["query"]
    assert any(keyword in state["search_payload"]["query"] for keyword in ("주가", "현재가"))
    assert data["agentState"] == "FALLBACK"


def test_info_request_normalizes_chatty_query_before_search() -> None:
    search_client = CapturingSearchClient(
        {
            "success": True,
            "provider": "test",
            "query": "",
            "answer": (
                "OpenAI pricing changes include updated API pricing and "
                "enterprise packaging."
            ),
            "results": [
                {
                    "title": "OpenAI pricing changes",
                    "snippet": (
                        "OpenAI pricing changes include updated API pricing and "
                        "enterprise packaging."
                    ),
                }
            ],
            "error": None,
        }
    )
    state = _invoke_state(
        "Please tell me OpenAI pricing changes in simple terms",
        reasoning_client=ChattyInfoSlotReasoningClient(),
        web_search_client=search_client,
    )

    assert state["search_payload"]["query"] == "OpenAI pricing changes"


def test_info_request_news_kind_sets_search_controls() -> None:
    search_client = CapturingSearchClient(
        {
            "success": True,
            "provider": "test",
            "query": "",
            "answer": "OpenAI pricing changes were covered in recent news reports.",
            "results": [
                {
                    "title": "OpenAI pricing changes",
                    "snippet": "OpenAI pricing changes were covered in recent news reports.",
                }
            ],
            "error": None,
        }
    )
    state = _invoke_state(
        "OpenAI pricing changes",
        reasoning_client=NewsInfoSlotReasoningClient(),
        web_search_client=search_client,
    )

    assert state["search_payload"]["topic"] == "news"
    assert state["search_payload"]["timeRange"] == "day"


def test_info_request_uses_backup_query_cascade_before_fallback() -> None:
    state = _invoke_state(
        "최근 오픈AI 가격 정책 뉴스 알려줘",
        reasoning_client=SearchPlanReasoningClient(),
        web_search_client=SequentialSearchClient(
            [
                {
                    "success": True,
                    "provider": "test",
                    "query": "오픈AI 가격 정책 최근 뉴스",
                    "answer": " unrelated article ",
                    "results": [{"title": "Other topic", "snippet": "irrelevant content"}],
                    "error": None,
                },
                {
                    "success": True,
                    "provider": "test",
                    "query": "OpenAI pricing changes",
                    "answer": "OpenAI pricing changes were covered in recent reports.",
                    "results": [
                        {
                            "title": "OpenAI pricing changes",
                            "snippet": "OpenAI pricing changes were covered in recent reports.",
                        }
                    ],
                    "error": None,
                },
            ]
        ),
    )

    assert state["search_attempt_count"] == 2
    assert state["search_queries_tried"][:2] == [
        "오픈AI 가격 정책 최근 뉴스 as of 2026-04-24",
        "OpenAI pricing changes as of 2026-04-24",
    ]
    assert state["search_payload"]["query"] == "OpenAI pricing changes as of 2026-04-24"


def test_nurse_call_response_reflects_pain_urgency() -> None:
    state = _invoke_state(
        "위가 너무너무 아파 간호사 좀 불러줘",
        reasoning_client=MockLLMClient(),
        web_search_client=StaticSearchClient(
            {
                "success": False,
                "provider": "unused",
                "query": "",
                "answer": None,
                "results": [],
                "error": "unused",
            }
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["intent"] == "CALL_NURSE"
    assert any(keyword in data["responseText"] for keyword in ("아프", "통증", "불편"))
    assert "간호사" in data["responseText"]


def test_delivery_responses_reflect_target_object() -> None:
    phone = response_from_state(
        _invoke_state(
            "휴대폰 가져다줘",
            reasoning_client=MockLLMClient(),
            web_search_client=StaticSearchClient(
                {"success": False, "provider": "unused", "query": "", "answer": None, "results": [], "error": "unused"}
            ),
        )
    ).model_dump(by_alias=True)["data"]["responseText"]
    water = response_from_state(
        _invoke_state(
            "물 가져다줘",
            reasoning_client=MockLLMClient(),
            web_search_client=StaticSearchClient(
                {"success": False, "provider": "unused", "query": "", "answer": None, "results": [], "error": "unused"}
            ),
        )
    ).model_dump(by_alias=True)["data"]["responseText"]

    assert "휴대폰" in phone
    assert any(keyword in water for keyword in ("물", "생수"))
    assert phone != water


def test_symptom_report_routes_to_staff_message_without_web_search() -> None:
    state = _invoke_state(
        "지금 허리가 좀 아파 불편하고 뻐근하게 아픈 것 같아",
        reasoning_client=MockLLMClient(),
        web_search_client=StaticSearchClient(
            {"success": False, "provider": "unused", "query": "", "answer": None, "results": [], "error": "unused"}
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["taskType"] == "STAFF_MESSAGE"
    assert data["intent"] == "SAVE_STAFF_MESSAGE"
    assert "WEB_SEARCH" not in data["loopMeta"]["usedTools"]
    assert data["payload"]["staffPayload"] is not None
    assert data["payload"]["staffPayload"]["bodyPart"] == "허리"
    assert data["payload"]["staffPayload"]["messageType"] in {"DISCOMFORT_REPORT", "SYMPTOM_REPORT"}


def test_severe_abdominal_pain_routes_with_high_urgency() -> None:
    state = _invoke_state(
        "배가 너무 아파",
        reasoning_client=MockLLMClient(),
        web_search_client=StaticSearchClient(
            {"success": False, "provider": "unused", "query": "", "answer": None, "results": [], "error": "unused"}
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["intent"] in {"CALL_NURSE", "SAVE_STAFF_MESSAGE"}
    if data["intent"] == "CALL_NURSE":
        assert data["payload"]["nurseCallPayload"]["urgency"] in {"HIGH", "EMERGENCY"}
    else:
        assert data["payload"]["staffPayload"]["urgency"] in {"HIGH", "EMERGENCY"}


def test_dizzy_and_upset_stomach_routes_to_staff_message() -> None:
    state = _invoke_state(
        "어지럽고 속이 안 좋아",
        reasoning_client=MockLLMClient(),
        web_search_client=StaticSearchClient(
            {"success": False, "provider": "unused", "query": "", "answer": None, "results": [], "error": "unused"}
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["taskType"] == "STAFF_MESSAGE"
    assert data["intent"] == "SAVE_STAFF_MESSAGE"
    assert "WEB_SEARCH" not in data["loopMeta"]["usedTools"]


def test_medical_question_request_to_doctor_routes_to_staff_message() -> None:
    state = _invoke_state(
        "의사선생님께 허리 아픈 거 물어봐줘",
        reasoning_client=MockLLMClient(),
        web_search_client=StaticSearchClient(
            {"success": False, "provider": "unused", "query": "", "answer": None, "results": [], "error": "unused"}
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["taskType"] == "STAFF_MESSAGE"
    assert data["intent"] == "SAVE_STAFF_MESSAGE"
    assert data["payload"]["staffPayload"]["targetRole"] == "DOCTOR"


def test_symptom_cause_question_can_remain_info_request() -> None:
    state = _invoke_state(
        "허리 통증 원인이 뭐야?",
        reasoning_client=MockLLMClient(),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "query": "허리 통증 원인이 뭐야?",
                "answer": "허리 통증은 자세 문제나 근육 긴장 등 여러 원인이 있을 수 있습니다.",
                "results": [{"title": "허리 통증 원인", "snippet": "허리 통증은 자세 문제나 근육 긴장 등 여러 원인이 있을 수 있습니다."}],
                "error": None,
            }
        ),
    )
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["intent"] == "INFO_REQUEST"


def _invoke_state(
    utterance: str,
    *,
    reasoning_client: Any,
    web_search_client: Any,
    context_client: Any | None = None,
    response_client: Any | None = None,
    info_answer_client: Any | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    settings = settings or Settings(llm_provider="mock")
    graph = compile_graph(
        AgentDependencies(
            settings=settings,
            llm_client=reasoning_client,
            reasoning_client=reasoning_client,
            response_client=response_client or reasoning_client,
            info_answer_client=info_answer_client or reasoning_client,
            reference_resolution_client=reasoning_client,
            context_client=context_client or MockContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=web_search_client,
        )
    )
    request = AgentPlanRequest.model_validate(base_request(utterance))
    return graph.invoke(initial_agent_state(request))


class StaticSearchClient:
    def __init__(self, result: dict[str, Any]) -> None:
        self._result = result

    async def search(self, payload: dict[str, Any]) -> dict[str, Any]:
        result = dict(self._result)
        result["query"] = payload.get("query")
        return result


class TypedInfoReasoningClient(MockLLMClient):
    def __init__(
        self,
        *,
        query: str,
        domain_category: str,
        expected_answer_type: str,
        direct_answer: str | None = None,
        grounded_summary: str | None = None,
    ) -> None:
        super().__init__()
        self.query = query
        self.domain_category = domain_category
        self.expected_answer_type = expected_answer_type
        self.direct_answer = direct_answer
        self.grounded_summary = grounded_summary

    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        if schema_name == "router":
            return {
                "problemDefinition": "current information request",
                "taskType": "INFO_REQUEST",
                "intent": "INFO_REQUEST",
                "intentConfidence": 0.95,
                "needsContext": False,
                "reason": "explicit information question",
            }
        if schema_name == "info_slots":
            return {
                "query": self.query,
                "infoKind": "GENERAL",
                "domainCategory": self.domain_category,
                "expectedAnswerType": self.expected_answer_type,
                "requiresWebSearch": True,
                "missingFields": [],
            }
        if schema_name == "info_search_validation":
            return {
                "isRelevant": True,
                "isAnswerable": True,
                "needsClarification": False,
                "needsContext": False,
                "shouldRetry": False,
                "expectedAnswerType": self.expected_answer_type,
                "directAnswer": self.direct_answer,
                "groundedSummary": self.grounded_summary,
                "reason": "answer is supported by the search result",
            }
        return await super().complete_json(messages, schema_name=schema_name)

    async def complete_text(self, messages: list[dict[str, str]]) -> str:
        del messages
        return self.grounded_summary or self.direct_answer or ""


class CapturingSearchClient:
    def __init__(self, result: dict[str, Any]) -> None:
        self._result = result
        self.payloads: list[dict[str, Any]] = []

    async def search(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.payloads.append(dict(payload))
        result = dict(self._result)
        result["query"] = payload.get("query")
        return result


class SequentialSearchClient:
    def __init__(self, results: list[dict[str, Any]]) -> None:
        self._results = list(results)
        self.calls: list[str] = []

    async def search(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(str(payload.get("query")))
        index = min(len(self.calls) - 1, len(self._results) - 1)
        result = dict(self._results[index])
        result["query"] = payload.get("query")
        return result


def test_lotte_opponent_schedule_answer_uses_direct_answer_without_result_noise() -> None:
    query = "오늘 롯데 자이언츠 경기 누구랑 해"
    state = _invoke_state(
        query,
        reasoning_client=TypedInfoReasoningClient(
            query=query,
            domain_category="sports",
            expected_answer_type="schedule",
            direct_answer="NC 다이노스",
            grounded_summary="오늘 롯데 자이언츠는 NC 다이노스와 경기합니다.",
        ),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "answer": "오늘 롯데 자이언츠는 NC 다이노스와 경기합니다.",
                "results": [
                    {
                        "title": "롯데 자이언츠 오늘 경기 일정",
                        "snippet": "오늘 롯데 자이언츠는 NC 다이노스와 경기합니다.",
                    },
                    {
                        "title": "주요 경기장 간 거리",
                        "snippet": "롯데 자이언츠. 주요 경기장 간 거리예요. KIA 타이거즈 정보도 함께 표시됩니다.",
                    },
                ],
                "error": None,
            }
        ),
    )

    assert "expectedAnswerType" not in state["search_plan"]
    assert state["search_validation"]["direct_answer"] == "NC 다이노스"
    assert "NC 다이노스" in state["response_text"]
    assert "주요 경기장 간 거리" not in state["response_text"]
    assert "KIA 타이거즈" not in state["response_text"]


def test_kia_opponent_schedule_answer_does_not_use_old_score_result() -> None:
    query = "오늘 기아타이거즈 야구 경기 어느 팀이랑 해"
    state = _invoke_state(
        query,
        reasoning_client=TypedInfoReasoningClient(
            query=query,
            domain_category="sports",
            expected_answer_type="schedule",
            direct_answer="두산베어스",
            grounded_summary="오늘 기아타이거즈는 두산베어스와 경기합니다.",
        ),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "answer": "오늘 기아타이거즈는 두산베어스와 경기합니다.",
                "results": [
                    {
                        "title": "기아타이거즈 오늘 경기 일정",
                        "snippet": "기아타이거즈는 오늘 두산베어스와 경기합니다.",
                    },
                    {
                        "title": "KIA 경기 결과",
                        "snippet": "과거 경기 결과: KIA 3 : 7 롯데.",
                    },
                ],
                "error": None,
            }
        ),
    )

    assert "expectedAnswerType" not in state["search_plan"]
    assert "두산베어스" in state["response_text"]
    assert "KIA 3 : 7 롯데" not in state["response_text"]


def test_kia_yesterday_result_keeps_result_expected_type_and_score() -> None:
    query = "기아 어제 경기 결과 어때"
    state = _invoke_state(
        query,
        reasoning_client=TypedInfoReasoningClient(
            query=query,
            domain_category="sports",
            expected_answer_type="result",
            direct_answer="KIA 3 : 7 롯데",
            grounded_summary="어제 기아 경기는 KIA가 롯데에 3 : 7로 졌습니다.",
        ),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "answer": "어제 기아 경기는 KIA가 롯데에 3 : 7로 졌습니다.",
                "results": [
                    {
                        "title": "KIA 경기 결과",
                        "snippet": "KIA 3 : 7 롯데 경기 결과입니다.",
                    },
                    {
                        "title": "KIA 다음 경기 일정",
                        "snippet": "다음 경기 일정은 추후 예정입니다.",
                    },
                ],
                "error": None,
            }
        ),
    )

    assert "expectedAnswerType" not in state["search_plan"]
    assert "3 : 7" in state["response_text"]
    assert "다음 경기" not in state["response_text"]


def test_samsung_current_stock_query_infers_numeric_value() -> None:
    query = "삼성전자 지금 주가 얼마야"
    state = _invoke_state(
        query,
        reasoning_client=TypedInfoReasoningClient(
            query=query,
            domain_category="finance",
            expected_answer_type="numeric_value",
            direct_answer="85,000원",
            grounded_summary="삼성전자 현재 주가는 85,000원입니다.",
        ),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "answer": "삼성전자 현재 주가는 85,000원입니다.",
                "results": [{"title": "삼성전자 주가", "snippet": "현재가 85,000원"}],
                "error": None,
            }
        ),
    )

    assert "expectedAnswerType" not in state["search_plan"]


def test_domestic_stock_current_query_uses_code_without_absolute_date() -> None:
    search_client = CapturingSearchClient(
        {
            "success": True,
            "provider": "test",
            "answer": None,
            "results": [
                {
                    "title": "삼성전자 주가",
                    "snippet": "삼성전자 현재가 85,000원. 관련 공시는 2026.05.14에 게시되었습니다.",
                }
            ],
            "error": None,
        }
    )
    state = _invoke_state(
        "오늘 삼성전자 주가 어때?",
        reasoning_client=MockLLMClient(),
        web_search_client=search_client,
    )

    assert search_client.payloads[0]["query"] == "삼성전자 주가 현재가"
    assert "2026-05-15" not in search_client.payloads[0]["query"]
    assert state["search_validation"]["is_answerable"] is True
    assert state["search_validation"]["failure_type"] is None


def test_kospi_current_index_query_uses_index_query_without_stock_noise() -> None:
    search_client = CapturingSearchClient(
        {
            "success": True,
            "provider": "test",
            "answer": None,
            "results": [
                {
                    "title": "코스피 KOSPI 지수",
                    "snippet": "코스피 지수 현재가 2,750.12.",
                }
            ],
            "error": None,
        }
    )
    state = _invoke_state(
        "오늘 코스피 지수는 어때?",
        reasoning_client=MockLLMClient(),
        web_search_client=search_client,
    )

    assert "코스피" in search_client.payloads[0]["query"]
    assert "지수" in search_client.payloads[0]["query"]
    assert "주가" not in search_client.payloads[0]["query"]
    assert "2026-05-15" not in search_client.payloads[0]["query"]
    assert state["search_validation"]["is_answerable"] is True


def test_finance_code_search_result_retries_with_extracted_market_code() -> None:
    search_client = CapturingSequentialSearchClient(
        [
            {
                "success": True,
                "provider": "test",
                "answer": None,
                "results": [
                    {
                        "title": "테스트전자 종목코드",
                        "snippet": "테스트전자 종목코드는 123456입니다.",
                        "url": "https://finance.example.com/item?code=123456",
                    }
                ],
                "error": None,
            },
            {
                "success": True,
                "provider": "test",
                "answer": None,
                "results": [
                    {
                        "title": "테스트전자 123456 주가",
                        "snippet": "테스트전자 현재가 12,300원.",
                    }
                ],
                "error": None,
            },
        ]
    )
    state = _invoke_state(
        "오늘 테스트전자 주가 어때?",
        reasoning_client=MockLLMClient(),
        web_search_client=search_client,
    )

    assert search_client.payloads[0]["query"] == "테스트전자 주가 현재가"
    assert any("123456" in query for query in state["search_queries_tried"][1:])
    assert state["search_validation"]["is_answerable"] is True


def test_nvidia_stock_price_query_uses_finance_domain_numeric_type_and_answerable_price() -> None:
    query = "엔비디아 주가 알려줘"
    search_client = CapturingSearchClient(
        {
            "success": True,
            "provider": "test",
            "answer": None,
            "results": [
                {
                    "title": "엔비디아 NVIDIA Corp NVDA Stock Price",
                    "snippet": "엔비디아 NVDA current price is 913.45 USD.",
                    "url": "https://finance.example.com/quote/NVDA",
                }
            ],
            "error": None,
        }
    )
    state = _invoke_state(
        query,
        reasoning_client=ValidationSequenceReasoningClient(
            router_response=INFO_REQUEST_ROUTER_RESPONSE,
            info_slots={
                "query": query,
                "infoKind": "GENERAL",
                "domainCategory": "finance",
                "expectedAnswerType": "numeric_value",
                "requiresWebSearch": True,
                "missingFields": [],
            },
            validation_results=[
                {
                    "isRelevant": True,
                    "isAnswerable": True,
                    "needsClarification": False,
                    "needsContext": False,
                    "shouldRetry": False,
                    "expectedAnswerType": "numeric_value",
                    "directAnswer": "913.45 USD",
                    "groundedSummary": "엔비디아 NVDA current price is 913.45 USD.",
                }
            ],
        ),
        web_search_client=search_client,
    )

    assert state["search_plan"]["topic"] == "finance"
    assert "domainCategory" not in state["search_plan"]
    assert "expectedAnswerType" not in state["search_plan"]
    assert state["search_plan"]["country"] == "south korea"
    assert search_client.payloads[0]["topic"] == "finance"
    assert "domainCategory" not in search_client.payloads[0]
    assert "expectedAnswerType" not in search_client.payloads[0]
    assert state["search_validation"]["is_answerable"] is True


def test_finance_numeric_missing_price_retries_once_with_raw_content_without_query_bloat() -> None:
    query = "엔비디아 NVDA 주가 현재가 실시간 가격"
    search_client = CapturingSequentialSearchClient(
        [
            {
                "success": True,
                "provider": "test",
                "answer": None,
                "results": [
                    {
                        "title": "NVIDIA Corp NVDA Stock Price",
                        "snippet": "NVIDIA market page for NVDA.",
                        "url": "https://finance.example.com/quote/NVDA",
                    }
                ],
                "error": None,
            },
            {
                "success": True,
                "provider": "test",
                "answer": None,
                "results": [
                    {
                        "title": "NVIDIA Corp NVDA Stock Price",
                        "snippet": "NVDA current price is 913.45 USD.",
                        "url": "https://finance.example.com/quote/NVDA",
                    }
                ],
                "error": None,
            },
        ]
    )
    state = _invoke_state(
        query,
        reasoning_client=ValidationSequenceReasoningClient(
            router_response=INFO_REQUEST_ROUTER_RESPONSE,
            info_slots={
                "query": query,
                "infoKind": "GENERAL",
                "domainCategory": "finance",
                "expectedAnswerType": "numeric_value",
                "requiresWebSearch": True,
                "missingFields": [],
            },
            validation_results=[
                {
                    "isRelevant": True,
                    "isAnswerable": True,
                    "needsClarification": False,
                    "needsContext": False,
                    "shouldRetry": False,
                    "expectedAnswerType": "numeric_value",
                }
            ],
        ),
        web_search_client=search_client,
    )

    assert state["search_attempt_count"] == 2
    assert search_client.payloads[1]["searchDepth"] == "advanced"
    assert search_client.payloads[1]["includeRawContent"] is True
    assert state["search_queries_tried"][1]


def test_finance_query_retries_with_finance_topic_when_general_attempt_fails() -> None:
    query = "나스닥 지수 알려줘"
    search_client = CapturingSequentialSearchClient(
        [
            {
                "success": False,
                "provider": "test",
                "answer": None,
                "results": [],
                "error": None,
            },
            {
                "success": True,
                "provider": "test",
                "answer": "NASDAQ Composite is 17,250.12.",
                "results": [
                    {
                        "title": "NASDAQ Composite",
                        "snippet": "NASDAQ Composite is 17,250.12.",
                    }
                ],
                "error": None,
            },
        ]
    )
    state = _invoke_state(
        query,
        reasoning_client=ValidationSequenceReasoningClient(
            router_response=INFO_REQUEST_ROUTER_RESPONSE,
            info_slots={
                "query": query,
                "infoKind": "GENERAL",
                "searchTopic": "general",
                "domainCategory": "finance",
                "expectedAnswerType": "numeric_value",
                "requiresWebSearch": True,
                "missingFields": [],
            },
            validation_results=[
                {
                    "isRelevant": False,
                    "isAnswerable": False,
                    "needsClarification": False,
                    "needsContext": False,
                    "failureType": "NO_RESULTS",
                    "shouldRetry": True,
                    "reason": "general topic returned no finance result",
                },
                {
                    "isRelevant": True,
                    "isAnswerable": True,
                    "needsClarification": False,
                    "needsContext": False,
                    "expectedAnswerType": "numeric_value",
                    "directAnswer": "17,250.12",
                    "groundedSummary": "NASDAQ Composite is 17,250.12.",
                },
            ],
        ),
        web_search_client=search_client,
    )

    assert state["search_attempt_count"] == 1
    assert search_client.payloads[0]["topic"] == "finance"


def test_search_validation_rejects_result_with_mismatched_requested_date() -> None:
    state = _invoke_state(
        "2026년 5월 13일 롯데 자이언츠 경기 상대팀",
        reasoning_client=ValidationSequenceReasoningClient(
            router_response=INFO_REQUEST_ROUTER_RESPONSE,
            info_slots={
                "query": "2026-05-13 롯데 자이언츠 경기 상대팀",
                "infoKind": "SPORTS",
                "domainCategory": "sports",
                "expectedAnswerType": "schedule",
                "requiresWebSearch": True,
                "missingFields": [],
            },
            validation_results=[
                {
                    "isRelevant": True,
                    "isAnswerable": True,
                    "needsClarification": False,
                    "needsContext": False,
                    "reason": "should not be used because deterministic date check wins",
                }
            ],
        ),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "answer": "롯데 자이언츠는 5월 12일 한화 이글스와 경기한다.",
                "results": [
                    {
                        "title": "KBO 일정",
                        "snippet": "롯데 자이언츠는 5월 12일 한화 이글스와 경기한다.",
                    }
                ],
                "error": None,
            }
        ),
    )

    assert state["search_validation"]["failure_type"] == "DATE_MISMATCH"
    assert state["search_validation"]["is_answerable"] is False


def test_today_seoul_weather_query_infers_weather_current_status() -> None:
    query = "오늘 서울 날씨 어때"
    state = _invoke_state(
        query,
        reasoning_client=TypedInfoReasoningClient(
            query=query,
            domain_category="weather",
            expected_answer_type="current_status",
            direct_answer="맑음, 18도",
            grounded_summary="오늘 서울 날씨는 맑고 현재 기온은 18도입니다.",
        ),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "answer": "오늘 서울 날씨는 맑고 현재 기온은 18도입니다.",
                "results": [{"title": "서울 날씨", "snippet": "맑음, 현재 18도"}],
                "error": None,
            }
        ),
    )

    assert state["search_plan"]["topic"] == "general"
    assert "domainCategory" not in state["search_plan"]
    assert "expectedAnswerType" not in state["search_plan"]


def test_esports_recent_match_result_uses_esports_domain_and_preserves_query_terms() -> None:
    utterance = "티원이랑 디케이 가장 최근 경기 결과 알려줘"
    search_client = CapturingSearchClient(
        {
            "success": True,
            "provider": "test",
            "answer": "T1과 DK의 최근 경기 결과 요약",
            "results": [
                {
                    "title": "T1 DK match result",
                    "snippet": "T1 and DK recent match result",
                }
            ],
            "error": None,
        }
    )
    state = _invoke_state(
        utterance,
        reasoning_client=ValidationSequenceReasoningClient(
            router_response=INFO_REQUEST_ROUTER_RESPONSE,
            info_slots={
                "query": utterance,
                "infoKind": "GENERAL",
                "searchTopic": "general",
                "searchTimeRange": "day",
                "backupQueries": ["T1 DK latest match result"],
                "exactTerms": ["티원", "디케이"],
                "aliasTerms": ["T1", "DK"],
                "country": "south korea",
                "language": "ko",
                "domainCategory": "esports",
                "expectedAnswerType": "result",
                "requiresWebSearch": True,
                "missingFields": [],
            },
            validation_results=[
                {
                    "isRelevant": True,
                    "isAnswerable": True,
                    "needsClarification": False,
                    "needsContext": False,
                    "shouldRetry": False,
                    "expectedAnswerType": "result",
                    "reason": "esports match result is supported",
                }
            ],
        ),
        web_search_client=search_client,
    )

    assert "domainCategory" not in state["search_plan"]
    assert "exactTerms" not in state["search_plan"]
    assert "aliasTerms" not in state["search_plan"]
    assert "티원" in state["search_plan"]["primaryQuery"]
    assert "디케이" in state["search_plan"]["primaryQuery"]
    assert "domainCategory" not in search_client.payloads[0]
    assert search_client.payloads[0]["query"] == state["search_plan"]["primaryQuery"]
    assert "domainCategory" not in state["search_debug"][0]["internalMetadata"]


def test_esports_schedule_plan_prioritizes_english_schedule_and_relaxes_policy() -> None:
    nodes = GraphNodes(
        AgentDependencies(
            settings=Settings(llm_provider="mock"),
            llm_client=MockLLMClient(),
            reasoning_client=MockLLMClient(),
            context_client=MockContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=StaticSearchClient({"success": False, "results": []}),
        )
    )
    state = {
        "utterance": "today Valorant DRX match schedule",
        "metadata": {"timestamp": "2026-05-15T10:00:00+09:00"},
    }
    base_payload = {
        "requestId": "REQ-001",
        "sessionId": "SESSION-001",
        "patientId": "PATIENT-001",
        "query": "today Valorant DRX match schedule",
        "metadata": state["metadata"],
    }
    search_plan = nodes._build_search_plan(
        state,
        entities={
            "query": "today Valorant DRX match schedule",
            "infoKind": "GENERAL",
            "aliasTerms": ["DRX"],
            "exactTerms": ["DRX"],
        },
        base_payload=base_payload,
    )

    assert search_plan["queries"][1] == "2026-05-15 DRX VCT Valorant schedule"

    tier_two_payload = nodes._rebuild_search_payload(
        base_payload=base_payload,
        query=search_plan["primaryQuery"],
        search_plan=search_plan,
        recovery_plan=None,
        retry_source="sourcePolicyTier2",
    )
    tier_three_payload = nodes._rebuild_search_payload(
        base_payload=base_payload,
        query=search_plan["primaryQuery"],
        search_plan=search_plan,
        recovery_plan=None,
        retry_source="sourcePolicyTier3",
    )

    assert "lolesports.com" in tier_two_payload["includeDomains"]
    assert "sports.news.naver.com" in tier_two_payload["includeDomains"]
    assert "koreabaseball.com" not in tier_two_payload["includeDomains"]
    assert "includeDomains" not in tier_three_payload
    assert tier_three_payload["sourcePolicyTier"] == 3


def test_esports_schedule_plan_uses_slot_alias_and_keeps_esports_policy() -> None:
    nodes = GraphNodes(
        AgentDependencies(
            settings=Settings(llm_provider="mock"),
            llm_client=MockLLMClient(),
            reasoning_client=MockLLMClient(),
            context_client=MockContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=StaticSearchClient({"success": False, "results": []}),
        )
    )
    state = {
        "utterance": "\uc624\ub298 \ub514\ud50c\ub7ec\uc2a4\uae30\uc544 \ub864 \uacbd\uae30 \ub204\uad6c\ub791 \ud574?",
        "metadata": {"timestamp": "2026-05-15T10:00:00+09:00"},
    }
    base_payload = {
        "requestId": "REQ-001",
        "sessionId": "SESSION-001",
        "patientId": "PATIENT-001",
        "query": state["utterance"],
        "metadata": state["metadata"],
    }
    search_plan = nodes._build_search_plan(
        state,
        entities={
            "query": state["utterance"],
            "infoKind": "GENERAL",
            "aliasTerms": ["Dplus KIA"],
        },
        base_payload=base_payload,
    )

    assert any("Dplus KIA" in query for query in search_plan["queries"])

    tier_two_payload = nodes._rebuild_search_payload(
        base_payload=base_payload,
        query=search_plan["primaryQuery"],
        search_plan=search_plan,
        recovery_plan=None,
        retry_source="sourcePolicyTier2",
    )

    assert "lolesports.com" in tier_two_payload["includeDomains"]
    assert "koreabaseball.com" not in tier_two_payload["includeDomains"]


def test_general_sports_query_keeps_sports_domain_category() -> None:
    utterance = "오늘 야구 경기 결과 알려줘"
    state = _invoke_state(
        utterance,
        reasoning_client=ValidationSequenceReasoningClient(
            router_response=INFO_REQUEST_ROUTER_RESPONSE,
            info_slots={
                "query": utterance,
                "infoKind": "GENERAL",
                "searchTopic": "general",
                "searchTimeRange": "day",
                "domainCategory": "sports",
                "expectedAnswerType": "result",
                "requiresWebSearch": True,
                "missingFields": [],
            },
            validation_results=[
                {
                    "isRelevant": True,
                    "isAnswerable": True,
                    "needsClarification": False,
                    "needsContext": False,
                    "shouldRetry": False,
                    "expectedAnswerType": "result",
                    "reason": "sports match result is supported",
                }
            ],
        ),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "answer": "오늘 야구 경기 결과 요약",
                "results": [{"title": "야구 경기 결과", "snippet": "오늘 야구 경기 결과"}],
                "error": None,
            }
        ),
    )

    assert "domainCategory" not in state["search_plan"]


def test_source_policy_applies_official_domains_and_debug_metadata() -> None:
    query = "today sports schedule"
    search_client = CapturingSearchClient(
        {
            "success": True,
            "provider": "test",
            "answer": None,
            "results": [
                {
                    "title": "Official sports schedule",
                    "snippet": "today sports schedule is available",
                    "url": "https://www.flashscore.co.kr/match/test",
                }
            ],
            "error": None,
        }
    )

    state = _invoke_state(
        query,
        reasoning_client=ValidationSequenceReasoningClient(
            router_response=INFO_REQUEST_ROUTER_RESPONSE,
            info_slots={
                "query": query,
                "infoKind": "SPORTS",
                "domainCategory": "sports",
                "expectedAnswerType": "schedule",
                "requiresWebSearch": True,
                "missingFields": [],
            },
            validation_results=[
                {
                    "isRelevant": True,
                    "isAnswerable": True,
                    "needsClarification": False,
                    "needsContext": False,
                    "shouldRetry": False,
                    "expectedAnswerType": "schedule",
                }
            ],
        ),
        web_search_client=search_client,
    )

    payload = search_client.payloads[0]
    assert payload["includeDomains"] == [
        "flashscore.co.kr",
        "koreabaseball.com",
        "m.koreabaseball.com",
        "sports.news.naver.com",
        "m.sports.naver.com",
    ]
    assert "sourcePolicyTier" not in payload
    assert "selectedSourcePolicy" not in payload
    assert "searchDomain" not in payload
    assert "queryPrefix" not in payload
    assert "deterministicExtractionPreferred" not in payload
    assert "searchDomain" not in state["search_plan"]
    assert "queryPrefix" not in state["search_plan"]
    assert state["search_plan"]["includeDomains"] == [
        "flashscore.co.kr",
        "koreabaseball.com",
        "m.koreabaseball.com",
        "sports.news.naver.com",
        "m.sports.naver.com",
    ]
    debug_metadata = state["search_debug"][0]["internalMetadata"]
    assert "selectedSourcePolicy" not in debug_metadata
    assert debug_metadata["includeDomainsApplied"] == [
        "flashscore.co.kr",
        "koreabaseball.com",
        "m.koreabaseball.com",
        "sports.news.naver.com",
        "m.sports.naver.com",
    ]


def test_search_plan_passes_tavily_controls_from_info_slots() -> None:
    query = "서울 주말 행사 알려줘"
    search_client = CapturingSearchClient(
        {
            "success": True,
            "provider": "test",
            "answer": "서울 주말 행사 목록입니다.",
            "results": [{"title": "서울 행사", "snippet": "주말 행사 목록"}],
            "error": None,
        }
    )

    state = _invoke_state(
        query,
        reasoning_client=ValidationSequenceReasoningClient(
            router_response={
                **INFO_REQUEST_ROUTER_RESPONSE,
                "problemDefinition": "user asks for local event information",
            },
            info_slots={
                "query": query,
                "infoKind": "GENERAL",
                "searchTopic": "general",
                "country": "south korea",
                "maxResults": 12,
                "searchDepth": "advanced",
                "includeImages": True,
                "preferredDomains": ["visitseoul.net"],
                "requiresWebSearch": True,
                "missingFields": [],
            },
            validation_results=[
                {
                    "isRelevant": True,
                    "isAnswerable": True,
                    "needsClarification": False,
                    "needsContext": False,
                    "shouldRetry": False,
                    "reason": "local event result is answerable",
                }
            ],
        ),
        web_search_client=search_client,
    )

    payload = search_client.payloads[0]
    assert state["search_plan"]["query"] == "서울 주말 행사"
    assert state["search_plan"]["primaryQuery"] == "서울 주말 행사"
    assert payload["query"] == "서울 주말 행사"
    assert "알려줘" not in payload["query"]
    assert state["search_plan"]["country"] == "south korea"
    assert state["search_plan"]["maxResults"] == 12
    assert state["search_plan"]["searchDepth"] == "advanced"
    assert state["search_plan"]["includeImages"] is True
    assert state["search_plan"]["includeDomains"] == ["visitseoul.net"]
    assert payload["country"] == "south korea"
    assert payload["maxResults"] == 12
    assert payload["searchDepth"] == "advanced"
    assert payload["includeImages"] is True
    assert payload["includeDomains"] == ["visitseoul.net"]


def test_relative_today_query_adds_requested_date_to_search_payload() -> None:
    query = "today seoul weather"
    search_client = CapturingSearchClient(
        {
            "success": True,
            "provider": "test",
            "answer": None,
            "results": [
                {
                    "title": "Seoul weather",
                    "snippet": "Seoul weather is clear.",
                    "url": "https://weather.go.kr/weather",
                }
            ],
            "error": None,
        }
    )

    state = _invoke_state(
        query,
        reasoning_client=ValidationSequenceReasoningClient(
            router_response=INFO_REQUEST_ROUTER_RESPONSE,
            info_slots={
                "query": query,
                "infoKind": "WEATHER",
                "domainCategory": "weather",
                "expectedAnswerType": "current_status",
                "requiresWebSearch": True,
                "missingFields": [],
            },
            validation_results=[
                {
                    "isRelevant": True,
                    "isAnswerable": True,
                    "needsClarification": False,
                    "needsContext": False,
                    "shouldRetry": False,
                    "expectedAnswerType": "current_status",
                }
            ],
        ),
        web_search_client=search_client,
    )

    assert search_client.payloads[0]["query"] == "today seoul weather 2026-04-24"
    assert state["search_plan"]["primaryQuery"] == "today seoul weather 2026-04-24"
    assert "absoluteDateHint" not in state["search_plan"]


def test_relative_recent_and_this_week_queries_add_absolute_context() -> None:
    nodes = GraphNodes(
        AgentDependencies(
            settings=Settings(llm_provider="mock"),
            llm_client=MockLLMClient(),
            reasoning_client=MockLLMClient(),
            response_client=MockLLMClient(),
            info_answer_client=MockLLMClient(),
            reference_resolution_client=MockLLMClient(),
            context_client=MockContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=StaticSearchClient(
                {"success": False, "provider": "test", "results": [], "error": None}
            ),
        )
    )
    state = {"metadata": {"requestedAt": "2026-04-24T10:00:00+09:00"}}

    recent_query = nodes._query_with_absolute_date_context(
        state,
        "latest OpenAI pricing news",
    )
    week_query = nodes._query_with_absolute_date_context(
        state,
        "this week sports schedule",
    )

    assert recent_query == "latest OpenAI pricing news as of 2026-04-24"
    assert week_query == "this week sports schedule 2026-04-20 to 2026-04-26"


def test_source_policy_filters_low_trust_domains_from_mixed_results() -> None:
    query = "today sports schedule"
    state = _invoke_state(
        query,
        reasoning_client=ValidationSequenceReasoningClient(
            router_response=INFO_REQUEST_ROUTER_RESPONSE,
            info_slots={
                "query": query,
                "infoKind": "SPORTS",
                "domainCategory": "sports",
                "expectedAnswerType": "schedule",
                "requiresWebSearch": True,
                "missingFields": [],
            },
            validation_results=[
                {
                    "isRelevant": True,
                    "isAnswerable": True,
                    "needsClarification": False,
                    "needsContext": False,
                    "shouldRetry": False,
                    "expectedAnswerType": "schedule",
                }
            ],
        ),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "answer": None,
                "results": [
                    {
                        "title": "Namu mirror",
                        "snippet": "untrusted schedule text",
                        "url": "https://namu.wiki/w/sports",
                    },
                    {
                        "title": "Official sports schedule",
                        "snippet": "trusted schedule text",
                        "url": "https://www.flashscore.co.kr/match/test",
                    },
                ],
                "error": None,
            }
        ),
    )

    urls = [item["url"] for item in state["search_results"]["results"]]
    assert urls == [
        "https://namu.wiki/w/sports",
        "https://www.flashscore.co.kr/match/test",
    ]
    assert "excludedResultCount" not in state["search_debug"][0]["internalMetadata"]


def test_source_policy_fallback_tiers_expand_then_remove_include_domains() -> None:
    query = "today sports schedule"
    search_client = CapturingSequentialSearchClient(
        [
            {"success": False, "provider": "test", "answer": None, "results": [], "error": None},
            {"success": False, "provider": "test", "answer": None, "results": [], "error": None},
            {"success": False, "provider": "test", "answer": None, "results": [], "error": None},
        ]
    )

    state = _invoke_state(
        query,
        reasoning_client=ValidationSequenceReasoningClient(
            router_response=INFO_REQUEST_ROUTER_RESPONSE,
            info_slots={
                "query": query,
                "infoKind": "SPORTS",
                "domainCategory": "sports",
                "expectedAnswerType": "schedule",
                "requiresWebSearch": True,
                "missingFields": [],
            },
            validation_results=[
                {
                    "isRelevant": False,
                    "isAnswerable": False,
                    "needsClarification": False,
                    "needsContext": False,
                    "failureType": "SEARCH_NO_RESULTS",
                    "shouldRetry": False,
                },
                {
                    "isRelevant": False,
                    "isAnswerable": False,
                    "needsClarification": False,
                    "needsContext": False,
                    "failureType": "SEARCH_NO_RESULTS",
                    "shouldRetry": False,
                },
                {
                    "isRelevant": False,
                    "isAnswerable": False,
                    "needsClarification": False,
                    "needsContext": False,
                    "failureType": "SEARCH_NO_RESULTS",
                    "shouldRetry": False,
                },
            ],
        ),
        web_search_client=search_client,
    )

    assert state["search_attempt_count"] == 1
    assert "sourcePolicyTier" not in search_client.payloads[0]
    assert search_client.payloads[0]["includeDomains"] == [
        "flashscore.co.kr",
        "koreabaseball.com",
        "m.koreabaseball.com",
        "sports.news.naver.com",
        "m.sports.naver.com",
    ]


def test_validation_rewrite_changing_proper_noun_is_discarded() -> None:
    nodes = GraphNodes(
        AgentDependencies(
            settings=Settings(llm_provider="mock"),
            llm_client=MockLLMClient(),
            reasoning_client=MockLLMClient(),
            response_client=MockLLMClient(),
            info_answer_client=MockLLMClient(),
            reference_resolution_client=MockLLMClient(),
            context_client=MockContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=StaticSearchClient(
                {"success": False, "provider": "test", "results": [], "error": None}
            ),
        )
    )

    normalized = nodes._normalize_info_search_validation(
        {
            "isRelevant": False,
            "isAnswerable": False,
            "needsClarification": False,
            "needsContext": False,
            "shouldRetry": True,
            "rewriteQuery": "TSLA stock price",
        },
        deterministic={
            "is_relevant": False,
            "is_answerable": False,
            "needs_context": False,
            "needs_clarification": False,
        },
        query="NVDA stock price",
        state={
            "utterance": "NVDA stock price",
            "entities": {"aliasTerms": ["NVDA"]},
            "search_plan": {
                "domainCategory": "finance",
                "expectedAnswerType": "numeric_value",
                "aliasTerms": ["NVDA"],
            },
        },
    )

    assert normalized["rewrite_query"] is None
    assert normalized["failure_type"] == "VALIDATION_REWRITE_INVALID"


def test_validation_accepts_grounded_answer_even_if_model_marks_unusable() -> None:
    nodes = GraphNodes(
        AgentDependencies(
            settings=Settings(llm_provider="mock"),
            llm_client=MockLLMClient(),
            reasoning_client=MockLLMClient(),
            response_client=MockLLMClient(),
            info_answer_client=MockLLMClient(),
            reference_resolution_client=MockLLMClient(),
            context_client=MockContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=StaticSearchClient(
                {"success": True, "provider": "test", "results": [], "error": None}
            ),
        )
    )

    normalized = nodes._normalize_info_search_validation(
        {
            "isRelevant": False,
            "isAnswerable": False,
            "needsClarification": False,
            "needsContext": False,
            "shouldRetry": False,
            "finalFallbackReason": SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value,
            "reason": "search results do not match the main target in the query",
            "directAnswer": "Recent social issues include election and housing debates.",
            "groundedSummary": "Recent social issues include election and housing debates.",
        },
        deterministic={
            "is_relevant": False,
            "is_answerable": False,
            "needs_context": False,
            "needs_clarification": False,
        },
        query="recent social issues",
        state={
            "utterance": "What social issues are trending?",
            "entities": {"query": "recent social issues"},
            "search_plan": {"topic": "general"},
        },
    )

    assert normalized["is_relevant"] is True
    assert normalized["is_answerable"] is True
    assert normalized["should_retry"] is False
    assert normalized["final_fallback_reason"] is None


def test_broad_issue_summary_query_infers_summary() -> None:
    query = "요즘 이슈 요약해줘"
    state = _invoke_state(
        query,
        reasoning_client=TypedInfoReasoningClient(
            query=query,
            domain_category="social_issue",
            expected_answer_type="summary",
            grounded_summary="요즘 주요 이슈는 여러 현안을 중심으로 보도되고 있습니다.",
        ),
        web_search_client=StaticSearchClient(
            {
                "success": True,
                "provider": "test",
                "answer": "요즘 주요 이슈는 여러 현안을 중심으로 보도되고 있습니다.",
                "results": [{"title": "주요 이슈", "snippet": "요즘 주요 이슈 요약"}],
                "error": None,
            }
        ),
    )

    assert "expectedAnswerType" not in state["search_plan"]


class CapturingSequentialSearchClient:
    def __init__(self, results: list[dict[str, Any]]) -> None:
        self._results = list(results)
        self.payloads: list[dict[str, Any]] = []

    async def search(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.payloads.append(dict(payload))
        index = min(len(self.payloads) - 1, len(self._results) - 1)
        result = dict(self._results[index])
        result["query"] = payload.get("query")
        return result


class ValidationSequenceReasoningClient(MockLLMClient):
    def __init__(
        self,
        *,
        validation_results: list[dict[str, Any]],
        info_slots: dict[str, Any] | None = None,
        router_response: dict[str, Any] | None = None,
    ) -> None:
        self._validation_results = list(validation_results)
        self._validation_call_count = 0
        self._info_slots = info_slots
        self._router_response = router_response

    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        if schema_name == "router":
            if self._router_response is not None:
                return self._router_response
        if schema_name == "info_slots":
            if self._info_slots is not None:
                return self._info_slots
        if schema_name == "info_search_validation":
            index = min(self._validation_call_count, len(self._validation_results) - 1)
            self._validation_call_count += 1
            result = self._validation_results[index]
            return dict(result)
        return await super().complete_json(messages, schema_name=schema_name)


INFO_REQUEST_ROUTER_RESPONSE = {
    "problemDefinition": "user asks for sports schedule details",
    "taskType": "INFO_REQUEST",
    "intent": "INFO_REQUEST",
    "intentConfidence": 0.91,
    "needsContext": False,
    "reason": "sports information request",
}


class EmptyContextClient:
    async def get_recent_context(self, payload: dict[str, Any]) -> dict[str, Any]:
        del payload
        return {"success": True, "recentContext": [], "error": None}


class FollowUpInfoReasoningClient(MockLLMClient):
    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        if schema_name == "router":
            return {
                "problemDefinition": "사용자가 앞선 맥락을 전제로 정보를 물었다.",
                "taskType": "INFO_REQUEST",
                "intent": "INFO_REQUEST",
                "intentConfidence": 0.82,
                "needsContext": True,
                "reason": "follow-up info question",
            }
        return await super().complete_json(messages, schema_name=schema_name)


class ChattyInfoSlotReasoningClient(MockLLMClient):
    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        if schema_name == "router":
            return {
                "problemDefinition": "pricing info request",
                "taskType": "INFO_REQUEST",
                "intent": "INFO_REQUEST",
                "intentConfidence": 0.91,
                "needsContext": False,
                "reason": "explicit external knowledge question",
            }
        if schema_name == "info_slots":
            return {
                "query": "Please tell me OpenAI pricing changes in simple terms",
                "infoKind": "GENERAL",
                "requiresWebSearch": True,
                "missingFields": [],
            }
        return await super().complete_json(messages, schema_name=schema_name)


class NewsInfoSlotReasoningClient(MockLLMClient):
    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        if schema_name == "router":
            return {
                "problemDefinition": "news info request",
                "taskType": "INFO_REQUEST",
                "intent": "INFO_REQUEST",
                "intentConfidence": 0.91,
                "needsContext": False,
                "reason": "explicit external knowledge question",
            }
        if schema_name == "info_slots":
            return {
                "query": "OpenAI pricing changes",
                "infoKind": "GENERAL",
                "searchTopic": None,
                "searchTimeRange": None,
                "requiresWebSearch": True,
                "missingFields": [],
            }
        return await super().complete_json(messages, schema_name=schema_name)


class SearchPlanReasoningClient(MockLLMClient):
    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        if schema_name == "router":
            return {
                "problemDefinition": "news info request",
                "taskType": "INFO_REQUEST",
                "intent": "INFO_REQUEST",
                "intentConfidence": 0.93,
                "needsContext": False,
                "reason": "explicit external knowledge question",
            }
        if schema_name == "info_slots":
            return {
                "query": "오픈AI 가격 정책 최근 뉴스",
                "infoKind": "GENERAL",
                "searchTopic": "news",
                "searchTimeRange": "day",
                "backupQueries": [
                    "OpenAI pricing changes",
                    "\"OpenAI\" pricing changes news",
                ],
                "exactTerms": ["OpenAI"],
                "aliasTerms": ["오픈AI"],
                "requiresWebSearch": True,
                "missingFields": [],
            }
        return await super().complete_json(messages, schema_name=schema_name)


class WeatherFalseSlotReasoningClient(MockLLMClient):
    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        if schema_name == "info_slots":
            return {
                "query": "오늘 서울 날씨는 어때",
                "infoKind": "WEATHER",
                "requiresWebSearch": False,
                "missingFields": [],
            }
        return await super().complete_json(messages, schema_name=schema_name)


class RewriteValidationReasoningClient(MockLLMClient):
    def __init__(self) -> None:
        super().__init__()
        self.validation_calls = 0

    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        if schema_name == "info_search_validation":
            self.validation_calls += 1
            if self.validation_calls == 1:
                return {
                    "isRelevant": False,
                    "isAnswerable": False,
                    "needsClarification": False,
                    "needsContext": False,
                    "clarificationQuestion": None,
                    "rewriteQuery": "서울 오늘 날씨",
                    "reason": "검색 결과가 다른 지역을 가리킵니다.",
                }
            return {
                "isRelevant": True,
                "isAnswerable": True,
                "needsClarification": False,
                "needsContext": False,
                "clarificationQuestion": None,
                "rewriteQuery": None,
                "reason": "질문한 지역의 날씨를 답할 수 있습니다.",
            }
        return await super().complete_json(messages, schema_name=schema_name)


class WrongDomainValidationReasoningClient(MockLLMClient):
    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        if schema_name == "info_slots":
            return {
                "query": "롯데 자이언츠 2026년 5월 12일 경기 결과",
                "infoKind": "SPORTS",
                "searchTopic": "sports",
                "searchTimeRange": "day",
                "backupQueries": ["롯데 자이언츠 경기 결과", "KBO 롯데 자이언츠"],
                "exactTerms": ["KBO", "롯데 자이언츠"],
                "aliasTerms": ["Lotte Giants"],
                "country": "south korea",
                "language": "ko",
                "domainCategory": "sports",
                "expectedAnswerType": "match_result",
                "mustIncludeConcepts": [["KBO"], ["롯데 자이언츠"]],
                "avoidConcepts": [["MLB"]],
                "requiresWebSearch": True,
                "missingFields": [],
            }
        if schema_name == "info_search_validation":
            return {
                "isRelevant": False,
                "isAnswerable": False,
                "needsClarification": False,
                "needsContext": False,
                "clarificationQuestion": None,
                "rewriteQuery": None,
                "failureType": "WRONG_DOMAIN",
                "missingConcepts": ["KBO", "롯데 자이언츠"],
                "badMatches": ["IPL", "MLB"],
                "shouldRetry": True,
                "recoverySearchPlan": {
                    "country": "south korea",
                    "language": "ko",
                    "domainCategory": "sports",
                    "expectedAnswerType": "match_result",
                    "mustIncludeConcepts": [["KBO"], ["롯데 자이언츠"]],
                    "avoidConcepts": [["MLB"], ["IPL"]],
                },
                "finalFallbackReason": "SEARCH_NO_RELEVANT_RESULTS",
                "reason": "search result is from another league",
            }
        return await super().complete_json(messages, schema_name=schema_name)


class PolishingInfoClient(MockLLMClient):
    def __init__(self, text_response: str) -> None:
        super().__init__()
        self.model = "info-polisher"
        self.text_response = text_response

    async def complete_text(self, messages: list[dict[str, str]]) -> str:
        del messages
        return self.text_response


class FailingTextClient(MockLLMClient):
    async def complete_text(self, messages: list[dict[str, str]]) -> str:
        del messages
        raise RuntimeError("response generation failed")
