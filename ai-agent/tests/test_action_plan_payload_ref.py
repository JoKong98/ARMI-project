from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app
from app.schemas.payloads import empty_payload
from app.validators.action_validator import validate_action_plan
from tests.test_agent_plan_delivery import AGENT_PLAN_PATH, base_request

client = TestClient(app)


def test_action_plan_payload_refs_match_payload_keys() -> None:
    for utterance in [
        "휴대폰 줘",
        "제자리로 돌아가",
        "오른쪽 팔이 불편한데 기록해줘",
        "간호사 불러줘",
        "멈춰",
    ]:
        data = client.post(AGENT_PLAN_PATH, json=base_request(utterance)).json()["data"]
        for action in data["actionPlan"]:
            payload_ref = action["payloadRef"]
            assert payload_ref in data["payload"]
            assert data["payload"][payload_ref] is not None


def test_runtime_tools_are_never_action_types() -> None:
    for utterance in [
        "휴대폰 줘",
        "오늘 날씨 알려줘",
        "오른쪽 팔이 불편한데 기록해줘",
        "간호사 불러줘",
        "멈춰",
        "약 가져다줘",
        "노트북 가져다줘",
    ]:
        data = client.post(AGENT_PLAN_PATH, json=base_request(utterance)).json()["data"]
        assert all(
            action["actionType"] not in {"GET_RECENT_CONTEXT", "GET_OBJECT_POLICY", "WEB_SEARCH"}
            for action in data["actionPlan"]
        )


def test_action_plan_validator_rejects_null_payload_ref() -> None:
    action_plan = [
        {
            "actionType": "INVOKE_CONTROL_PC",
            "actionCategory": "COMMAND",
            "executionMode": "ASYNC",
            "payloadRef": "robotTaskPayload",
        }
    ]

    with pytest.raises(ValueError):
        validate_action_plan(action_plan, empty_payload())


def test_action_plan_validator_rejects_runtime_tool_action_type() -> None:
    action_plan = [
        {
            "actionType": "GET_OBJECT_POLICY",
            "actionCategory": "COMMAND",
            "executionMode": "SYNC",
            "payloadRef": "robotTaskPayload",
        }
    ]

    with pytest.raises(ValidationError):
        validate_action_plan(action_plan, {"robot_task_payload": {"task_type": "DELIVER_OBJECT"}})


def test_no_direct_db_or_control_pc_execution_client_exists() -> None:
    root = Path(__file__).resolve().parents[1] / "app"
    source = "\n".join(path.read_text(encoding="utf-8") for path in root.rglob("*.py"))
    forbidden_snippets = [
        "redis.Redis(",
        "psycopg",
        "sqlalchemy.create_engine",
        "/control-pc",
        "TRIGGER_EMERGENCY_STOP",
    ]
    for snippet in forbidden_snippets:
        assert snippet not in source
