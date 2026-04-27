from __future__ import annotations

from fastapi import APIRouter, Request

from app.core.state import initial_agent_state
from app.schemas.api import AgentPlanRequest, AgentPlanResponse, response_from_state

router = APIRouter()


@router.post(
    "/agent/plan",
    response_model=AgentPlanResponse,
    response_model_by_alias=True,
)
async def plan_agent(request_body: AgentPlanRequest, request: Request) -> AgentPlanResponse:
    graph = request.app.state.agent_graph
    initial_state = initial_agent_state(request_body)
    result_state = await graph.ainvoke(initial_state)
    return response_from_state(result_state)

