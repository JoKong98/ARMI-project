from __future__ import annotations

import asyncio
import time
from typing import Any

from app.config import AgentDependencies
from app.core.state import initial_agent_state
from app.monitoring.loop_logger import log_api_plan_event, log_plan_event
from app.schemas.api import AgentPlanRequest, AgentPlanResponse, response_from_state


def run_agent_plan(
    request_body: AgentPlanRequest,
    graph: Any,
    dependencies: AgentDependencies | None = None,
) -> AgentPlanResponse:
    request_with_context = _request_with_session_context(request_body, dependencies)
    initial_state = initial_agent_state(request_with_context)
    started_at = time.perf_counter()
    log_plan_event("start", request_with_context, state=initial_state)
    log_api_plan_event("start", request_with_context, state=initial_state, elapsed_ms=0, success=True)
    try:
        result_state = graph.invoke(initial_state)
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - started_at) * 1000)
        log_plan_event(
            "error",
            request_with_context,
            state=initial_state,
            elapsed_ms=elapsed_ms,
            success=False,
            error=exc,
        )
        log_api_plan_event(
            "error",
            request_with_context,
            state=initial_state,
            elapsed_ms=elapsed_ms,
            success=False,
            error=exc,
        )
        raise
    else:
        elapsed_ms = int((time.perf_counter() - started_at) * 1000)
        log_plan_event(
            "end",
            request_with_context,
            state=result_state,
            elapsed_ms=elapsed_ms,
            success=True,
        )
        log_api_plan_event(
            "end",
            request_with_context,
            state=result_state,
            elapsed_ms=elapsed_ms,
            success=True,
        )
    response = response_from_state(result_state)
    _record_session_turn(request_with_context, response, dependencies)
    return response


async def run_agent_plan_async(
    request_body: AgentPlanRequest,
    graph: Any,
    dependencies: AgentDependencies | None = None,
) -> AgentPlanResponse:
    """Run the synchronous LangGraph pipeline without blocking FastAPI's event loop."""
    return await asyncio.to_thread(
        run_agent_plan,
        request_body,
        graph,
        dependencies,
    )


def _request_with_session_context(
    request_body: AgentPlanRequest,
    dependencies: AgentDependencies | None,
) -> AgentPlanRequest:
    settings = getattr(dependencies, "settings", None)
    store = getattr(dependencies, "conversation_store", None)
    if (
        store is None
        or settings is None
        or not getattr(settings, "agent_session_memory_enabled", False)
    ):
        return request_body

    history = store.merge(
        request_body.session_id,
        request_body.conversation_history,
        limit=request_body.context_window_size,
    )
    if history == request_body.conversation_history:
        return request_body
    return request_body.model_copy(update={"conversation_history": history})


def _record_session_turn(
    request_body: AgentPlanRequest,
    response: AgentPlanResponse,
    dependencies: AgentDependencies | None,
) -> None:
    settings = getattr(dependencies, "settings", None)
    store = getattr(dependencies, "conversation_store", None)
    if (
        store is None
        or settings is None
        or not getattr(settings, "agent_session_memory_enabled", False)
    ):
        return

    store.append_turn(
        request_body.session_id,
        user_text=request_body.utterance,
        assistant_text=response.data.response_text,
    )
