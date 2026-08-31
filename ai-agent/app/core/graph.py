from __future__ import annotations

import os
import time
from typing import Any

from langgraph.graph import END, START, StateGraph

from app.config import AgentDependencies, build_dependencies
from app.core.nodes import GraphNodes
from app.core.router import (
    route_after_action_selection,
    route_after_long_term_memory,
    route_after_object_policy,
    route_after_reference_resolution,
    route_after_reflection,
    route_after_router,
    route_after_slot_fill,
)
from app.core.state import AgentState
from app.monitoring.loop_logger import is_enabled, log_node_exit, log_node_input


def compile_graph(
    dependencies: AgentDependencies | None = None,
    checkpointer: Any | None = None,
) -> Any:
    dependencies = dependencies or build_dependencies()
    nodes = GraphNodes(dependencies)
    graph = StateGraph(AgentState)

    graph.add_node("state_init", _with_node_progress("state_init", nodes.state_init))
    graph.add_node("router", _with_node_progress("router", nodes.router))
    graph.add_node("slot_fill", _with_node_progress("slot_fill", nodes.slot_fill))
    graph.add_node(
        "get_recent_context",
        _with_node_progress("get_recent_context", nodes.get_recent_context),
    )
    graph.add_node(
        "get_long_term_memory",
        _with_node_progress("get_long_term_memory", nodes.get_long_term_memory),
    )
    graph.add_node(
        "reference_resolution",
        _with_node_progress("reference_resolution", nodes.reference_resolution),
    )
    graph.add_node("planning", _with_node_progress("planning", nodes.planning))
    graph.add_node(
        "action_selection",
        _with_node_progress("action_selection", nodes.action_selection),
    )
    graph.add_node(
        "fetch_object_policy",
        _with_node_progress("fetch_object_policy", nodes.fetch_object_policy),
    )
    graph.add_node(
        "internal_tool_execution",
        _with_node_progress("internal_tool_execution", nodes.internal_tool_execution),
    )
    graph.add_node("payload_build", _with_node_progress("payload_build", nodes.payload_build))
    graph.add_node("reflection", _with_node_progress("reflection", nodes.reflection))
    graph.add_node("final_answer", _with_node_progress("final_answer", nodes.final_answer))
    graph.add_node("finalization", _with_node_progress("finalization", nodes.finalization))
    graph.add_node("fallback", _with_node_progress("fallback", nodes.fallback))

    graph.add_edge(START, "state_init")
    graph.add_edge("state_init", "router")
    graph.add_conditional_edges(
        "router",
        route_after_router,
        {
            "get_recent_context": "get_recent_context",
            "slot_fill": "slot_fill",
            "fetch_object_policy": "fetch_object_policy",
            "internal_tool_execution": "internal_tool_execution",
            "payload_build": "payload_build",
            "final_answer": "final_answer",
            "fallback": "fallback",
            "planning": "planning",
            "action_selection": "action_selection",
            "reflection": "reflection",
            "finalization": "finalization",
        },
    )
    graph.add_edge("get_recent_context", "reference_resolution")
    graph.add_conditional_edges(
        "reference_resolution",
        route_after_reference_resolution,
        {
            "internal_tool_execution": "internal_tool_execution",
            "fetch_object_policy": "fetch_object_policy",
            "payload_build": "payload_build",
            "slot_fill": "slot_fill",
            "get_long_term_memory": "get_long_term_memory",
            "final_answer": "final_answer",
            "planning": "planning",
            "action_selection": "action_selection",
            "reflection": "reflection",
            "finalization": "finalization",
            "fallback": "fallback",
        },
    )
    graph.add_conditional_edges(
        "slot_fill",
        route_after_slot_fill,
        {
            "get_recent_context": "get_recent_context",
            "get_long_term_memory": "get_long_term_memory",
            "fetch_object_policy": "fetch_object_policy",
            "internal_tool_execution": "internal_tool_execution",
            "payload_build": "payload_build",
            "final_answer": "final_answer",
            "planning": "planning",
            "action_selection": "action_selection",
            "fallback": "fallback",
            "reflection": "reflection",
            "finalization": "finalization",
        },
    )
    graph.add_conditional_edges(
        "get_long_term_memory",
        route_after_long_term_memory,
        {
            "planning": "planning",
            "action_selection": "action_selection",
            "reflection": "reflection",
            "finalization": "finalization",
            "fallback": "fallback",
        },
    )
    graph.add_edge("planning", "action_selection")
    graph.add_conditional_edges(
        "action_selection",
        route_after_action_selection,
        {
            "internal_tool_execution": "internal_tool_execution",
            "fetch_object_policy": "fetch_object_policy",
            "payload_build": "payload_build",
            "final_answer": "final_answer",
            "reflection": "reflection",
            "finalization": "finalization",
            "fallback": "fallback",
        },
    )
    graph.add_conditional_edges(
        "fetch_object_policy",
        route_after_object_policy,
        {
            "payload_build": "payload_build",
            "fallback": "fallback",
            "reflection": "reflection",
            "finalization": "finalization",
        },
    )
    graph.add_edge("internal_tool_execution", "final_answer")
    graph.add_edge("payload_build", "final_answer")
    # A completed answer already passed deterministic payload/response validation.
    # Keep reflection available for explicit recovery paths, but do not pay for an
    # extra graph turn on every successful request.
    graph.add_edge("final_answer", "finalization")
    graph.add_conditional_edges(
        "reflection",
        route_after_reflection,
        {
            "action_selection": "action_selection",
            "get_recent_context": "get_recent_context",
            "fetch_object_policy": "fetch_object_policy",
            "internal_tool_execution": "internal_tool_execution",
            "payload_build": "payload_build",
            "final_answer": "final_answer",
            "fallback": "fallback",
            "finalization": "finalization",
        },
    )
    graph.add_edge("fallback", "reflection")
    graph.add_edge("finalization", END)

    return graph.compile(checkpointer=checkpointer)


def _with_node_progress(node_name: str, func: Any) -> Any:
    def _wrapped(state: dict[str, Any]) -> dict[str, Any]:
        request_id = state.get("request_id")
        started = time.perf_counter()
        monitoring_enabled = is_enabled()
        if monitoring_enabled:
            log_node_input(node_name=node_name, state=state)
        if _node_progress_enabled():
            _print_node_progress(request_id, node_name, "ENTER")
        try:
            result = func(state)
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            if _node_progress_enabled():
                _print_node_progress(
                    request_id,
                    node_name,
                    "ERROR",
                    elapsed_ms=elapsed_ms,
                    detail=str(exc),
                )
            if monitoring_enabled:
                log_node_exit(node_name=node_name, state=state, elapsed_ms=elapsed_ms)
            raise
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        if _node_progress_enabled():
            _print_node_progress(request_id, node_name, "EXIT", elapsed_ms=elapsed_ms)
        if monitoring_enabled:
            log_node_exit(node_name=node_name, state=result, elapsed_ms=elapsed_ms)
        return result

    return _wrapped


def _node_progress_enabled() -> bool:
    return os.getenv("AGENT_GRAPH_NODE_PROGRESS", "").lower() in {"1", "true", "yes", "on"}


def _print_node_progress(
    request_id: Any,
    node_name: str,
    phase: str,
    *,
    elapsed_ms: int | None = None,
    detail: str | None = None,
) -> None:
    message = f"[graph-node] requestId={request_id} node={node_name} {phase}"
    if elapsed_ms is not None:
        message += f" elapsedMs={elapsed_ms}"
    if detail:
        message += f" detail={detail}"
    print(message, flush=True)
