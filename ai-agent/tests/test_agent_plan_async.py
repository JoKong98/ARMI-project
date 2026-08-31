from __future__ import annotations

import asyncio
import threading

from app.services import agent_plan_service


def test_run_agent_plan_async_offloads_sync_graph_work(
    monkeypatch,
) -> None:
    caller_thread_id = threading.get_ident()
    worker_thread_id: int | None = None
    expected_response = object()

    def fake_run_agent_plan(request_body, graph, dependencies):
        nonlocal worker_thread_id
        worker_thread_id = threading.get_ident()
        assert request_body == "request"
        assert graph == "graph"
        assert dependencies == "dependencies"
        return expected_response

    monkeypatch.setattr(agent_plan_service, "run_agent_plan", fake_run_agent_plan)

    response = asyncio.run(
        agent_plan_service.run_agent_plan_async(
            "request",
            "graph",
            "dependencies",
        )
    )

    assert response is expected_response
    assert worker_thread_id is not None
    assert worker_thread_id != caller_thread_id
