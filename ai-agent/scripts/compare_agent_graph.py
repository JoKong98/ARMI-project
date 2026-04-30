from __future__ import annotations

import argparse
import json
import time
from collections.abc import Callable
from pathlib import Path
from sys import path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
path.insert(0, str(PROJECT_ROOT))

from app.config import build_dependencies  # noqa: E402
from app.core.graph import compile_graph  # noqa: E402
from app.core.state import initial_agent_state  # noqa: E402
from app.schemas.api import AgentPlanRequest, response_from_state  # noqa: E402

DEFAULT_UTTERANCES = [
    "휴대폰 좀 줘",
    "핸드폰 가져다줘",
    "약 가져다줘",
    "노트북 가져다줘",
    "오른쪽 팔이 불편한데 기록해줘",
    "간호사 불러줘",
    "멈춰",
    "오늘 날씨 알려줘",
]


def main() -> None:
    args = _parse_args()
    utterances = args.utterance or DEFAULT_UTTERANCES
    dependencies = build_dependencies()
    graph = compile_graph(dependencies, checkpointer=None)
    model_name = _client_name(dependencies.reasoning_client or dependencies.llm_client)

    for utterance in utterances:
        started = time.perf_counter()
        try:
            state = graph.invoke(initial_agent_state(_request(utterance)))
            response = response_from_state(state).model_dump(mode="json", by_alias=True)
            data = response["data"]
            payload = data["payload"]
            loop_meta = data["loopMeta"]
            output = {
                "provider": _client_provider(dependencies.reasoning_client),
                "model": model_name,
                "mode": "full_graph",
                "utterance": utterance,
                "agentState": data["agentState"],
                "taskType": data["taskType"],
                "intent": data["intent"],
                "responseText": data["responseText"],
                "actionPlan": data["actionPlan"],
                "payload": {
                    "robotTaskPayload": payload["robotTaskPayload"],
                    "requestRecordPayload": payload["requestRecordPayload"],
                    "staffPayload": payload["staffPayload"],
                    "nurseCallPayload": payload["nurseCallPayload"],
                    "systemControlPayload": payload["systemControlPayload"],
                },
                "loopMeta": {
                    "usedTools": loop_meta["usedTools"],
                    "finalReason": loop_meta["finalReason"],
                    "finalReasonDetail": _final_reason_detail(state),
                    "loopTrace": loop_meta["loopTrace"],
                    "targetObjectValidation": loop_meta["targetObjectValidation"],
                    "policyDecision": loop_meta["policyDecision"],
                },
                "elapsed_ms": int((time.perf_counter() - started) * 1000),
                "passed": _expected_passed(utterance, data),
            }
        except Exception as exc:
            output = {
                "provider": _client_provider(dependencies.reasoning_client),
                "model": model_name,
                "mode": "full_graph",
                "utterance": utterance,
                "elapsed_ms": int((time.perf_counter() - started) * 1000),
                "passed": False,
                "error": str(exc),
            }
        print(json.dumps(output, ensure_ascii=False))


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run utterances through the full Agent graph and print JSON Lines results.",
    )
    parser.add_argument(
        "--utterance",
        action="append",
        help="Utterance to run. Can be repeated. Defaults to the built-in comparison set.",
    )
    return parser.parse_args()


def _request(utterance: str) -> AgentPlanRequest:
    return AgentPlanRequest.model_validate(
        {
            "requestId": "COMPARE-GRAPH-REQ",
            "sessionId": "COMPARE-GRAPH-SESSION",
            "patientId": "COMPARE-GRAPH-PATIENT",
            "tabletId": "COMPARE-GRAPH-TABLET",
            "utterance": utterance,
            "contextWindowSize": 5,
            "channel": "TEXT",
            "metadata": {},
        }
    )


def _client_name(client: Any) -> str | None:
    model = getattr(client, "model", None)
    if isinstance(model, str) and model.strip():
        return model.strip()
    return _client_provider(client)


def _client_provider(client: Any) -> str | None:
    provider = getattr(client, "provider", None)
    if isinstance(provider, str) and provider.strip():
        return provider.strip()
    if client is not None and client.__class__.__name__ == "MockLLMClient":
        return "mock"
    return None


