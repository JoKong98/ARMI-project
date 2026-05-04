from __future__ import annotations

from typing import Any

from app.schemas.enums import AgentStateStatus, Intent, NextAction


def route_after_action_selection(state: dict[str, Any]) -> str:
    next_action = state.get("next_action")
    if next_action == NextAction.WEB_SEARCH.value:
        return "internal_tool_execution"
    if next_action == NextAction.BUILD_PAYLOAD.value:
        if state.get("intent") == Intent.DELIVER_OBJECT.value:
            return "fetch_object_policy"
        return "payload_build"
    if next_action == NextAction.GENERATE_ANSWER.value:
        return "final_answer"
    if next_action == NextAction.REFLECT.value:
        return "reflection"
    if next_action == NextAction.FINAL.value:
        return "finalization"
    return "fallback"


def route_after_object_policy(state: dict[str, Any]) -> str:
    validation = state.get("target_object_validation")
    if validation == "ALLOWED":
        return "payload_build"
    if (
        validation == "DANGEROUS"
        or state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value
    ):
        return "finalization"
    if validation in {"NOT_REGISTERED", "LOOKUP_FAILED", "UNKNOWN_POLICY", "ERROR"}:
        return "fallback"
    if state.get("agent_state") in {AgentStateStatus.FALLBACK.value, AgentStateStatus.ERROR.value}:
        return "fallback"
    return "payload_build"


def route_after_reflection(state: dict[str, Any]) -> str:
    if state.get("loop_count", 0) >= 3 and state.get("next_action") != NextAction.FINAL.value:
        return "fallback"
    if state.get("next_action") == NextAction.FALLBACK.value:
        return "fallback"
    if state.get("next_action") == NextAction.FINAL.value:
        return "finalization"
    if state.get("continue_loop") and state.get("loop_count", 0) < 3:
        return "action_selection"
    return "finalization"
