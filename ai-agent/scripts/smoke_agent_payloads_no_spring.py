from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

DEFAULT_UTTERANCES = [
    "\uc548\ub155\ud558\uc138\uc694",
    "\uac04\ud638\uc0ac \ubd88\ub7ec\uc918",
    "\uc624\ub978\ucabd \ud314\uc774 \uacc4\uc18d \uc800\ub9ac\ub2e4\uace0 \uc758\ub8cc\uc9c4\uc5d0\uac8c \uc804\ub2ec\ud574\uc918",
    "\ud734\ub300\ud3f0 \uac00\uc838\ub2e4\uc918",
]


def main() -> None:
    _configure_stdout()
    parser = argparse.ArgumentParser(
        description=(
            "Run Agent graph payload smoke tests with real LLM clients and mocked Spring tools."
        )
    )
    parser.add_argument(
        "--utterance",
        action="append",
        help="Utterance to run. Repeat this option to run multiple cases.",
    )
    parser.add_argument("--llm-provider", help="Override LLM_PROVIDER, e.g. ollama_qwen.")
    parser.add_argument("--ollama-base-url", help="Override OLLAMA_BASE_URL.")
    parser.add_argument("--ollama-model", help="Override OLLAMA_MODEL.")
    parser.add_argument("--timeout", type=float, default=8.0, help="LLM timeout seconds.")
    parser.add_argument("--full", action="store_true", help="Print full Agent responses.")
    args = parser.parse_args()

    _force_no_spring_real_llm_env(args)

    from app.config import Settings, build_dependencies
    from app.core.graph import compile_graph
    from app.schemas.api import AgentPlanRequest
    from app.services.agent_plan_service import run_agent_plan

    settings = Settings(llm_timeout_seconds=args.timeout)
    dependencies = build_dependencies(settings)
    graph = compile_graph(dependencies, checkpointer=None)

    responses = []
    for index, utterance in enumerate(args.utterance or DEFAULT_UTTERANCES, start=1):
        request = AgentPlanRequest.model_validate(_request_body(index, utterance))
        response = run_agent_plan(request, graph, dependencies).model_dump(
            mode="json",
            by_alias=True,
        )
        responses.append(response if args.full else _summary(response, dependencies, utterance))

    print(json.dumps(responses, ensure_ascii=False, indent=2))


def _force_no_spring_real_llm_env(args: argparse.Namespace) -> None:
    # Mock only Spring-side tools: context/object-policy clients. LLM still follows LLM_PROVIDER.
    os.environ["USE_MOCK_CLIENTS"] = "true"
    os.environ["WEB_SEARCH_PROVIDER"] = "mock"
    os.environ["AGENT_SESSION_MEMORY_ENABLED"] = "false"
    os.environ["AGENT_GRAPH_CHECKPOINTER_ENABLED"] = "false"

    if args.llm_provider:
        os.environ["LLM_PROVIDER"] = args.llm_provider
    if args.ollama_base_url:
        os.environ["OLLAMA_BASE_URL"] = args.ollama_base_url
    if args.ollama_model:
        os.environ["OLLAMA_MODEL"] = args.ollama_model


def _request_body(index: int, utterance: str) -> dict[str, Any]:
    now = datetime.now(timezone(timedelta(hours=9))).replace(microsecond=0).isoformat()
    return {
        "requestId": f"LOCAL-REAL-LLM-{index:03d}",
        "sessionId": "SESSION-LOCAL-REAL-LLM",
        "patientId": "PATIENT-001",
        "utterance": utterance,
        "contextWindowSize": 5,
        "channel": "VOICE",
        "metadata": {
            "timestamp": now,
            "roomId": "ROOM-501",
            "bedId": "BED-01",
            "deviceId": "DEVICE-001",
        },
    }


def _summary(response: dict[str, Any], dependencies: Any, utterance: str) -> dict[str, Any]:
    data = response["data"]
    payload = data["payload"]
    loop_meta = data["loopMeta"]
    return {
        "utterance": utterance,
        "success": response["success"],
        "agentState": data["agentState"],
        "taskType": data["taskType"],
        "intent": data["intent"],
        "intentConfidence": data["intentConfidence"],
        "actionTypes": [item["actionType"] for item in data["actionPlan"]],
        "payloadPresence": {key: value is not None for key, value in payload.items()},
        "keyPayload": {
            "robotTaskPayload": payload.get("robotTaskPayload"),
            "staffPayload": payload.get("staffPayload"),
            "nurseCallPayload": payload.get("nurseCallPayload"),
            "systemControlPayload": payload.get("systemControlPayload"),
        },
        "responseText": data["responseText"],
        "usedTools": loop_meta["usedTools"],
        "llmTrace": [
            {
                "node": item.get("node"),
                "model": item.get("model"),
                "provider": item.get("provider"),
                "success": item.get("success"),
                "errorType": item.get("errorType"),
                "elapsedMs": item.get("elapsedMs"),
            }
            for item in loop_meta.get("llmTrace", [])
        ],
        "llmProvider": dependencies.settings.llm_provider,
        "llmClient": type(dependencies.llm_client).__name__,
        "springTools": "mock",
        "error": data.get("error") or response.get("error"),
    }


def _configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


if __name__ == "__main__":
    main()
