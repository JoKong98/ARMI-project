from __future__ import annotations

from fastapi.testclient import TestClient

from app.clients.llm_client import MockLLMClient
from app.clients.object_policy_client import MockObjectPolicyClient
from app.clients.web_search_client import MockWebSearchClient
from app.config import AgentDependencies, Settings
from app.core.graph import compile_graph
from app.core.state import initial_agent_state
from app.main import app
from app.schemas.api import AgentPlanRequest, response_from_state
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
    assert robot_payload["handoverTargetLocation"] == "patient_hand_zone"
    assert "missionId" not in robot_payload
    assert request_payload["originalUtterance"] == "휴대폰 좀 줘"
    assert request_payload["missionType"] == "DELIVER_OBJECT"


def test_synonym_object_normalization() -> None:
    data = _post("핸드폰 가져다줘")

    assert data["payload"]["robotTaskPayload"]["targetObject"] == "cell_phone"
    assert data["payload"]["requestRecordPayload"]["normalizedTargetObject"] == "cell_phone"
    assert data["intentConfidence"] == 0.95


def test_policy_blocked_medication() -> None:
    data = _post("약 가져다줘")

    assert data["agentState"] == "POLICY_BLOCKED"
    assert data["actionPlan"] == []
    assert data["error"]["code"] == "POLICY_BLOCKED"
    assert data["loopMeta"]["detectedIntent"] == "DELIVER_OBJECT"
    assert data["loopMeta"]["policyDecision"] == "BLOCKED"


def test_medication_question_is_not_delivery() -> None:
    data = _post("약 먹어도 돼?")

    assert data["taskType"] == "STAFF_MESSAGE"
    assert data["intent"] == "SAVE_STAFF_MESSAGE"
    assert "WEB_SEARCH" not in data["loopMeta"]["usedTools"]
    assert data["payload"]["staffPayload"] is not None


def test_medication_record_request_is_not_direct_delivery_block() -> None:
    data = _post("약 먹는 시간 기록해줘")

    assert data["agentState"] != "POLICY_BLOCKED"
    assert data["intent"] in {"SAVE_STAFF_MESSAGE", "UNKNOWN"}
    if data["intent"] == "SAVE_STAFF_MESSAGE":
        assert data["payload"]["staffPayload"]["taskType"] == "STAFF_MESSAGE"


def test_object_not_registered() -> None:
    data = _post("우산 가져다줘")

    assert data["agentState"] == "FALLBACK"
    assert data["error"]["code"] == "OBJECT_NOT_REGISTERED"
    assert data["actionPlan"] == []
    assert data["intentConfidence"] < 1.0


def test_restricted_notebook_delivery_is_policy_blocked() -> None:
    data = _post("노트북 가져다줘")

    assert data["agentState"] == "POLICY_BLOCKED"
    assert data["taskType"] == "FALLBACK"
    assert data["intent"] == "UNKNOWN"
    assert data["actionPlan"] == []
    assert data["error"]["code"] == "POLICY_BLOCKED"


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
    assert [item["actionType"] for item in data["actionPlan"]] == [
        "SAVE_REQUEST_MISSION",
        "SAVE_STAFF_MESSAGE",
    ]
    assert data["payload"]["requestRecordPayload"]["missionType"] == "SAVE_STAFF_MESSAGE"


def test_nurse_call_payload_contract() -> None:
    data = _post("간호사 불러줘")
    nurse_call_payload = data["payload"]["nurseCallPayload"]

    assert nurse_call_payload["taskType"] == "NURSE_CALL"
    assert nurse_call_payload["intent"] == "CALL_NURSE"
    assert nurse_call_payload["urgency"]
    assert nurse_call_payload["originalUtterance"]
    assert [item["actionType"] for item in data["actionPlan"]] == [
        "SAVE_REQUEST_MISSION",
        "TRIGGER_NURSE_CALL",
    ]
    assert data["payload"]["requestRecordPayload"]["missionType"] == "CALL_NURSE"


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
    assert system_control_payload["urgency"] == "EMERGENCY"
    assert "missionId" not in system_control_payload


def test_stop_keyword_inside_small_talk_is_not_emergency_stop() -> None:
    data = _post("멈춰서 심심해")

    assert data["intent"] != "EMERGENCY_STOP"
    assert data["taskType"] != "SYSTEM_CONTROL"


def test_delivery_verb_without_target_does_not_confirm_delivery() -> None:
    data = _post("가져다줘")

    assert data["intent"] != "DELIVER_OBJECT"
    assert data["actionPlan"] == []


def test_info_request_uses_search_result_in_response() -> None:
    data = _post("오늘 날씨 알려줘")

    assert data["taskType"] == "INFO_REQUEST"
    assert data["actionPlan"] == []
    assert "WEB_SEARCH" in data["loopMeta"]["usedTools"]
    assert "맑음" in data["responseText"]
    assert "확인하여 안내드리겠습니다" not in data["responseText"]


def test_context_reference_delivery_shortcut() -> None:
    data = _post("그거 가져다줘")

    assert data["payload"]["robotTaskPayload"]["targetObject"] == "remote_control"
    assert data["loopMeta"]["referenceResolutionMode"] == "DETERMINISTIC"
    assert data["loopMeta"]["llmCallCount"] <= 2
    assert data["loopMeta"]["lightPathUsed"] is False
    assert "classification_gate" in data["loopMeta"]["loopTrace"]
    assert "reflection" not in data["loopMeta"]["loopTrace"]


def test_context_reference_delivery_falls_back_without_allowed_context_object() -> None:
    graph = compile_graph(
        AgentDependencies(
            settings=Settings(),
            llm_client=MockLLMClient(),
            context_client=EmptyContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=MockWebSearchClient(),
        )
    )
    request = AgentPlanRequest.model_validate(base_request("그거 가져다줘"))
    state = graph.invoke(initial_agent_state(request))
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["agentState"] == "FALLBACK"
    assert data["actionPlan"] == []
    assert data["error"]["code"] == "REFERENCE_RESOLUTION_FAILED"


def test_discomfort_report_requires_record_or_delivery_context() -> None:
    data = _post("불편한 이야기는 그만할래")

    assert data["intent"] != "SAVE_STAFF_MESSAGE"
    assert data["taskType"] != "STAFF_MESSAGE"


def _post(utterance: str) -> dict:
    response = client.post(AGENT_PLAN_PATH, json=base_request(utterance))
    assert response.status_code == 200
    return response.json()["data"]


class EmptyContextClient:
    async def get_recent_context(self, payload: dict) -> dict:
        del payload
        return {"success": True, "recentContext": [], "error": None}
