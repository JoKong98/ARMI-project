from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.api import AgentHealthResponse, AgentPlanResponse
from tests.test_agent_plan_delivery import AGENT_PLAN_PATH, base_request

client = TestClient(app)
AGENT_HEALTH_PATH = "/internal/api/v1/agent/health"


def test_health_endpoint() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    AgentHealthResponse.model_validate(body)
    assert body["success"] is True
    assert body["data"]["agentStatus"] == "READY"
    assert body["data"]["ready"] is True
    assert body["error"] is None


def test_internal_agent_health_matches_spring_contract() -> None:
    response = client.get(AGENT_HEALTH_PATH)

    assert response.status_code == 200
    body = response.json()
    AgentHealthResponse.model_validate(body)
    assert body["success"] is True
    assert body["data"]["agentStatus"] == "READY"
    assert body["data"]["ready"] is True
    assert body["data"]["modelStatus"] == "READY"
    assert body["data"]["toolClientStatus"] == "READY"
    assert body["data"]["schemaStatus"] == "READY"
    assert body["error"] is None


def test_legacy_agent_plan_route_is_kept() -> None:
    response = client.post("/agent/plan", json=base_request("hello"))

    assert response.status_code == 200
    AgentPlanResponse.model_validate(response.json())


def test_agent_plan_accepts_text_alias_for_dev_smoke_test() -> None:
    response = client.post(
        AGENT_PLAN_PATH,
        json={
            "requestId": "REQ-TEST-001",
            "sessionId": "SESSION-TEST-001",
            "patientId": "PATIENT-TEST-001",
            "text": "테스트 요청",
        },
    )

    assert response.status_code == 200
    body = response.json()
    AgentPlanResponse.model_validate(body)
    assert body["data"]["requestId"] == "REQ-TEST-001"
    assert body["data"]["sessionId"] == "SESSION-TEST-001"
    assert body["data"]["patientId"] == "PATIENT-TEST-001"
    assert body["data"]["agentState"] == "SUCCESS"
    assert body["data"]["taskType"] == "SMALL_TALK"
    assert body["data"]["intent"] == "SMALL_TALK"
    assert body["data"]["responseText"]


def test_agent_plan_returns_contract_on_internal_error() -> None:
    original_graph = app.state.agent_graph
    app.state.agent_graph = FailingGraph()
    try:
        response = client.post(AGENT_PLAN_PATH, json=base_request("hello"))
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
    assert data["responseText"] == (
        "요청을 처리하는 중 문제가 발생했어요. "
        "잠시 후 다시 요청하시거나 의료진에게 말씀해주세요."
    )


class FailingGraph:
    def invoke(self, state: dict) -> dict:
        raise RuntimeError("forced graph failure")
