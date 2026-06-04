from __future__ import annotations

from fastapi import FastAPI

from app.api.routes_agent import router as agent_router
from app.config import build_dependencies
from app.core.checkpointing import build_graph_checkpointer
from app.core.graph import compile_graph
from app.monitoring.loop_logger import initialize_loop_logging


def create_app() -> FastAPI:
    initialize_loop_logging()
    app = FastAPI(title="Care Agent Server", version="0.1.0")
    dependencies = build_dependencies()
    app.state.agent_dependencies = dependencies
    app.state.agent_graph = compile_graph(
        dependencies,
        checkpointer=build_graph_checkpointer(dependencies.settings),
    )
    app.include_router(agent_router)

    return app


app = create_app()
