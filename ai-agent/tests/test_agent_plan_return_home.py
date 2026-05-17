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
    assert [action["actionType"] for action in data["actionPlan"]] == [
        "SAVE_REQUEST_MISSION",
        "INVOKE_CONTROL_PC",
    ]
    control_action = data["actionPlan"][1]
    assert control_action["executionMode"] == "ASYNC"
    assert control_action["timeoutMs"] == 200000
    assert control_action["retryPolicy"] == {"retryable": True, "maxRetry": 1}
    assert data["actionPlan"][0]["required"] is True
    assert data["payload"]["robotTaskPayload"]["taskType"] == "ROBOT_ACTION"
    assert data["payload"]["robotTaskPayload"]["intent"] == "RETURN_HOME"
    assert data["payload"]["robotTaskPayload"]["targetObject"] is None
    assert data["payload"]["robotTaskPayload"]["handoverTargetLocation"] is None
    assert "missionId" not in data["payload"]["robotTaskPayload"]
    assert data["payload"]["requestRecordPayload"]["missionType"] == "RETURN_HOME"
    assert "missionId" not in data["payload"]["requestRecordPayload"]
    assert "GET_OBJECT_POLICY" not in data["loopMeta"]["usedTools"]
