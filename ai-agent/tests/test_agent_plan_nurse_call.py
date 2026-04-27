from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.api import AgentPlanResponse
from tests.test_agent_plan_delivery import base_request

client = TestClient(app)


def test_nurse_call_payload_and_action_plan() -> None:
    response = client.post("/agent/plan", json=base_request("간호사 불러줘"))
    assert response.status_code == 200
    data = response.json()
    AgentPlanResponse.model_validate(data)

    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "NURSE_CALL"
    assert data["intent"] == "CALL_NURSE"
    assert data["actionPlan"][0]["actionType"] == "TRIGGER_NURSE_CALL"
    assert data["actionPlan"][0]["payloadRef"] == "nurseCallPayload"
    assert data["payload"]["nurseCallPayload"]["reason"] == "간호사 불러줘"
    assert data["responseText"] == "간호사 호출을 요청할게요. 잠시만 기다려주세요."

