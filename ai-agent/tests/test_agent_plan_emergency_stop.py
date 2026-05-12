from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.api import AgentPlanResponse
from tests.test_agent_plan_delivery import AGENT_PLAN_PATH, base_request

client = TestClient(app)


def test_emergency_stop_uses_control_pc_action_type() -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request("멈춰"))
    assert response.status_code == 200
    body = response.json()
    AgentPlanResponse.model_validate(body)
    data = body["data"]

    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "SYSTEM_CONTROL"
    assert data["intent"] == "EMERGENCY_STOP"
    assert "INVOKE_CONTROL_PC" in {item["actionType"] for item in data["actionPlan"]}
    assert "TRIGGER_EMERGENCY_STOP" not in {item["actionType"] for item in data["actionPlan"]}
    assert data["payload"]["systemControlPayload"] is not None
    assert data["payload"]["systemControlPayload"]["controlType"] == "EMERGENCY_STOP"
    assert data["payload"]["systemControlPayload"]["urgency"] == "EMERGENCY"
    assert "missionId" not in data["payload"]["systemControlPayload"]
    stop_action = next(
        item for item in data["actionPlan"] if item["actionType"] == "INVOKE_CONTROL_PC"
    )
    assert stop_action["timeoutMs"] == 1000
    assert stop_action["retryPolicy"]["retryable"] is False
