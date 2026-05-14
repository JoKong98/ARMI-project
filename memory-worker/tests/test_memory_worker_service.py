from __future__ import annotations

from app.clients.embedding_client import MockEmbeddingClient
from app.clients.vector_search_client import MockVectorSearchClient
from app.schemas.memory import SessionMemoryRequest
from app.services.memory_extractor import MockMemoryExtractor
from app.services.memory_worker_service import MemoryWorkerService, build_transcript
from app.services.metadata_store import InMemoryMetadataStore


def test_process_session_memory_stores_profile_and_vector() -> None:
    metadata_store = InMemoryMetadataStore()
    vector_client = MockVectorSearchClient()
    service = MemoryWorkerService(
        extractor=MockMemoryExtractor(),
        embedding_client=MockEmbeddingClient(),
        metadata_store=metadata_store,
        vector_search_client=vector_client,
    )
    request = SessionMemoryRequest.model_validate(_payload("물 말고 주스가 좋아"))

    stored = service.process_session_memory(request)

    assert len(stored) == 1
    assert metadata_store.records[0].memory_category == "PROFILE"
    assert metadata_store.records[0].memory_type == "preference"
    assert metadata_store.records[0].patient_id == 101
    assert vector_client.upserts[0].datapoint_id == metadata_store.records[0].vector_datapoint_id
    assert vector_client.upserts[0].restricts == {
        "patient_id": ["101"],
        "memory_category": ["PROFILE"],
        "memory_type": ["preference"],
    }


def test_process_session_memory_stores_episodic_memory() -> None:
    metadata_store = InMemoryMetadataStore()
    vector_client = MockVectorSearchClient()
    service = MemoryWorkerService(
        extractor=MockMemoryExtractor(),
        embedding_client=MockEmbeddingClient(),
        metadata_store=metadata_store,
        vector_search_client=vector_client,
    )
    request = SessionMemoryRequest.model_validate(
        _payload("예전에 부산 바닷가에서 가족들이랑 산책하던 게 참 좋았어")
    )

    stored = service.process_session_memory(request)

    assert len(stored) == 1
    assert stored[0].memory_category == "EPISODIC"
    assert stored[0].memory_type == "life_story"
    assert vector_client.upserts[0].restricts["memory_category"] == ["EPISODIC"]


def test_process_session_memory_skips_empty_messages() -> None:
    metadata_store = InMemoryMetadataStore()
    vector_client = MockVectorSearchClient()
    service = MemoryWorkerService(
        extractor=MockMemoryExtractor(),
        embedding_client=MockEmbeddingClient(),
        metadata_store=metadata_store,
        vector_search_client=vector_client,
    )
    payload = _payload("물 말고 주스가 좋아")
    payload["messages"] = []
    request = SessionMemoryRequest.model_validate(payload)

    stored = service.process_session_memory(request)

    assert stored == []
    assert metadata_store.records == []
    assert vector_client.upserts == []


def test_build_transcript_sorts_messages_by_created_at() -> None:
    payload = _payload("물 말고 주스가 좋아")
    payload["messages"] = [
        {
            "chatMessageId": 9002,
            "requestId": 7002,
            "speaker": "AI",
            "text": "주스를 가져다드릴게요.",
            "intent": "DELIVER_OBJECT",
            "taskType": "ROBOT_ACTION",
            "createdAt": "2026-05-13T10:00:03+09:00",
        },
        {
            "chatMessageId": 9001,
            "requestId": 7001,
            "speaker": "USER",
            "text": "물 말고 주스가 좋아",
            "intent": None,
            "taskType": None,
            "createdAt": "2026-05-13T10:00:00+09:00",
        },
    ]
    request = SessionMemoryRequest.model_validate(payload)

    transcript = build_transcript(request.messages)

    assert transcript.splitlines() == [
        "[requestId=7001, chatMessageId=9001] USER: 물 말고 주스가 좋아",
        "[requestId=7002, chatMessageId=9002] AI: 주스를 가져다드릴게요.",
    ]


def _payload(user_text: str) -> dict:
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
                "text": user_text,
                "intent": None,
                "taskType": None,
                "createdAt": "2026-05-13T10:00:00+09:00",
            }
        ],
    }
