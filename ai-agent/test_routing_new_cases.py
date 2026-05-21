import os

import httpx

BASE_AG = "http://localhost:8000"
BASE_MW = "http://localhost:8002"

HEADERS_AG = {
    "X-Internal-Token": os.getenv("AGENT_INTERNAL_TOKEN", "YOUR_AGENT_INTERNAL_TOKEN"),
    "Content-Type": "application/json",
}

HEADERS_MW = {
    "X-Internal-Token": os.getenv("MEMORY_WORKER_INTERNAL_TOKEN", "local-outbound-token"),
    "Content-Type": "application/json",
}


def pretty(label, resp, expected_intent=None, expected_trace_contains=None):
    data = resp.json()
    d = data.get("data", {})

    intent = d.get("intent", "-")
    task_type = d.get("taskType", "-")
    trace = d.get("loopMeta", {}).get("loopTrace", [])
    response_text = d.get("responseText", "-")

    intent_ok = expected_intent is None or intent == expected_intent
    trace_ok = expected_trace_contains is None or all(node in trace for node in expected_trace_contains)

    status = "✅" if intent_ok and trace_ok else "❌"

    print(f"\n{'=' * 50}")
    print(f"[{label}] {resp.status_code} {status}")
    print(f"  intent    : {intent}")
    print(f"  taskType  : {task_type}")
    print(f"  loopTrace : {trace}")
    print(f"  response  : {response_text}")

    if not intent_ok:
        print(f"  ⚠ intent 기대값: {expected_intent}")

    if not trace_ok:
        print(f"  ⚠ trace 기대 노드: {expected_trace_contains}")

    return data


def plan(
    utterance,
    request_id=1,
    session_id=1001,
    patient_id=101,
    **kwargs,
):
    return {
        "requestId": request_id,
        "sessionId": session_id,
        "patientId": patient_id,
        "utterance": utterance,
        **kwargs,
    }


def post_plan(label, payload, **kwargs):
    resp = httpx.post(
        f"{BASE_AG}/agent/plan",
        json=payload,
        headers=HEADERS_AG,
        timeout=60,
    )

    return pretty(label, resp, **kwargs)


def check_health():
    print("=== 헬스체크 ===")

    agent_resp = httpx.get(f"{BASE_AG}/health", timeout=10)
    memory_resp = httpx.get(f"{BASE_MW}/health", timeout=10)

    print("ai-agent     :", agent_resp.json()["data"]["agentStatus"])
    print("memory-worker:", memory_resp.json()["data"]["status"])


def save_memory_session():
    """장기기억 테스트용 고향·취미 데이터 사전 저장"""
    payload = {
        "sessionId": 3001,
        "patientId": 101,
        "tabletId": "TAB-01",
        "bedStationId": 1,
        "startedAt": "2026-05-17T08:00:00+09:00",
        "endedAt": "2026-05-17T08:30:00+09:00",
        "messages": [
            {
                "chatMessageId": 10,
                "requestId": 10,
                "speaker": "USER",
                "text": "저는 고향이 전주예요. 그리고 독서랑 등산을 좋아해요.",
                "intent": None,
                "taskType": None,
                "createdAt": "2026-05-17T08:10:00+09:00",
            }
        ],
    }

    resp = httpx.post(
        f"{BASE_MW}/internal/api/v1/agent/memory/session",
        json=payload,
        headers=HEADERS_MW,
        timeout=60,
    )

    print(f"\n{'=' * 50}")
    print(f"[장기기억 사전 저장] {resp.status_code} {'✅' if resp.status_code == 202 else '❌'}")
    print(resp.json())

    return resp


