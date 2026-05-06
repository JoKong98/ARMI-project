from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.api import AgentPlanResponse
from tests.test_agent_plan_delivery import AGENT_PLAN_PATH, base_request

client = TestClient(app)


def test_return_home_builds_robot_task_without_object_policy() -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request("제자리로 돌아가"))
    assert response.status_code == 200
    body = response.json()
    AgentPlanResponse.model_validate(body)
    data = body["data"]

    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "RETURN_HOME"
    assert data["actionPlan"][0]["actionType"] == "INVOKE_CONTROL_PC"
    assert data["actionPlan"][0]["executionMode"] == "ASYNC"
    assert data["actionPlan"][0]["timeoutMs"] == 30000
    assert data["actionPlan"][0]["retryPolicy"] == {"retryable": True, "maxRetry": 1}
    assert data["actionPlan"][0]["required"] is True
    assert data["payload"]["robotTaskPayload"]["taskType"] == "ROBOT_ACTION"
    assert data["payload"]["robotTaskPayload"]["intent"] == "RETURN_HOME"
    assert data["payload"]["requestRecordPayload"] is None
    assert "GET_OBJECT_POLICY" not in data["loopMeta"]["usedTools"]
