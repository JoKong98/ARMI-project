from __future__ import annotations

from datetime import datetime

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
