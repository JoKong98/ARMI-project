from __future__ import annotations

from app.schemas.api import AgentPlanResponse


def validate_response_schema(data: dict) -> AgentPlanResponse:
    return AgentPlanResponse.model_validate(data)

