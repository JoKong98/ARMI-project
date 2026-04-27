from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.api import AgentPlanResponse
from tests.test_agent_plan_delivery import base_request

client = TestClient(app)


def test_medication_delivery_is_policy_blocked() -> None:
    response = client.post("/agent/plan", json=base_request("약 가져다줘"))
    assert response.status_code == 200
    data = response.json()
    AgentPlanResponse.model_validate(data)

    assert data["agentState"] == "POLICY_BLOCKED"
    assert data["taskType"] == "FALLBACK"
    assert data["intent"] == "UNKNOWN"
    assert data["actionPlan"] == []
    assert all(value is None for value in data["payload"].values())
    assert data["error"]["code"] == "POLICY_BLOCKED"
    assert data["responseText"] == (
        "약은 제가 직접 가져다드릴 수 없어요. 필요하시면 의료진을 호출해드릴게요."
    )
    assert "GET_OBJECT_POLICY" in data["loopMeta"]["usedTools"]
