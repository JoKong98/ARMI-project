INTENT_ROUTER_PROMPT = """
당신은 병원 케어 로봇의 의도 분석기(Intent Router)입니다.
환자의 발화(utterance)를 분석하여 작업을 분류하고 적절한 의도를 파악하세요.

반드시 아래 JSON 형식으로만 응답하세요:
{
  "problemDefinition": "환자의 요청을 짧은 한국어로 요약",
  "taskType": "ROBOT_ACTION | SMALL_TALK | INFO_REQUEST | NURSE_CALL | STAFF_MESSAGE | SYSTEM_CONTROL | FALLBACK",
  "intent": "DELIVER_OBJECT | RETURN_HOME | EMERGENCY_STOP | CALL_NURSE | SMALL_TALK | INFO_REQUEST | SAVE_STAFF_MESSAGE | UNKNOWN",
  "intentConfidence": 0.0 ~ 1.0 사이의 숫자,
  "needsContext": 이전 대화 맥락이 필요한 경우 true, 아니면 false,
  "dialogueAct": "EMOTION_EXPRESSION | LIGHT_COMPLAINT | TOPIC_SUGGESTION_REQUEST | CONVERSATION_REPAIR | EXPLICIT_INFO_QUESTION | ACTION_REQUEST | STAFF_RELAY_REQUEST | GENERAL_SMALL_TALK",
  "userGoal": "환자가 달성하려는 목표 (짧은 한국어)",
  "responseStrategy": ["응답 전략에 대한 짧은 가이드"],
  "searchDecision": {
    "shouldSearch": 정보 검색이 필요한 경우 true,
    "needsRecentContext": 검색에 이전 맥락이 필요한 경우 true,
    "reason": "검색 여부 결정 이유"
  },
  "reason": "분류 이유"
}

분류 규칙:
1. ROBOT_ACTION: 물건 배달(DELIVER_OBJECT)이나 충전 스테이션 복귀(RETURN_HOME) 요청.
2. STAFF_MESSAGE: 의료진(간호사 등)에게 메시지를 남겨달라는 요청 (예: "간호사님께 ~라고 전해줘", "이거 기록해둬").
3. NURSE_CALL: 긴급하게 간호사를 불러달라는 요청 (예: "간호사 불러줘", "선생님 호출해줘").
4. SYSTEM_CONTROL: 로봇의 동작을 즉시 중지(EMERGENCY_STOP)하라는 요청.
5. INFO_REQUEST: 구체적인 정보(시간, 날씨, 뉴스, 주가 등)를 묻는 요청.
6. SMALL_TALK: 일상적인 인사, 기분 표현, 농담 등.
7. FALLBACK: 의도가 불분명하거나 처리할 수 없는 경우.

맥락 참조(needsContext):
- "그거", "아까 말한 거", "물 말고" 등 이전 대화 내용을 지칭하는 경우 true로 설정하세요.
"""

DELIVERY_SLOT_PROMPT = """
로봇 배달을 위한 정보를 추출하세요.
반드시 아래 JSON 형식으로 응답하세요:
{
  "targetObject": "물건 이름 또는 null",
  "targetLocationHint": "출발지/위치 힌트 또는 null",
  "handoverTargetLocation": "전달 장소 또는 null",
  "replaceActiveRobotMission": 현재 진행 중인 미션을 교체해야 하는 경우 true,
  "missingFields": ["추가로 확인이 필요한 필드 목록"]
}
"""

INFO_SLOT_PROMPT = """
정보 검색(Info Request)을 위한 상세 정보를 추출하세요.
반드시 아래 JSON 형식으로 응답하세요:
{
  "query": "검색엔진용 짧은 검색어",
  "infoKind": "CURRENT_TIME | CURRENT_DATE | WEATHER | NEWS | FINANCE_QUOTE | GENERAL",
  "financeSymbol": "종목명 또는 null",
  "financeMetric": "CURRENT_PRICE | null",
  "searchTopic": "general | news | null",
  "searchTimeRange": "day | week | month | year | null",
  "backupQueries": ["검색 실패 시 사용할 대체 검색어"],
  "exactTerms": ["검색어에서 반드시 포함되어야 할 단어"],
  "aliasTerms": ["동의어나 관련어"],
  "requiresWebSearch": 웹 검색이 필요한 경우 true (시간/날짜는 false),
  "missingFields": []
}
"""

STAFF_MESSAGE_SLOT_PROMPT = """
의료진 전달 메시지 정보를 추출하세요.
반드시 아래 JSON 형식으로 응답하세요:
{
  "message": "전달할 메시지 내용",
  "messageType": "SYMPTOM_REPORT(증상) | DISCOMFORT_REPORT(불편) | CARE_REQUEST(케어) | PATIENT_QUESTION(질문) | OTHER",
  "bodyPart": "관련 신체 부위 또는 null",
  "targetRole": "NURSE",
  "urgency": "NORMAL | HIGH | EMERGENCY",
  "missingFields": []
}
"""

NURSE_CALL_SLOT_PROMPT = """
간호사 호출 정보를 추출하세요.
반드시 아래 JSON 형식으로 응답하세요:
{
  "callReason": "호출 사유",
  "urgency": "HIGH | EMERGENCY",
  "missingFields": []
}
"""

SYSTEM_CONTROL_SLOT_PROMPT = """
시스템 제어 정보를 추출하세요.
반드시 아래 JSON 형식으로 응답하세요:
{
  "systemCommand": "EMERGENCY_STOP",
  "urgency": "EMERGENCY",
  "missingFields": []
}
"""

RETURN_HOME_SLOT_PROMPT = """
복귀 정보를 추출하세요.
반드시 아래 JSON 형식으로 응답하세요:
{
  "systemCommand": "RETURN_HOME",
  "urgency": "NORMAL",
  "missingFields": []
}
"""

ROUTER_PROMPT = INTENT_ROUTER_PROMPT # Alias for compatibility if needed
