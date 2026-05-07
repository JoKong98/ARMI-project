from __future__ import annotations

import asyncio
import json
import re
from typing import Any

from app.clients.context_client import MockContextClient
from app.clients.llm_client import MockLLMClient
from app.clients.object_policy_client import MockObjectPolicyClient
from app.clients.web_search_client import MockWebSearchClient
from app.config import AgentDependencies, Settings
from app.core.graph import compile_graph
from app.core.state import initial_agent_state
from app.schemas.api import AgentPlanRequest, response_from_state
from tests.test_agent_plan_delivery import base_request


class RecordingLLMClient:
    def __init__(
        self,
        *,
        model: str,
        text_response: str = "네, 잠깐 이야기 나눠요.",
        delay_seconds: float = 0.0,
        fail_text: bool = False,
    ) -> None:
        self.model = model
        self.text_response = text_response
        self.delay_seconds = delay_seconds
        self.fail_text = fail_text
        self.complete_text_calls: list[list[dict[str, str]]] = []
        self.complete_json_calls: list[str | None] = []
        self.analyze_calls = 0

    @property
    def provider(self) -> str:
        return "recording"

    async def analyze(self, state: dict[str, Any]) -> dict[str, Any]:
        self.analyze_calls += 1
        return {
            "problem_type": "FALLBACK",
            "problem_definition": "fallback",
            "task_type": "FALLBACK",
            "intent": "UNKNOWN",
            "intent_confidence": 0.3,
            "entities": {},
            "required_outcome": "fallback",
            "constraints": [],
        }

    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        self.complete_json_calls.append(schema_name)
        if schema_name == "router":
            return MockLLMClient._mock_router(messages)
        if schema_name == "reflection":
            return MockLLMClient._mock_reflection(messages)
        del messages
        return {}

    async def complete_text(self, messages: list[dict[str, str]]) -> str:
        self.complete_text_calls.append(messages)
        if self.delay_seconds:
            await asyncio.sleep(self.delay_seconds)
        if self.fail_text:
            raise RuntimeError("response generation failed")
        return self.text_response


def test_small_talk_uses_response_client_not_reasoning_model() -> None:
    reasoning_client = RecordingLLMClient(model="qwen3:30b")
    response_client = RecordingLLMClient(
        model="qwen3:8b",
        text_response="네, 좋아요. 무슨 이야기를 해볼까요?",
    )

    data = _invoke(
        "심심해",
        reasoning_client=reasoning_client,
        response_client=response_client,
    )

    assert data["taskType"] == "SMALL_TALK"
    assert data["loopMeta"]["responseGenerationMode"] == "RESPONSE_MODEL"
    assert data["loopMeta"]["responseModelUsed"] == "qwen3:8b"
    assert len(response_client.complete_text_calls) == 1
    assert reasoning_client.complete_text_calls == []
    assert data["loopMeta"]["responseModelUsed"] != "qwen3:30b"


def test_small_talk_response_client_timeout_returns_fallback_template() -> None:
    response_client = RecordingLLMClient(
        model="qwen3:8b",
        text_response="this should timeout",
        delay_seconds=0.05,
    )

    data = _invoke(
        "심심해",
        response_client=response_client,
        settings=Settings(llm_provider="mock", response_model_timeout_seconds=0.001),
    )

    assert data["taskType"] == "SMALL_TALK"
    assert data["responseText"]
    assert data["loopMeta"]["responseGenerationMode"] == "FALLBACK_TEMPLATE"
    assert data["loopMeta"]["responseTimeoutFallbackUsed"] is True
    assert len(response_client.complete_text_calls) == 1


def test_small_talk_response_is_limited_to_three_sentences() -> None:
    response_client = RecordingLLMClient(
        model="qwen3:8b",
        text_response="one. two. three. four.",
    )

    data = _invoke("심심해", response_client=response_client)

    assert _sentence_count(data["responseText"]) <= 3
    assert data["responseText"] == "one. two. three."


def test_info_request_uses_search_result_in_response_text() -> None:
    info_client = RecordingLLMClient(model="gemma3:4b", fail_text=True)

    data = _invoke("오늘 날씨 알려줘", info_answer_client=info_client)

    assert data["taskType"] == "INFO_REQUEST"
    assert "WEB_SEARCH" in data["loopMeta"]["usedTools"]
    assert "Mock" in data["responseText"]
    assert data["loopMeta"]["responseGenerationMode"] == "DETERMINISTIC"
    assert data["loopMeta"]["responseTimeoutFallbackUsed"] is True


def test_execution_request_uses_response_client_after_payload_build() -> None:
    response_client = RecordingLLMClient(
        model="qwen3:8b",
        text_response="요청을 준비할게요.",
    )

    data = _invoke(
        "휴대폰 좀 줘",
        response_client=response_client,
        settings=Settings(llm_provider="mock", action_response_polish_enabled=True),
    )

    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "DELIVER_OBJECT"
    assert data["loopMeta"]["responseGenerationMode"] == "RESPONSE_MODEL"
    assert data["loopMeta"]["responseModelUsed"] == "qwen3:8b"
    assert len(response_client.complete_text_calls) == 1
    assert "final_answer" in data["loopMeta"]["loopTrace"]

    prompt_payload = json.loads(response_client.complete_text_calls[0][-1]["content"])
    assert prompt_payload["utterance"] == "휴대폰 좀 줘"
    assert prompt_payload["intent"] == "DELIVER_OBJECT"
    assert prompt_payload["actionPlanSummary"]["actionTypes"]
    assert prompt_payload["payloadSummary"]["populatedPayloads"]
    assert prompt_payload["draftResponseText"]
    assert "responseDraft" not in prompt_payload
    assert prompt_payload["fallbackResponseText"]
    assert prompt_payload["safetyConstraints"]


