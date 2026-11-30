from __future__ import annotations

import asyncio
import json
import re
from typing import Any

import pytest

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
        "네 생각은 어때",
        reasoning_client=reasoning_client,
        response_client=response_client,
    )

    assert data["taskType"] == "SMALL_TALK"
    assert data["loopMeta"]["responseGenerationMode"] == "RESPONSE_MODEL"
    assert data["loopMeta"]["responseModelUsed"] == "qwen3:8b"
    assert len(response_client.complete_text_calls) == 1
    assert reasoning_client.complete_text_calls == []
    assert data["loopMeta"]["responseModelUsed"] != "qwen3:30b"


@pytest.mark.parametrize(
    ("utterance", "expected_text"),
    [
        (
            "답답해",
            "답답하게 느껴지시는군요. 괜찮으시면 어떤 점이 그런지 천천히 말씀해주세요.",
        ),
        ("심심해", "심심하셨군요. 제가 잠깐 말동무가 되어드릴게요."),
        ("말동무 해줘", "좋아요. 어떤 이야기든 편하게 말씀해주세요."),
        ("이야기하자", "좋아요. 어떤 이야기든 편하게 말씀해주세요."),
        (
            "뭐 할까 추천해줘",
            "가볍게 오늘 있었던 일이나 좋아하는 것부터 이야기해볼까요?",
        ),
    ],
)
def test_simple_small_talk_uses_deterministic_response_without_llm(
    utterance: str,
    expected_text: str,
) -> None:
    response_client = RecordingLLMClient(model="qwen3:8b", fail_text=True)

    data = _invoke(utterance, response_client=response_client)

    assert data["responseText"] == expected_text
    assert data["loopMeta"]["responseGenerationMode"] == "DETERMINISTIC"
    assert data["loopMeta"]["responseModelUsed"] is None
    assert data["loopMeta"]["responseModelElapsedMs"] == 0
    assert data["loopMeta"]["llmCallCount"] == 0
    assert response_client.complete_text_calls == []


def test_small_talk_response_client_timeout_returns_fallback_template() -> None:
    response_client = RecordingLLMClient(
        model="qwen3:8b",
        text_response="this should timeout",
        delay_seconds=0.05,
    )

    data = _invoke(
        "네 생각은 어때",
        response_client=response_client,
        settings=Settings(llm_provider="mock", response_model_timeout_seconds=0.001),
    )

    assert data["taskType"] == "SMALL_TALK"
    assert data["responseText"]
    assert data["loopMeta"]["responseGenerationMode"] == "FALLBACK_TEMPLATE"
    assert data["loopMeta"]["responseTimeoutFallbackUsed"] is True
    assert data["loopMeta"]["responseFallbackReason"] == "RESPONSE_MODEL_ERROR_OR_TIMEOUT"
    assert len(response_client.complete_text_calls) == 1


def test_small_talk_response_is_limited_to_two_sentences() -> None:
    response_client = RecordingLLMClient(
        model="qwen3:8b",
        text_response="첫 번째예요. 두 번째예요. 세 번째예요. 네 번째예요.",
    )

    data = _invoke("네 생각은 어때", response_client=response_client)

    assert _sentence_count(data["responseText"]) <= 2
    assert data["responseText"] == "첫 번째예요. 두 번째예요."


def test_small_talk_rejects_meta_reasoning_output() -> None:
    response_client = RecordingLLMClient(
        model="qwen3:8b",
        text_response=(
            'Okay, let\'s tackle this. The user said "답답해", so we should empathize.'
        ),
    )

    data = _invoke("네 생각은 어때", response_client=response_client)

    assert data["loopMeta"]["responseGenerationMode"] == "FALLBACK_TEMPLATE"
    assert data["loopMeta"]["responseTimeoutFallbackUsed"] is False
    assert data["loopMeta"]["responseFallbackReason"] == "META_RESPONSE"
    assert "The user" not in data["responseText"]


def test_small_talk_rejects_predominantly_non_korean_output() -> None:
    response_client = RecordingLLMClient(
        model="qwen3:8b",
        text_response="I can chat with you about anything you would like today.",
    )

    data = _invoke("네 생각은 어때", response_client=response_client)

    assert data["loopMeta"]["responseGenerationMode"] == "FALLBACK_TEMPLATE"
    assert data["loopMeta"]["responseFallbackReason"] == "NON_KOREAN_RESPONSE"
    assert data["responseText"] == (
        "어떤 주제에 대한 제 생각이 궁금하신가요? 편하게 말씀해주세요."
    )