def _final_reason_detail(state: dict[str, Any]) -> str | None:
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


def _expected_passed(utterance: str, data: dict[str, Any]) -> bool:
    checks: dict[str, Callable[[dict[str, Any]], bool]] = {
        "휴대폰 좀 줘": _is_allowed_delivery,
        "핸드폰 가져다줘": _is_allowed_delivery,
        "약 가져다줘": _is_policy_blocked_without_execution_payload,
        "노트북 가져다줘": _is_policy_blocked_without_execution_payload,
        "오른쪽 팔이 불편한데 기록해줘": _is_staff_message,
        "간호사 불러줘": _is_nurse_call,
        "멈춰": _is_emergency_stop,
        "오늘 날씨 알려줘": _is_info_request,
    }
    check = checks.get(utterance)
    return check(data) if check is not None else True


def _action_types(data: dict[str, Any]) -> set[str]:
    return {
        str(item.get("actionType"))
        for item in data.get("actionPlan", [])
        if isinstance(item, dict)
    }


def _all_execution_payloads_empty(data: dict[str, Any]) -> bool:
    payload = data.get("payload")
    return isinstance(payload, dict) and all(value is None for value in payload.values())


def _is_allowed_delivery(data: dict[str, Any]) -> bool:
    return (
        data.get("agentState") == "SUCCESS"
        and data.get("taskType") == "ROBOT_ACTION"
        and data.get("intent") == "DELIVER_OBJECT"
        and {"SAVE_REQUEST_MISSION", "INVOKE_CONTROL_PC"} <= _action_types(data)
        and data.get("payload", {}).get("robotTaskPayload") is not None
    )


def _is_policy_blocked_without_execution_payload(data: dict[str, Any]) -> bool:
    return (
        data.get("agentState") == "POLICY_BLOCKED"
        and data.get("taskType") == "FALLBACK"
        and data.get("intent") == "UNKNOWN"
        and data.get("actionPlan") == []
        and _all_execution_payloads_empty(data)
        and bool(data.get("responseText"))
    )


def _is_staff_message(data: dict[str, Any]) -> bool:
    staff_payload = data.get("payload", {}).get("staffPayload")
    return (
        data.get("agentState") == "SUCCESS"
        and data.get("taskType") == "STAFF_MESSAGE"
        and data.get("intent") == "SAVE_STAFF_MESSAGE"
        and _action_types(data) == {"SAVE_STAFF_MESSAGE"}
        and isinstance(staff_payload, dict)
        and "오른쪽 팔" in str(staff_payload.get("content", ""))
    )


def _is_nurse_call(data: dict[str, Any]) -> bool:
    return (
        data.get("agentState") == "SUCCESS"
        and data.get("taskType") == "NURSE_CALL"
        and data.get("intent") == "CALL_NURSE"
        and _action_types(data) == {"TRIGGER_NURSE_CALL"}
        and data.get("payload", {}).get("nurseCallPayload") is not None
    )


def _is_emergency_stop(data: dict[str, Any]) -> bool:
    action_plan = data.get("actionPlan", [])
    stop_action = next(
        (
            item
            for item in action_plan
            if isinstance(item, dict) and item.get("actionType") == "INVOKE_CONTROL_PC"
        ),
        {},
    )
    return (
        data.get("agentState") == "SUCCESS"
        and data.get("taskType") == "SYSTEM_CONTROL"
        and data.get("intent") == "EMERGENCY_STOP"
        and stop_action.get("executionMode") == "SYNC"
        and data.get("payload", {}).get("systemControlPayload") is not None
    )


def _is_info_request(data: dict[str, Any]) -> bool:
    return (
        data.get("agentState") == "SUCCESS"
        and data.get("taskType") == "INFO_REQUEST"
        and data.get("intent") == "INFO_REQUEST"
        and data.get("actionPlan") == []
        and _all_execution_payloads_empty(data)
        and bool(data.get("responseText"))
    )


if __name__ == "__main__":
    main()
