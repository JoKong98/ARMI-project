from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.api import AgentPlanResponse
from tests.test_agent_plan_delivery import AGENT_PLAN_PATH, base_request

client = TestClient(app)


def test_nurse_call_payload_and_action_plan() -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request("간호사 불러줘"))
    assert response.status_code == 200
    body = response.json()
    AgentPlanResponse.model_validate(body)
    data = body["data"]

    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "NURSE_CALL"
    assert data["intent"] == "CALL_NURSE"
    assert "TRIGGER_NURSE_CALL" in {item["actionType"] for item in data["actionPlan"]}
    assert data["payload"]["nurseCallPayload"] is not None
