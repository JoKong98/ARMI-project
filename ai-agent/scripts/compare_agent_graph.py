from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from dataclasses import replace
from datetime import datetime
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
    provider = _client_provider(dependencies.reasoning_client)
    started_at = _now_iso()
    run_started = time.perf_counter()
    results: list[dict[str, Any]] = []
    total = len(selected_cases)

    _log(
        "[compare-agent-graph] "
        f"model={model_name} provider={provider} mode=full_graph cases={total}"
    )

    for index, case in enumerate(selected_cases, start=1):
        result = _run_case(
            graph=graph,
            case=case,
            index=index,
            total=total,
            request_id=request_ids[id(case)],
            provider=provider,
            model_name=model_name,
            debug_final_answer=args.debug_final_answer,
        )
        results.append(result)
        _log_case_result(index, total, result)

    finished_at = _now_iso()
    elapsed_ms = int((time.perf_counter() - run_started) * 1000)
    summary = _summary(
        results,
        model_name=model_name,
        provider=provider,
        mode="full_graph",
        started_at=started_at,
        finished_at=finished_at,
        elapsed_ms=elapsed_ms,
    )
    report = {"summary": summary, "results": results}
    output_path = _write_report(
        report,
        output_dir=Path(args.output_dir),
        output_format=args.output_format,
    )

    if args.jsonl:
        for result in results:
            print(json.dumps(result, ensure_ascii=False))

    _log(
        "[compare-agent-graph] DONE "
        f"total={summary['total']} passed={summary['passed']} "
        f"failed={summary['failed']} unscored={summary['unscored']} "
        f"elapsedMs={summary['elapsedMs']}"
    )
    _log(f"[compare-agent-graph] saved: {output_path.as_posix()}")


def _run_case(
    *,
    graph: Any,
    case: dict[str, Any],
    index: int,
    total: int,
    request_id: str,
    provider: str | None,
    model_name: str | None,
    debug_final_answer: bool,
) -> dict[str, Any]:
    utterance = str(case["utterance"])
    _log(f"[{index:03d}/{total:03d}] START utterance={json.dumps(utterance, ensure_ascii=False)}")
    started = time.perf_counter()
    try:
        state = graph.invoke(initial_agent_state(_request(utterance, index, case)))
        response = response_from_state(state).model_dump(mode="json", by_alias=True)
        data = _data_for_assertions(response["data"], state)
        assessment = evaluate_expected(data, case.get("expected"))
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return _result_from_data(
            provider=provider,
            model_name=model_name,
            request_id=request_id,
            utterance=utterance,
            data=data,
            state=state,
            elapsed_ms=elapsed_ms,
            assessment=assessment,
            debug_final_answer=debug_final_answer,
        )
    except Exception as exc:
        assessment = evaluate_expected({}, case.get("expected"))
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return {
            "provider": provider,
            "model": model_name,
            "mode": "full_graph",
            "requestId": request_id,
            "utterance": utterance,
            "elapsedMs": elapsed_ms,
            "agentState": None,
            "taskType": None,
            "intent": None,
            "responseText": "",
            "actionPlan": [],
            "payload": {},
            "loopMeta": {},
            "debug": {},
            "passed": False if assessment["scored"] else None,
            "scored": assessment["scored"],
            "reason": str(exc),
            "failures": [str(exc)],
            "error": str(exc),
        }


def _result_from_data(
    *,
    provider: str | None,
    model_name: str | None,
    request_id: str,
    utterance: str,
    data: dict[str, Any],
    state: dict[str, Any],
    elapsed_ms: int,
    assessment: dict[str, Any],
    debug_final_answer: bool,
) -> dict[str, Any]:
    loop_meta = _loop_meta_for_output(data)
    debug = _final_answer_debug(state) if debug_final_answer else {}
    return {
        "provider": provider,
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
        "loopMeta": loop_meta,
        "debug": debug,
        "elapsedMs": elapsed_ms,
        **assessment,
    }


def _loop_meta_for_output(data: dict[str, Any]) -> dict[str, Any]:
    loop_meta = data.get("loopMeta", {})
    latency = loop_meta.get("latency", {}) if isinstance(loop_meta, dict) else {}
    return {
        "loopCount": loop_meta.get("loopCount"),
        "usedTools": loop_meta.get("usedTools", []),
        "finalReason": loop_meta.get("finalReason"),
        "finalReasonDetail": loop_meta.get("finalReasonDetail"),
        "elapsedMs": loop_meta.get("elapsedMs"),
        "loopTrace": loop_meta.get("loopTrace", []),
        "targetObjectValidation": loop_meta.get("targetObjectValidation"),
        "policyDecision": loop_meta.get("policyDecision"),
        "llmCallCount": loop_meta.get("llmCallCount"),
        "runtimeToolCallCount": loop_meta.get("runtimeToolCallCount"),
        "responseGenerationMode": loop_meta.get("responseGenerationMode"),
        "responseModelUsed": loop_meta.get("responseModelUsed"),
        "responseModelElapsedMs": loop_meta.get("responseModelElapsedMs"),
        "responseTimeoutFallbackUsed": loop_meta.get("responseTimeoutFallbackUsed"),
        "responseFallbackReason": loop_meta.get("responseFallbackReason"),
        "latency": {
            "finalAnswerLlmMs": latency.get("finalAnswerLlmMs"),
            "responseModelElapsedMs": latency.get("responseModelElapsedMs"),
            "totalElapsedMs": latency.get("totalElapsedMs"),
        },
    }


