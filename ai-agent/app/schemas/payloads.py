from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from app.schemas.base import CamelModel
from app.schemas.enums import Intent, SystemControlCommand, TaskType


class RobotTaskPayload(CamelModel):
    request_id: str
    session_id: str
    patient_id: str
    task_type: Literal["ROBOT_ACTION"]
    intent: Literal["DELIVER_OBJECT", "RETURN_HOME"]
    target_object: str | None = None
    target_location_hint: str | None = None
    handover_target_location: str | None = None
    urgency: str
    mission_id: str | None = None
    policy_info: dict[str, Any] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RequestRecordPayload(CamelModel):
    request_id: str
    session_id: str
    patient_id: str
    task_type: TaskType
    intent: Intent
    mission_type: str
    original_utterance: str
    target_object: str | None = None
    normalized_target_object: str | None = None
    urgency: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class StaffPayload(CamelModel):
    request_id: str
    session_id: str
    patient_id: str
    task_type: Literal["STAFF_MESSAGE"]
    intent: Literal["SAVE_STAFF_MESSAGE"]
    message_type: str
    category: str
    raw_text: str
    content: str
    body_part: str | None = None
    urgency: str
    original_utterance: str
    target_role: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class NurseCallPayload(CamelModel):
    request_id: str
    session_id: str
    patient_id: str
    task_type: Literal["NURSE_CALL"]
    intent: Literal["CALL_NURSE"]
    reason: str
    urgency: str
    original_utterance: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class SystemControlPayload(CamelModel):
    request_id: str
    session_id: str
    patient_id: str
    task_type: Literal["SYSTEM_CONTROL"]
    intent: Literal["EMERGENCY_STOP"]
    control_type: SystemControlCommand
    reason: str
    urgency: str
    original_utterance: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class PayloadEnvelope(CamelModel):
    robot_task_payload: RobotTaskPayload | None = None
    request_record_payload: RequestRecordPayload | None = None
    staff_payload: StaffPayload | None = None
    nurse_call_payload: NurseCallPayload | None = None
    system_control_payload: SystemControlPayload | None = None


def empty_payload() -> dict[str, Any | None]:
    return {
        "robot_task_payload": None,
        "request_record_payload": None,
        "staff_payload": None,
        "nurse_call_payload": None,
        "system_control_payload": None,
    }
