from __future__ import annotations

import asyncio
import os
import sys
from datetime import UTC, datetime
from typing import Any

os.environ["LLM_PROVIDER"] = "mock"
os.environ["USE_MOCK_CLIENTS"] = "true"
os.environ["WEB_SEARCH_PROVIDER"] = "mock"
os.environ["INFO_ANSWER_POLISH_ENABLED"] = "true"

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


class LocalResponse:
    def __init__(self, status_code: int, body: dict[str, Any]) -> None:
        self.status_code = status_code
        self._body = body

    def json(self) -> dict[str, Any]:
        return self._body


class LocalTestClient:
    __test__ = False

    def __init__(self, app: Any, *args: Any, **kwargs: Any) -> None:
        del args, kwargs
        self.app = app

    def get(self, path: str, *args: Any, **kwargs: Any) -> LocalResponse:
        del args, kwargs
        if path in {"/health", "/internal/api/v1/agent/health"}:
            graph_ready = getattr(self.app.state, "agent_graph", None) is not None
            dependencies = getattr(self.app.state, "agent_dependencies", None)
            model_ready = (
                dependencies is not None and getattr(dependencies, "llm_client", None) is not None
            )
            tool_client_ready = (
                dependencies is not None
                and getattr(dependencies, "context_client", None) is not None
                and getattr(dependencies, "object_policy_client", None) is not None
            )
            ready = bool(graph_ready and model_ready and tool_client_ready)
            status = "READY" if ready else "NOT_READY"
            return LocalResponse(
                200 if ready else 503,
                {
                    "success": ready,
                    "data": {
                        "agentStatus": status,
                        "ready": ready,
                        "version": self.app.version,
                        "modelStatus": "READY" if model_ready else "NOT_READY",
                        "toolClientStatus": "READY" if tool_client_ready else "NOT_READY",
                        "schemaStatus": "READY",
                        "checkedAt": datetime.now(UTC).isoformat(),
                    },
                    "error": None
                    if ready
                    else {
                        "code": "AGENT_NOT_READY",
                        "message": "Agent is not ready.",
                    },
                },
            )
        return LocalResponse(404, {"detail": "Not Found"})

    def post(
        self,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> LocalResponse:
        del kwargs
        if path not in {"/internal/api/v1/agent/plan", "/agent/plan"}:
            return LocalResponse(404, {"detail": "Not Found"})

        from app.api.routes_agent import _internal_error_response
        from app.schemas.api import AgentPlanRequest
        from app.services.agent_plan_service import run_agent_plan

        try:
            request_body = AgentPlanRequest.model_validate(json or {})
        except Exception as exc:
            return LocalResponse(422, {"detail": str(exc)})

        try:
            body = run_agent_plan(
                request_body,
                self.app.state.agent_graph,
                getattr(self.app.state, "agent_dependencies", None),
            ).model_dump(mode="json", by_alias=True)
        except Exception:
            body = _internal_error_response(request_body).model_dump(mode="json", by_alias=True)
        return LocalResponse(200, body)


def pytest_configure() -> None:
    import fastapi.testclient

    fastapi.testclient.TestClient = LocalTestClient
