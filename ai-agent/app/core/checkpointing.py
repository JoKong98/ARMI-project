from __future__ import annotations

from typing import Any

from langgraph.checkpoint.memory import InMemorySaver

from app.config import Settings


def build_graph_checkpointer(settings: Settings) -> Any | None:
    if not settings.agent_graph_checkpointer_enabled:
        return None
    return InMemorySaver()
