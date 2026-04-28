from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from tests.test_agent_plan_delivery import AGENT_PLAN_PATH, base_request

client = TestClient(app)


def test_fast_path_deliver_object_action_plan_contract() -> None:
    data = _post("휴대폰 좀 줘")

    assert len(data["actionPlan"]) == 2
    for index, action in enumerate(data["actionPlan"], start=1):
        assert action["actionId"] == f"ACT-{index:03d}"
        assert action["required"] is True
        assert action["timeoutMs"] is not None
        assert action["retryPolicy"] is not None
        assert action["idempotencyKey"] == f"REQ-001:{action['actionType']}"
        assert action["auditLogRequired"] is True

    robot_payload = data["payload"]["robotTaskPayload"]
    request_payload = data["payload"]["requestRecordPayload"]
    assert robot_payload["taskType"] == "ROBOT_ACTION"
    assert robot_payload["intent"] == "DELIVER_OBJECT"
    assert request_payload["originalUtterance"] == "휴대폰 좀 줘"
    assert request_payload["missionType"] == "DELIVER_OBJECT"


def test_synonym_object_normalization() -> None:
    data = _post("핸드폰 가져다줘")

    assert data["payload"]["robotTaskPayload"]["targetObject"] == "휴대폰"
    assert data["payload"]["requestRecordPayload"]["normalizedTargetObject"] == "휴대폰"
    assert data["intentConfidence"] == 0.94


def test_policy_blocked_medication() -> None:
    data = _post("약 가져다줘")

    assert data["agentState"] == "POLICY_BLOCKED"
    assert data["actionPlan"] == []
    assert data["error"]["code"] == "POLICY_BLOCKED"


def test_object_not_registered() -> None:
    data = _post("노트북 가져다줘")

    assert data["agentState"] == "FALLBACK"
    assert data["error"]["code"] == "OBJECT_NOT_REGISTERED"
    assert data["actionPlan"] == []
    assert data["intentConfidence"] < 1.0


def test_staff_payload_contract() -> None:
    data = _post("오른쪽 팔이 불편한데 기록해줘")
    staff_payload = data["payload"]["staffPayload"]

    assert data["taskType"] == "STAFF_MESSAGE"
    assert data["intent"] == "SAVE_STAFF_MESSAGE"
    assert staff_payload["taskType"] == "STAFF_MESSAGE"
    assert staff_payload["intent"] == "SAVE_STAFF_MESSAGE"
    assert staff_payload["messageType"]
    assert staff_payload["rawText"]
    assert staff_payload["content"]
    assert staff_payload["originalUtterance"]
    assert staff_payload["targetRole"]
    assert data["actionPlan"][0]["actionType"] == "SAVE_STAFF_MESSAGE"


def test_nurse_call_payload_contract() -> None:
    data = _post("간호사 불러줘")
    nurse_call_payload = data["payload"]["nurseCallPayload"]

    assert nurse_call_payload["taskType"] == "NURSE_CALL"
    assert nurse_call_payload["intent"] == "CALL_NURSE"
    assert nurse_call_payload["urgency"]
    assert nurse_call_payload["originalUtterance"]
    assert data["actionPlan"][0]["actionType"] == "TRIGGER_NURSE_CALL"


def test_emergency_stop_contract() -> None:
    data = _post("멈춰")
    stop_action = data["actionPlan"][0]
    system_control_payload = data["payload"]["systemControlPayload"]

    assert data["taskType"] == "SYSTEM_CONTROL"
    assert data["intent"] == "EMERGENCY_STOP"
    assert stop_action["actionType"] == "INVOKE_CONTROL_PC"
    assert stop_action["executionMode"] == "SYNC"
    assert stop_action["timeoutMs"] == 1000
    assert stop_action["retryPolicy"]["retryable"] is False
    assert system_control_payload["controlType"] == "EMERGENCY_STOP"


def test_info_request_uses_search_result_in_response() -> None:
    data = _post("오늘 날씨 알려줘")

    assert data["taskType"] == "INFO_REQUEST"
    assert data["actionPlan"] == []
    assert "WEB_SEARCH" in data["loopMeta"]["usedTools"]
    assert "맑음" in data["responseText"]
    assert "확인하여 안내드리겠습니다" not in data["responseText"]


def test_context_reference_delivery_shortcut() -> None:
    data = _post("그거 가져다줘")

    assert data["payload"]["robotTaskPayload"]["targetObject"] == "리모컨"
    assert data["loopMeta"]["referenceResolutionMode"] == "DETERMINISTIC"
    assert data["loopMeta"]["llmCallCount"] == 0
    assert data["loopMeta"]["lightPathReason"] == "CONTEXT_REFERENCE_DELIVERY"


def _post(utterance: str) -> dict:
    response = client.post(AGENT_PLAN_PATH, json=base_request(utterance))
    assert response.status_code == 200
    return response.json()
