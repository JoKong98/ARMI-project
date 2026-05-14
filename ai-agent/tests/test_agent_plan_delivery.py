from __future__ import annotations

import pytest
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
    assert data["payload"]["robotTaskPayload"]["handoverTargetLocation"] == "PATIENT_REACHABLE_AREA"
    assert "missionId" not in data["payload"]["robotTaskPayload"]
    assert data["payload"]["robotTaskPayload"]["targetObject"] == "cell_phone"
    assert data["payload"]["requestRecordPayload"]["normalizedTargetObject"] == "cell_phone"
    assert "GET_OBJECT_POLICY" in data["loopMeta"]["usedTools"]
    assert all(
        item["actionType"] not in {"GET_RECENT_CONTEXT", "GET_OBJECT_POLICY", "WEB_SEARCH"}
        for item in data["actionPlan"]
    )


@pytest.mark.parametrize(
    ("utterance", "target_object"),
    [
        ("핸드폰 가져다줘", "cell_phone"),
        ("티비 리모컨 가져다줘", "remote_control"),
        ("종이컵 줘", "cup"),
        ("티슈 가져다줘", "tissue"),
        ("머리빗 가져다줘", "comb"),
        ("주스 가져다줘", "cup"),
        ("마실 것 가져다줘", "cup"),
        ("박카스 가져다줘", "drinks"),
        ("비타오백 가져다줘", "drinks"),
        ("오로나민씨 가져다줘", "drinks"),
        ("물 가져다줘", "bottles"),
        ("오렌지 하나 가져다줘", "oranges"),
        ("감귤 하나 가져다줘", "oranges"),
        ("둥근 과일 가져다줘", "oranges"),
    ],
)
def test_delivery_payload_uses_robot_object_name(
    utterance: str,
    target_object: str,
) -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request(utterance))
    assert response.status_code == 200
    data = response.json()["data"]

    assert data["agentState"] == "SUCCESS"
    assert data["payload"]["robotTaskPayload"]["targetObject"] == target_object
    assert data["payload"]["requestRecordPayload"]["normalizedTargetObject"] == target_object
