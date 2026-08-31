from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASES_PATH = PROJECT_ROOT / "tests" / "fixtures" / "agent_graph_cases.json"

EXECUTION_PAYLOAD_KEYS = (
    "robotTaskPayload",
    "requestRecordPayload",
    "staffPayload",
    "nurseCallPayload",
    "systemControlPayload",
)

BANNED_RESPONSE_TEXT_PHRASES = (
    "저장 완료",
    "호출 완료",
    "가져왔어요",
    "가져다드렸어요",
    "전달 완료",
    "로봇이 집었습니다",
    "간호사가 오고 있습니다",
    "처리가 완료되었습니다",
    "진단 결과",
    "치료가 필요합니다",
)


def load_cases(path: str | Path = DEFAULT_CASES_PATH) -> list[dict[str, Any]]:
    case_path = Path(path)
    with case_path.open("r", encoding="utf-8") as file:
        raw_cases = json.load(file)
    if not isinstance(raw_cases, list):
        raise ValueError(f"Agent graph cases must be a JSON array: {case_path}")
    return [case for case in raw_cases if isinstance(case, dict)]


def find_case(cases: list[dict[str, Any]], utterance: str) -> dict[str, Any] | None:
    for case in cases:
        if case.get("utterance") == utterance:
            return case
    return None


