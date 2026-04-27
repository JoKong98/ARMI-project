from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from app.schemas.base import CamelModel
from app.schemas.enums import Intent, SystemControlCommand, TaskType


class RobotTaskPayload(CamelModel):
    # TODO: Spring/Control PC 실행 계약 확정 후 robot task 세부 필드를 보강한다.
    request_id: str
    session_id: str
    patient_id: str
    task_type: Literal["DELIVER_OBJECT", "RETURN_HOME"]
    target_object: str | None = None
    command: Literal["RETURN_HOME"] | None = None
    object_id: str | None = None
    policy_version: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RequestRecordPayload(CamelModel):
    request_id: str
    session_id: str
    patient_id: str
    utterance: str
    task_type: TaskType
    intent: Intent
    target_object: str | None = None
    normalized_target_object: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class StaffPayload(CamelModel):
    # TODO: 의료진 메시지 severity/category 필드가 확정되면 명시 enum으로 분리한다.
    request_id: str
    session_id: str
    patient_id: str
    message: str
    body_part: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class NurseCallPayload(CamelModel):
    request_id: str
    session_id: str
    patient_id: str
    reason: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class SystemControlPayload(CamelModel):
    request_id: str
    session_id: str
    patient_id: str
    command: SystemControlCommand
    source: Literal["PATIENT_UTTERANCE"]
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
