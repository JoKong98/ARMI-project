from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.test_agent_plan_delivery import AGENT_PLAN_PATH, base_request

BANNED_COMPLETION_CLAIMS = (
    "저장 완료",
    "기록 완료",
    "호출 완료",
    "간호사를 호출했습니다",
    "로봇이 실행했습니다",
    "로봇 실행 완료",
    "가져다드렸습니다",
    "전달 완료",
)

client = TestClient(app)


@pytest.mark.parametrize(
    "utterance",
    [
        "휴대폰 줘",
        "제자리로 돌아가",
        "오른쪽 팔이 불편한데 기록해줘",
        "간호사 불러줘",
        "멈춰",
        "오늘 날씨 알려줘",
        "무슨 말인지 모르겠어",
    ],
)
def test_agent_plan_response_text_is_present_and_not_completion_claim(
    utterance: str,
) -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request(utterance))

    assert response.status_code == 200
    response_text = response.json()["data"]["responseText"]
    assert response_text
    assert all(claim not in response_text for claim in BANNED_COMPLETION_CLAIMS)
