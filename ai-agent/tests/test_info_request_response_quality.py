from __future__ import annotations

import asyncio

from app.builders.response_builder import (
    build_info_answer_draft,
    build_info_request_fallback_text,
    build_response_text,
    info_answer_needs_polish,
    sanitize_info_response_text,
    search_results_need_polish,
    validate_info_answer_matches_expected_type,
    validate_polish_preserves_draft_facts,
)
from app.clients.context_client import MockContextClient
from app.clients.llm_client import MockLLMClient
from app.clients.object_policy_client import MockObjectPolicyClient
from app.config import AgentDependencies, Settings
from app.core.graph import compile_graph
from app.core.state import initial_agent_state
from app.schemas.api import AgentPlanRequest, response_from_state
from app.schemas.enums import SearchFallbackReason
from tests.test_agent_plan_delivery import base_request


def test_build_info_answer_draft_filters_ui_artifact_weather_answer() -> None:
    draft = build_info_answer_draft(
        {
            "success": True,
            "query": "오늘 날씨 알려줘",
            "answer": "## 날씨. 별표를 누르면 관심지역으로 등록 또는 삭제할 수 있습니다.",
            "results": [
                {
                    "title": "서울 날씨",
                    "snippet": "오늘 서울은 대체로 맑고 최고 23도, 최저 14도예요.",
                }
            ],
        }
    )

    assert draft == "오늘 서울은 대체로 맑고 최고 23도, 최저 14도예요."


def test_build_info_answer_draft_filters_source_url_fragment() -> None:
    draft = build_info_answer_draft(
        {
            "success": True,
            "query": "월드컵 한국 첫 경기 누구랑 해",
            "answer": "Maeil Business News Korea 매일경제 60 (https://www.mk.",
            "results": [
                {
                    "title": "Maeil Business News Korea",
                    "snippet": "Maeil Business News Korea 매일경제 60 (https://www.mk.",
                }
            ],
        },
        expected_answer_type="schedule",
    )

    assert draft is None


def test_build_info_answer_draft_formats_weather_snippet_as_conversation() -> None:
    draft = build_info_answer_draft(
        {
            "success": True,
            "query": "오늘 날씨 알려줘",
            "answer": "[! [[날씨] 오늘 흐리고 중부 약한 비.",
            "results": [],
        }
    )

    assert draft == "오늘은 흐리고 중부에는 약한 비가 와요."


def test_natural_weather_search_answer_does_not_need_llm_polish() -> None:
    search_results = {
        "success": True,
        "query": "오늘 날씨 2026-04-24",
        "answer": "Mock 검색 결과 기준으로 오늘 날씨는 맑음이고, 낮 동안 큰 비 예보는 없어요.",
        "results": [],
    }

    draft = build_info_answer_draft(search_results)

    assert draft is not None
    assert "맑음" in draft
    assert info_answer_needs_polish(draft) is False
    assert search_results_need_polish(search_results) is False


def test_build_info_answer_draft_ignores_direct_answer_candidate() -> None:
    draft = build_info_answer_draft(
        {
            "success": True,
            "query": "recent social issues",
            "directAnswer": "Election campaigns, strikes, and diplomatic debates.",
            "groundedSummary": (
                "Recent social issues include active local election campaigning and labor disputes. "
                "Diplomatic and security debates are also drawing attention."
            ),
            "answer": "Election campaigns, strikes, and diplomatic debates.",
            "results": [],
        },
        expected_answer_type="summary",
    )

    assert draft == (
        "Recent social issues include active local election campaigning and labor disputes. "
        "Diplomatic and security debates are also drawing attention라고 해요."
    )


def test_info_answer_validation_does_not_require_direct_answer_literal() -> None:
    valid, reason = validate_info_answer_matches_expected_type(
        "Recent social issues include active local election campaigning and labor disputes.",
        expected_answer_type="summary",
        direct_answer="Election campaigns, strikes, and diplomatic debates.",
    )

    assert valid is True
    assert reason is None


def test_build_response_text_uses_query_aware_info_fallback() -> None:
    response_text = build_response_text(
        {
            "intent": "INFO_REQUEST",
            "utterance": "오늘 날씨 알려줘",
            "error_code": "WEB_SEARCH_FAILED",
        }
    )

    assert response_text == "날씨 정보를 바로 확인하지 못했어요. 잠시 후 다시 물어봐주세요."


def test_build_info_request_fallback_text_by_reason() -> None:
    assert build_info_request_fallback_text(SearchFallbackReason.USER_QUERY_UNCLEAR.value) == (
        "질문이 조금 넓어서 바로 답하기 어려워요. 알고 싶은 주제나 범위를 조금만 더 구체적으로 말해주시면 찾아볼게요."
    )
    assert build_info_request_fallback_text(SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value) == (
        "검색 결과에서 요청하신 정보를 충분히 확인하지 못했어요. 키워드를 조금 더 구체적으로 말해주시면 다시 찾아볼게요."
    )
    assert build_info_request_fallback_text(
        SearchFallbackReason.ANSWER_UNSUPPORTED_BY_RESULTS.value
    ) == "검색 결과에 일부 단서는 있었지만 답으로 확정할 만큼 근거가 충분하지 않았어요."
    assert build_info_request_fallback_text(SearchFallbackReason.SEARCH_PROVIDER_ERROR.value) == (
        "검색 서비스 연결에 문제가 있어서 지금은 정보를 확인하지 못했어요."
    )
    assert build_info_request_fallback_text(SearchFallbackReason.SEARCH_TIMEOUT.value) == (
        "검색 응답이 늦어져서 지금은 정보를 확인하지 못했어요. 잠시 뒤 다시 시도해주세요."
    )


