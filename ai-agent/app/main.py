from fastapi import FastAPI

from app.api.routes_agent import router as agent_router


app = FastAPI(
    title="ARMI Agent",
    version="0.1.0"
)

app.include_router(agent_router)
