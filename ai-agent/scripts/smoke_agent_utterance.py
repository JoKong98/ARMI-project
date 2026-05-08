from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run an end-to-end Agent utterance smoke test through the Agent graph."
    )
    parser.add_argument("--utterance", default="오늘 서울 날씨 알려줘")
    parser.add_argument("--llm-provider", help="Override LLM_PROVIDER, e.g. mock or ollama_qwen")
    parser.add_argument("--web-search-provider", help="Override WEB_SEARCH_PROVIDER, e.g. tavily")
    parser.add_argument("--ollama-base-url", help="Override OLLAMA_BASE_URL")
    parser.add_argument("--ollama-model", help="Override OLLAMA_MODEL")
    polish_group = parser.add_mutually_exclusive_group()
    polish_group.add_argument(
        "--polish",
        action="store_true",
        help="Set INFO_ANSWER_POLISH_ENABLED=true to run the final answer LLM polish step.",
    )
    polish_group.add_argument(
        "--no-polish",
        action="store_true",
        help="Set INFO_ANSWER_POLISH_ENABLED=false for faster search-only answer generation.",
    )
    parser.add_argument("--full", action="store_true", help="Print the full Agent response JSON.")
    args = parser.parse_args()

    _set_if_present("LLM_PROVIDER", args.llm_provider)
    _set_if_present("WEB_SEARCH_PROVIDER", args.web_search_provider)
    _set_if_present("OLLAMA_BASE_URL", args.ollama_base_url)
    _set_if_present("OLLAMA_MODEL", args.ollama_model)
    if args.web_search_provider and args.web_search_provider.lower() != "mock":
        os.environ["USE_MOCK_CLIENTS"] = "false"
    if args.polish:
        os.environ["INFO_ANSWER_POLISH_ENABLED"] = "true"
    elif args.no_polish:
        os.environ["INFO_ANSWER_POLISH_ENABLED"] = "false"

    from app.config import Settings, build_dependencies
    from app.core.graph import compile_graph
    from app.core.state import initial_agent_state
    from app.schemas.api import AgentPlanRequest, response_from_state

    dependencies = build_dependencies(Settings())
    _fail_if_real_web_search_fell_back_to_mock(args.web_search_provider, dependencies)
    graph = compile_graph(dependencies)
    request = AgentPlanRequest.model_validate(
        {
            "requestId": "SMOKE-INFO-001",
            "sessionId": "SMOKE-INFO-SESSION",
            "patientId": "PATIENT-001",
            "utterance": args.utterance,
            "contextWindowSize": 5,
            "channel": "VOICE",
            "metadata": {
                "timestamp": "2026-05-06T10:00:00+09:00",
                "roomId": "ROOM-501",
                "bedId": "BED-01",
                "deviceId": "DEVICE-001",
            },
        }
    )

    final_state = graph.invoke(initial_agent_state(request))
    response = response_from_state(final_state).model_dump(mode="json", by_alias=True)
    search_result = final_state.get("search_results")
    data = response["data"]
    summary: dict[str, Any] = {
        "success": response["success"],
        "agentState": data["agentState"],
        "taskType": data["taskType"],
        "intent": data["intent"],
        "usedTools": data["loopMeta"]["usedTools"],
        "llmProvider": dependencies.settings.llm_provider,
        "llmClient": type(dependencies.llm_client).__name__,
        "webSearchClient": type(dependencies.web_search_client).__name__,
        "infoAnswerPolishEnabled": dependencies.settings.info_answer_polish_enabled,
        "responseGenerationMode": data["loopMeta"].get("responseGenerationMode"),
        "responseModelUsed": data["loopMeta"].get("responseModelUsed"),
        "responseTimeoutFallbackUsed": data["loopMeta"].get("responseTimeoutFallbackUsed"),
        "responseFallbackReason": data["loopMeta"].get("responseFallbackReason"),
        "responseModelElapsedMs": data["loopMeta"].get("responseModelElapsedMs"),
        "progressState": data["loopMeta"].get("progressState"),
        "interimResponseText": data["loopMeta"].get("interimResponseText"),
        "searchPlan": data["loopMeta"].get("searchPlan"),
        "searchQueriesTried": data["loopMeta"].get("searchQueriesTried"),
        "latency": data["loopMeta"].get("latency"),
        "responseText": data["responseText"],
        "search": _search_summary(search_result),
        "error": response.get("error") or data.get("error"),
    }
    print(json.dumps(response if args.full else summary, ensure_ascii=False, indent=2))


def _set_if_present(name: str, value: str | None) -> None:
    if value:
        os.environ[name] = value


def _fail_if_real_web_search_fell_back_to_mock(
    requested_provider: str | None,
    dependencies: Any,
) -> None:
    if not requested_provider or requested_provider.lower() in {"mock", "auto"}:
        return
    client_name = type(dependencies.web_search_client).__name__
    if client_name != "MockWebSearchClient":
        return
    raise SystemExit(
        "WEB_SEARCH_PROVIDER was set to a real provider, but MockWebSearchClient was selected. "
        "Check USE_MOCK_CLIENTS=false and TAVILY_API_KEY."
    )


def _search_summary(search_result: Any) -> dict[str, Any] | None:
    if not isinstance(search_result, dict):
        return None
    results = search_result.get("results") if isinstance(search_result.get("results"), list) else []
    return {
        "success": search_result.get("success"),
        "provider": search_result.get("provider"),
        "query": search_result.get("query"),
        "resultCount": len(results),
        "firstTitle": (results[0] or {}).get("title") if results else None,
        "cached": search_result.get("cached"),
        "error": search_result.get("error"),
    }


if __name__ == "__main__":
    main()
