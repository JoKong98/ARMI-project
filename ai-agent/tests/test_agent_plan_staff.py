from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.api import AgentPlanResponse
from tests.test_agent_plan_delivery import AGENT_PLAN_PATH, base_request

client = TestClient(app)


def test_staff_message_payload_and_action_plan() -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request("오른쪽 팔이 불편한데 기록해줘"))
    assert response.status_code == 200
    body = response.json()
    AgentPlanResponse.model_validate(body)
    data = body["data"]

    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "STAFF_MESSAGE"
    assert data["intent"] == "SAVE_STAFF_MESSAGE"
    assert "SAVE_STAFF_MESSAGE" in {item["actionType"] for item in data["actionPlan"]}
    assert data["payload"]["staffPayload"] is not None
    assert data["payload"]["staffPayload"]["bodyPart"] in {"오른쪽 팔", "팔"}
