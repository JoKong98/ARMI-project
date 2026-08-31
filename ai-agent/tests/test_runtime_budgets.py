from __future__ import annotations

import time
from typing import Any

import pytest

from app.clients.context_client import MockContextClient
from app.clients.object_policy_client import MockObjectPolicyClient
from app.clients.web_search_client import MockWebSearchClient
from app.config import AgentDependencies, Settings
from app.core.nodes import GraphNodes
from app.core.runtime_budget import AgentDeadlineExceeded, LLMCallBudgetExceeded, RuntimeBudget


class CountingLLM:
    provider = "test"
    model = "test-model"

    def __init__(self) -> None:
        self.calls = 0

    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        del messages, schema_name
        self.calls += 1
        return {"ok": True}

    async def complete_text(self, messages: list[dict[str, str]]) -> str:
        del messages
        self.calls += 1
        return "ok"

    async def analyze(self, state: dict[str, Any]) -> dict[str, Any]:
        del state
        self.calls += 1
        return {"ok": True}


def _nodes(settings: Settings, llm: CountingLLM | None = None) -> tuple[GraphNodes, CountingLLM]:
    client = llm or CountingLLM()
    dependencies = AgentDependencies(
        settings=settings,
        llm_client=client,
        reasoning_client=client,
        response_client=client,
        info_answer_client=client,
        reference_resolution_client=client,
        context_client=MockContextClient(),
        object_policy_client=MockObjectPolicyClient(),
        web_search_client=MockWebSearchClient(),
    )
    return GraphNodes(dependencies), client


def test_default_runtime_budgets_match_service_targets() -> None:
    settings = Settings(llm_provider="mock")

    assert settings.agent_total_timeout_seconds == 10.0
    assert settings.max_llm_call_count == 3
    assert settings.web_search_timeout_seconds == 4.0
    assert settings.info_model_timeout_seconds == 2.0


def test_llm_call_is_rejected_before_exceeding_budget() -> None:
    nodes, client = _nodes(Settings(llm_provider="mock", max_llm_call_count=3))
    state = {
        "llm_call_count": 3,
        "loop_count": 0,
        "_started_monotonic": time.perf_counter(),
    }

    result, trace, error = nodes._call_llm_json_with_trace(
        state,
        node_name="router",
        schema_name="router",
        client=client,
        messages=[{"role": "user", "content": "test"}],
    )

    assert result is None
    assert isinstance(error, LLMCallBudgetExceeded)
    assert trace["success"] is False
    assert client.calls == 0
    assert nodes._llm_count_update(state)["llm_call_count"] == 3


def test_external_call_timeout_is_capped_by_request_deadline() -> None:
    nodes, _ = _nodes(
        Settings(
            llm_provider="mock",
            agent_total_timeout_seconds=10.0,
        )
    )
    state = {"_started_monotonic": time.perf_counter() - 9.5}

    effective_timeout = nodes._effective_timeout_seconds(state, 4.0)

    assert 0 < effective_timeout <= 0.6


def test_expired_request_rejects_new_external_call() -> None:
    nodes, _ = _nodes(
        Settings(
            llm_provider="mock",
            agent_total_timeout_seconds=10.0,
        )
    )
    state = {"_started_monotonic": time.perf_counter() - 10.1}

    with pytest.raises(AgentDeadlineExceeded):
        nodes._effective_timeout_seconds(state, 2.0)


def test_runtime_budget_snapshot_reports_remaining_request_time() -> None:
    budget = RuntimeBudget(total_timeout_seconds=10.0, max_llm_calls=3)
    state = {"_started_monotonic": time.perf_counter() - 2.0}

    snapshot = budget.snapshot(
        state,
        web_search_timeout_seconds=4.0,
        validation_timeout_seconds=2.0,
    )

    assert 7900 <= snapshot["agent_remaining_ms"] <= 8100
    assert snapshot["web_search_timeout_seconds"] == 4.0
    assert snapshot["validation_timeout_seconds"] == 2.0
