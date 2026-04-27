from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.api import AgentPlanResponse

client = TestClient(app)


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
    response = client.post("/agent/plan", json=base_request("휴대폰 줘"))
    assert response.status_code == 200
    data = response.json()
    AgentPlanResponse.model_validate(data)

    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "DELIVER_OBJECT"
    assert data["responseText"] == "휴대폰을 가져다드릴게요."
    assert [item["actionType"] for item in data["actionPlan"]] == [
        "SAVE_REQUEST_MISSION",
        "INVOKE_CONTROL_PC",
    ]
    assert data["payload"]["robotTaskPayload"]["targetObject"] == "휴대폰"
    assert data["payload"]["requestRecordPayload"]["targetObject"] == "휴대폰"
    assert "GET_RECENT_CONTEXT" in data["loopMeta"]["usedTools"]
    assert "GET_OBJECT_POLICY" in data["loopMeta"]["usedTools"]
    assert data["loopMeta"]["finalReason"] == "SUCCESS"
    assert isinstance(data["loopMeta"]["elapsedMs"], int)
    assert data["payload"]["robotTaskPayload"]["objectId"] == "OBJ-001"
    assert all(
        item["actionType"] not in {"GET_RECENT_CONTEXT", "GET_OBJECT_POLICY", "WEB_SEARCH"}
        for item in data["actionPlan"]
    )
