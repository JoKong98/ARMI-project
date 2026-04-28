from __future__ import annotations

from fastapi.testclient import TestClient

from app.builders.action_plan_builder import build_action_plan
from app.builders.payload_builder import build_payloads
from app.clients.context_client import MockContextClient
from app.clients.llm_client import MockLLMClient
from app.clients.object_policy_client import MockObjectPolicyClient
from app.clients.web_search_client import MockWebSearchClient
from app.config import AgentDependencies, Settings
from app.core.graph import compile_graph
from app.core.state import initial_agent_state
from app.main import app
from app.schemas.api import AgentPlanRequest, AgentPlanResponse, response_from_state
from app.schemas.enums import AgentStateStatus, Intent, TaskType
from tests.test_agent_plan_delivery import AGENT_PLAN_PATH, base_request

client = TestClient(app)

TOP_LEVEL_KEYS = {
    "requestId",
    "sessionId",
    "patientId",
    "agentState",
    "taskType",
    "intent",
    "intentConfidence",
    "problemDefinition",
    "responseText",
    "actionPlan",
    "payload",
    "loopMeta",
    "error",
}

PAYLOAD_KEYS = {
    "robotTaskPayload",
    "requestRecordPayload",
    "staffPayload",
    "nurseCallPayload",
    "systemControlPayload",
}


def test_fast_path_responses_keep_top_level_and_payload_schema_invariant() -> None:
    for utterance in [
        "휴대폰 좀 줘",
        "핸드폰 가져다줘",
        "노트북 가져다줘",
        "약 가져다줘",
        "진통제 가져다줘",
        "가위 가져다줘",
        "오른쪽 팔이 불편한데 기록해줘",
        "간호사 불러줘",
        "호출벨 눌러줘",
        "멈춰",
    ]:
        data = _post(utterance)

        assert set(data) == TOP_LEVEL_KEYS
        assert isinstance(data["payload"], dict)
        assert set(data["payload"]) == PAYLOAD_KEYS
        assert isinstance(data["actionPlan"], list)
        assert isinstance(data["loopMeta"], dict)
        assert data["responseText"]
        assert data["loopMeta"]["fastPathUsed"] is True
        assert data["loopMeta"]["llmCallCount"] == 0
        AgentPlanResponse.model_validate(data)


def test_robot_fast_path_payload_contract_matches_general_payload_builder_shape() -> None:
    data = _post("휴대폰 좀 줘")
    expected = _general_delivery_response("휴대폰 좀 줘")

    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "DELIVER_OBJECT"
    assert {item["actionType"] for item in data["actionPlan"]} == {
        "SAVE_REQUEST_MISSION",
        "INVOKE_CONTROL_PC",
    }
    assert data["payload"]["robotTaskPayload"] is not None
    assert data["payload"]["requestRecordPayload"] is not None
    assert data["payload"]["staffPayload"] is None
    assert data["payload"]["nurseCallPayload"] is None
    assert data["payload"]["systemControlPayload"] is None
    assert set(data["payload"]["robotTaskPayload"]) == set(
        expected["payload"]["robotTaskPayload"]
    )
    assert set(data["payload"]["requestRecordPayload"]) == set(
        expected["payload"]["requestRecordPayload"]
    )
    _assert_payload_refs_exist(data)


def test_fallback_fast_path_payload_contract() -> None:
    data = _post("노트북 가져다줘")

    assert data["agentState"] == "FALLBACK"
    assert data["taskType"] == "FALLBACK"
    assert data["intent"] == "UNKNOWN"
    assert data["actionPlan"] == []
    assert set(data["payload"]) == PAYLOAD_KEYS
    assert all(value is None for value in data["payload"].values())
    assert data["error"]["code"] == "OBJECT_NOT_REGISTERED"
    assert data["loopMeta"]["fastPathUsed"] is True
    assert data["loopMeta"]["llmCallCount"] == 0


def test_policy_blocked_fast_path_payload_contract() -> None:
    data = _post("약 가져다줘")

    assert data["agentState"] == "POLICY_BLOCKED"
    assert data["taskType"] == "FALLBACK"
    assert data["intent"] == "UNKNOWN"
    assert data["actionPlan"] == []
    assert set(data["payload"]) == PAYLOAD_KEYS
    assert all(value is None for value in data["payload"].values())
    assert data["error"]["code"] == "POLICY_BLOCKED"
    assert data["loopMeta"]["fastPathUsed"] is True
    assert data["loopMeta"]["llmCallCount"] == 0