def test_execution_request_uses_deterministic_response_by_default() -> None:
    response_client = RecordingLLMClient(
        model="qwen3:8b",
        text_response="요청을 준비할게요.",
    )

    data = _invoke("휴대폰 좀 줘", response_client=response_client)

    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "DELIVER_OBJECT"
    assert data["responseText"] == "휴대폰 요청 확인했어요. 가져올 수 있도록 준비할게요."
    assert data["loopMeta"]["responseGenerationMode"] == "DETERMINISTIC"
    assert data["loopMeta"]["responseModelUsed"] is None
    assert data["loopMeta"]["responseModelElapsedMs"] == 0
    assert response_client.complete_text_calls == []
    assert "final_answer" in data["loopMeta"]["loopTrace"]


def test_router_short_circuits_clear_keyword_info_request() -> None:
    reasoning_client = RecordingLLMClient(model="qwen3:30b")

    data = _invoke("오늘 날씨", reasoning_client=reasoning_client)

    assert data["taskType"] == "INFO_REQUEST"
    assert data["intent"] == "INFO_REQUEST"
    assert "router" not in reasoning_client.complete_json_calls
    assert "planning" not in reasoning_client.complete_json_calls
    assert "action_selection" not in reasoning_client.complete_json_calls


def test_ambiguous_context_reference_uses_planning_and_action_selection_llms() -> None:
    reasoning_client = RecordingLLMClient(model="qwen3:30b")

    data = _invoke("그거 가져다줘", reasoning_client=reasoning_client)

    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "DELIVER_OBJECT"
    assert "planning" in reasoning_client.complete_json_calls
    assert "action_selection" in reasoning_client.complete_json_calls


def test_execution_request_records_final_answer_debug_state() -> None:
    generated_text = "휴대폰 요청 확인했어요. 가져올 수 있도록 준비할게요."
    response_client = RecordingLLMClient(
        model="qwen3:8b",
        text_response=generated_text,
    )

    state = _invoke_state(
        "휴대폰 좀 줘",
        response_client=response_client,
        settings=Settings(llm_provider="mock", action_response_polish_enabled=True),
    )

    assert state["final_answer_input"]["intent"] == "DELIVER_OBJECT"
    assert state["final_answer_input"]["fallbackResponseText"]
    assert state["final_answer_prompt"]
    assert state["final_answer_raw_output"] == generated_text
    assert state["post_processed_response_text"] == generated_text
    assert state["response_generation_mode"] == "RESPONSE_MODEL"
    assert state["response_fallback_reason"] is None


def test_execution_request_marks_unsafe_raw_output_as_template_fallback() -> None:
    response_client = RecordingLLMClient(
        model="qwen3:8b",
        text_response="호출 완료",
    )

    data = _invoke(
        "간호사 불러줘",
        response_client=response_client,
        settings=Settings(llm_provider="mock", action_response_polish_enabled=True),
    )

    assert data["loopMeta"]["responseGenerationMode"] == "FALLBACK_TEMPLATE"
    assert data["loopMeta"]["responseTimeoutFallbackUsed"] is False
    assert data["loopMeta"]["responseFallbackReason"] == "BANNED_PHRASE_IN_RESPONSE"
    assert "호출 완료" not in data["responseText"]


def _invoke(
    utterance: str,
    *,
    settings: Settings | None = None,
    reasoning_client: RecordingLLMClient | None = None,
    response_client: RecordingLLMClient | None = None,
    info_answer_client: RecordingLLMClient | None = None,
) -> dict[str, Any]:
    state = _invoke_state(
        utterance,
        settings=settings,
        reasoning_client=reasoning_client,
        response_client=response_client,
        info_answer_client=info_answer_client,
    )
    return response_from_state(state).model_dump(by_alias=True)["data"]


def _invoke_state(
    utterance: str,
    *,
    settings: Settings | None = None,
    reasoning_client: RecordingLLMClient | None = None,
    response_client: RecordingLLMClient | None = None,
    info_answer_client: RecordingLLMClient | None = None,
) -> dict[str, Any]:
    settings = settings or Settings(llm_provider="mock")
    reasoning_client = reasoning_client or RecordingLLMClient(model="qwen3:30b")
    response_client = response_client or RecordingLLMClient(model="qwen3:8b")
    info_answer_client = info_answer_client or RecordingLLMClient(model="gemma3:4b")
    graph = compile_graph(
        AgentDependencies(
            settings=settings,
            llm_client=reasoning_client,
            reasoning_client=reasoning_client,
            response_client=response_client,
            info_answer_client=info_answer_client,
            reference_resolution_client=reasoning_client,
            context_client=MockContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=MockWebSearchClient(),
        )
    )
    request = AgentPlanRequest.model_validate(base_request(utterance))
    return graph.invoke(initial_agent_state(request))


def _sentence_count(text: str) -> int:
    return len([part for part in re.findall(r"[^.!?\n。！？]+[.!?。！？]?", text) if part.strip()])
