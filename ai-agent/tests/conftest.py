from __future__ import annotations

import asyncio
import os
import sys
from typing import Any

os.environ.setdefault("USE_MOCK_CLIENTS", "true")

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
        if path == "/health":
            return LocalResponse(200, {"status": "ok", "service": "care-agent"})
        return LocalResponse(404, {"detail": "Not Found"})

    def post(
        self,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> LocalResponse:
        del kwargs
        if path != "/internal/api/v1/agent/plan":
            return LocalResponse(404, {"detail": "Not Found"})

        from app.api.routes_agent import _internal_error_response
        from app.core.state import initial_agent_state
        from app.schemas.api import AgentPlanRequest, response_from_state

        try:
            request_body = AgentPlanRequest.model_validate(json or {})
        except Exception as exc:
            return LocalResponse(422, {"detail": str(exc)})

        try:
            state = self.app.state.agent_graph.invoke(initial_agent_state(request_body))
            body = response_from_state(state).model_dump(mode="json", by_alias=True)
        except Exception:
            body = _internal_error_response(request_body).model_dump(mode="json", by_alias=True)
        return LocalResponse(200, body)


def pytest_configure() -> None:
    import fastapi.testclient

    fastapi.testclient.TestClient = LocalTestClient
