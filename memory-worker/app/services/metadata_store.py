from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol
from uuid import uuid4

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
