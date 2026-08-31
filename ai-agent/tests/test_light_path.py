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


def test_info_request_uses_classification_gate_without_success_reflection() -> None:
    data = _post("오늘 날씨 알려줘")

    assert data["loopMeta"]["lightPathUsed"] is False
    assert data["taskType"] == "INFO_REQUEST"
    assert data["intent"] == "INFO_REQUEST"
    assert data["actionPlan"] == []
    assert RuntimeTool.WEB_SEARCH.value in data["loopMeta"]["usedTools"]
    assert "classification_gate" in data["loopMeta"]["loopTrace"]
    assert "action_selection" not in data["loopMeta"]["loopTrace"]
    assert "planning" not in data["loopMeta"]["loopTrace"]
    assert "reflection" not in data["loopMeta"]["loopTrace"]


def test_small_talk_uses_router_and_final_answer() -> None:
    data = _post("심심해")

    assert data["loopMeta"]["lightPathUsed"] is False
    assert data["taskType"] == "SMALL_TALK"
    assert data["intent"] == "SMALL_TALK"
    assert data["actionPlan"] == []
    assert data["responseText"]
    assert "final_answer" in data["loopMeta"]["loopTrace"]
    assert "reflection" not in data["loopMeta"]["loopTrace"]


def test_context_reference_delivery_uses_context_and_reference_resolution() -> None:
    data = _post("그거 가져다줘")

    assert data["loopMeta"]["lightPathUsed"] is False
    assert RuntimeTool.GET_RECENT_CONTEXT.value in data["loopMeta"]["usedTools"]
    assert RuntimeTool.GET_OBJECT_POLICY.value in data["loopMeta"]["usedTools"]
    assert "reference_resolution" in data["loopMeta"]["loopTrace"]
    assert "classification_finalize" in data["loopMeta"]["loopTrace"]
    assert "planning" not in data["loopMeta"]["loopTrace"]
    assert "action_selection" not in data["loopMeta"]["loopTrace"]
    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "DELIVER_OBJECT"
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
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["loopMeta"]["lightPathUsed"] is False
    assert data["taskType"] == "FALLBACK"
    assert data["actionPlan"] == []
    assert data["error"]["code"] == "REFERENCE_RESOLUTION_FAILED"
    assert "reflection" not in data["loopMeta"]["loopTrace"]
    assert data["loopMeta"]["loopTrace"][-1] == "finalization"


def test_router_path_latency_keys_are_present() -> None:
    for utterance in ["오늘 날씨 알려줘", "심심해", "그거 가져다줘"]:
        data = _post(utterance)
        latency = data["loopMeta"]["latency"]
        assert "resolveReferenceLlmMs" in latency
        assert "infoFinalAnswerLlmMs" in latency
        assert "smallTalkFinalAnswerLlmMs" in latency


def _post(utterance: str) -> dict[str, Any]:
    response = client.post(AGENT_PLAN_PATH, json=base_request(utterance))
    assert response.status_code == 200
    return response.json()["data"]


class EmptyContextClient:
    async def get_recent_context(self, payload: dict[str, Any]) -> dict[str, Any]:
        del payload
        return {"success": True, "recentContext": [], "error": None}
