from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.memory import SessionMemoryRequest


client = TestClient(app)
SESSION_MEMORY_PATH = "/internal/api/v1/agent/memory/session"


def test_accept_session_memory_returns_accepted(monkeypatch) -> None:
    monkeypatch.setenv("SPRING_TO_AGENT_TOKEN", "spring-to-agent")
    monkeypatch.setenv("AGENT_TO_SPRING_TOKEN", "agent-to-spring")
    monkeypatch.setenv("INTERNAL_API_TOKEN_HEADER", "X-Internal-Token")

    response = client.post(
        SESSION_MEMORY_PATH,
        json=_session_memory_payload(),
        headers={"X-Internal-Token": "spring-to-agent"},
    )

    assert response.status_code == 202
    assert response.headers["X-Internal-Token"] == "agent-to-spring"
    body = response.json()
    assert body == {
        "success": True,
        "data": {
            "accepted": True,
            "sessionId": 3001,
            "patientId": 101,
            "messageCount": 2,
        },
        "error": None,
    }


def test_accept_session_memory_accepts_empty_messages(monkeypatch) -> None:
    monkeypatch.setenv("SPRING_TO_AGENT_TOKEN", "spring-to-agent")
    payload = _session_memory_payload()
    payload["messages"] = []

    response = client.post(
        SESSION_MEMORY_PATH,
        json=payload,
        headers={"X-Internal-Token": "spring-to-agent"},
    )

    assert response.status_code == 202
    assert response.json()["data"]["messageCount"] == 0


def test_accept_session_memory_rejects_wrong_token(monkeypatch) -> None:
    monkeypatch.setenv("SPRING_TO_AGENT_TOKEN", "spring-to-agent")

    response = client.post(
        SESSION_MEMORY_PATH,
        json=_session_memory_payload(),
        headers={"X-Internal-Token": "wrong-token"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "INVALID_INTERNAL_TOKEN"


def test_session_memory_request_uses_backend_payload_names() -> None:
    request = SessionMemoryRequest.model_validate(_session_memory_payload())

    assert request.session_id == 3001
    assert request.patient_id == 101
    assert request.tablet_id == "TAB-05"
    assert request.bed_station_id == 12
    assert request.messages[0].chat_message_id == 9001
    assert request.messages[0].request_id == 7001
    assert request.messages[1].task_type == "ROBOT_ACTION"


def _session_memory_payload() -> dict:
    return {
        "sessionId": 3001,
        "patientId": 101,
        "tabletId": "TAB-05",
        "bedStationId": 12,
        "startedAt": "2026-05-13T09:00:00+09:00",
        "endedAt": "2026-05-13T10:30:00+09:00",
        "messages": [
            {
                "chatMessageId": 9001,
                "requestId": 7001,
                "speaker": "USER",
                "text": "물 말고 주스",
                "intent": None,
                "taskType": None,
                "createdAt": "2026-05-13T10:00:00+09:00",
            },
            {
                "chatMessageId": 9001,
                "requestId": 7001,
                "speaker": "AI",
                "text": "주스를 가져다드릴게요.",
                "intent": "DELIVER_OBJECT",
                "taskType": "ROBOT_ACTION",
                "createdAt": "2026-05-13T10:00:03+09:00",
            },
        ],
    }
