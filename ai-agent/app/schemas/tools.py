from __future__ import annotations

from typing import Any

from pydantic import Field

from app.schemas.base import CamelModel
from app.schemas.enums import MessageRole, ObjectPolicyDecision


class ToolError(CamelModel):
    code: str
    message: str


class ContextToolRequest(CamelModel):
    request_id: str
    session_id: str
    patient_id: str
    context_window_size: int


class ContextMessage(CamelModel):
    role: MessageRole
    text: str
    timestamp: str


class ContextToolResponse(CamelModel):
    success: bool
    recent_context: list[ContextMessage] = Field(default_factory=list)
    error: ToolError | None = None


class ObjectPolicyToolRequest(CamelModel):
    request_id: str
    session_id: str
    patient_id: str
    candidate_object: str
    metadata: dict[str, Any]


class AllowedObject(CamelModel):
    object_id: str
    display_name: str
    aliases: list[str] = Field(default_factory=list)
    category: str
    max_weight_gram: int | None = None
    handover_allowed: bool


class DangerousObject(CamelModel):
    object_id: str
    display_name: str
    aliases: list[str] = Field(default_factory=list)
    category: str
    block_reason: str


class MatchedObject(CamelModel):
    object_id: str
    display_name: str
    matched_alias: str
    policy: ObjectPolicyDecision


class ObjectPolicyToolResponse(CamelModel):
    success: bool
    policy_version: str | None = None
    allowed_objects: list[AllowedObject] = Field(default_factory=list)
    dangerous_objects: list[DangerousObject] = Field(default_factory=list)
    matched_object: MatchedObject | None = None
    error: ToolError | None = None
