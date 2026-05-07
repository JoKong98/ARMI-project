from __future__ import annotations

from typing import Any

from app.config import AgentDependencies
from app.core.state import initial_agent_state
from app.schemas.api import AgentPlanRequest, AgentPlanResponse, response_from_state


def run_agent_plan(
    request_body: AgentPlanRequest,
    graph: Any,
    dependencies: AgentDependencies | None = None,
) -> AgentPlanResponse:
    request_with_context = _request_with_session_context(request_body, dependencies)
    initial_state = initial_agent_state(request_with_context)
    result_state = graph.invoke(initial_state)
    response = response_from_state(result_state)
    _record_session_turn(request_with_context, response, dependencies)
    return response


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
