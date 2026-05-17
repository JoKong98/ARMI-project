from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.api import AgentPlanResponse

client = TestClient(app)
AGENT_PLAN_PATH = "/internal/api/v1/agent/plan"


def base_request(utterance: str) -> dict:
    return {
        "requestId": "REQ-001",
        "sessionId": "SESSION-001",
        "patientId": "PATIENT-001",
        "utterance": utterance,
        "contextWindowSize": 5,
        "channel": "VOICE",
        "metadata": {
            "timestamp": "2026-04-24T10:00:00+09:00",
            "roomId": "ROOM-501",
            "bedId": "BED-01",
            "deviceId": "DEVICE-001",
        },
    }


def test_delivery_phone_success() -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request("휴대폰 줘"))
    assert response.status_code == 200
    body = response.json()
    AgentPlanResponse.model_validate(body)
    data = body["data"]

    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "DELIVER_OBJECT"
    action_types = {item["actionType"] for item in data["actionPlan"]}
    assert "SAVE_REQUEST_MISSION" in action_types
    assert "INVOKE_CONTROL_PC" in action_types
    control_action = next(
        item for item in data["actionPlan"] if item["actionType"] == "INVOKE_CONTROL_PC"
    )
    assert control_action["timeoutMs"] == 200000
    assert data["payload"]["robotTaskPayload"]["handoverTargetLocation"] == "PATIENT_REACHABLE_AREA"
    assert "missionId" not in data["payload"]["robotTaskPayload"]
    assert data["payload"]["robotTaskPayload"]["targetObject"] == "휴대폰"
    assert data["payload"]["requestRecordPayload"]["normalizedTargetObject"] == "휴대폰"
    assert "GET_OBJECT_POLICY" in data["loopMeta"]["usedTools"]
    assert all(
        item["actionType"] not in {"GET_RECENT_CONTEXT", "GET_OBJECT_POLICY", "WEB_SEARCH"}
        for item in data["actionPlan"]
    )
