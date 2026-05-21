from __future__ import annotations

import logging
from dataclasses import dataclass

from app.clients.embedding_client import EmbeddingClient, build_embedding_client
from app.clients.spring_be_client import SpringBeClient, build_spring_be_client
from app.clients.vector_search_client import VectorSearchClient, build_vector_search_client
from app.config import Settings
from app.schemas.memory import MemoryQueryRequest, SessionMemoryMessage, SessionMemoryRequest, StoredMemory
from app.services.memory_extractor import MemoryExtractor, build_memory_extractor
from app.services.metadata_store import (
    InMemoryMetadataStore,
    MemoryMetadataStore,
    PostgresMetadataStore,
)
from app.validators.memory_validator import deduplicate_memories, filter_valid_memories

logger = logging.getLogger(__name__)


@dataclass
class MemoryWorkerService:
    extractor: MemoryExtractor
    embedding_client: EmbeddingClient
    metadata_store: MemoryMetadataStore
    vector_search_client: VectorSearchClient
    spring_be_client: SpringBeClient | None = None

    def process_session_memory(self, request: SessionMemoryRequest) -> list[StoredMemory]:
        if not request.messages:
            return []

        transcript = build_transcript(request.messages)
        raw_memories = self.extractor.extract(request, transcript)
        memories = deduplicate_memories(filter_valid_memories(raw_memories))
        logger.info(
            "sessionId=%s extracted=%d valid=%d",
            request.session_id, len(raw_memories), len(memories),
        )
        stored_memories: list[StoredMemory] = []
        for memory in memories:
            stored = self.metadata_store.save(
                request=request,
                memory=memory,
                embedding_model=self.embedding_client.model_name,
            )
            embedding = self.embedding_client.embed(memory.content)
            self.vector_search_client.upsert(
                datapoint_id=stored.vector_datapoint_id,
                embedding=embedding,
                restricts={
                    "patient_id": [str(request.patient_id)],
                    "memory_category": [memory.memory_category],
                    "memory_type": [memory.memory_type],
                },
            )
            logger.info(
                "Stored memory: category=%s type=%s importance=%s confidence=%s content=%s | chunkText=%s",
                memory.memory_category, memory.memory_type,
                memory.importance, memory.confidence, memory.content, memory.chunk_text,
            )
            if self.spring_be_client is not None:
                try:
                    self.spring_be_client.save_memory(stored, request)
                except Exception:
                    logger.exception(
                        "Failed to save memory to Spring BE: datapointId=%s",
                        stored.vector_datapoint_id,
                    )
            stored_memories.append(stored)
        return stored_memories


    def query_memories(self, request: MemoryQueryRequest) -> list[dict]:
        embedding = self.embedding_client.embed(
            request.query_text, task_type="RETRIEVAL_QUERY"
        )
        datapoint_ids = self.vector_search_client.find_nearest(
            embedding=embedding,
            patient_id=request.patient_id,
            top_k=request.top_k,
        )
        if not datapoint_ids:
            return []
        if self.spring_be_client is None:
            logger.warning("Spring BE client not configured; cannot fetch memory details.")
            return []
        try:
            return self.spring_be_client.get_memories(datapoint_ids)
        except Exception:
            logger.exception(
                "Failed to fetch memory details from Spring BE: patientId=%s datapointCount=%d",
                request.patient_id,
                len(datapoint_ids),
            )
            return []


def build_transcript(messages: list[SessionMemoryMessage]) -> str:
    sorted_messages = sorted(messages, key=lambda message: message.created_at)
    return "\n".join(
        f"[requestId={message.request_id}, chatMessageId={message.chat_message_id}] {message.speaker.upper()}: {message.text.strip()}"
        for message in sorted_messages
        if message.text and message.text.strip()
    )


def build_memory_worker_service(settings: Settings | None = None) -> MemoryWorkerService:
    settings = settings or Settings()

    return MemoryWorkerService(
        extractor=build_memory_extractor(settings),
        embedding_client=build_embedding_client(settings),
        metadata_store=build_metadata_store(settings),
        vector_search_client=build_vector_search_client(settings),
        spring_be_client=build_spring_be_client(settings),
    )


def build_metadata_store(settings: Settings) -> MemoryMetadataStore:
    if settings.memory_metadata_store == "memory":
        return InMemoryMetadataStore()
    if settings.memory_metadata_store == "postgres":
        if not settings.memory_db_dsn:
            raise ValueError("MEMORY_DB_DSN is required when MEMORY_METADATA_STORE=postgres")
        return PostgresMetadataStore(settings.memory_db_dsn)
    raise ValueError(f"Unsupported memory metadata store: {settings.memory_metadata_store}")
