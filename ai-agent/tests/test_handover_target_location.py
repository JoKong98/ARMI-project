from __future__ import annotations

import pytest

from app.builders.payload_builder import build_payloads
from app.schemas.payloads import (
    ALLOWED_HANDOVER_TARGET_LOCATIONS,
    DEFAULT_HANDOVER_TARGET_LOCATION,
    RobotTaskPayload,
)


def _delivery_state(handover_target_location: str | None = None) -> dict:
    entities = {"target_object": "cell_phone"}
    if handover_target_location is not None:
        entities["handover_target_location"] = handover_target_location
    return {
        "agent_state": "SUCCESS",
        "task_type": "ROBOT_ACTION",
        "intent": "DELIVER_OBJECT",
        "request_id": "REQ-HANDOVER",
        "session_id": "SESSION-HANDOVER",
        "patient_id": "PATIENT-HANDOVER",
        "utterance": "bring my phone",
        "entities": entities,
        "metadata": {},
    }


def test_delivery_defaults_to_patient_hand_zone() -> None:
    payloads = build_payloads(_delivery_state())

    assert (
        payloads["robot_task_payload"]["handover_target_location"]
        == DEFAULT_HANDOVER_TARGET_LOCATION
    )


@pytest.mark.parametrize("location", sorted(ALLOWED_HANDOVER_TARGET_LOCATIONS))
def test_delivery_accepts_allowed_handover_locations(location: str) -> None:
    payloads = build_payloads(_delivery_state(location))

    assert payloads["robot_task_payload"]["handover_target_location"] == location


def test_delivery_falls_back_to_default_for_unknown_handover_location() -> None:
    payloads = build_payloads(_delivery_state("PATIENT_REACHABLE_AREA"))

    assert (
        payloads["robot_task_payload"]["handover_target_location"]
        == DEFAULT_HANDOVER_TARGET_LOCATION
    )


def test_robot_task_payload_rejects_unknown_handover_location() -> None:
    with pytest.raises(ValueError, match="handoverTargetLocation must be one of"):
        RobotTaskPayload.model_validate(
            {
                "taskType": "ROBOT_ACTION",
                "intent": "DELIVER_OBJECT",
                "targetObject": "cell_phone",
                "targetLocationHint": None,
                "handoverTargetLocation": "PATIENT_REACHABLE_AREA",
                "urgency": "NORMAL",
                "patientId": "PATIENT-HANDOVER",
                "sessionId": "SESSION-HANDOVER",
                "requestId": "REQ-HANDOVER",
                "metadata": {},
            }
        )
