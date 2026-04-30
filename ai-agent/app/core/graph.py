from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from app.config import AgentDependencies, build_dependencies
from app.core.nodes import GraphNodes
from app.core.router import (
    route_after_object_policy,
    route_after_reference_resolution,
    route_after_reflection,
    route_after_router,
)
from app.core.state import AgentState


def compile_graph(
    dependencies: AgentDependencies | None = None,
    checkpointer: Any | None = None,
) -> Any:
    dependencies = dependencies or build_dependencies()
    nodes = GraphNodes(dependencies)
    graph = StateGraph(AgentState)

    graph.add_node("state_init", nodes.state_init)
    graph.add_node("router", nodes.router)
    graph.add_node("get_recent_context", nodes.get_recent_context)
    graph.add_node("reference_resolution", nodes.reference_resolution)
    graph.add_node("problem_definition", nodes.problem_definition)
    graph.add_node("planning", nodes.planning)
    graph.add_node("action_selection", nodes.action_selection)
    graph.add_node("fetch_object_policy", nodes.fetch_object_policy)
    graph.add_node("internal_tool_execution", nodes.internal_tool_execution)
    graph.add_node("payload_build", nodes.payload_build)
    graph.add_node("reflection", nodes.reflection)
    graph.add_node("final_answer", nodes.final_answer)
    graph.add_node("finalization", nodes.finalization)
    graph.add_node("fallback", nodes.fallback)

    graph.add_edge(START, "state_init")
    graph.add_edge("state_init", "router")
    graph.add_conditional_edges(
        "router",
        route_after_router,
        {
            "get_recent_context": "get_recent_context",
            "fetch_object_policy": "fetch_object_policy",
            "internal_tool_execution": "internal_tool_execution",
            "payload_build": "payload_build",
            "final_answer": "final_answer",
            "fallback": "fallback",
            "reflection": "reflection",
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
    graph.add_edge("final_answer", "reflection")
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