def run_new_tests():
    # ── 1. 로봇 복귀 ─────────────────────────────────────────────────────────
    # 기존: DELIVER_OBJECT 계열만 테스트 → RETURN_HOME은 신규
    post_plan(
        "로봇 복귀",
        plan("로봇 제자리로 돌아가줘", request_id=101),
        expected_intent="RETURN_HOME",
        expected_trace_contains=["payload_build"],
    )

    # ── 2. 리모컨 배달 ────────────────────────────────────────────────────────
    # 기존: 물·칼 계열 → 리모컨(remote_control)은 신규 오브젝트
    post_plan(
        "리모컨 배달",
        plan("리모컨 좀 줘", request_id=102),
        expected_intent="DELIVER_OBJECT",
        expected_trace_contains=["fetch_object_policy"],
    )

    # ── 3. 현재 시간 (SYSTEM_TIME, LLM 응답 없이 결정론적 처리) ───────────────
    post_plan(
        "현재 시간 (SYSTEM_TIME)",
        plan("지금 몇 시야?", request_id=103),
        expected_intent="INFO_REQUEST",
    )

    # ── 4. 현재 날짜 (SYSTEM_TIME) ────────────────────────────────────────────
    post_plan(
        "현재 날짜 (SYSTEM_TIME)",
        plan("오늘 날짜가 뭐야?", request_id=104),
        expected_intent="INFO_REQUEST",
    )

    # ── 5. 주식 정보 (WEB_SEARCH, 금융 도메인) ────────────────────────────────
    post_plan(
        "주식 정보",
        plan("삼성전자 주가 얼마야?", request_id=105),
        expected_intent="INFO_REQUEST",
        expected_trace_contains=["internal_tool_execution"],
    )

    # ── 6. 스포츠 정보 (WEB_SEARCH, 스포츠 도메인) ───────────────────────────
    post_plan(
        "스포츠 정보",
        plan("오늘 기아타이거즈 경기 있어?", request_id=106),
        expected_intent="INFO_REQUEST",
        expected_trace_contains=["internal_tool_execution"],
    )

    # ── 7. 스태프 메시지 - 환자 질문 ─────────────────────────────────────────
    # 기존: 증상 기록 계열 → 의사에게 질문 전달은 신규
    post_plan(
        "스태프 메시지 - 환자 질문",
        plan("의사한테 퇴원이 언제냐고 물어봐줘", request_id=107),
        expected_intent="SAVE_STAFF_MESSAGE",
        expected_trace_contains=["payload_build"],
    )

    # ── 8. 스태프 메시지 - 증상 보고 ─────────────────────────────────────────
    post_plan(
        "스태프 메시지 - 증상",
        plan("왼쪽 발이 저리다고 기록해줘", request_id=108),
        expected_intent="SAVE_STAFF_MESSAGE",
        expected_trace_contains=["payload_build"],
    )

    # ── 9. 간호사 호출 - 다른 표현 ───────────────────────────────────────────
    post_plan(
        "간호사 호출 - 다른 표현",
        plan("너무 아파 지금 당장 간호사 와줘", request_id=109),
        expected_intent="CALL_NURSE",
        expected_trace_contains=["payload_build"],
    )

    # ── 10. 스몰톡 - 불만 ────────────────────────────────────────────────────
    post_plan(
        "스몰톡 - 불만",
        plan("밥이 너무 맛없어", request_id=110),
        expected_intent="SMALL_TALK",
    )

    # ── 11. 스몰톡 - 주제 요청 ───────────────────────────────────────────────
    post_plan(
        "스몰톡 - 주제 요청",
        plan("뭐 재미있는 거 없어?", request_id=111),
        expected_intent="SMALL_TALK",
    )

    # ── 12. 정책 차단 - 노트북 (RESTRICTED 또는 NOT_REGISTERED) ──────────────
    # 기존: 칼(DANGEROUS) → 노트북은 다른 차단 경로
    post_plan(
        "정책 차단 - 노트북",
        plan("노트북 가져다줘", request_id=112),
        expected_trace_contains=["fetch_object_policy", "finalization"],
    )

    # ── 13. 장기기억 조회 - 고향 / 취미 ─────────────────────────────────────
    # 기존: 부산 추억·주스 선호 → 고향·취미는 신규 쿼리
    post_plan(
        "장기기억 조회 - 고향",
        plan("제 고향이 어디라고 했었나요?", request_id=113, session_id=3001),
        expected_intent="SMALL_TALK",
        expected_trace_contains=["get_long_term_memory"],
    )

    # ── 14. 퀵 버튼 - EMERGENCY_STOP ─────────────────────────────────────────
    # 기존: CALL_NURSE 퀵 버튼 → EMERGENCY_STOP 퀵 버튼은 신규
    post_plan(
        "퀵 버튼 - EMERGENCY_STOP",
        {
            "requestId": 114,
            "sessionId": 1001,
            "patientId": 101,
            "inputType": "QUICK_BUTTON",
            "quickActionCode": "EMERGENCY_STOP",
            "utterance": "EMERGENCY_STOP",
        },
        expected_intent="EMERGENCY_STOP",
        expected_trace_contains=["payload_build"],
    )


if __name__ == "__main__":
    check_health()
    save_memory_session()
    run_new_tests()
