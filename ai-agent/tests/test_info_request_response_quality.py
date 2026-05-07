from __future__ import annotations

import asyncio

from app.builders.response_builder import (
    build_info_answer_draft,
    build_response_text,
    sanitize_info_response_text,
)
from app.clients.context_client import MockContextClient
from app.clients.llm_client import MockLLMClient
from app.clients.object_policy_client import MockObjectPolicyClient
from app.config import AgentDependencies, Settings
from app.core.graph import compile_graph
from app.core.state import initial_agent_state
from app.schemas.api import AgentPlanRequest, response_from_state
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


def test_build_response_text_uses_query_aware_info_fallback() -> None:
    response_text = build_response_text(
        {
            "intent": "INFO_REQUEST",
            "utterance": "오늘 날씨 알려줘",
            "error_code": "WEB_SEARCH_FAILED",
        }
    )

    assert response_text == "날씨 정보를 바로 확인하지 못했어요. 잠시 후 다시 물어봐주세요."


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
    assert data["responseText"] == "날씨 정보를 바로 확인하지 못했어요. 잠시 후 다시 물어봐주세요."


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
    assert data["loopMeta"]["responseGenerationMode"] == "RESPONSE_MODEL"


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
    assert data["responseText"] == "확인된 내용이 충분하지 않아 정확히 답하기 어려워요. 다시 말씀해주시면 한 번 더 확인해볼게요."
    assert "[[" not in data["responseText"]
    assert "클릭" not in data["responseText"]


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
