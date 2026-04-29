from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.api import AgentPlanResponse
from tests.test_agent_plan_delivery import AGENT_PLAN_PATH, base_request

client = TestClient(app)


def test_info_request_weather_uses_web_search_without_action_plan() -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request("오늘 날씨 알려줘"))
    assert response.status_code == 200
    body = response.json()
    AgentPlanResponse.model_validate(body)
    data = body["data"]

    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "INFO_REQUEST"
    assert data["intent"] == "INFO_REQUEST"
    assert data["actionPlan"] == []
    assert all(value is None for value in data["payload"].values())
    assert "WEB_SEARCH" in data["loopMeta"]["usedTools"]
    assert data["responseText"]
