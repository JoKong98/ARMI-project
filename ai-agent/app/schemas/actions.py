from __future__ import annotations

from pydantic import Field

from app.schemas.base import CamelModel
from app.schemas.enums import ActionCategory, ActionType, ExecutionMode, PayloadRef


class RetryPolicy(CamelModel):
    retryable: bool
    max_retry: int = Field(ge=0)


class ActionPlanItem(CamelModel):
    action_id: str
    action_type: ActionType
    action_category: ActionCategory
    execution_mode: ExecutionMode
    payload_ref: PayloadRef
    required: bool
    timeout_ms: int = Field(ge=0)
    retry_policy: RetryPolicy
    idempotency_key: str
    audit_log_required: bool
