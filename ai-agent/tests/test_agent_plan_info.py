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


def test_current_time_request_uses_deterministic_system_time() -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request("지금 몇 시야"))
    assert response.status_code == 200
    body = response.json()
    AgentPlanResponse.model_validate(body)
    data = body["data"]

    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "INFO_REQUEST"
    assert data["intent"] == "INFO_REQUEST"
    assert data["actionPlan"] == []
    assert all(value is None for value in data["payload"].values())
    assert "SYSTEM_TIME" in data["loopMeta"]["usedTools"]
    assert "WEB_SEARCH" not in data["loopMeta"]["usedTools"]
    assert data["loopMeta"]["responseGenerationMode"] == "DETERMINISTIC"
    assert data["loopMeta"]["responseModelUsed"] is None
    assert data["responseText"]


def test_current_time_request_interprets_requested_timestamp_in_kst() -> None:
    payload = base_request("지금 몇 시야")
    payload["metadata"]["timestamp"] = "2026-04-24T15:30:00+00:00"

    response = client.post(AGENT_PLAN_PATH, json=payload)
    assert response.status_code == 200
    body = response.json()
    AgentPlanResponse.model_validate(body)
    data = body["data"]

    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "INFO_REQUEST"
    assert data["intent"] == "INFO_REQUEST"
    assert data["responseText"] == "지금은 0시 30분이에요."