def test_build_info_request_fallback_text_uses_existing_default_for_none_or_unknown() -> None:
    default_text = "지금은 필요한 정보를 바로 확인하지 못했어요. 다시 한 번 질문해주시겠어요?"

    assert build_info_request_fallback_text(None) == default_text
    assert build_info_request_fallback_text(SearchFallbackReason.UNKNOWN_ERROR.value) == default_text
    assert build_info_request_fallback_text("SOMETHING_ELSE") == default_text


def test_info_polish_guard_discards_changed_stock_price() -> None:
    draft = "엔비디아 주가는 현재 225.64달러입니다."
    polished = "엔비디아 주가는 현재 980달러대입니다."

    assert validate_polish_preserves_draft_facts(draft, polished) == (
        False,
        "missing_draft_number:225.64",
    )


def test_info_polish_guard_discards_changed_date() -> None:
    draft = "롯데 자이언츠는 2026년 5월 13일 한화 이글스와 경기합니다."
    polished = "롯데 자이언츠는 2026년 5월 12일 한화 이글스와 경기합니다."

    is_valid, reason = validate_polish_preserves_draft_facts(draft, polished)

    assert not is_valid
    assert reason and reason.startswith("missing_draft_date:")


def test_info_polish_guard_discards_changed_nc_opponent() -> None:
    draft = "오늘 롯데 자이언츠의 상대팀은 NC 다이노스입니다."
    polished = "오늘 롯데 자이언츠의 상대팀은 키움 히어로즈예요."

    is_valid, reason = validate_polish_preserves_draft_facts(draft, polished)

    assert not is_valid
    assert reason == "missing_draft_kbo_team:NC 다이노스"


def test_info_polish_guard_discards_changed_doosan_opponent() -> None:
    draft = "오늘 기아타이거즈의 상대팀은 두산 베어스입니다."
    polished = "오늘 기아타이거즈의 상대팀은 삼성 라이온즈예요."

    is_valid, reason = validate_polish_preserves_draft_facts(draft, polished)

    assert not is_valid
    assert reason == "missing_draft_kbo_team:두산 베어스"


def test_info_polish_guard_accepts_style_only_price_polish() -> None:
    draft = "엔비디아 주가는 현재 225.64달러입니다."
    polished = "엔비디아 주가는 현재 225.64달러예요."

    assert validate_polish_preserves_draft_facts(draft, polished) == (True, None)


def test_info_final_answer_discards_fact_changed_polish_and_keeps_draft() -> None:
    graph = _compile_polish_graph(
        draft="엔비디아 주가는 현재 225.64달러입니다.",
        polished="엔비디아 주가는 현재 980달러대입니다.",
    )
    request = AgentPlanRequest.model_validate(base_request("엔비디아 주가 알려줘"))

    state = graph.invoke(initial_agent_state(request))
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["responseText"] == "엔비디아 주가는 현재 225.64달러입니다."
    assert "980" not in data["responseText"]
    assert data["loopMeta"]["infoPolishUsed"] is False
    assert data["loopMeta"]["infoPolishDiscarded"] is True
    assert data["loopMeta"]["fallbackToDraftUsed"] is True


def test_info_final_answer_uses_style_only_polish() -> None:
    graph = _compile_polish_graph(
        draft="엔비디아 주가는 현재 225.64달러입니다.",
        polished="엔비디아 주가는 현재 225.64달러예요.",
    )
    request = AgentPlanRequest.model_validate(base_request("엔비디아 주가 알려줘"))

    state = graph.invoke(initial_agent_state(request))
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["responseText"] == "엔비디아 주가는 현재 225.64달러예요."
    assert data["loopMeta"]["infoPolishUsed"] is True
    assert data["loopMeta"]["infoPolishDiscarded"] is False
    assert data["loopMeta"]["fallbackToDraftUsed"] is False


def test_failed_web_search_keeps_info_request_intent() -> None:
    graph = compile_graph(
        AgentDependencies(
            settings=Settings(llm_provider="mock"),
            llm_client=MockLLMClient(),
            reasoning_client=MockLLMClient(),
            response_client=MockLLMClient(),
            info_answer_client=MockLLMClient(),
            reference_resolution_client=MockLLMClient(),
            context_client=MockContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=RaisingWebSearchClient(),
        )
    )
    request = AgentPlanRequest.model_validate(base_request("오늘 날씨 알려줘"))

    state = graph.invoke(initial_agent_state(request))
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["agentState"] == "FALLBACK"
    assert data["taskType"] == "INFO_REQUEST"
    assert data["intent"] == "INFO_REQUEST"
    assert data["error"]["code"] == "WEB_SEARCH_FAILED"
    assert data["responseText"] == "검색 서비스 연결에 문제가 있어서 지금은 정보를 확인하지 못했어요."


