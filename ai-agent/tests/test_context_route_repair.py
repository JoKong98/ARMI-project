from __future__ import annotations

from app.config import Settings, build_dependencies
from app.core.nodes import GraphNodes
from app.schemas.enums import AgentStateStatus, Intent, TaskType


def test_reference_resolution_repairs_search_follow_up_from_context() -> None:
    nodes = GraphNodes(build_dependencies(Settings(llm_provider="mock")))
    state = {
        "request_id": 388,
        "trace_id": "request-388",
        "session_id": 3,
        "tablet_id": "TAB-001",
        "patient_id": 1,
        "utterance": "아니 네가 찾아 달라고",
        "normalized_text": "아니 네가 찾아 달라고",
        "intent": Intent.DELIVER_OBJECT.value,
        "task_type": TaskType.ROBOT_ACTION.value,
        "intent_confidence": 0.7,
        "entities": {},
        "recent_context": [
            {"role": "user", "text": "5월 17일 기준으로 삼성과 기아의 경기가 있었는데 어떤 선수가 제일 잘 했어"},
            {"role": "assistant", "text": "검색 서비스 연결에 문제가 있어서 지금은 정보를 확인하지 못했어요."},
            {"role": "user", "text": "그게 무슨 말이야 다시 찾아 봐"},
        ],
        "loop_trace": ["state_init", "router", "get_recent_context"],
        "latency": {},
        "used_tools": ["GET_RECENT_CONTEXT"],
        "tool_plan": ["GET_RECENT_CONTEXT"],
    }

    update = nodes.reference_resolution(state)

    assert update.get("agent_state", AgentStateStatus.SUCCESS.value) == AgentStateStatus.SUCCESS.value
    assert update["task_type"] == TaskType.INFO_REQUEST.value
    assert update["intent"] == Intent.INFO_REQUEST.value
    assert update["route_override_reason"] == "context:info_search_follow_up"
    assert update["reference_resolution_mode"] == "CONTEXT_ROUTE_REPAIR"


def test_month_day_query_gets_nearest_absolute_date_hint() -> None:
    nodes = GraphNodes(build_dependencies(Settings(llm_provider="mock")))
    state = {
        "metadata": {"requestedAt": "2026-05-18T11:00:00+09:00"},
        "utterance": "5월 17일 기준으로 삼성과 기아 경기가 있었어",
    }

    query = nodes._query_with_absolute_date_context(
        state,
        "5월 17일 삼성 KIA 경기 결과",
        reference_text=state["utterance"],
    )

    assert "2026-05-17" in query


def test_router_timeout_can_be_configured_separately(monkeypatch) -> None:
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "20")
    monkeypatch.delenv("ROUTER_LLM_TIMEOUT_SECONDS", raising=False)
    assert Settings().router_llm_timeout_seconds == 20

    monkeypatch.setenv("ROUTER_LLM_TIMEOUT_SECONDS", "30")
    assert Settings().router_llm_timeout_seconds == 30
