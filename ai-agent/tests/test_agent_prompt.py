from pprint import pprint

from app.config import build_dependencies
from app.core.graph import compile_graph
from app.schemas.api import AgentPlanRequest
from app.services.agent_plan_service import run_agent_plan


def run_samples(samples: list[str]) -> None:
    deps = build_dependencies()
    graph = compile_graph(deps)

    for idx, utter in enumerate(samples, 1):
        req = AgentPlanRequest(
            request_id=f"REQ-{idx}",
            session_id="S-001",
            patient_id="P-001",
            utterance=utter,
            context_window_size=5,
            channel="VOICE",
        )
        res = run_agent_plan(req, graph, deps)

        data = getattr(res, "data", None)
        print(f"\n[USER] {utter}")
        if data is None:
            print("[ERROR] response data is missing")
            print("-" * 80)
            continue

        print("[INTENT]", data.intent)
        print("[TASK]", data.task_type)
        print("[RESP]", data.response_text)
        print("[ACTION_PLAN]", [item.model_dump() for item in data.action_plan])
        print(
            "[META] "
            f"request_id={data.request_id} "
            f"session_id={data.session_id} "
            f"intent_confidence={data.intent_confidence} "
            f"urgency={data.urgency}"
        )

        loop_meta = getattr(data, "loop_meta", None)
        search_plan = getattr(loop_meta, "search_plan", None) if loop_meta is not None else None
        search_attempt_count = len(getattr(loop_meta, "search_debug", []) or []) if loop_meta is not None else 0
        if loop_meta is not None:
            search_debug = getattr(loop_meta, "search_debug", []) or []
            if not isinstance(search_debug, list):
                search_debug = []
            search_attempt_count = getattr(
                loop_meta, "search_attempt_count", len(search_debug)
            )
        else:
            search_debug = []
        print(f"[SEARCH_ATTEMPT] {search_attempt_count}")

        if loop_meta is not None:
            loop_meta_raw = loop_meta.model_dump()
            print(
                "[LOOP_META_SUMMARY] "
                f"loop_count={loop_meta_raw.get('loop_count')} "
                f"used_tools={len(loop_meta_raw.get('used_tools', []))} "
                f"final_reason={loop_meta_raw.get('final_reason')} "
                f"fast_path={loop_meta_raw.get('fast_path_used')} "
                f"light_path={loop_meta_raw.get('light_path_used')} "
                f"search_plan_present={search_plan is not None} "
                f"debug_items={len(search_debug)}"
            )

        if isinstance(search_plan, dict):
            print("[SEARCH_PLAN]", search_plan)

        if not search_debug:
            print("[SEARCH_DEBUG] []")
        else:
            print("[SEARCH_DEBUG]")
            for item in search_debug:
                if not isinstance(item, dict):
                    print(f"  - invalid_search_debug_item={item!r}")
                    continue

                validation = item.get("validation", {}) or {}
                print(
                    f"  - attempt={item.get('attempt')} "
                    f"query={item.get('query')!r} "
                    f"search_ms={item.get('search_elapsed_ms')} "
                    f"validate_ms={item.get('validation_elapsed_ms')} "
                    f"results={item.get('result_count')} "
                    f"provider={item.get('provider')}"
                )
                print(
                    "    "
                    f"reason={validation.get('reason')} "
                    f"is_relevant={validation.get('is_relevant')} "
                    f"is_answerable={validation.get('is_answerable')} "
                    f"needs_context={validation.get('needs_context')} "
                    f"needs_clarification={validation.get('needs_clarification')}"
                )
                if item.get("search_summary"):
                    print(f"    summary={item.get('search_summary')}")
                if item.get("top_results"):
                    print("    top_results:")
                    for rank, result in enumerate(item.get("top_results", []), 1):
                        if not isinstance(result, dict):
                            continue
                        print(
                            f"      {rank}. title={result.get('title')} "
                            f"url={result.get('url')}"
                        )
                        snippet = result.get("snippet") or ""
                        if snippet:
                            print(f"         snippet={snippet}")

        print("[LOOP_META_RAW]")
        if loop_meta is None:
            print("None")
            print("-" * 80)
            continue
        pprint(loop_meta.model_dump())
        print("-" * 80)


if __name__ == "__main__":
    samples = [
        "T1이랑 DK 경기 결과 알려줘 어제 한 경기야",
        "기아 타이거즈랑 롯데 자이언츠랑 어제 한 경기 알려줘",
        "어제 롯데 자이언츠 경기 결과 알려줘",
    ]
    run_samples(samples)
