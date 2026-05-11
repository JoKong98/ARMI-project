from __future__ import annotations

from typing import Any, TypeVar

from pydantic import Field, model_validator

from app.schemas.base import CamelModel
from app.schemas.enums import ActionType, Intent, NextAction, RuntimeTool, TaskType

T = TypeVar("T")


class RouterEntities(CamelModel):
    target_object: str | None = None
    target_location_hint: str | None = None
    handover_target_location: str | None = None
    staff_message: str | None = None
    body_part: str | None = None
    message_type: str | None = None
    target_role: str | None = None
    query: str | None = None
    info_kind: str | None = None
    call_reason: str | None = None
    system_command: str | None = None
    urgency: str | None = None


class RouterOutput(CamelModel):
    problem_definition: str = ""
    task_type: TaskType = TaskType.FALLBACK
    intent: Intent = Intent.UNKNOWN
    intent_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    urgency: str = "NORMAL"
    dialogue_act: str | None = None
    user_goal: str | None = None
    response_strategy: list[str] = Field(default_factory=list)
    search_decision: dict[str, Any] | None = None
    entities: RouterEntities = Field(default_factory=RouterEntities)
    required_tools: list[RuntimeTool] = Field(default_factory=list)
    required_actions: list[ActionType] = Field(default_factory=list)
    requires_spring_action: bool = False
    requires_confirmation: bool = False
    confirmation_question: str | None = None
    replace_active_robot_mission: bool = False
    reason: str = ""

    @model_validator(mode="after")
    def validate_action_requirement(self) -> RouterOutput:
        self.required_tools = _unique(self.required_tools)
        self.required_actions = _unique(self.required_actions)
        if self.required_actions:
            self.requires_spring_action = True
        return self


class ReflectionOutput(CamelModel):
    is_problem_solved: bool = False
    policy_risk_found: bool = False
    contract_valid: bool = True
    missing_information: list[str] = Field(default_factory=list)
    should_retry: bool = False
    next_action: NextAction = NextAction.FINAL
    reason: str = ""


def router_output_from_raw(raw: dict[str, Any]) -> RouterOutput:
    data = dict(raw)
    if "problemDefinition" not in data and "problem_definition" not in data:
        data["problemDefinition"] = data.get("problem_definition") or data.get("problem_type") or ""
    if "taskType" not in data and "task_type" in data:
        data["taskType"] = data["task_type"]
    if "intentConfidence" not in data and "intent_confidence" in data:
        data["intentConfidence"] = data["intent_confidence"]
    if "requiredTools" not in data and "required_tools" in data:
        data["requiredTools"] = data["required_tools"]
    if "requiredActions" not in data and "required_actions" in data:
        data["requiredActions"] = data["required_actions"]
    if "dialogueAct" not in data and "dialogue_act" in data:
        data["dialogueAct"] = data["dialogue_act"]
    if "userGoal" not in data and "user_goal" in data:
        data["userGoal"] = data["user_goal"]
    if "responseStrategy" not in data and "response_strategy" in data:
        data["responseStrategy"] = data["response_strategy"]
    if "searchDecision" not in data and "search_decision" in data:
        data["searchDecision"] = data["search_decision"]
    if "requiresSpringAction" not in data and "requires_spring_action" in data:
        data["requiresSpringAction"] = data["requires_spring_action"]
    if "requiresConfirmation" not in data and "requires_confirmation" in data:
        data["requiresConfirmation"] = data["requires_confirmation"]
    if "confirmationQuestion" not in data and "confirmation_question" in data:
        data["confirmationQuestion"] = data["confirmation_question"]
    if "replaceActiveRobotMission" not in data and "replace_active_robot_mission" in data:
        data["replaceActiveRobotMission"] = data["replace_active_robot_mission"]
    data["entities"] = _normalize_entities(data.get("entities"))
    for key in (
        "problem_type",
        "task_type",
        "intent_confidence",
        "required_tools",
        "required_actions",
        "dialogue_act",
        "user_goal",
        "response_strategy",
        "search_decision",
        "requires_spring_action",
        "requires_confirmation",
        "confirmation_question",
        "replace_active_robot_mission",
        "required_outcome",
        "requiredOutcome",
        "constraints",
    ):
        data.pop(key, None)
    return RouterOutput.model_validate(data)


def reflection_output_from_raw(raw: dict[str, Any]) -> ReflectionOutput:
    data = dict(raw)
    if "isProblemSolved" not in data and "is_problem_solved" in data:
        data["isProblemSolved"] = data["is_problem_solved"]
    if "policyRiskFound" not in data and "policy_risk_found" in data:
        data["policyRiskFound"] = data["policy_risk_found"]
    if "contractValid" not in data and "contract_valid" in data:
        data["contractValid"] = data["contract_valid"]
    if "missingInformation" not in data and "missing_information" in data:
        data["missingInformation"] = data["missing_information"]
    if "shouldRetry" not in data and "should_retry" in data:
        data["shouldRetry"] = data["should_retry"]
    if "nextAction" not in data and "next_action" in data:
        data["nextAction"] = data["next_action"]
    return ReflectionOutput.model_validate(data)


def _normalize_entities(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    entities = dict(value)
    aliases = {
        "target_object": "targetObject",
        "target_location_hint": "targetLocationHint",
        "handover_target_location": "handoverTargetLocation",
        "staff_message": "staffMessage",
        "body_part": "bodyPart",
        "message_type": "messageType",
        "target_role": "targetRole",
        "info_kind": "infoKind",
        "call_reason": "callReason",
        "system_command": "systemCommand",
    }
    for snake, camel in aliases.items():
        if camel not in entities and snake in entities:
            entities[camel] = entities[snake]
        if camel in entities and snake in entities:
            entities.pop(snake, None)
    if "staffMessage" not in entities and "message" in entities:
        entities["staffMessage"] = entities["message"]
    allowed = set(RouterEntities.model_fields) | {
        "targetObject",
        "targetLocationHint",
        "handoverTargetLocation",
        "staffMessage",
        "bodyPart",
        "messageType",
        "targetRole",
        "infoKind",
        "callReason",
        "systemCommand",
    }
    return {key: value for key, value in entities.items() if key in allowed}


def _unique(values: list[T]) -> list[T]:
    result: list[T] = []
    for value in values:
        if value not in result:
            result.append(value)
    return result