def test_staff_fast_path_payload_contract() -> None:
    data = _post("오른쪽 팔이 불편한데 기록해줘")
    expected = _general_staff_response("오른쪽 팔이 불편한데 기록해줘")

    assert data["taskType"] == "STAFF_MESSAGE"
    assert data["intent"] == "SAVE_STAFF_MESSAGE"
    assert data["payload"]["staffPayload"] is not None
    assert data["payload"]["robotTaskPayload"] is None
    assert data["payload"]["requestRecordPayload"] is None
    assert data["payload"]["nurseCallPayload"] is None
    assert data["payload"]["systemControlPayload"] is None
    assert data["actionPlan"][0]["payloadRef"] == "staffPayload"
    assert set(data["payload"]["staffPayload"]) == set(expected["payload"]["staffPayload"])
    _assert_payload_refs_exist(data)


def test_nurse_call_fast_path_payload_contract() -> None:
    data = _post("간호사 불러줘")

    assert data["taskType"] == "NURSE_CALL"
    assert data["intent"] == "CALL_NURSE"
    assert data["payload"]["nurseCallPayload"] is not None
    assert data["actionPlan"][0]["payloadRef"] == "nurseCallPayload"
    _assert_payload_refs_exist(data)


def test_emergency_stop_fast_path_payload_contract() -> None:
    data = _post("멈춰")

    assert data["taskType"] == "SYSTEM_CONTROL"
    assert data["intent"] == "EMERGENCY_STOP"
    assert data["payload"]["systemControlPayload"] is not None
    assert data["actionPlan"][0]["payloadRef"] == "systemControlPayload"
    _assert_payload_refs_exist(data)


def test_fast_path_still_passes_existing_finalization_node() -> None:
    graph = compile_graph(
        AgentDependencies(
            settings=Settings(),
            llm_client=MockLLMClient(),
            context_client=MockContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=MockWebSearchClient(),
        )
    )
    request = AgentPlanRequest.model_validate(base_request("휴대폰 좀 줘"))
    state = graph.invoke(initial_agent_state(request))

    assert state["fast_path_used"] is True
    assert state["llm_call_count"] == 0
    assert "finalization" in state["loop_trace"]
    response = response_from_state(state).model_dump(by_alias=True)
    assert set(response) == TOP_LEVEL_KEYS
    assert set(response["payload"]) == PAYLOAD_KEYS


def _post(utterance: str) -> dict:
    response = client.post(AGENT_PLAN_PATH, json=base_request(utterance))
    assert response.status_code == 200
    return response.json()


def _assert_payload_refs_exist(data: dict) -> None:
    for action in data["actionPlan"]:
        payload_ref = action["payloadRef"]
        assert payload_ref in data["payload"]
        assert data["payload"][payload_ref] is not None


def _general_delivery_response(utterance: str) -> dict:
    request = AgentPlanRequest.model_validate(base_request(utterance))
    state = dict(initial_agent_state(request))
    state.update(
        {
            "agent_state": AgentStateStatus.SUCCESS.value,
            "task_type": TaskType.ROBOT_ACTION.value,
            "intent": Intent.DELIVER_OBJECT.value,
            "intent_confidence": 1.0,
            "problem_definition": "일반 graph payload builder 비교용 상태",
            "entities": {"target_object": "휴대폰"},
            "object_policy": {
                "policyVersion": "OBJ-POLICY-v1",
                "matchedObject": {
                    "objectId": "OBJ-001",
                    "displayName": "휴대폰",
                    "policy": "ALLOWED",
                },
            },
        }
    )
    payloads = build_payloads(state)
    state.update(payloads)
    state["action_plan"] = build_action_plan(state)
    return response_from_state(state).model_dump(by_alias=True)


def _general_staff_response(utterance: str) -> dict:
    request = AgentPlanRequest.model_validate(base_request(utterance))
    state = dict(initial_agent_state(request))
    state.update(
        {
            "agent_state": AgentStateStatus.SUCCESS.value,
            "task_type": TaskType.STAFF_MESSAGE.value,
            "intent": Intent.SAVE_STAFF_MESSAGE.value,
            "intent_confidence": 1.0,
            "problem_definition": "일반 graph payload builder 비교용 상태",
            "entities": {"message": utterance},
        }
    )
    payloads = build_payloads(state)
    state.update(payloads)
    state["action_plan"] = build_action_plan(state)
    return response_from_state(state).model_dump(by_alias=True)
