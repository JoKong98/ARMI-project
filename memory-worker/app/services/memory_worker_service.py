from __future__ import annotations

from dataclasses import dataclass

from app.clients.embedding_client import EmbeddingClient, MockEmbeddingClient
from app.clients.vector_search_client import MockVectorSearchClient, VectorSearchClient
from app.config import Settings
from app.schemas.memory import SessionMemoryMessage, SessionMemoryRequest, StoredMemory
from app.services.memory_extractor import MemoryExtractor, MockMemoryExtractor
from app.services.metadata_store import (
    InMemoryMetadataStore,
    MemoryMetadataStore,
    PostgresMetadataStore,
)
from app.validators.memory_validator import filter_valid_memories


@dataclass
class MemoryWorkerService:
    extractor: MemoryExtractor
    embedding_client: EmbeddingClient
    metadata_store: MemoryMetadataStore
    vector_search_client: VectorSearchClient

    def process_session_memory(self, request: SessionMemoryRequest) -> list[StoredMemory]:
        if not request.messages:
            return []

        transcript = build_transcript(request.messages)
        memories = filter_valid_memories(self.extractor.extract(request, transcript))
        stored_memories: list[StoredMemory] = []
        for memory in memories:
            stored = self.metadata_store.save(
                request=request,
                memory=memory,
                embedding_model=self.embedding_client.model_name,
            )
            embedding = self.embedding_client.embed(memory.chunk_text)
            self.vector_search_client.upsert(
                datapoint_id=stored.vector_datapoint_id,
                embedding=embedding,
                restricts={
                    "patient_id": [str(request.patient_id)],
                    "memory_category": [memory.memory_category],
                    "memory_type": [memory.memory_type],
                },
            )
            stored_memories.append(stored)
        return stored_memories


def build_transcript(messages: list[SessionMemoryMessage]) -> str:
    sorted_messages = sorted(messages, key=lambda message: message.created_at)
    return "\n".join(
        f"{message.speaker.upper()}: {message.text.strip()}"
        for message in sorted_messages
        if message.text and message.text.strip()
    )


def build_memory_worker_service(settings: Settings | None = None) -> MemoryWorkerService:
    settings = settings or Settings()
    if settings.memory_extractor_provider != "mock":
        raise ValueError(f"Unsupported memory extractor provider: {settings.memory_extractor_provider}")
    if settings.memory_embedding_provider != "mock":
        raise ValueError(f"Unsupported memory embedding provider: {settings.memory_embedding_provider}")
    if settings.memory_vector_store != "mock":
        raise ValueError(f"Unsupported memory vector store: {settings.memory_vector_store}")

    return MemoryWorkerService(
        extractor=MockMemoryExtractor(),
        embedding_client=MockEmbeddingClient(),
        metadata_store=build_metadata_store(settings),
        vector_search_client=MockVectorSearchClient(),
    )


def build_metadata_store(settings: Settings) -> MemoryMetadataStore:
    if settings.memory_metadata_store == "memory":
        return InMemoryMetadataStore()
    if settings.memory_metadata_store == "postgres":
        if not settings.memory_db_dsn:
            raise ValueError("MEMORY_DB_DSN is required when MEMORY_METADATA_STORE=postgres")
        return PostgresMetadataStore(settings.memory_db_dsn)
    raise ValueError(f"Unsupported memory metadata store: {settings.memory_metadata_store}")
