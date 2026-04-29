from __future__ import annotations

from fastapi import FastAPI

from app.api.routes_agent import router as agent_router
from app.config import build_dependencies
from app.core.graph import compile_graph


def create_app() -> FastAPI:
    app = FastAPI(title="Care Agent Server", version="0.1.0")
    dependencies = build_dependencies()
    app.state.agent_dependencies = dependencies
    app.state.agent_graph = compile_graph(dependencies, checkpointer=None)
    app.include_router(agent_router)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "care-agent"}

    return app


app = create_app()