def _final_answer_debug(state: dict[str, Any]) -> dict[str, Any]:
    final_answer_input = state.get("final_answer_input")
    return {
        "finalAnswerInput": final_answer_input if isinstance(final_answer_input, dict) else None,
        "finalAnswerPrompt": state.get("final_answer_prompt"),
        "finalAnswerRawOutput": state.get("final_answer_raw_output"),
        "postProcessedResponseText": state.get("post_processed_response_text"),
        "responseGenerationMode": state.get("response_generation_mode"),
        "responseModelUsed": state.get("response_model_used"),
        "responseTimeoutFallbackUsed": state.get("response_timeout_fallback_used"),
        "responseFallbackReason": state.get("response_fallback_reason"),
    }


def _log_case_result(index: int, total: int, result: dict[str, Any]) -> None:
    prefix = f"[{index:03d}/{total:03d}]"
    loop_meta = result.get("loopMeta", {})
    loop_trace = loop_meta.get("loopTrace", [])
    if loop_trace:
        _log(f"{prefix} trace: {' -> '.join(str(item) for item in loop_trace)}")

    _log(
        f"{prefix} router result: taskType={result.get('taskType')} "
        f"intent={result.get('intent')}"
    )

    used_tools = ",".join(loop_meta.get("usedTools", []) or []) or "-"
    policy_decision = loop_meta.get("policyDecision") or "-"
    target_validation = loop_meta.get("targetObjectValidation") or "-"
    _log(
        f"{prefix} meta: usedTools={used_tools} "
        f"policyDecision={policy_decision} targetValidation={target_validation}"
    )

    action_types = _action_types(result.get("actionPlan"))
    if action_types:
        _log(f"{prefix} payload_build: actions={','.join(action_types)}")

    if "final_answer" in loop_trace:
        latency = loop_meta.get("latency", {})
        _log(
            f"{prefix} final_answer: mode={loop_meta.get('responseGenerationMode')} "
            f"model={loop_meta.get('responseModelUsed')} "
            f"elapsedMs={latency.get('finalAnswerLlmMs')} "
            f"fallbackUsed={loop_meta.get('responseTimeoutFallbackUsed')} "
            f"fallbackReason={loop_meta.get('responseFallbackReason')}"
        )
    elif result.get("agentState") == "POLICY_BLOCKED":
        _log(f"{prefix} finalization: POLICY_BLOCKED short-circuit")

    response = json.dumps(str(result.get("responseText") or ""), ensure_ascii=False)
    passed = result.get("passed")
    status = "UNSCORED" if passed is None else ("PASS" if passed else "FAIL")
    _log(
        f"{prefix} DONE status={status} passed={passed} "
        f"elapsedMs={result.get('elapsedMs')} response={response}"
    )
    failures = result.get("failures") or []
    for failure in failures:
        _log(f"{prefix} FAIL {failure}")


def _action_types(action_plan: Any) -> list[str]:
    if not isinstance(action_plan, list):
        return []
    action_types: list[str] = []
    for item in action_plan:
        if not isinstance(item, dict):
            continue
        action_type = item.get("actionType") or item.get("action_type")
        if action_type:
            action_types.append(str(action_type))
    return action_types


def _write_report(
    report: dict[str, Any],
    *,
    output_dir: Path,
    output_format: str,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = _next_output_path(output_dir, output_format)
    if output_format == "txt":
        output_path.write_text(_format_txt_report(report), encoding="utf-8")
    else:
        output_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return output_path


def _next_output_path(output_dir: Path, output_format: str) -> Path:
    index = 1
    while True:
        candidate = output_dir / f"output_{index}.{output_format}"
        if not candidate.exists():
            return candidate
        index += 1


def _format_txt_report(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "compare-agent-graph",
        json.dumps(summary, ensure_ascii=False, indent=2),
        "",
        "results",
    ]
    for result in report["results"]:
        lines.extend(
            [
                "",
                f"[{result.get('requestId')}] {result.get('utterance')}",
                f"passed={result.get('passed')} state={result.get('agentState')} "
                f"taskType={result.get('taskType')} intent={result.get('intent')}",
                f"response={result.get('responseText')}",
                "loopMeta="
                + json.dumps(result.get("loopMeta", {}), ensure_ascii=False, indent=2),
            ]
        )
        if result.get("debug"):
            lines.append(
                "debug=" + json.dumps(result.get("debug", {}), ensure_ascii=False, indent=2)
            )
    return "\n".join(lines) + "\n"


def _summary(
    results: list[dict[str, Any]],
    *,
    model_name: str | None,
    provider: str | None,
    mode: str,
    started_at: str,
    finished_at: str,
    elapsed_ms: int,
) -> dict[str, Any]:
    passed = sum(1 for result in results if result.get("passed") is True)
    failed = sum(1 for result in results if result.get("passed") is False)
    unscored = sum(1 for result in results if result.get("passed") is None)
    return {
        "total": len(results),
        "passed": passed,
        "failed": failed,
        "unscored": unscored,
        "model": model_name,
        "provider": provider,
        "mode": mode,
        "startedAt": started_at,
        "finishedAt": finished_at,
        "elapsedMs": elapsed_ms,
    }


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
        description="Run utterances through the full Agent graph and save analysis output.",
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
    parser.add_argument(
        "--output-dir",
        default="outputs",
        help="Directory for output_n files. Defaults to outputs.",
    )
    parser.add_argument(
        "--output-format",
        choices=("json", "txt"),
        default="json",
        help="Saved report format. Defaults to json.",
    )
    parser.add_argument(
        "--debug-final-answer",
        action="store_true",
        help="Include final_answer input, prompt, raw output, and post-processed text.",
    )
    parser.add_argument(
        "--jsonl",
        action="store_true",
        help="Also print each result as JSONL after the monitoring logs.",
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


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat()


def _log(message: str) -> None:
    print(message, flush=True)


if __name__ == "__main__":
    main()
