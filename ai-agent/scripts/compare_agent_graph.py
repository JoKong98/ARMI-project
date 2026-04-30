from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from dataclasses import replace
from pathlib import Path
from sys import path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
path.insert(0, str(PROJECT_ROOT))

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from app.config import build_dependencies  # noqa: E402
from app.core.graph import compile_graph  # noqa: E402
from app.core.state import initial_agent_state  # noqa: E402
from app.schemas.api import AgentPlanRequest, response_from_state  # noqa: E402
from scripts.agent_graph_assertions import (  # noqa: E402
    DEFAULT_CASES_PATH,
    evaluate_expected,
    find_case,
    load_cases,
)


def main() -> None:
    args = _parse_args()
    cases = load_cases(args.cases)
    selected_cases = _selected_cases(cases, args.utterance)
    request_ids = {
        id(case): _request_id(index)
        for index, case in enumerate(selected_cases, start=1)
    }

    dependencies = build_dependencies()
    context_responses = _context_responses_by_request_id(selected_cases, request_ids)
    if context_responses:
        dependencies = replace(
            dependencies,
            context_client=FixtureContextClient(
                dependencies.context_client,
                context_responses,
            ),
        )
    graph = compile_graph(dependencies, checkpointer=None)
    model_name = _client_name(dependencies.reasoning_client or dependencies.llm_client)

    for index, case in enumerate(selected_cases, start=1):
        utterance = str(case["utterance"])
        request_id = request_ids[id(case)]
        started = time.perf_counter()
        try:
            state = graph.invoke(initial_agent_state(_request(utterance, index, case)))
            response = response_from_state(state).model_dump(mode="json", by_alias=True)
            data = _data_for_assertions(response["data"], state)
            assessment = evaluate_expected(data, case.get("expected"))
            output = {
                "provider": _client_provider(dependencies.reasoning_client),
                "model": model_name,
                "mode": "full_graph",
                "requestId": request_id,
                "utterance": utterance,
                "agentState": data["agentState"],
                "taskType": data["taskType"],
                "intent": data["intent"],
                "responseText": data["responseText"],
                "actionPlan": data["actionPlan"],
                "payload": data["payload"],
                "loopMeta": {
                    "loopCount": data["loopMeta"]["loopCount"],
                    "usedTools": data["loopMeta"]["usedTools"],
                    "finalReason": data["loopMeta"]["finalReason"],
                    "finalReasonDetail": data["loopMeta"].get("finalReasonDetail"),
                    "loopTrace": data["loopMeta"]["loopTrace"],
                    "targetObjectValidation": data["loopMeta"]["targetObjectValidation"],
                    "policyDecision": data["loopMeta"]["policyDecision"],
                    "llmCallCount": data["loopMeta"]["llmCallCount"],
                    "runtimeToolCallCount": data["loopMeta"]["runtimeToolCallCount"],
                    "responseGenerationMode": data["loopMeta"]["responseGenerationMode"],
                    "responseModelUsed": data["loopMeta"]["responseModelUsed"],
                    "responseModelElapsedMs": data["loopMeta"]["responseModelElapsedMs"],
                    "responseTimeoutFallbackUsed": data["loopMeta"][
                        "responseTimeoutFallbackUsed"
                    ],
                    "latency": {
                        "finalAnswerLlmMs": data["loopMeta"]["latency"].get(
                            "finalAnswerLlmMs"
                        ),
                        "responseModelElapsedMs": data["loopMeta"]["latency"].get(
                            "responseModelElapsedMs"
                        ),
                    },
                },
                "elapsed_ms": int((time.perf_counter() - started) * 1000),
                **assessment,
            }
        except Exception as exc:
            assessment = evaluate_expected({}, case.get("expected"))
            output = {
                "provider": _client_provider(dependencies.reasoning_client),
                "model": model_name,
                "mode": "full_graph",
                "requestId": request_id,
                "utterance": utterance,
                "elapsed_ms": int((time.perf_counter() - started) * 1000),
                "passed": False if assessment["scored"] else None,
                "scored": assessment["scored"],
                "reason": str(exc),
                "failures": [str(exc)],
                "error": str(exc),
            }
        print(json.dumps(output, ensure_ascii=False))