def test_low_quality_info_draft_triggers_info_polish_even_when_disabled() -> None:
    info_client = RecordingInfoClient("오늘은 흐리고 중부에는 약한 비가 와요.")
    graph = compile_graph(
        AgentDependencies(
            settings=Settings(llm_provider="mock", info_answer_polish_enabled=False),
            llm_client=MockLLMClient(),
            reasoning_client=MockLLMClient(),
            response_client=MockLLMClient(),
            info_answer_client=info_client,
            reference_resolution_client=MockLLMClient(),
            context_client=MockContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=WeirdWeatherSearchClient(),
        )
    )
    request = AgentPlanRequest.model_validate(base_request("오늘 날씨 알려줘"))

    state = graph.invoke(initial_agent_state(request))
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["agentState"] == "SUCCESS"
    assert data["intent"] == "INFO_REQUEST"
    assert data["responseText"] == "오늘은 흐리고 중부에는 약한 비가 와요."
    assert info_client.complete_text_calls == 1
    assert data["loopMeta"]["latency"]["infoFinalAnswerLlmMs"] >= 1
    assert data["loopMeta"]["infoPolishUsed"] is True
    assert data["loopMeta"]["infoPolishDiscarded"] is False
    assert data["loopMeta"]["fallbackToDraftUsed"] is False


def test_sanitize_info_response_text_removes_raw_snippet_artifacts() -> None:
    sanitized = sanitize_info_response_text(
        "[! [[날씨] 오늘 흐리고 | 최고 23도 | 최저 14도",
        "확인된 내용이 충분하지 않아 정확히 답하기 어려워요. 다시 말씀해주시면 한 번 더 확인해볼게요.",
        query="오늘 날씨 알려줘",
    )

    assert "[[" not in sanitized
    assert "[!" not in sanitized
    assert " | " not in sanitized
    assert sanitized.endswith(("요.", "니다."))


def test_info_polish_output_that_still_looks_like_snippet_falls_back_naturally() -> None:
    info_client = RecordingInfoClient("[[메뉴]] | 클릭 | 등록")
    graph = compile_graph(
        AgentDependencies(
            settings=Settings(llm_provider="mock", info_answer_polish_enabled=False),
            llm_client=MockLLMClient(),
            reasoning_client=MockLLMClient(),
            response_client=MockLLMClient(),
            info_answer_client=info_client,
            reference_resolution_client=MockLLMClient(),
            context_client=MockContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=WeirdWeatherSearchClient(),
        )
    )
    request = AgentPlanRequest.model_validate(base_request("오늘 날씨 알려줘"))

    state = graph.invoke(initial_agent_state(request))
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["intent"] == "INFO_REQUEST"
    assert data["responseText"] == "오늘은 흐리고 중부에는 약한 비가 와요."
    assert "[[" not in data["responseText"]
    assert "클릭" not in data["responseText"]
    assert data["loopMeta"]["infoPolishUsed"] is False
    assert data["loopMeta"]["infoPolishDiscarded"] is True
    assert data["loopMeta"]["fallbackToDraftUsed"] is True


class RaisingWebSearchClient:
    async def search(self, payload: dict[str, object]) -> dict[str, object]:
        del payload
        raise RuntimeError("search service unavailable")


class WeirdWeatherSearchClient:
    async def search(self, payload: dict[str, object]) -> dict[str, object]:
        query = str(payload.get("query") or "")
        return {
            "success": True,
            "provider": "mock-weird",
            "query": query,
            "answer": "[! [[날씨] 오늘 흐리고 중부 약한 비.",
            "results": [],
            "error": None,
        }


class FixedAnswerSearchClient:
    def __init__(self, answer: str) -> None:
        self.answer = answer

    async def search(self, payload: dict[str, object]) -> dict[str, object]:
        del payload
        return {
            "success": True,
            "provider": "fixed",
            "query": "",
            "answer": self.answer,
            "results": [],
            "error": None,
        }


class RecordingInfoClient:
    def __init__(self, text_response: str) -> None:
        self.model = "info-polisher"
        self.text_response = text_response
        self.complete_text_calls = 0

    @property
    def provider(self) -> str:
        return "recording"

    async def complete_text(self, messages: list[dict[str, str]]) -> str:
        del messages
        self.complete_text_calls += 1
        await asyncio.sleep(0)
        return self.text_response


def _compile_polish_graph(draft: str, polished: str):
    return compile_graph(
        AgentDependencies(
            settings=Settings(llm_provider="mock", info_answer_polish_enabled=True),
            llm_client=MockLLMClient(),
            reasoning_client=MockLLMClient(),
            response_client=MockLLMClient(),
            info_answer_client=RecordingInfoClient(polished),
            reference_resolution_client=MockLLMClient(),
            context_client=MockContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=FixedAnswerSearchClient(draft),
        )
    )
