from __future__ import annotations

import logging

from fastapi import FastAPI

from app.api.routes_memory import router as memory_router
from app.services.memory_worker_service import build_memory_worker_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)


def create_app() -> FastAPI:
    app = FastAPI(title="Care Memory Worker", version="0.1.0")
    app.state.memory_worker_service = build_memory_worker_service()
    app.include_router(memory_router)
    return app


app = create_app()
