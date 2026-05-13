from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_public_health_returns_ready() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["service"] == "care-memory-worker"
    assert body["data"]["status"] == "READY"
    assert body["data"]["ready"] is True
    assert body["data"]["internal"] is False
    assert body["error"] is None


def test_internal_health_accepts_matching_token(monkeypatch) -> None:
    monkeypatch.setenv("SPRING_TO_AGENT_TOKEN", "spring-to-agent")
    monkeypatch.setenv("AGENT_TO_SPRING_TOKEN", "agent-to-spring")
    monkeypatch.setenv("INTERNAL_API_TOKEN_HEADER", "X-Internal-Token")

    response = client.get(
        "/internal/api/v1/agent/memory/health",
        headers={"X-Internal-Token": "spring-to-agent"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["internal"] is True
    assert body["data"]["internalHeaders"] == {"X-Internal-Token": "agent-to-spring"}


def test_internal_health_rejects_wrong_token(monkeypatch) -> None:
    monkeypatch.setenv("SPRING_TO_AGENT_TOKEN", "spring-to-agent")
    monkeypatch.setenv("INTERNAL_API_TOKEN_HEADER", "X-Internal-Token")

    response = client.get(
        "/internal/api/v1/agent/memory/health",
        headers={"X-Internal-Token": "wrong-token"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "INVALID_INTERNAL_TOKEN"


def test_internal_health_fails_closed_without_configured_token(monkeypatch) -> None:
    monkeypatch.delenv("SPRING_TO_AGENT_TOKEN", raising=False)
    monkeypatch.delenv("AGENT_OUTBOUND_TOKEN", raising=False)
    monkeypatch.delenv("AGENT_INTERNAL_TOKEN", raising=False)

    response = client.get(
        "/internal/api/v1/agent/memory/health",
        headers={"X-Internal-Token": "spring-to-agent"},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "INTERNAL_TOKEN_NOT_CONFIGURED"