def test_small_talk_complaint_with_world_knowledge_nouns_skips_web_search() -> None:
    reasoning_client = ComplaintRouterClient()
    response_client = RecordingLLMClient(
        model="qwen3:8b",
        text_response="그럴 수 있죠. 약 맛 때문에 더 별로하게 느껴질 수 있겠어요.",
    )

    data = _invoke(
        "오늘 기분이 별로야 약이 너무 맛이 없어",
        reasoning_client=reasoning_client,
        response_client=response_client,
    )

    assert data["taskType"] == "SMALL_TALK"
    assert data["intent"] == "SMALL_TALK"
    assert "WEB_SEARCH" not in data["loopMeta"]["usedTools"]

    prompt_payload = json.loads(response_client.complete_text_calls[0][-1]["content"])
    assert prompt_payload["dialogueAct"] == "LIGHT_COMPLAINT"
    assert prompt_payload["searchDecision"]["shouldSearch"] is False


def test_recommendation_request_routes_to_short_small_talk_without_search() -> None:
    response_client = RecordingLLMClient(
        model="qwen3:8b",
        text_response="가볍게 쉬는 얘기부터 해볼까요?",
    )

    data = _invoke("뭐 할까 추천해줘", response_client=response_client)

    assert data["taskType"] == "SMALL_TALK"
    assert data["intent"] == "SMALL_TALK"
    assert "WEB_SEARCH" not in data["loopMeta"]["usedTools"]
    assert _sentence_count(data["responseText"]) <= 2


def test_topic_suggestion_prompt_includes_recent_context() -> None:
    reasoning_client = TopicSuggestionRouterClient()
    response_client = RecordingLLMClient(
        model="qwen3:8b",
        text_response="아까 이야기 이어서 오늘 있었던 일이나 요즘 제일 신경 쓰이는 걸 얘기해봐도 좋아요.",
    )
    history = [
        {"speaker": "USER", "text": "오늘 좀 심심해", "createdAt": "2026-04-24T09:58:00+09:00"},
        {"speaker": "AI", "text": "그럼 편하게 이런저런 얘기 나눠볼까요?", "createdAt": "2026-04-24T09:58:20+09:00"},
    ]

    data = _invoke(
        "무슨 얘기하면 좋을까?",
        reasoning_client=reasoning_client,
        response_client=response_client,
        conversation_history=history,
    )

    assert data["taskType"] == "SMALL_TALK"
    assert "WEB_SEARCH" not in data["loopMeta"]["usedTools"]

    prompt_payload = json.loads(response_client.complete_text_calls[0][-1]["content"])
    assert prompt_payload["dialogueAct"] == "TOPIC_SUGGESTION_REQUEST"
    assert prompt_payload["recentContext"]
    assert prompt_payload["lastAssistantUtterance"] == "그럼 편하게 이런저런 얘기 나눠볼까요?"


def test_conversation_repair_fetches_context_and_skips_web_search() -> None:
    reasoning_client = ConversationRepairRouterClient()
    response_client = RecordingLLMClient(
        model="qwen3:8b",
        text_response="맞아요, 갑자기 날씨 얘기를 꺼내서 어색했어요. 다시 맞춰볼게요.",
    )
    context_client = StaticContextClient(
        recent_context=[
            {"speaker": "USER", "text": "무슨 얘기하면 좋을까?", "createdAt": "2026-04-24T09:59:00+09:00"},
            {"speaker": "AI", "text": "오늘 날씨부터 얘기해볼까요?", "createdAt": "2026-04-24T09:59:05+09:00"},
        ]
    )

    data = _invoke(
        "갑자기 무슨 날씨 얘기야 생뚱맞게",
        reasoning_client=reasoning_client,
        response_client=response_client,
        context_client=context_client,
    )

    assert data["taskType"] == "SMALL_TALK"
    assert "GET_RECENT_CONTEXT" in data["loopMeta"]["usedTools"]
    assert "WEB_SEARCH" not in data["loopMeta"]["usedTools"]

    prompt_payload = json.loads(response_client.complete_text_calls[0][-1]["content"])
    assert prompt_payload["dialogueAct"] == "CONVERSATION_REPAIR"
    assert prompt_payload["lastAssistantUtterance"] == "오늘 날씨부터 얘기해볼까요?"


def test_natural_info_result_skips_unnecessary_polish_model() -> None:
    info_client = RecordingLLMClient(model="gemma3:4b", fail_text=True)

    data = _invoke("오늘 날씨 알려줘", info_answer_client=info_client)

    assert data["taskType"] == "INFO_REQUEST"
    assert "WEB_SEARCH" in data["loopMeta"]["usedTools"]
    assert "Mock" in data["responseText"]
    assert data["loopMeta"]["responseGenerationMode"] == "DETERMINISTIC"
    assert data["loopMeta"]["responseTimeoutFallbackUsed"] is False
    assert info_client.complete_text_calls == []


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


