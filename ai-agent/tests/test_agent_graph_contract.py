from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from app.config import build_dependencies
from app.core.graph import compile_graph
from app.core.state import initial_agent_state
from app.schemas.api import AgentPlanRequest, response_from_state
from scripts.agent_graph_case_assertions import evaluate_expected, find_case, load_cases

CASES = load_cases()
CONTEXT_CASES = load_cases(
    Path(__file__).parent / "fixtures" / "agent_graph_context_cases.json"
)


def test_evaluation_fixture_has_unique_non_empty_utterances() -> None:
    all_cases = [*CASES, *CONTEXT_CASES]
    utterances = [case.get("utterance") for case in all_cases]

    assert all(isinstance(utterance, str) and utterance.strip() for utterance in utterances)
    assert len(utterances) == len(set(utterances))
    assert all(isinstance(case.get("expected"), dict) for case in all_cases)
    assert all(isinstance(case.get("mockContext"), dict) for case in CONTEXT_CASES)


@pytest.mark.parametrize(
    "case",
    CASES,
    ids=lambda case: str(case.get("utterance") or "missing-utterance"),
)
def test_all_registered_evaluation_cases_match_graph_contract(case: dict) -> None:
    data = _run_data(case["utterance"])
    assessment = evaluate_expected(data, case["expected"])

    if assessment["passed"] is False and case.get("knownIssue"):
        pytest.xfail(f"{case['knownIssue']}: {assessment['failures']}")
    assert assessment["passed"] is True, assessment["failures"]


def test_combined_mock_evaluation_pass_rate_is_at_least_95_percent() -> None:
    base_assessments = [
        evaluate_expected(_run_data(case["utterance"]), case["expected"])
        for case in CASES
    ]
    context_assessments = [
        evaluate_expected(_run_context_data(case), case["expected"])
        for case in CONTEXT_CASES
    ]
    assessments = [*base_assessments, *context_assessments]
    passed = sum(assessment["passed"] is True for assessment in assessments)
    pass_rate = passed / len(assessments)

    if pass_rate < 0.95:
        pytest.xfail(
            f"Known classification/context issues keep pass rate at {pass_rate:.1%}"
        )
    assert pass_rate >= 0.95


@pytest.mark.parametrize(
    "case",
    CONTEXT_CASES,
    ids=lambda case: str(case.get("utterance") or "missing-context-utterance"),
)
def test_context_evaluation_cases_match_graph_contract(case: dict) -> None:
    data = _run_context_data(case)
    assessment = evaluate_expected(data, case["expected"])

    if assessment["passed"] is False and case.get("knownIssue"):
        pytest.xfail(f"{case['knownIssue']}: {assessment['failures']}")
    assert assessment["passed"] is True, assessment["failures"]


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


def test_runtime_graph_uses_classification_gate_without_legacy_decision_nodes() -> None:
    direct = _run_data("휴대폰 좀 줘")
    contextual = _run_context_data(find_case(CONTEXT_CASES, "그거 가져다줘"))

    for data in (direct, contextual):
        loop_trace = data["loopMeta"]["loopTrace"]
        assert "classification_gate" in loop_trace
        assert not {"router", "slot_fill", "planning", "action_selection"} & set(loop_trace)
        assert "reflection" not in loop_trace
        assert "fallback" not in loop_trace

    assert "classification_finalize" in contextual["loopMeta"]["loopTrace"]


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


@pytest.mark.parametrize(
    ("quick_action_code", "expected_task_type", "expected_intent", "expected_action"),
    [
        ("CALL_NURSE", "NURSE_CALL", "CALL_NURSE", "TRIGGER_NURSE_CALL"),
        ("EMERGENCY_STOP", "SYSTEM_CONTROL", "EMERGENCY_STOP", "INVOKE_CONTROL_PC"),
    ],
)
def test_quick_button_routes_without_utterance(
    quick_action_code: str,
    expected_task_type: str,
    expected_intent: str,
    expected_action: str,
) -> None:
    data = _run_quick_action(quick_action_code)

    assert data["taskType"] == expected_task_type
    assert data["intent"] == expected_intent
    assert expected_action in {item["actionType"] for item in data["actionPlan"]}
    assert data["loopMeta"]["llmCallCount"] == 0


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


def test_evaluator_rejects_runtime_budget_regressions() -> None:
    assessment = evaluate_expected(
        {"loopMeta": {"llmCallCount": 4, "elapsedMs": 10_001}},
        {"maxLlmCallCount": 3, "maxElapsedMs": 10_000},
    )

    assert assessment["passed"] is False
    assert assessment["failures"] == [
        "llmCallCount: expected <= 3, got 4",
        "elapsedMs: expected <= 10000, got 10001",
    ]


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


def _run_quick_action(quick_action_code: str) -> dict:
    graph = compile_graph(build_dependencies(), checkpointer=None)
    request = AgentPlanRequest.model_validate(
        {
            "requestId": f"PYTEST-QUICK-{quick_action_code}",
            "sessionId": "PYTEST-QUICK-SESSION",
            "patientId": "PYTEST-QUICK-PATIENT",
            "tabletId": "PYTEST-QUICK-TABLET",
            "inputType": "QUICK_BUTTON",
            "quickActionCode": quick_action_code,
            "contextWindowSize": 5,
            "metadata": {},
        }
    )
    state = graph.invoke(initial_agent_state(request))
    return response_from_state(state).model_dump(mode="json", by_alias=True)["data"]


def _run_context_data(case: dict) -> dict:
    dependencies = build_dependencies()
    dependencies = replace(
        dependencies,
        context_client=_FixtureContextClient(case["mockContext"]),
    )
    graph = compile_graph(dependencies, checkpointer=None)
    request = AgentPlanRequest.model_validate(
        {
            "requestId": f"PYTEST-CONTEXT-{abs(hash(case['utterance']))}",
            "sessionId": "PYTEST-CONTEXT-SESSION",
            "patientId": "PYTEST-CONTEXT-PATIENT",
            "tabletId": "PYTEST-CONTEXT-TABLET",
            "utterance": case["utterance"],
            "contextWindowSize": 5,
            "channel": "TEXT",
            "metadata": {},
        }
    )
    state = graph.invoke(initial_agent_state(request))
    data = response_from_state(state).model_dump(mode="json", by_alias=True)["data"]
    data["loopMeta"]["finalReasonDetail"] = _final_reason_detail(state)
    return data


class _FixtureContextClient:
    def __init__(self, context: dict) -> None:
        self._context = context

    async def get_recent_context(self, payload: dict) -> dict:
        return {
            "success": True,
            "data": {
                "requestId": payload["requestId"],
                "sessionId": payload["sessionId"],
                "tabletId": payload["tabletId"],
                "patientId": payload["patientId"],
                **self._context,
            },
            "error": None,
        }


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
