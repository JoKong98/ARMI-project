from __future__ import annotations

from pydantic import Field

from app.schemas.base import CamelModel
from app.schemas.enums import ActionCategory, ActionType, ExecutionMode, PayloadRef


class RetryPolicy(CamelModel):
    retryable: bool
    max_retry: int = Field(ge=0)


class ActionPlanItem(CamelModel):
    action_type: ActionType
    action_category: ActionCategory
    execution_mode: ExecutionMode
    payload_ref: PayloadRef
    timeout_ms: int | None = Field(default=None, ge=0)
    retry_policy: RetryPolicy | None = None