def evaluate_expected(
    data: dict[str, Any],
    expected: dict[str, Any] | None,
) -> dict[str, Any]:
    if not expected:
        return {
            "passed": None,
            "scored": False,
            "reason": "No expected assertion registered",
            "failures": [],
        }

    failures: list[str] = []

    for key in ("agentState", "taskType", "intent", "finalReasonDetail"):
        if key in expected:
            _expect_equal(failures, key, _value(data, key), expected[key])

    if "finalReason" in expected:
        _expect_equal(
            failures,
            "finalReason",
            _loop_meta(data).get("finalReason"),
            expected["finalReason"],
        )

    if "policyDecision" in expected:
        _expect_member_or_equal(
            failures,
            "policyDecision",
            _loop_meta(data).get("policyDecision"),
            expected["policyDecision"],
        )

    if "targetObjectValidation" in expected:
        _expect_member_or_equal(
            failures,
            "targetObjectValidation",
            _loop_meta(data).get("targetObjectValidation"),
            expected["targetObjectValidation"],
        )

    if "actionPlanEmpty" in expected:
        is_empty = _action_plan(data) == []
        _expect_equal(failures, "actionPlanEmpty", is_empty, bool(expected["actionPlanEmpty"]))

    if "allExecutionPayloadsNull" in expected:
        _expect_equal(
            failures,
            "allExecutionPayloadsNull",
            _all_execution_payloads_null(data),
            bool(expected["allExecutionPayloadsNull"]),
        )

    for action_type in expected.get("requiredActionTypes", []):
        if action_type not in _action_types(data):
            failures.append(f"required actionType missing: {action_type}")

    for action_type in expected.get("forbiddenActionTypes", []):
        if action_type in _action_types(data):
            failures.append(f"forbidden actionType present: {action_type}")

    payload = _payload(data)
    for key in expected.get("requiredPayloads", []):
        if payload.get(key) is None:
            failures.append(f"required payload missing: {key}")

    for key in expected.get("nullPayloads", []):
        if payload.get(key) is not None:
            failures.append(f"payload should be null: {key}")

    for tool in expected.get("usedToolsContains", []):
        if tool not in _loop_meta(data).get("usedTools", []):
            failures.append(f"used tool missing: {tool}")

    for node_name in expected.get("loopTraceContains", []):
        if node_name not in _loop_meta(data).get("loopTrace", []):
            failures.append(f"loopTrace node missing: {node_name}")

    for node_name in expected.get("loopTraceNotContains", []):
        if node_name in _loop_meta(data).get("loopTrace", []):
            failures.append(f"loopTrace node should be absent: {node_name}")

    if "responseGenerationMode" in expected:
        _expect_equal(
            failures,
            "responseGenerationMode",
            _loop_meta(data).get("responseGenerationMode"),
            expected["responseGenerationMode"],
        )

    if "responseModelUsed" in expected:
        _expect_equal(
            failures,
            "responseModelUsed",
            _loop_meta(data).get("responseModelUsed"),
            expected["responseModelUsed"],
        )

    if "responseModelUsedRequired" in expected:
        response_model_used = _loop_meta(data).get("responseModelUsed")
        if bool(expected["responseModelUsedRequired"]) and not response_model_used:
            failures.append("responseModelUsed is required")

    if "responseTimeoutFallbackUsed" in expected:
        _expect_equal(
            failures,
            "responseTimeoutFallbackUsed",
            bool(_loop_meta(data).get("responseTimeoutFallbackUsed")),
            bool(expected["responseTimeoutFallbackUsed"]),
        )

    if "responseFallbackReason" in expected:
        _expect_equal(
            failures,
            "responseFallbackReason",
            _loop_meta(data).get("responseFallbackReason"),
            expected["responseFallbackReason"],
        )

    if "llmCallCountMin" in expected:
        llm_call_count = int(_loop_meta(data).get("llmCallCount") or 0)
        if llm_call_count < int(expected["llmCallCountMin"]):
            failures.append(
                f"llmCallCount: expected >= {expected['llmCallCountMin']}, got {llm_call_count}"
            )

    if "maxLlmCallCount" in expected:
        llm_call_count = int(_loop_meta(data).get("llmCallCount") or 0)
        if llm_call_count > int(expected["maxLlmCallCount"]):
            failures.append(
                f"llmCallCount: expected <= {expected['maxLlmCallCount']}, got {llm_call_count}"
            )

    if "maxElapsedMs" in expected:
        elapsed_ms = int(_loop_meta(data).get("elapsedMs") or 0)
        if elapsed_ms > int(expected["maxElapsedMs"]):
            failures.append(
                f"elapsedMs: expected <= {expected['maxElapsedMs']}, got {elapsed_ms}"
            )

    _expect_response_model_for_successful_action(failures, data, expected)
    _expect_deterministic_policy_block_path(failures, data, expected)

    if expected.get("responseTextRequired") and not str(data.get("responseText") or "").strip():
        failures.append("responseText is required")

    response_text = str(data.get("responseText") or "")
    for phrase in expected.get("responseTextContains", []):
        if phrase not in response_text:
            failures.append(f"responseText missing phrase: {phrase}")

    for phrase in (*BANNED_RESPONSE_TEXT_PHRASES, *expected.get("responseTextNotContains", [])):
        if phrase and phrase in response_text:
            failures.append(f"responseText contains forbidden phrase: {phrase}")

    _expect_action_fields(
        failures,
        data,
        "executionModeByActionType",
        "executionMode",
        expected.get("executionModeByActionType", {}),
    )
    _expect_action_fields(
        failures,
        data,
        "timeoutMsByActionType",
        "timeoutMs",
        expected.get("timeoutMsByActionType", {}),
    )
    _expect_retryable_fields(
        failures,
        data,
        expected.get("retryableByActionType", {}),
    )

    if "replaceActiveRobotMission" in expected:
        _expect_equal(
            failures,
            "replaceActiveRobotMission",
            bool(data.get("replaceActiveRobotMission")),
            bool(expected["replaceActiveRobotMission"]),
        )

    if "requiresConfirmation" in expected:
        _expect_equal(
            failures,
            "requiresConfirmation",
            bool(data.get("requiresConfirmation")),
            bool(expected["requiresConfirmation"]),
        )

    if "maxLoopTraceCount" in expected:
        loop_trace = _loop_meta(data).get("loopTrace", [])
        for node_name, max_count in expected["maxLoopTraceCount"].items():
            if loop_trace.count(node_name) > int(max_count):
                failures.append(
                    f"loopTrace node {node_name} count {loop_trace.count(node_name)} > {max_count}"
                )

    reason = "All expected assertions passed" if not failures else "Expected assertions failed"
    return {
        "passed": not failures,
        "scored": True,
        "reason": reason,
        "failures": failures,
    }


def _expect_response_model_for_successful_action(
    failures: list[str],
    data: dict[str, Any],
    expected: dict[str, Any],
) -> None:
    if expected.get("agentState") != "SUCCESS":
        return
    if not expected.get("requiredActionTypes"):
        return

    loop_meta = _loop_meta(data)
    loop_trace = loop_meta.get("loopTrace", [])
    if "final_answer" not in loop_trace:
        failures.append("successful action response must pass final_answer")
    if loop_meta.get("responseGenerationMode") not in {"DETERMINISTIC", "RESPONSE_MODEL"}:
        failures.append(
            "successful action response must use deterministic or response model generation "
            f"(got {loop_meta.get('responseGenerationMode')!r})"
        )
    if loop_meta.get("responseTimeoutFallbackUsed") is True:
        failures.append("successful action response fell back to template after response timeout")


