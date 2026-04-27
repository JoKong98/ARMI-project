from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.api import AgentPlanResponse
from tests.test_agent_plan_delivery import base_request

client = TestClient(app)


def test_staff_message_payload_and_action_plan() -> None:
    response = client.post("/agent/plan", json=base_request("오른쪽 팔이 불편한데 기록해줘"))
    assert response.status_code == 200
    data = response.json()
    AgentPlanResponse.model_validate(data)

    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "STAFF_MESSAGE"
    assert data["intent"] == "SAVE_STAFF_MESSAGE"
    assert data["actionPlan"] == [
        {
            "actionType": "SAVE_STAFF_MESSAGE",
            "actionCategory": "SAVE",
            "executionMode": "SYNC",
            "payloadRef": "staffPayload",
            "timeoutMs": None,
            "retryPolicy": None,
        }
    ]
    assert data["payload"]["staffPayload"]["message"] == "오른쪽 팔이 불편한데 기록해줘"
    assert "기록" in data["responseText"]

