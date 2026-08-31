from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from app.api.routes_agent import router as agent_router
from app.config import AgentDependencies, build_dependencies, close_dependencies
from app.core.async_runtime import close_async_runtime
from app.core.checkpointing import build_graph_checkpointer
from app.core.graph import compile_graph
from app.monitoring.loop_logger import initialize_loop_logging


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    try:
        yield
    finally:
        dependencies = getattr(app.state, "agent_dependencies", None)
        if isinstance(dependencies, AgentDependencies):
            await asyncio.to_thread(close_dependencies, dependencies)
        close_async_runtime()


def create_app() -> FastAPI:
    initialize_loop_logging()
    app = FastAPI(title="Care Agent Server", version="0.1.0", lifespan=_lifespan)
    dependencies = build_dependencies()
    app.state.agent_dependencies = dependencies
    app.state.agent_graph = compile_graph(
        dependencies,
        checkpointer=build_graph_checkpointer(dependencies.settings),
    )
    app.include_router(agent_router)

    return app


app = create_app()