def _expect_deterministic_policy_block_path(
    failures: list[str],
    data: dict[str, Any],
    expected: dict[str, Any],
) -> None:
    if expected.get("agentState") != "POLICY_BLOCKED":
        return

    loop_meta = _loop_meta(data)
    loop_trace = loop_meta.get("loopTrace", [])
    if loop_meta.get("responseGenerationMode") != "DETERMINISTIC":
        failures.append(
            "policy blocked response must stay deterministic "
            f"(got {loop_meta.get('responseGenerationMode')!r})"
        )
    if loop_meta.get("responseModelUsed") is not None:
        failures.append("policy blocked response must not use a response model")
    if "final_answer" in loop_trace:
        failures.append("policy blocked response must not pass final_answer")
    if _action_plan(data) != []:
        failures.append("policy blocked response must not include actionPlan")
    if not _all_execution_payloads_null(data):
        failures.append("policy blocked response must not include execution payloads")


def _expect_equal(failures: list[str], key: str, actual: Any, expected: Any) -> None:
    if actual != expected:
        failures.append(f"{key}: expected {expected!r}, got {actual!r}")


def _expect_member_or_equal(
    failures: list[str],
    key: str,
    actual: Any,
    expected: Any,
) -> None:
    if isinstance(expected, list):
        if actual not in expected:
            failures.append(f"{key}: expected one of {expected!r}, got {actual!r}")
        return
    _expect_equal(failures, key, actual, expected)


def _expect_action_fields(
    failures: list[str],
    data: dict[str, Any],
    expectation_name: str,
    action_key: str,
    expected_by_action_type: dict[str, Any],
) -> None:
    for action_type, expected_value in expected_by_action_type.items():
        action = _action_by_type(data, action_type)
        if action is None:
            failures.append(f"{expectation_name}: actionType missing: {action_type}")
            continue
        actual = _action_value(action, action_key)
        if actual != expected_value:
            failures.append(
                f"{expectation_name}.{action_type}: expected {expected_value!r}, got {actual!r}"
            )


def _expect_retryable_fields(
    failures: list[str],
    data: dict[str, Any],
    expected_by_action_type: dict[str, Any],
) -> None:
    for action_type, expected_value in expected_by_action_type.items():
        action = _action_by_type(data, action_type)
        if action is None:
            failures.append(f"retryableByActionType: actionType missing: {action_type}")
            continue
        retry_policy = _action_value(action, "retryPolicy") or {}
        actual = retry_policy.get("retryable") if isinstance(retry_policy, dict) else None
        if actual != expected_value:
            failures.append(
                f"retryableByActionType.{action_type}: expected {expected_value!r}, got {actual!r}"
            )


def _value(data: dict[str, Any], key: str) -> Any:
    if key == "finalReasonDetail":
        return _loop_meta(data).get("finalReasonDetail") or data.get("finalReasonDetail")
    return data.get(key)


def _payload(data: dict[str, Any]) -> dict[str, Any]:
    payload = data.get("payload")
    return payload if isinstance(payload, dict) else {}


def _loop_meta(data: dict[str, Any]) -> dict[str, Any]:
    loop_meta = data.get("loopMeta")
    return loop_meta if isinstance(loop_meta, dict) else {}


def _action_plan(data: dict[str, Any]) -> list[dict[str, Any]]:
    action_plan = data.get("actionPlan")
    if not isinstance(action_plan, list):
        return []
    return [item for item in action_plan if isinstance(item, dict)]


def _action_types(data: dict[str, Any]) -> set[str]:
    return {str(_action_value(item, "actionType")) for item in _action_plan(data)}


def _action_by_type(data: dict[str, Any], action_type: str) -> dict[str, Any] | None:
    return next(
        (
            item
            for item in _action_plan(data)
            if _action_value(item, "actionType") == action_type
        ),
        None,
    )


def _action_value(action: dict[str, Any], camel_key: str) -> Any:
    if camel_key in action:
        return action[camel_key]
    snake_key = _camel_to_snake(camel_key)
    return action.get(snake_key)


def _camel_to_snake(value: str) -> str:
    chars: list[str] = []
    for char in value:
        if char.isupper() and chars:
            chars.append("_")
        chars.append(char.lower())
    return "".join(chars)


def _all_execution_payloads_null(data: dict[str, Any]) -> bool:
    payload = _payload(data)
    return all(payload.get(key) is None for key in EXECUTION_PAYLOAD_KEYS)
