from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.api import AgentPlanResponse
from tests.test_agent_plan_delivery import AGENT_PLAN_PATH, base_request

client = TestClient(app)


def test_medication_delivery_is_policy_blocked() -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request("약 가져다줘"))
    assert response.status_code == 200
    body = response.json()
    AgentPlanResponse.model_validate(body)
    data = body["data"]

    assert data["agentState"] == "POLICY_BLOCKED"
    assert data["taskType"] == "FALLBACK"
    assert data["intent"] == "UNKNOWN"
    assert data["actionPlan"] == []
    assert all(value is None for value in data["payload"].values())
    assert data["error"]["code"] == "POLICY_BLOCKED"
    assert "GET_OBJECT_POLICY" in data["loopMeta"]["usedTools"]
    assert data["loopMeta"]["loopTrace"] == [
        "state_init",
        "classification_gate",
        "fetch_object_policy",
        "finalization",
    ]
