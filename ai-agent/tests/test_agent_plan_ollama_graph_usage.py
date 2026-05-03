from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.clients.llm_client import GemmaOllamaLLMClient, QwenOllamaLLMClient
from app.main import create_app
from tests.test_agent_plan_delivery import AGENT_PLAN_PATH, base_request

BANNED_COMPLETION_CLAIMS = ("저장 완료", "호출 완료", "로봇 실행 완료")


@pytest.mark.parametrize(
    ("provider", "client_cls"),
    [
        ("ollama_qwen", QwenOllamaLLMClient),
        ("ollama_gemma", GemmaOllamaLLMClient),
    ],
)
def test_agent_plan_route_uses_selected_ollama_client(
    monkeypatch: pytest.MonkeyPatch,
    provider: str,
    client_cls: type[QwenOllamaLLMClient] | type[GemmaOllamaLLMClient],
) -> None:
    calls: list[tuple[type[Any], str]] = []

    async def complete_json(
        self: QwenOllamaLLMClient | GemmaOllamaLLMClient,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        del messages
        calls.append((type(self), schema_name or ""))
        if schema_name == "problem_definition":
            return {
                "problem_type": "SMALL_TALK",
                "problem_definition": "환자가 인사를 건넸다.",
                "task_type": "SMALL_TALK",
                "intent": "SMALL_TALK",
                "intent_confidence": 0.91,
                "entities": {},
                "required_outcome": "자연어 응답 생성",
                "constraints": ["Agent는 직접 실행하지 않는다."],
            }
        if schema_name == "planning":
            return {"plan": ["answer generation"]}
        if schema_name == "action_selection":
            return {"next_action": "GENERATE_ANSWER", "reason": "small talk"}
        if schema_name == "reflection":
            return {"isProblemSolved": True, "shouldRetry": False, "reason": "answered"}
        return {}

    async def complete_text(
        self: QwenOllamaLLMClient | GemmaOllamaLLMClient,
        messages: list[dict[str, str]],
    ) -> str:
        del messages
        calls.append((type(self), "complete_text"))
        return "네, 말씀해주세요."

    monkeypatch.setenv("LLM_PROVIDER", provider)
    monkeypatch.setenv("OLLAMA_MODEL", "test-model")
    monkeypatch.setenv("USE_MOCK_CLIENTS", "true")
    monkeypatch.setattr(client_cls, "complete_json", complete_json)
    monkeypatch.setattr(client_cls, "complete_text", complete_text)

    client = TestClient(create_app())
    response = client.post(AGENT_PLAN_PATH, json=base_request("안녕"))

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["agentState"] == "SUCCESS"
    assert data["responseText"] == "네, 말씀해주세요."
    assert (client_cls, "router") in calls
    assert (client_cls, "problem_definition") in calls
    assert (client_cls, "planning") not in calls
    assert (client_cls, "action_selection") not in calls
    assert (client_cls, "complete_text") in calls
    assert "reflection" in data["loopMeta"]["loopTrace"]


def test_payload_build_does_not_use_payload_builder_llm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    async def complete_json(
        self: QwenOllamaLLMClient,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        del self, messages
        calls.append(schema_name or "")
        if schema_name == "problem_definition":
            return {
                "problem_type": "ROBOT_ACTION",
                "problem_definition": "환자가 휴대폰 전달을 요청했다.",
                "task_type": "ROBOT_ACTION",
                "intent": "DELIVER_OBJECT",
                "intent_confidence": 0.93,
                "entities": {"target_object": "휴대폰"},
                "required_outcome": "Spring actionPlan/payload 생성",
                "constraints": ["Agent는 직접 실행하지 않는다."],
            }
        if schema_name == "planning":
            return {"plan": ["payload build"]}
        if schema_name == "action_selection":
            return {"next_action": "BUILD_PAYLOAD"}
        if schema_name == "payload_builder":
            return {"isPayloadReady": True, "reason": "payload ready"}
        if schema_name == "reflection":
            return {"isProblemSolved": True, "shouldRetry": False}
        return {}

    monkeypatch.setenv("LLM_PROVIDER", "ollama_qwen")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen-test")
    monkeypatch.setenv("USE_MOCK_CLIENTS", "true")
    monkeypatch.setattr(QwenOllamaLLMClient, "complete_json", complete_json)

    client = TestClient(create_app())
    response = client.post(AGENT_PLAN_PATH, json=base_request("휴대폰 부탁"))

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["agentState"] == "SUCCESS"
    assert "payload_builder" not in calls
    assert "reflection" in data["loopMeta"]["loopTrace"]


def test_ollama_json_parse_failure_returns_fallback_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def bad_chat(
        self: QwenOllamaLLMClient,
        messages: list[dict[str, str]],
        *,
        json_mode: bool,
    ) -> str:
        del self, messages
        assert json_mode is True
        return "JSON 객체가 아닌 응답"

    monkeypatch.setenv("LLM_PROVIDER", "ollama_qwen")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen-test")
    monkeypatch.setenv("USE_MOCK_CLIENTS", "true")
    monkeypatch.setattr(QwenOllamaLLMClient, "_chat", bad_chat)

    client = TestClient(create_app())
    response = client.post(AGENT_PLAN_PATH, json=base_request("안녕"))

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["agentState"] == "FALLBACK"
    assert data["taskType"] == "FALLBACK"
    assert data["intent"] == "UNKNOWN"
    assert data["error"]["code"] == "LLM_JSON_PARSE_FAILED"
    assert data["responseText"]


def test_final_answer_sanitizes_llm_completion_claims(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def complete_json(
        self: QwenOllamaLLMClient,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        del self, messages
        if schema_name == "problem_definition":
            return {
                "problem_type": "SMALL_TALK",
                "problem_definition": "환자가 인사를 건넸다.",
                "task_type": "SMALL_TALK",
                "intent": "SMALL_TALK",
                "intent_confidence": 0.91,
                "entities": {},
                "required_outcome": "자연어 응답 생성",
                "constraints": ["Agent는 직접 실행하지 않는다."],
            }
        if schema_name == "planning":
            return {"plan": ["answer generation"]}
        if schema_name == "action_selection":
            return {"next_action": "GENERATE_ANSWER"}
        if schema_name == "reflection":
            return {"isProblemSolved": True, "shouldRetry": False}
        return {}

    async def complete_text(
        self: QwenOllamaLLMClient,
        messages: list[dict[str, str]],
    ) -> str:
        del self, messages
        return "호출 완료"

    monkeypatch.setenv("LLM_PROVIDER", "ollama_qwen")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen-test")
    monkeypatch.setenv("USE_MOCK_CLIENTS", "true")
    monkeypatch.setattr(QwenOllamaLLMClient, "complete_json", complete_json)
    monkeypatch.setattr(QwenOllamaLLMClient, "complete_text", complete_text)

    client = TestClient(create_app())
    response = client.post(AGENT_PLAN_PATH, json=base_request("안녕"))

    assert response.status_code == 200
    response_text = response.json()["data"]["responseText"]
    assert response_text
    assert all(claim not in response_text for claim in BANNED_COMPLETION_CLAIMS)


def test_final_answer_unwraps_nested_response_text_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def complete_json(
        self: QwenOllamaLLMClient,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        del self, messages
        if schema_name == "problem_definition":
            return {
                "problem_type": "SMALL_TALK",
                "problem_definition": "환자가 대화를 요청했다.",
                "task_type": "SMALL_TALK",
                "intent": "SMALL_TALK",
                "intent_confidence": 0.95,
                "entities": {},
                "required_outcome": "자연어 응답 생성",
                "constraints": ["Agent는 직접 실행하지 않는다."],
            }
        if schema_name == "planning":
            return {"plan": ["answer generation"]}
        if schema_name == "action_selection":
            return {"next_action": "GENERATE_ANSWER"}
        if schema_name == "reflection":
            return {"isProblemSolved": True, "shouldRetry": False}
        return {}

    async def complete_text(
        self: QwenOllamaLLMClient,
        messages: list[dict[str, str]],
    ) -> str:
        del self, messages
        return '```json\n{"responseText": "오늘 날씨는 맑음이라고 해요."}\n```'

    monkeypatch.setenv("LLM_PROVIDER", "ollama_qwen")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen-test")
    monkeypatch.setenv("USE_MOCK_CLIENTS", "true")
    monkeypatch.setattr(QwenOllamaLLMClient, "complete_json", complete_json)
    monkeypatch.setattr(QwenOllamaLLMClient, "complete_text", complete_text)

    client = TestClient(create_app())
    response = client.post(AGENT_PLAN_PATH, json=base_request("이야기하자"))

    assert response.status_code == 200
    response_text = response.json()["data"]["responseText"]
    assert response_text == "오늘 날씨는 맑음이라고 해요."
    assert "```json" not in response_text
    assert '"responseText"' not in response_text
    assert "{" not in response_text
    assert "}" not in response_text
