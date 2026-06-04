from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.api import AgentPlanResponse
from tests.test_agent_plan_delivery import AGENT_PLAN_PATH, base_request

client = TestClient(app)


def test_unregistered_object_falls_back_without_action_plan() -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request("우산 가져다줘"))
    assert response.status_code == 200
    body = response.json()
    AgentPlanResponse.model_validate(body)
    data = body["data"]

    assert data["agentState"] == "FALLBACK"
    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "DELIVER_OBJECT"
    assert data["actionPlan"] == []
    assert all(value is None for value in data["payload"].values())
    assert data["error"]["code"] == "OBJECT_NOT_REGISTERED"
    assert data["loopMeta"]["finalReason"] == "OBJECT_NOT_REGISTERED"
    assert data["loopMeta"]["targetObjectValidation"] == "NOT_REGISTERED"
