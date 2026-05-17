from __future__ import annotations

from typing import Any

from pydantic import Field

from app.schemas.base import CamelModel


class RouterInput(CamelModel):
    utterance: str
    normalized_text: str
    input_type: str
    quick_action_code: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    context_summary: str | None = None
    allowed_task_types: list[str]
    allowed_intents: list[str]
    allowed_tools: list[str]
    allowed_actions: list[str]
    service_constraints: list[str]


class ReferenceResolutionInput(CamelModel):
    utterance: str
    recent_context: list[dict[str, Any]] = Field(default_factory=list)
    active_mission_summary: dict[str, Any] | None = None
    active_nurse_call_summary: dict[str, Any] | None = None


class ReflectionInput(CamelModel):
    problem_definition: str
    task_type: str
    intent: str
    intent_confidence: float
    entities: dict[str, Any]
    last_action: str | None = None
    tool_results_summary: dict[str, Any] = Field(default_factory=dict)
    payload_validation_summary: dict[str, Any] = Field(default_factory=dict)
    action_plan_summary: dict[str, Any] = Field(default_factory=dict)
    response_draft: str | None = None
    success_criteria: list[str] = Field(default_factory=list)
    loop_count: int = 0
    max_loop_count: int = 3


class FinalAnswerInput(CamelModel):
    utterance: str
    task_type: str
    intent: str
    agent_state: str
    problem_definition: str
    context_summary: str | None = None
    recent_context: list[dict[str, Any]] = Field(default_factory=list)
    last_user_utterance: str | None = None
    last_assistant_utterance: str | None = None
    dialogue_act: str | None = None
    user_goal: str | None = None
    response_strategy: list[str] = Field(default_factory=list)
    search_decision: dict[str, Any] | None = None
    target_object: str | None = None
    staff_message: str | None = None
    call_reason: str | None = None
    system_command: str | None = None
    search_summary: str | None = None
    action_summary: str | None = None
    action_plan_summary: dict[str, Any] = Field(default_factory=dict)
    payload_summary: dict[str, Any] = Field(default_factory=dict)
    draft_response_text: str | None = None
    response_goal: str
    execution_boundary: str
    safety_constraints: list[str] = Field(default_factory=list)
    error_code: str | None = None
    urgency: str = "NORMAL"
    long_term_memories: list[dict[str, Any]] = Field(default_factory=list)
