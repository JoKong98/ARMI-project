from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.api import AgentPlanResponse

client = TestClient(app)


def spring_plan_request(utterance: str) -> dict:
    return {
        "requestId": 7001,
        "traceId": "req-20260424-001",
        "sessionId": 3001,
        "tabletId": "TAB-05",
        "patientId": 101,
        "inputType": "VOICE",
        "utterance": utterance,
        "quickButtonCode": None,
        "hasActiveMission": False,
        "hasActiveNurseCall": False,
        "activeMissionSummary": None,
        "conversationHistory": [],
        "metadata": {
            "bedStationId": 12,
            "roomCode": "501",
            "bedNumber": "A",
            "deviceId": "DEVICE-001",
            "requestedAt": "2026-04-24T10:30:00+09:00",
        },
    }


def test_agent_plan_response_matches_spring_wrapper_contract() -> None:
    response = client.post(
        "/internal/api/v1/agent/plan",
        json=spring_plan_request("휴대폰 줘"),
    )

    assert response.status_code == 200
    body = response.json()
    AgentPlanResponse.model_validate(body)

    assert set(body) == {"success", "data", "error"}
    assert body["success"] is True
    assert body["error"] is None

    data = body["data"]
    assert data["requestId"] == 7001
    assert data["traceId"] == "req-20260424-001"
    assert data["sessionId"] == 3001
    assert data["patientId"] == 101
    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "DELIVER_OBJECT"
    assert data["urgency"] == "NORMAL"
    assert data["replaceActiveRobotMission"] is False
    assert data["requiresConfirmation"] is False
    assert data["confirmationQuestion"] is None

    robot_payload = data["payload"]["robotTaskPayload"]
    request_payload = data["payload"]["requestRecordPayload"]
    assert robot_payload["requestId"] == 7001
    assert robot_payload["handoverTargetLocation"] == "PATIENT_REACHABLE_AREA"
    assert robot_payload["targetObject"] == "cell_phone"
    assert "missionId" not in robot_payload
    assert "policyInfo" not in robot_payload
    assert request_payload["originalUtterance"] == "휴대폰 줘"
    assert request_payload["normalizedTargetObject"] == "cell_phone"
    assert "targetObject" not in request_payload

    assert [action["actionId"] for action in data["actionPlan"]] == ["ACT-001", "ACT-002"]
    assert {action["payloadRef"] for action in data["actionPlan"]} == {
        "requestRecordPayload",
        "robotTaskPayload",
    }


def test_nurse_call_payload_contains_spring_call_type() -> None:
    response = client.post(
        "/internal/api/v1/agent/plan",
        json=spring_plan_request("간호사 불러줘"),
    )

    assert response.status_code == 200
    payload = response.json()["data"]["payload"]["nurseCallPayload"]
    assert payload["taskType"] == "NURSE_CALL"
    assert payload["intent"] == "CALL_NURSE"
    assert payload["callType"] == "NURSE_CALL"
