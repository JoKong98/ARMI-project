from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from app.clients.llm_client import MockLLMClient
from app.clients.object_policy_client import MockObjectPolicyClient
from app.clients.web_search_client import MockWebSearchClient
from app.config import AgentDependencies, Settings
from app.core.graph import compile_graph
from app.core.state import initial_agent_state
from app.main import app
from app.schemas.api import AgentPlanRequest, response_from_state
from app.schemas.enums import RuntimeTool
from tests.test_agent_plan_delivery import AGENT_PLAN_PATH, base_request

client = TestClient(app)
PAYLOAD_KEYS = {
    "robotTaskPayload",
    "requestRecordPayload",
    "staffPayload",
    "nurseCallPayload",
    "systemControlPayload",
}
STAFF_MESSAGE_TEMPLATE = "전달할 수 있도록 정리했어요"


def test_clear_info_request_uses_light_path_with_web_search() -> None:
    data = _post("오늘 날씨 알려줘")

    assert data["loopMeta"]["lightPathUsed"] is True
    assert data["loopMeta"]["lightPathReason"] == "CLEAR_INFO_REQUEST"
    assert data["taskType"] == "INFO_REQUEST"
    assert data["intent"] == "INFO_REQUEST"
    assert data["actionPlan"] == []
    assert set(data["payload"]) == PAYLOAD_KEYS
    assert all(value is None for value in data["payload"].values())
    assert "WEB_SEARCH" in data["loopMeta"]["usedTools"]
    assert data["loopMeta"]["llmCallCount"] <= 2
    assert STAFF_MESSAGE_TEMPLATE not in data["responseText"]


def test_clear_small_talk_uses_light_path_with_final_answer_only() -> None:
    data = _post("심심해")

    assert data["loopMeta"]["lightPathUsed"] is True
    assert data["loopMeta"]["lightPathReason"] == "CLEAR_SMALL_TALK"
    assert data["taskType"] == "SMALL_TALK"
    assert data["intent"] == "SMALL_TALK"
    assert data["actionPlan"] == []
    assert set(data["payload"]) == PAYLOAD_KEYS
    assert all(value is None for value in data["payload"].values())
    assert data["loopMeta"]["llmCallCount"] <= 2
    assert data["responseText"]
    assert STAFF_MESSAGE_TEMPLATE not in data["responseText"]


def test_context_reference_delivery_uses_light_path_reference_resolution() -> None:
    data = _post("그거 가져다줘")

    assert data["loopMeta"]["lightPathUsed"] is True
    assert data["loopMeta"]["lightPathReason"] == "CONTEXT_REFERENCE_DELIVERY"
    assert RuntimeTool.GET_RECENT_CONTEXT.value in data["loopMeta"]["usedTools"]
    assert RuntimeTool.GET_OBJECT_POLICY.value in data["loopMeta"]["usedTools"]
    assert data["loopMeta"]["llmCallCount"] <= 2
    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "DELIVER_OBJECT"
    assert data["payload"]["robotTaskPayload"]["targetObject"] == "리모컨"
    assert data["payload"]["requestRecordPayload"]["normalizedTargetObject"] == "리모컨"
    assert {item["actionType"] for item in data["actionPlan"]} == {
        "SAVE_REQUEST_MISSION",
        "INVOKE_CONTROL_PC",
    }


def test_context_reference_delivery_falls_back_when_reference_cannot_be_resolved() -> None:
    graph = compile_graph(
        AgentDependencies(
            settings=Settings(),
            llm_client=MockLLMClient(),
            context_client=EmptyContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=MockWebSearchClient(),
        )
    )
    request = AgentPlanRequest.model_validate(base_request("그거 가져다줘"))
    state = graph.invoke(initial_agent_state(request))
    data = response_from_state(state).model_dump(by_alias=True)

    assert data["loopMeta"]["lightPathUsed"] is True
    assert data["taskType"] == "FALLBACK"
    assert data["actionPlan"] == []
    assert data["error"]["code"] == "REFERENCE_RESOLUTION_FAILED"
    assert set(data["payload"]) == PAYLOAD_KEYS
    assert all(value is None for value in data["payload"].values())


def test_light_path_latency_keys_are_present() -> None:
    for utterance in ["오늘 날씨 알려줘", "심심해", "그거 가져다줘"]:
        data = _post(utterance)
        latency = data["loopMeta"]["latency"]
        assert "resolveReferenceLlmMs" in latency
        assert "infoFinalAnswerLlmMs" in latency
        assert "smallTalkFinalAnswerLlmMs" in latency


def _post(utterance: str) -> dict[str, Any]:
    response = client.post(AGENT_PLAN_PATH, json=base_request(utterance))
    assert response.status_code == 200
    return response.json()


class EmptyContextClient:
    async def get_recent_context(self, payload: dict[str, Any]) -> dict[str, Any]:
        del payload
        return {"success": True, "recentContext": [], "error": None}
