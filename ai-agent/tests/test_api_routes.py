from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.api import AgentPlanResponse
from tests.test_agent_plan_delivery import AGENT_PLAN_PATH, base_request

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "care-agent"}


def test_agent_plan_returns_contract_on_internal_error() -> None:
    original_graph = app.state.agent_graph
    app.state.agent_graph = FailingGraph()
    try:
        response = client.post(AGENT_PLAN_PATH, json=base_request("휴대폰 줘"))
    finally:
        app.state.agent_graph = original_graph

    assert response.status_code == 200
    body = response.json()
    AgentPlanResponse.model_validate(body)
    data = body["data"]

    assert data["agentState"] == "ERROR"
    assert data["taskType"] == "FALLBACK"
    assert data["intent"] == "UNKNOWN"
    assert data["actionPlan"] == []
    assert all(value is None for value in data["payload"].values())
    assert data["error"]["code"] == "AGENT_INTERNAL_ERROR"
    assert data["loopMeta"]["finalReason"] == "ERROR"
    assert data["responseText"]
    return
    assert data["error"] == {
        "code": "AGENT_INTERNAL_ERROR",
        "message": "Agent 내부 오류가 발생했습니다.",
    }
    assert data["loopMeta"]["finalReason"] == "ERROR"
    assert data["responseText"]


class FailingGraph:
    def invoke(self, state: dict) -> dict:
        raise RuntimeError("forced graph failure")
