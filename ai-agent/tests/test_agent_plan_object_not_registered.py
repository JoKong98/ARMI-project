from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.api import AgentPlanResponse
from tests.test_agent_plan_delivery import base_request

client = TestClient(app)


def test_unregistered_object_falls_back_without_action_plan() -> None:
    response = client.post("/agent/plan", json=base_request("노트북 가져다줘"))
    assert response.status_code == 200
    data = response.json()
    AgentPlanResponse.model_validate(data)

    assert data["agentState"] == "FALLBACK"
    assert data["taskType"] == "FALLBACK"
    assert data["intent"] == "UNKNOWN"
    assert data["actionPlan"] == []
    assert all(value is None for value in data["payload"].values())
    assert data["error"]["code"] == "OBJECT_NOT_REGISTERED"
    assert data["responseText"] == (
        "요청하신 물품이 등록된 전달 가능 물품인지 확인이 필요해요. "
        "다른 물건을 말씀해주시거나 의료진에게 요청해드릴게요."
    )
    assert "GET_OBJECT_POLICY" in data["loopMeta"]["usedTools"]

