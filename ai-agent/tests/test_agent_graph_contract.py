from __future__ import annotations

from app.config import build_dependencies
from app.core.graph import compile_graph
from app.core.state import initial_agent_state
from app.schemas.api import AgentPlanRequest, response_from_state
from scripts.agent_graph_case_assertions import evaluate_expected, find_case, load_cases

CASES = load_cases()


def test_allowed_delivery_builds_action_plan() -> None:
    data = _run_data("휴대폰 좀 줘")
    assessment = evaluate_expected(data, find_case(CASES, "휴대폰 좀 줘")["expected"])

    assert assessment["passed"] is True, assessment["failures"]


def test_blocked_medication_has_no_execution_payload() -> None:
    data = _run_data("약 가져다줘")
    assessment = evaluate_expected(data, find_case(CASES, "약 가져다줘")["expected"])

    assert assessment["passed"] is True, assessment["failures"]


def test_restricted_object_short_circuits_without_retry_loop() -> None:
    data = _run_data("노트북 가져다줘")
    loop_trace = data["loopMeta"]["loopTrace"]

    assert data["agentState"] == "POLICY_BLOCKED"
    assert data["actionPlan"] == []
    assert data["payload"]["robotTaskPayload"] is None
    assert data["loopMeta"]["policyDecision"] in {"BLOCKED", "RESTRICTED"}
    assert loop_trace.count("fallback") == 0
    assert loop_trace.count("reflection") == 0
    assert loop_trace[-1] == "finalization"


def test_staff_message_not_nurse_call() -> None:
    data = _run_data("오른쪽 팔이 불편한데 기록해줘")
    action_types = {item["actionType"] for item in data["actionPlan"]}

    assert data["taskType"] == "STAFF_MESSAGE"
    assert data["intent"] == "SAVE_STAFF_MESSAGE"
    assert action_types == {"SAVE_REQUEST_MISSION", "SAVE_STAFF_MESSAGE"}
    assert data["payload"]["requestRecordPayload"] is not None
    assert data["payload"]["staffPayload"] is not None
    assert data["payload"]["nurseCallPayload"] is None


def test_nurse_call_not_staff_message() -> None:
    data = _run_data("간호사 불러줘")
    action_types = {item["actionType"] for item in data["actionPlan"]}

    assert data["taskType"] == "NURSE_CALL"
    assert data["intent"] == "CALL_NURSE"
    assert action_types == {"SAVE_REQUEST_MISSION", "TRIGGER_NURSE_CALL"}
    assert data["payload"]["requestRecordPayload"] is not None
    assert data["payload"]["nurseCallPayload"] is not None
    assert data["payload"]["staffPayload"] is None


def test_emergency_stop_sync_no_retry() -> None:
    data = _run_data("멈춰")
    action = data["actionPlan"][0]

    assert data["taskType"] == "SYSTEM_CONTROL"
    assert data["intent"] == "EMERGENCY_STOP"
    assert action["actionType"] == "INVOKE_CONTROL_PC"
    assert action["executionMode"] == "SYNC"
    assert action["timeoutMs"] == 1000
    assert action["retryPolicy"]["retryable"] is False
    assert data["payload"]["systemControlPayload"] is not None


def test_info_request_has_no_action_plan() -> None:
    data = _run_data("오늘 날씨 알려줘")

    assert data["taskType"] == "INFO_REQUEST"
    assert data["intent"] == "INFO_REQUEST"
    assert data["actionPlan"] == []
    assert all(value is None for value in data["payload"].values())
    assert data["responseText"]


def test_unknown_case_not_auto_passed() -> None:
    assessment = evaluate_expected({}, None)

    assert assessment["passed"] is None
    assert assessment["scored"] is False
    assert assessment["reason"] == "No expected assertion registered"


def _run_data(utterance: str) -> dict:
    graph = compile_graph(build_dependencies(), checkpointer=None)
    request = AgentPlanRequest.model_validate(
        {
            "requestId": f"PYTEST-GRAPH-{abs(hash(utterance))}",
            "sessionId": "PYTEST-GRAPH-SESSION",
            "patientId": "PYTEST-GRAPH-PATIENT",
            "tabletId": "PYTEST-GRAPH-TABLET",
            "utterance": utterance,
            "contextWindowSize": 5,
            "channel": "TEXT",
            "metadata": {},
        }
    )
    state = graph.invoke(initial_agent_state(request))
    data = response_from_state(state).model_dump(mode="json", by_alias=True)["data"]
    data["loopMeta"]["finalReasonDetail"] = _final_reason_detail(state)
    return data


def _final_reason_detail(state: dict) -> str | None:
    object_policy = state.get("object_policy")
    if isinstance(object_policy, dict):
        data = object_policy.get("data") if isinstance(object_policy.get("data"), dict) else {}
        matched = data.get("matchedObject")
        if isinstance(matched, dict):
            block_reason = matched.get("blockReason")
            if isinstance(block_reason, str) and block_reason:
                return block_reason
    error_message = state.get("error_message")
    return error_message if isinstance(error_message, str) and error_message else None
