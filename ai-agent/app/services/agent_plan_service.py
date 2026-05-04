from __future__ import annotations

from typing import Any

from app.core.state import initial_agent_state
from app.schemas.api import AgentPlanRequest, AgentPlanResponse, response_from_state


def run_agent_plan(request_body: AgentPlanRequest, graph: Any) -> AgentPlanResponse:
    initial_state = initial_agent_state(request_body)
    result_state = graph.invoke(initial_state)
    return response_from_state(result_state)
