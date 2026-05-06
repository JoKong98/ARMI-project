from __future__ import annotations

from app.builders.action_plan_builder import build_action_plan
from app.builders.payload_builder import build_payloads
from app.validators.task_intent_validator import (
    guard_task_intent_pair,
    is_valid_task_intent_pair,
)


def test_valid_task_intent_pairs_are_accepted() -> None:
    assert is_valid_task_intent_pair("ROBOT_ACTION", "DELIVER_OBJECT")
    assert is_valid_task_intent_pair("STAFF_MESSAGE", "SAVE_STAFF_MESSAGE")
    assert is_valid_task_intent_pair("INFO_REQUEST", "INFO_REQUEST")
    assert is_valid_task_intent_pair("FALLBACK", "UNKNOWN")


def test_non_execution_pair_can_be_repaired() -> None:
    result = guard_task_intent_pair("SMALL_TALK", "INFO_REQUEST")

    assert result.valid is True
    assert result.repaired is True
    assert result.task_type == "INFO_REQUEST"
    assert result.intent == "INFO_REQUEST"


def test_execution_pair_mismatch_requires_fallback() -> None:
    result = guard_task_intent_pair("FALLBACK", "DELIVER_OBJECT")

    assert result.valid is False
    assert result.fallback_required is True
    assert result.task_type == "FALLBACK"
    assert result.intent == "UNKNOWN"


def test_invalid_execution_pair_never_builds_payload_or_action_plan() -> None:
    state = {
        "agent_state": "SUCCESS",
        "task_type": "FALLBACK",
        "intent": "DELIVER_OBJECT",
        "request_id": "REQ-INVALID",
        "session_id": "SESSION-INVALID",
        "patient_id": "PATIENT-INVALID",
        "utterance": "휴대폰 가져다줘",
        "entities": {"target_object": "휴대폰"},
        "metadata": {},
    }

    assert build_payloads(state) == {
        "robot_task_payload": None,
        "request_record_payload": None,
        "staff_payload": None,
        "nurse_call_payload": None,
        "system_control_payload": None,
    }
    assert build_action_plan(state) == []
