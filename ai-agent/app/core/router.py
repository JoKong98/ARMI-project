from __future__ import annotations

from typing import Any

from app.schemas.enums import AgentStateStatus, Intent, NextAction, RuntimeTool, TaskType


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


def route_after_router(state: dict[str, Any]) -> str:
    if state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value:
        return "finalization"
    if state.get("agent_state") in {
        AgentStateStatus.FALLBACK.value,
        AgentStateStatus.ERROR.value,
    }:
        return "reflection"
    if state.get("pre_policy_guard_applied"):
        return "fetch_object_policy"

    required_tools = set(state.get("required_tools", []))
    used_tools = set(state.get("used_tools", []))
    if (
        RuntimeTool.GET_RECENT_CONTEXT.value in required_tools
        and RuntimeTool.GET_RECENT_CONTEXT.value not in used_tools
    ):
        return "get_recent_context"
    return "slot_fill"


def route_after_slot_fill(state: dict[str, Any]) -> str:
    return _route_after_post_classification(state)


def route_after_reference_resolution(state: dict[str, Any]) -> str:
    if state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value:
        return "finalization"
    if state.get("agent_state") in {
        AgentStateStatus.FALLBACK.value,
        AgentStateStatus.ERROR.value,
    }:
        return "reflection"
    if not state.get("slot_fill_completed"):
        return "slot_fill"
    return _route_after_post_classification(state)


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


def route_after_reflection(state: dict[str, Any]) -> str:
    next_action = state.get("next_action")
    if next_action == NextAction.FALLBACK.value:
        return "fallback"
    if next_action == NextAction.FINAL.value:
        return "finalization"
    if next_action == NextAction.GET_RECENT_CONTEXT.value:
        return "get_recent_context"
    if next_action == NextAction.GET_OBJECT_POLICY.value:
        return "fetch_object_policy"
    if next_action == NextAction.WEB_SEARCH.value:
        return "internal_tool_execution"
    if next_action == NextAction.BUILD_PAYLOAD.value:
        return "payload_build"
    if next_action == NextAction.GENERATE_ANSWER.value:
        return "final_answer"
    if state.get("continue_loop"):
        return "fallback"
    return "finalization"


def _route_after_planning_state(state: dict[str, Any]) -> str:
    if state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value:
        return "finalization"
    if state.get("agent_state") in {
        AgentStateStatus.FALLBACK.value,
        AgentStateStatus.ERROR.value,
    }:
        return "reflection"

    required_tools = set(state.get("required_tools", []))
    used_tools = set(state.get("used_tools", []))
    intent = state.get("intent")
    task_type = state.get("task_type")

    if (
        RuntimeTool.GET_RECENT_CONTEXT.value in required_tools
        and RuntimeTool.GET_RECENT_CONTEXT.value not in used_tools
    ):
        return "get_recent_context"

    if intent == Intent.DELIVER_OBJECT.value:
        if RuntimeTool.GET_OBJECT_POLICY.value not in used_tools:
            return "fetch_object_policy"
        if state.get("target_object_validation") != "ALLOWED":
            return "reflection"
        return "payload_build"

    if (
        RuntimeTool.WEB_SEARCH.value in required_tools
        and RuntimeTool.WEB_SEARCH.value not in used_tools
    ):
        return "internal_tool_execution"

    if task_type == TaskType.INFO_REQUEST.value:
        return "final_answer"
    if task_type == TaskType.SMALL_TALK.value:
        return "final_answer"

    if state.get("required_actions") or state.get("requires_spring_action"):
        return "payload_build"

    if intent == Intent.UNKNOWN.value or task_type == TaskType.FALLBACK.value:
        return "fallback"
    return "final_answer"


def route_after_long_term_memory(state: dict[str, Any]) -> str:
    return _route_after_post_classification(state)


def _route_after_post_classification(state: dict[str, Any]) -> str:
    if state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value:
        return "finalization"
    if state.get("agent_state") in {
        AgentStateStatus.FALLBACK.value,
        AgentStateStatus.ERROR.value,
    }:
        return "reflection"
    required = set(state.get("required_tools", []))
    used = set(state.get("used_tools", []))
    if RuntimeTool.GET_LONG_TERM_MEMORY.value in required and RuntimeTool.GET_LONG_TERM_MEMORY.value not in used:
        return "get_long_term_memory"
    if state.get("planning_required"):
        return "planning"
    return "action_selection"
