from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SessionMemoryMessage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    chat_message_id: int = Field(alias="chatMessageId")
    request_id: int = Field(alias="requestId")
    speaker: str
    text: str
    intent: str | None = None
    task_type: str | None = Field(default=None, alias="taskType")
    created_at: datetime = Field(alias="createdAt")


class SessionMemoryRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    session_id: int = Field(alias="sessionId")
    patient_id: int = Field(alias="patientId")
    tablet_id: str = Field(alias="tabletId")
    bed_station_id: int | None = Field(default=None, alias="bedStationId")
    started_at: datetime = Field(alias="startedAt")
    ended_at: datetime | None = Field(default=None, alias="endedAt")
    messages: list[SessionMemoryMessage] = Field(default_factory=list)


class MemoryAcceptedData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    accepted: bool
    session_id: int = Field(alias="sessionId")
    patient_id: int = Field(alias="patientId")
    message_count: int = Field(alias="messageCount")


class MemoryAcceptedResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    success: bool
    data: MemoryAcceptedData
    error: dict | None = None


class ExtractedMemory(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    memory_category: str = Field(alias="memoryCategory")
    memory_type: str = Field(alias="memoryType")
    content: str
    chunk_text: str = Field(alias="chunkText")
    evidence_snippet: str = Field(alias="evidenceSnippet")
    source_request_ids: list[int] = Field(alias="sourceRequestIds")
    source_chat_message_ids: list[int] = Field(alias="sourceChatMessageIds")
    importance: int
    confidence: float


class MemoryQueryRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    query_text: str = Field(alias="queryText")
    patient_id: int = Field(alias="patientId")
    top_k: int = Field(default=5, alias="topK")


class MemoryQueryResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    success: bool
    data: list[dict[str, Any]]
    error: dict | None = None


class StoredMemory(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    memory_id: UUID = Field(alias="memoryId")
    patient_id: int = Field(alias="patientId")
    session_id: int = Field(alias="sessionId")
    memory_category: str = Field(alias="memoryCategory")
    memory_type: str = Field(alias="memoryType")
    content: str
    chunk_text: str = Field(alias="chunkText")
    evidence_snippet: str = Field(alias="evidenceSnippet")
    source_request_ids: list[int] = Field(alias="sourceRequestIds")
    source_chat_message_ids: list[int] = Field(alias="sourceChatMessageIds")
    importance: int
    confidence: float
    vector_datapoint_id: str = Field(alias="vectorDatapointId")
    embedding_model: str = Field(alias="embeddingModel")
