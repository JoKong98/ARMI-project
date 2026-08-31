from __future__ import annotations

from app.core.action_nodes import ActionNodes
from app.core.context_nodes import ContextNodes
from app.core.info_nodes import InfoNodes
from app.core.node_runtime import NodeRuntime
from app.core.node_support import *  # noqa: F403
from app.core.node_support import bind_graph_nodes_type
from app.core.response_nodes import ResponseNodes
from app.core.routing_nodes import RoutingNodes


class GraphNodes(
    RoutingNodes,
    ContextNodes,
    ActionNodes,
    InfoNodes,
    ResponseNodes,
    NodeRuntime,
):
    """Compatibility facade composed from feature-specific graph node mixins."""


bind_graph_nodes_type(GraphNodes)
