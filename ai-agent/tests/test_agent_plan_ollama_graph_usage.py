from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.clients.context_client import MockContextClient
from app.clients.llm_client import GemmaOllamaLLMClient, QwenOllamaLLMClient
from app.clients.web_search_client import MockWebSearchClient
from app.config import AgentDependencies, Settings
from app.core.graph import compile_graph
from app.core.state import initial_agent_state
from app.main import create_app
from app.schemas.api import AgentPlanRequest, response_from_state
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
        if schema_name == "router":
            return {
                "problemDefinition": "환자가 인사를 건넸다.",
                "taskType": "SMALL_TALK",
                "intent": "SMALL_TALK",
                "intentConfidence": 0.91,
                "needsContext": False,
                "reason": "small talk",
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
    assert (client_cls, "problem_definition") not in calls
    assert (client_cls, "planning") not in calls
    assert (client_cls, "action_selection") not in calls
    assert (client_cls, "complete_text") in calls
    assert "reflection" not in data["loopMeta"]["loopTrace"]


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
        if schema_name == "router":
            return {
                "problemDefinition": "환자가 휴대폰 전달을 요청했다.",
                "taskType": "ROBOT_ACTION",
                "intent": "DELIVER_OBJECT",
                "intentConfidence": 0.93,
                "needsContext": False,
                "reason": "delivery request",
            }
        if schema_name == "delivery_slots":
            return {"targetObject": "휴대폰", "missingFields": []}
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
    assert "reflection" not in data["loopMeta"]["loopTrace"]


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


def test_clear_delivery_request_skips_timeout_router() -> None:
    class TimeoutRouterClient:
        model = "qwen-timeout-test"
        provider = "test"

        async def analyze(self, state: dict[str, Any]) -> dict[str, Any]:
            del state
            return {}

        async def complete_json(
            self,
            messages: list[dict[str, str]],
            schema_name: str | None = None,
        ) -> dict[str, Any]:
            del messages
            if schema_name == "router":
                raise TimeoutError("router timed out")
            if schema_name == "delivery_slots":
                return {"targetObject": "물", "missingFields": []}
            if schema_name == "reflection":
                return {"isProblemSolved": True, "shouldRetry": False, "nextAction": "FINAL"}
            return {}

        async def complete_text(self, messages: list[dict[str, str]]) -> str:
            del messages
            return "물을 가져다드릴게요."

    class WaterPolicyClient:
        async def get_object_policy(self, payload: dict[str, Any]) -> dict[str, Any]:
            return {
                "success": True,
                "data": {
                    "requestId": payload.get("requestId"),
                    "policyVersion": "test",
                    "candidateObject": payload.get("candidateObject"),
                    "matchedObject": {
                        "objectId": "OBJ-WATER",
                        "displayName": "물",
                        "matchedAlias": "물",
                        "category": "FOOD_AND_BEVERAGE",
                        "policy": "ALLOWED",
                        "handoverAllowed": True,
                        "maxWeightGram": 500,
                    },
                },
                "error": None,
            }

    llm_client = TimeoutRouterClient()
    graph = compile_graph(
        AgentDependencies(
            settings=Settings(llm_provider="mock", llm_timeout_seconds=0.001),
            llm_client=llm_client,
            reasoning_client=llm_client,
            response_client=llm_client,
            info_answer_client=llm_client,
            reference_resolution_client=llm_client,
            context_client=MockContextClient(),
            object_policy_client=WaterPolicyClient(),
            web_search_client=MockWebSearchClient(),
        )
    )

    request = AgentPlanRequest.model_validate(base_request("물 가져다줘"))
    state = graph.invoke(initial_agent_state(request))
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "DELIVER_OBJECT"
    assert data["payload"]["robotTaskPayload"] is not None
    assert data["payload"]["requestRecordPayload"] is not None
    assert state["route_override_applied"] is True
    assert state["route_override_reason"] == "keyword:object_delivery"
    assert "router" not in {
        item["schemaName"] for item in data["loopMeta"]["llmTrace"]
    }


def test_final_answer_sanitizes_llm_completion_claims(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def complete_json(
        self: QwenOllamaLLMClient,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        del self, messages
        if schema_name == "router":
            return {
                "problemDefinition": "환자가 인사를 건넸다.",
                "taskType": "SMALL_TALK",
                "intent": "SMALL_TALK",
                "intentConfidence": 0.91,
                "needsContext": False,
                "reason": "small talk",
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
        if schema_name == "router":
            return {
                "problemDefinition": "환자가 대화를 요청했다.",
                "taskType": "SMALL_TALK",
                "intent": "SMALL_TALK",
                "intentConfidence": 0.95,
                "needsContext": False,
                "reason": "small talk",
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
    response = client.post(AGENT_PLAN_PATH, json=base_request("네 생각은 어때"))

    assert response.status_code == 200
    response_text = response.json()["data"]["responseText"]
    assert response_text == "오늘 날씨는 맑음이라고 해요."
    assert "```json" not in response_text
    assert '"responseText"' not in response_text
    assert "{" not in response_text
    assert "}" not in response_text
