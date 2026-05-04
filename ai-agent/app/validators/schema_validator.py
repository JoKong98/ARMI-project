from __future__ import annotations

from typing import Any

from app.schemas.api import AgentPlanResponse
from app.schemas.payloads import PayloadEnvelope


def validate_response_schema(data: dict[str, Any]) -> AgentPlanResponse:
    return AgentPlanResponse.model_validate(data)


def validate_payload_schema(payload: dict[str, Any]) -> PayloadEnvelope:
    return PayloadEnvelope.model_validate(payload)
