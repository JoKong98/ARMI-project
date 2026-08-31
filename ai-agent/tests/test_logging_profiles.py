from __future__ import annotations

import logging

import pytest

from app.monitoring.log_config import (
    body_logging_enabled,
    detailed_node_logging_enabled,
    log_profile,
    logging_enabled,
)
from app.monitoring.loop_logger import log_node_input, log_plan_event


def test_dev_is_default_logging_profile(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AGENT_LOG_PROFILE", raising=False)
    monkeypatch.delenv("AGENT_LOOP_MONITORING", raising=False)
    monkeypatch.delenv("AGENT_LOG_NODE_EVENTS", raising=False)

    assert log_profile() == "dev"
    assert logging_enabled() is True
    assert detailed_node_logging_enabled() is True
    assert body_logging_enabled() is False


def test_prod_profile_emits_one_completion_summary_without_patient_identifiers(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("AGENT_LOG_PROFILE", "prod")
    monkeypatch.delenv("AGENT_LOOP_MONITORING", raising=False)
    caplog.set_level(logging.INFO, logger="app.monitoring.loop_logger")
    request = {
        "request_id": "req-1",
        "trace_id": "trace-1",
        "session_id": "session-sensitive",
        "patient_id": "patient-sensitive",
        "utterance": "sensitive utterance",
        "input_type": "VOICE",
    }
    state = {
        "request_id": "req-1",
        "trace_id": "trace-1",
        "session_id": "session-sensitive",
        "patient_id": "patient-sensitive",
        "agent_state": "SUCCESS",
        "task_type": "SMALL_TALK",
        "intent": "SMALL_TALK",
        "loop_trace": ["state_init", "router", "finalization"],
        "llm_call_count": 1,
        "runtime_tool_call_count": 0,
        "final_reason": "SUCCESS",
    }

    log_plan_event("start", request, state=state, elapsed_ms=0, success=True)
    log_node_input("router", state)
    log_plan_event("end", request, state=state, elapsed_ms=100, success=True)

    records = [record for record in caplog.records if record.name == "app.monitoring.loop_logger"]
    assert len(records) == 1
    record = records[0]
    assert record.event == "agent.request.completed"
    assert record.requestId == "req-1"
    assert record.traceId == "trace-1"
    assert record.llmCallCount == 1
    assert record.nodeCount == 3
    assert not hasattr(record, "sessionId")
    assert not hasattr(record, "patientId")
    assert "sensitive utterance" not in record.getMessage()


def test_off_profile_disables_logs(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("AGENT_LOG_PROFILE", "off")
    monkeypatch.delenv("AGENT_LOOP_MONITORING", raising=False)
    caplog.set_level(logging.INFO, logger="app.monitoring.loop_logger")

    log_plan_event("end", {"request_id": "req-1"}, elapsed_ms=10, success=True)

    assert not caplog.records
