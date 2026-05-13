from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from hashlib import sha256
from typing import Protocol
from uuid import UUID, uuid4

from app.schemas.memory import ExtractedMemory, SessionMemoryRequest, StoredMemory


class MemoryMetadataStore(Protocol):
    def save(
        self,
        request: SessionMemoryRequest,
        memory: ExtractedMemory,
        embedding_model: str,
    ) -> StoredMemory:
        """Persist metadata for an extracted memory."""


@dataclass
class InMemoryMetadataStore:
    records: list[StoredMemory] = field(default_factory=list)

    def save(
        self,
        request: SessionMemoryRequest,
        memory: ExtractedMemory,
        embedding_model: str,
    ) -> StoredMemory:
        memory_id = uuid4()
        stored = StoredMemory.model_validate(
            {
                "memoryId": memory_id,
                "patientId": request.patient_id,
                "sessionId": request.session_id,
                "memoryCategory": memory.memory_category,
                "memoryType": memory.memory_type,
                "content": memory.content,
                "chunkText": memory.chunk_text,
                "evidenceSnippet": memory.evidence_snippet,
                "sourceRequestIds": memory.source_request_ids,
                "sourceChatMessageIds": memory.source_chat_message_ids,
                "importance": memory.importance,
                "confidence": memory.confidence,
                "vectorDatapointId": str(memory_id),
                "embeddingModel": embedding_model,
            }
        )
        self.records.append(stored)
        return stored


class PostgresMetadataStore:
    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    def save(
        self,
        request: SessionMemoryRequest,
        memory: ExtractedMemory,
        embedding_model: str,
    ) -> StoredMemory:
        import psycopg

        memory_id = uuid4()
        memory_hash = build_memory_hash(request.patient_id, memory)
        now = datetime.now(UTC)
        with psycopg.connect(self._dsn) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO patient_memories (
                      memory_id,
                      patient_id,
                      session_id,
                      source_request_ids,
                      source_chat_message_ids,
                      tablet_id,
                      bed_station_id,
                      session_started_at,
                      session_ended_at,
                      memory_category,
                      memory_type,
                      content,
                      chunk_text,
                      evidence_snippet,
                      importance,
                      confidence,
                      memory_hash,
                      vector_datapoint_id,
                      embedding_model,
                      created_at,
                      updated_at
                    )
                    VALUES (
                      %(memory_id)s,
                      %(patient_id)s,
                      %(session_id)s,
                      %(source_request_ids)s,
                      %(source_chat_message_ids)s,
                      %(tablet_id)s,
                      %(bed_station_id)s,
                      %(session_started_at)s,
                      %(session_ended_at)s,
                      %(memory_category)s,
                      %(memory_type)s,
                      %(content)s,
                      %(chunk_text)s,
                      %(evidence_snippet)s,
                      %(importance)s,
                      %(confidence)s,
                      %(memory_hash)s,
                      %(vector_datapoint_id)s,
                      %(embedding_model)s,
                      %(created_at)s,
                      %(updated_at)s
                    )
                    ON CONFLICT (patient_id, memory_hash)
                    WHERE deleted_at IS NULL
                    DO UPDATE SET
                      source_request_ids = EXCLUDED.source_request_ids,
                      source_chat_message_ids = EXCLUDED.source_chat_message_ids,
                      evidence_snippet = EXCLUDED.evidence_snippet,
                      importance = GREATEST(patient_memories.importance, EXCLUDED.importance),
                      confidence = GREATEST(patient_memories.confidence, EXCLUDED.confidence),
                      updated_at = EXCLUDED.updated_at
                    RETURNING
                      memory_id,
                      patient_id,
                      session_id,
                      memory_category,
                      memory_type,
                      content,
                      chunk_text,
                      evidence_snippet,
                      source_request_ids,
                      source_chat_message_ids,
                      importance,
                      confidence,
                      vector_datapoint_id,
                      embedding_model
                    """,
                    {
                        "memory_id": memory_id,
                        "patient_id": request.patient_id,
                        "session_id": request.session_id,
                        "source_request_ids": memory.source_request_ids,
                        "source_chat_message_ids": memory.source_chat_message_ids,
                        "tablet_id": request.tablet_id,
                        "bed_station_id": request.bed_station_id,
                        "session_started_at": request.started_at,
                        "session_ended_at": request.ended_at,
                        "memory_category": memory.memory_category,
                        "memory_type": memory.memory_type,
                        "content": memory.content,
                        "chunk_text": memory.chunk_text,
                        "evidence_snippet": memory.evidence_snippet,
                        "importance": memory.importance,
                        "confidence": memory.confidence,
                        "memory_hash": memory_hash,
                        "vector_datapoint_id": str(memory_id),
                        "embedding_model": embedding_model,
                        "created_at": now,
                        "updated_at": now,
                    },
                )
                row = cursor.fetchone()
        if row is None:
            raise RuntimeError("PostgreSQL did not return saved memory row.")
        return _stored_memory_from_row(row)


def build_memory_hash(patient_id: int, memory: ExtractedMemory) -> str:
    normalized_content = " ".join(memory.content.strip().lower().split())
    raw_value = f"{patient_id}:{memory.memory_category}:{memory.memory_type}:{normalized_content}"
    return sha256(raw_value.encode("utf-8")).hexdigest()


def _stored_memory_from_row(row) -> StoredMemory:
    (
        memory_id,
        patient_id,
        session_id,
        memory_category,
        memory_type,
        content,
        chunk_text,
        evidence_snippet,
        source_request_ids,
        source_chat_message_ids,
        importance,
        confidence,
        vector_datapoint_id,
        embedding_model,
    ) = row
    return StoredMemory.model_validate(
        {
            "memoryId": UUID(str(memory_id)),
            "patientId": patient_id,
            "sessionId": session_id,
            "memoryCategory": memory_category,
            "memoryType": memory_type,
            "content": content,
            "chunkText": chunk_text,
            "evidenceSnippet": evidence_snippet,
            "sourceRequestIds": list(source_request_ids),
            "sourceChatMessageIds": list(source_chat_message_ids),
            "importance": importance,
            "confidence": float(confidence),
            "vectorDatapointId": vector_datapoint_id,
            "embeddingModel": embedding_model,
        }
    )
