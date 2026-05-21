from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, model_validator

from app.schemas.base import CamelModel
from app.schemas.enums import Intent, SystemControlCommand, TaskType

Identifier = int | str

DEFAULT_HANDOVER_TARGET_LOCATION = "patient_hand_zone"
ALLOWED_HANDOVER_TARGET_LOCATIONS = frozenset(
    {
        DEFAULT_HANDOVER_TARGET_LOCATION,
        "bed_left_side",
        "bed_right_side",
        "tray_zone",
    }
)


class RobotTaskPayload(CamelModel):
    task_type: Literal["ROBOT_ACTION"]
    intent: Literal["DELIVER_OBJECT", "RETURN_HOME"]
    target_object: str | None = None
    target_location_hint: str | None = None
    handover_target_location: str | None = None
    urgency: str
    patient_id: Identifier
    session_id: Identifier
    request_id: Identifier
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_intent_payload_contract(self) -> RobotTaskPayload:
        if self.intent == Intent.DELIVER_OBJECT.value:
            if not self.target_object or not str(self.target_object).strip():
                raise ValueError("robotTaskPayload.targetObject is required for DELIVER_OBJECT")
            if not self.handover_target_location or not self.handover_target_location.strip():
                raise ValueError(
                    "robotTaskPayload.handoverTargetLocation is required for DELIVER_OBJECT"
                )
            if self.handover_target_location not in ALLOWED_HANDOVER_TARGET_LOCATIONS:
                allowed = ", ".join(sorted(ALLOWED_HANDOVER_TARGET_LOCATIONS))
                raise ValueError(
                    f"robotTaskPayload.handoverTargetLocation must be one of: {allowed}"
                )
        return self


class RequestRecordPayload(CamelModel):
    task_type: TaskType
    intent: Intent
    mission_type: str
    original_utterance: str
    normalized_target_object: str | None = None
    urgency: str
    patient_id: Identifier
    session_id: Identifier
    request_id: Identifier
    metadata: dict[str, Any] = Field(default_factory=dict)


class StaffPayload(CamelModel):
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
    patient_id: Identifier
    session_id: Identifier
    request_id: Identifier
    metadata: dict[str, Any] = Field(default_factory=dict)


class NurseCallPayload(CamelModel):
    task_type: Literal["NURSE_CALL"]
    intent: Literal["CALL_NURSE"]
    call_type: str
    reason: str
    urgency: str
    original_utterance: str
    patient_id: Identifier
    session_id: Identifier
    request_id: Identifier
    metadata: dict[str, Any] = Field(default_factory=dict)


class SystemControlPayload(CamelModel):
    task_type: Literal["SYSTEM_CONTROL"]
    intent: Literal["EMERGENCY_STOP"]
    control_type: SystemControlCommand
    reason: str
    urgency: Literal["EMERGENCY"]
    original_utterance: str
    patient_id: Identifier
    session_id: Identifier
    request_id: Identifier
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