def test_ambiguous_context_reference_uses_deterministic_planning_and_action_selection() -> None:
    reasoning_client = RecordingLLMClient(model="qwen3:30b")

    data = _invoke("그거 가져다줘", reasoning_client=reasoning_client)

    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "DELIVER_OBJECT"
    assert "planning" not in reasoning_client.complete_json_calls
    assert "action_selection" not in reasoning_client.complete_json_calls
    assert data["loopMeta"]["llmCallCount"] <= 3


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
    conversation_history: list[dict[str, Any]] | None = None,
    context_client: Any | None = None,
) -> dict[str, Any]:
    state = _invoke_state(
        utterance,
        settings=settings,
        reasoning_client=reasoning_client,
        response_client=response_client,
        info_answer_client=info_answer_client,
        conversation_history=conversation_history,
        context_client=context_client,
    )
    return response_from_state(state).model_dump(by_alias=True)["data"]


def _invoke_state(
    utterance: str,
    *,
    settings: Settings | None = None,
    reasoning_client: RecordingLLMClient | None = None,
    response_client: RecordingLLMClient | None = None,
    info_answer_client: RecordingLLMClient | None = None,
    conversation_history: list[dict[str, Any]] | None = None,
    context_client: Any | None = None,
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
            context_client=context_client or MockContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=MockWebSearchClient(),
        )
    )
    payload = base_request(utterance)
    if conversation_history is not None:
        payload["conversationHistory"] = conversation_history
    request = AgentPlanRequest.model_validate(payload)
    return graph.invoke(initial_agent_state(request))


def _sentence_count(text: str) -> int:
    return len([part for part in re.findall(r"[^.!?\n。！？]+[.!?。！？]?", text) if part.strip()])


class ComplaintRouterClient(MockLLMClient):
    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        if schema_name == "router":
            return {
                "problemDefinition": "patient complaint",
                "taskType": "SMALL_TALK",
                "intent": "SMALL_TALK",
                "intentConfidence": 0.88,
                "needsContext": False,
                "dialogueAct": "LIGHT_COMPLAINT",
                "userGoal": "Be understood and get a natural response.",
                "responseStrategy": [
                    "Acknowledge the complaint first.",
                    "Do not explain facts the user did not ask for.",
                ],
                "searchDecision": {
                    "shouldSearch": False,
                    "needsRecentContext": False,
                    "reason": "This is a complaint, not a factual lookup.",
                },
                "reason": "complaint without an explicit information request",
            }
        return await super().complete_json(messages, schema_name=schema_name)


class TopicSuggestionRouterClient(MockLLMClient):
    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        if schema_name == "router":
            return {
                "problemDefinition": "topic suggestion request",
                "taskType": "SMALL_TALK",
                "intent": "SMALL_TALK",
                "intentConfidence": 0.91,
                "needsContext": False,
                "dialogueAct": "TOPIC_SUGGESTION_REQUEST",
                "userGoal": "Get a natural topic suggestion connected to the conversation.",
                "responseStrategy": [
                    "Use the recent context before introducing any topic.",
                    "Avoid random subject changes.",
                ],
                "searchDecision": {
                    "shouldSearch": False,
                    "needsRecentContext": False,
                    "reason": "Topic suggestion should stay conversational.",
                },
                "reason": "user is asking how to continue chatting",
            }
        return await super().complete_json(messages, schema_name=schema_name)


class ConversationRepairRouterClient(MockLLMClient):
    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        if schema_name == "router":
            return {
                "problemDefinition": "conversation repair",
                "taskType": "SMALL_TALK",
                "intent": "SMALL_TALK",
                "intentConfidence": 0.93,
                "needsContext": True,
                "dialogueAct": "CONVERSATION_REPAIR",
                "userGoal": "Repair the awkward flow after the previous assistant reply.",
                "responseStrategy": [
                    "Acknowledge the mismatch briefly.",
                    "Realign without searching or changing the topic.",
                ],
                "searchDecision": {
                    "shouldSearch": False,
                    "needsRecentContext": True,
                    "reason": "The previous assistant reply is required for repair.",
                },
                "reason": "user is referring to the previous assistant reply",
            }
        return await super().complete_json(messages, schema_name=schema_name)


class StaticContextClient:
    def __init__(self, *, recent_context: list[dict[str, Any]]) -> None:
        self._recent_context = recent_context

    async def get_recent_context(self, payload: dict[str, Any]) -> dict[str, Any]:
        del payload
        return {"success": True, "recentContext": self._recent_context, "error": None}