class FixtureContextClient:
    def __init__(
        self,
        fallback_client: Any,
        responses_by_request_id: dict[str, dict[str, Any]],
    ) -> None:
        self._fallback_client = fallback_client
        self._responses_by_request_id = responses_by_request_id

    async def get_recent_context(self, payload: dict[str, Any]) -> dict[str, Any]:
        request_id = str(payload.get("requestId"))
        response = self._responses_by_request_id.get(request_id)
        if response is not None:
            return response
        return await self._fallback_client.get_recent_context(payload)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run utterances through the full Agent graph and print JSON Lines results.",
    )
    parser.add_argument(
        "--utterance",
        action="append",
        help="Utterance to run. Can be repeated. Defaults to all cases in --cases.",
    )
    parser.add_argument(
        "--cases",
        default=str(DEFAULT_CASES_PATH),
        help="JSON fixture path. Defaults to tests/fixtures/agent_graph_cases.json.",
    )
    return parser.parse_args()


def _selected_cases(
    cases: list[dict[str, Any]],
    utterances: list[str] | None,
) -> list[dict[str, Any]]:
    if not utterances:
        return [{**case} for case in cases if case.get("enabled", True) is not False]

    selected: list[dict[str, Any]] = []
    for utterance in utterances:
        registered = find_case(cases, utterance)
        if registered is None:
            selected.append({"utterance": utterance})
        else:
            selected.append({**registered})
    return selected


def _request(utterance: str, index: int, case: dict[str, Any]) -> AgentPlanRequest:
    metadata = {
        "timestamp": "2026-04-24T10:00:00+09:00",
        "roomId": "ROOM-501",
        "bedId": "BED-01",
        "deviceId": "COMPARE-GRAPH-TABLET",
        **case.get("metadata", {}),
    }
    return AgentPlanRequest.model_validate(
        {
            "requestId": _request_id(index),
            "sessionId": case.get("sessionId", "COMPARE-GRAPH-SESSION"),
            "patientId": case.get("patientId", "COMPARE-GRAPH-PATIENT"),
            "tabletId": case.get("tabletId", "COMPARE-GRAPH-TABLET"),
            "utterance": utterance,
            "contextWindowSize": case.get("contextWindowSize", 5),
            "channel": case.get("channel", "TEXT"),
            "metadata": metadata,
        }
    )


def _request_id(index: int) -> str:
    return f"COMPARE-GRAPH-REQ-{index:03d}"


def _context_responses_by_request_id(
    cases: list[dict[str, Any]],
    request_ids: dict[int, str],
) -> dict[str, dict[str, Any]]:
    responses: dict[str, dict[str, Any]] = {}
    for case in cases:
        request_id = request_ids[id(case)]
        if isinstance(case.get("contextToolResponse"), dict):
            responses[request_id] = case["contextToolResponse"]
        elif isinstance(case.get("mockContext"), dict):
            responses[request_id] = _mock_context_response(case["mockContext"], request_id, case)
    return responses


def _mock_context_response(
    mock_context: dict[str, Any],
    request_id: str,
    case: dict[str, Any],
) -> dict[str, Any]:
    return {
        "success": True,
        "data": {
            "requestId": request_id,
            "sessionId": case.get("sessionId", "COMPARE-GRAPH-SESSION"),
            "tabletId": case.get("tabletId", "COMPARE-GRAPH-TABLET"),
            "patientId": case.get("patientId", "COMPARE-GRAPH-PATIENT"),
            "recentContext": mock_context.get("recentContext", []),
            "conversationHistory": mock_context.get("conversationHistory", []),
            "activeMission": mock_context.get(
                "activeMission",
                {
                    "hasActiveMission": False,
                    "missionId": None,
                    "taskType": None,
                    "intent": None,
                    "missionStatus": None,
                    "requestedTarget": None,
                },
            ),
            "activeNurseCall": mock_context.get(
                "activeNurseCall",
                {
                    "hasActiveNurseCall": False,
                    "nurseCallId": None,
                    "nurseCallStatus": None,
                    "priority": None,
                },
            ),
            "tabletRuntime": mock_context.get(
                "tabletRuntime",
                {
                    "hasActiveSession": True,
                    "hasActiveMission": False,
                    "hasActiveNurseCall": False,
                    "robotId": "ROBOT-01",
                    "bedStationId": "BED-01",
                    "updatedAt": "2026-04-24T10:30:00+09:00",
                },
            ),
        },
        "error": None,
    }


def _data_for_assertions(data: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    loop_meta = {**data.get("loopMeta", {})}
    loop_meta["finalReasonDetail"] = _final_reason_detail(state)
    return {**data, "loopMeta": loop_meta}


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


if __name__ == "__main__":
    main()
