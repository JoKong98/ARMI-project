from __future__ import annotations

from typing import Any

from app.schemas.enums import AgentStateStatus, Intent, NextAction, RuntimeTool


def route_after_classification_gate(state: dict[str, Any]) -> str:
    return _route_after_classification(state)


def route_after_classification_finalize(state: dict[str, Any]) -> str:
    return _route_after_classification(state)


def _route_after_classification(state: dict[str, Any]) -> str:
    if state.get("agent_state") in {
        AgentStateStatus.POLICY_BLOCKED.value,
        AgentStateStatus.FALLBACK.value,
        AgentStateStatus.ERROR.value,
    }:
        return "finalization"
    if state.get("pre_policy_guard_applied"):
        return "fetch_object_policy"

    required_tools = set(state.get("required_tools", []))
    used_tools = set(state.get("used_tools", []))
    if (
        RuntimeTool.GET_RECENT_CONTEXT.value in required_tools
        and RuntimeTool.GET_RECENT_CONTEXT.value not in used_tools
    ):
        return "get_recent_context"
    if (
        RuntimeTool.GET_LONG_TERM_MEMORY.value in required_tools
        and RuntimeTool.GET_LONG_TERM_MEMORY.value not in used_tools
    ):
        return "get_long_term_memory"

    next_action = state.get("next_action")
    if next_action == NextAction.WEB_SEARCH.value:
        return "internal_tool_execution"
    if next_action == NextAction.BUILD_PAYLOAD.value:
        if state.get("intent") == Intent.DELIVER_OBJECT.value:
            return "fetch_object_policy"
        return "payload_build"
    if next_action == NextAction.GENERATE_ANSWER.value:
        return "final_answer"
    return "finalization"


def route_after_object_policy(state: dict[str, Any]) -> str:
    validation = state.get("target_object_validation")
    if state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value:
        return "finalization"
    if validation == "ALLOWED":
        return "payload_build"
    if validation in {"DANGEROUS", "BLOCKED", "RESTRICTED"}:
        return "finalization"
    if validation in {
        "NOT_REGISTERED",
        "LOOKUP_FAILED",
        "UNKNOWN_POLICY",
        "ERROR",
        "INVALID_RESPONSE",
    }:
        return "finalization"
    if state.get("agent_state") in {AgentStateStatus.FALLBACK.value, AgentStateStatus.ERROR.value}:
        return "finalization"
    return "payload_build"
