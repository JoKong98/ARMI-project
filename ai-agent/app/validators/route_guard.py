from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

from app.schemas.enums import Intent, TaskType


_PERSONAL_MEMORY_RECALL_RE = re.compile(
    r"내가\s+(?:\S+\s+){0,4}(갔던|했던|였던|먹었던|봤던|살았던|다녔던|다니던|다녀온|좋아했던|싫어했던|말했던|얘기했던|해봤던|가봤던|즐기던|경험했던)"
    r"|제가\s+(?:\S+\s+){0,4}(갔던|했던|였던|먹었던|봤던|살았던|다녔던|다니던|다녀온|좋아했던|싫어했던|말했던|얘기했던|해봤던|가봤던|즐기던|경험했던)"
    r"|너한테\s*(옛날에|예전에|전에)?\s*얘기했"
    r"|내가\s*(너한테|전에|예전에|옛날에)\s*얘기"
    r"|내가\s+뭐라고\s+했"
    r"|내가\s+뭘?\s*좋아한다고\s*했"
    r"|(?:아빠|엄마|부모님|형|언니|오빠|동생|할머니|할아버지|친구|남편|아내|와이프)(?:랑|와|과|하고)\s+(?:\S+\s+){0,4}(갔던|했던|먹었던|봤던|다녀온|다녔던|자주\s+갔던|함께\s+갔던)"
)


def is_personal_memory_recall(text: str) -> bool:
    normalized = text.lower().strip()
    normalized = " ".join(normalized.split())
    return bool(_PERSONAL_MEMORY_RECALL_RE.search(normalized))


@dataclass(frozen=True)
class RouteDecision:
    task_type: str
    intent: str
    entities: dict[str, Any]
    problem_definition: str
    required_outcome: str
    reason: str


STOP_KEYWORDS = ("멈춰", "멈춰줘", "멈춰 주세요", "중지", "정지", "그만", "스톱", "stop")
NURSE_CALL_KEYWORDS = (
    "간호사 불러",
    "간호사 호출",
    "선생님 불러",
    "선생님 호출",
    "사람 불러",
    "호출해",
    "호출 해",
    "지금 와달라고",
    "와달라고 해줘",
    "호출벨 눌러",
    "호출 벨 눌러",
    "콜벨 눌러",
)
STAFF_MESSAGE_KEYWORDS = (
    "기록해",
    "적어",
    "남겨",
    "전달해",
    "메모해",
    "물어봐",
    "회진 때",
    "말해줘",
    "알려줘야 해",
    "알려 줘야 해",
)
INFO_KEYWORDS = (
    "날씨",
    "뉴스",
    "오늘 날짜",
    "날짜",
    "시간",
    "정보",
    "경기",
    "일정",
    "주가",
    "환율",
    "스포츠",
    "e스포츠",
    "이스포츠",
    "정치",
    "국제",
    "국제 정세",
    "국제정세",
    "사회 이슈",
    "사회이슈",
    "경제",
    "주식",
    "코스피",
    "코스닥",
    "증시",
    "금리",
)
INFO_REQUEST_KEYWORDS = (
    "알려",
    "말해",
    "검색",
    "뭐야",
    "뭔지",
    "몇 시",
    "몇시",
    "며칠",
    "어때",
    "궁금",
    "보여줘",
    "찾아줘",
    "찾아 줘",
    "찾아봐",
    "찾아 봐",
    "찾아달",
    "찾아 달",
    "누구",
    "누구랑",
    "누구와",
)
INFO_SEARCH_FOLLOW_UP_KEYWORDS = (
    "다시 찾아",
    "다시 검색",
    "재검색",
    "검색해",
    "검색 해",
    "찾아봐",
    "찾아 봐",
    "찾아달",
    "찾아 달",
    "네가 찾아",
    "니가 찾아",
    "너가 찾아",
    "너보고 찾아",
    "찾으라고",
    "찾아달라고",
    "찾아 달라고",
)
INFO_CONTEXT_FAILURE_KEYWORDS = (
    "검색",
    "찾아",
    "정보",
    "결과",
    "확인하지 못",
    "확인 못",
    "충분히 확인",
    "다시 찾아",
    "다시 검색",
    "키워드",
    "구체적으로",
)
EXTERNAL_KNOWLEDGE_KEYWORDS = (
    "오늘",
    "지금",
    "요즘",
    "최근",
    "최신",
    "유행",
    "트렌드",
    "가격",
    "얼마",
    "주식",
    "코인",
    "환율",
    "경기",
    "일정",
    "날씨",
    "뉴스",
    "뜻",
    "의미",
    "설명",
    "비교",
    "뭐야",
    "뭔지",
    "어때",
    "알아",
    "먹어도 돼",
    "먹어도 되나",
    "괜찮아",
)
CURRENT_TIME_KEYWORDS = ("지금 몇 시", "지금 몇시", "몇 시야", "몇시야", "현재 시간")
CURRENT_DATE_KEYWORDS = ("오늘 날짜", "오늘 며칠", "며칠이야", "무슨 날짜")
CURRENT_INFO_TIME_KEYWORDS = ("오늘", "지금", "최신", "최근", "요즘")
CURRENT_INFO_TOPIC_KEYWORDS = (
    "경기",
    "일정",
    "뉴스",
    "날씨",
    "주가",
    "환율",
    "시세",
    "현재가",
    "스포츠",
    "e스포츠",
    "이스포츠",
    "정치",
    "국제",
    "국제 정세",
    "국제정세",
    "사회 이슈",
    "사회이슈",
    "경제",
    "코스피",
    "코스닥",
    "증시",
)
OPINION_OR_RECOMMENDATION_KEYWORDS = (
    "추천해줘",
    "추천해",
    "추천 좀",
    "뭐 할까",
    "뭐하지",
    "뭐 하면",
    "의견",
    "네 생각",
    "니 생각",
    "너 생각",
    "어떻게 생각",
    "어찌 생각",
)
SMALL_TALK_KEYWORDS = (
    "심심해",
    "답답해",
    "이야기하자",
    "얘기하자",
    "대화하자",
    "말동무",
    "테스트 요청",
    *OPINION_OR_RECOMMENDATION_KEYWORDS,
)
COMPLAINT_KEYWORDS = (
    "이상하",
    "구려",
    "별로",
    "엉망",
    "틀렸",
    "오류",
    "버그",
    "왜 이래",
    "제대로",
    "말이 안",
    "답변 퀄리티",
    "답변 품질",
)
STAFF_TARGET_KEYWORDS = ("의사", "의사선생님", "담당의", "주치의", "간호사", "의료진", "회진")
STAFF_RELAY_KEYWORDS = (
    "물어봐줘",
    "물어보고 싶",
    "전달해줘",
    "전해줘",
    "기록해줘",
    "메모해줘",
    "남겨줘",
    "회진 때 물어",
)
PERSONAL_MEDICAL_KEYWORDS = (
    "퇴원",
    "수술 후",
    "수술하고",
    "먹어도 돼",
    "먹어도 되나",
    "먹어도 될까",
    "먹어야 해",
    "먹어야 돼",
    "먹어야 하나",
    "언제까지 먹",
    "계속 먹",
    "안 먹으면",
    "끊어도",
    "중단해도",
    "복용 기간",
    "복용기간",
    "빼먹으면",
    "복용해도",
    "처방",
    "검사 결과",
    "담당의",
)
PERSONAL_PRONOUNS = ("나 ", "나는", "나도", "내 ", "내가", "저 ", "저는", "제가", "제 ")
FINANCE_QUOTE_KEYWORDS = ("주식", "주가", "현재가", "종가", "시세", "stock", "ticker")
SYMPTOM_REPORT_KEYWORDS = (
    "아파",
    "아픈",
    "통증",
    "불편",
    "뻐근",
    "쑤셔",
    "쑤시는",
    "어지러",
    "메스꺼",
    "답답",
    "열이",
    "숨쉬기 힘들어",
    "속이 안 좋아",
    "속이 안좋아",
)
URGENT_SYMPTOM_KEYWORDS = (
    "못 참",
    "못참",
    "숨쉬기 힘들어",
    "숨이 차",
    "가슴이 아파",
    "너무 아파",
    "심하게 아파",
    "극심한 통증",
)
INFO_QUESTION_KEYWORDS = (
    "뭐야",
    "왜",
    "원인",
    "무슨 뜻",
    "어때",
    "알아",
    "얼마",
    "몇",
    "누구",
    "누구랑",
    "누구와",
    "설명",
)
CONTEXT_REFERENCE_PATTERNS = (
    r"(?<![0-9a-z가-힣])(그거|저거|이거)(?:를|을|는|은|가|이|로|랑|와|야|죠|지|요)?(?![0-9a-z가-힣])",
    r"아까\s*말한",
    r"(?<![0-9a-z가-힣])방금(?![0-9a-z가-힣])",
    r"그\s*물건",
    r"저\s*물건",
)
DELIVERY_KEYWORDS = (
    "가져다줘",
    "가져다 줘",
    "가져와줘",
    "가져와 줘",
    "갖다줘",
    "갖다 줘",
    "집어줘",
    "집어 줘",
    "건네줘",
    "건네 줘",
)
GENERIC_DELIVERY_SUFFIXES = ("줘", "주세요")
RETURN_HOME_KEYWORDS = (
    "제자리",
    "제 자리",
    "복귀",
    "원위치",
    "돌아가줘",
    "돌아와줘",
    "돌아가 줘",
    "돌아와 줘",
)
DELIVERY_REMOVE_TOKENS = (
    "가져다줘",
    "가져다 줘",
    "가져와줘",
    "가져와 줘",
    "갖다줘",
    "갖다 줘",
    "집어줘",
    "집어 줘",
    "건네줘",
    "건네 줘",
    "주세요",
    "줘",
    "좀",
)
PARTICLES = ("을", "를", "이", "가", "은", "는", "좀")


def route_override_for_text(
    text: str,
    entities: dict[str, Any] | None = None,
) -> RouteDecision | None:
    normalized = normalize_text(text)
    base_entities = entities or {}

    if is_emergency_stop_text(normalized):
        return RouteDecision(
            task_type=TaskType.SYSTEM_CONTROL.value,
            intent=Intent.EMERGENCY_STOP.value,
            entities={**base_entities, "system_command": "EMERGENCY_STOP"},
            problem_definition="환자가 현재 동작의 중지를 요청했다.",
            required_outcome="Spring이 Control PC 중지 명령을 실행할 수 있는 payload 생성",
            reason="keyword:emergency_stop",
        )

    if is_nurse_call_text(normalized):
        return RouteDecision(
            task_type=TaskType.NURSE_CALL.value,
            intent=Intent.CALL_NURSE.value,
            entities={**base_entities, "call_reason": text},
            problem_definition="환자가 명시적으로 간호사 또는 보호 인력 호출을 요청했다.",
            required_outcome="Spring이 간호사 호출 이벤트를 생성할 수 있는 payload 생성",
            reason="keyword:nurse_call",
        )

    if requires_staff_message_routing(normalized):
        return RouteDecision(
            task_type=TaskType.STAFF_MESSAGE.value,
            intent=Intent.SAVE_STAFF_MESSAGE.value,
            entities={
                **base_entities,
                "message": text,
                "target_role": extract_staff_target_role(normalized),
                "message_type": (
                    infer_symptom_message_type(normalized)
                    if is_symptom_report_text(normalized)
                    else "PATIENT_QUESTION"
                ),
                "body_part": infer_body_part(normalized),
                "urgency": (
                    infer_symptom_urgency(normalized)
                    if is_symptom_report_text(normalized)
                    else "NORMAL"
                ),
            },
            problem_definition="환자가 의료진에게 전달하거나 확인받고 싶은 내용을 남기려 한다.",
            required_outcome="Spring용 staff message payload를 생성한다.",
            reason="keyword:staff_message_priority",
        )

    if is_staff_message_text(normalized):
        return RouteDecision(
            task_type=TaskType.STAFF_MESSAGE.value,
            intent=Intent.SAVE_STAFF_MESSAGE.value,
            entities={
                **base_entities,
                "message": text,
                "target_role": extract_staff_target_role(normalized),
            },
            problem_definition="환자가 의료진에게 전달할 내용을 기록해달라고 요청했다.",
            required_outcome="Spring이 staff message를 저장할 수 있는 payload 생성",
            reason="keyword:staff_message",
        )

    if is_return_home_text(normalized):
        return RouteDecision(
            task_type=TaskType.ROBOT_ACTION.value,
            intent=Intent.RETURN_HOME.value,
            entities=base_entities,
            problem_definition="환자가 로봇 복귀를 요청했다.",
            required_outcome="Spring이 로봇 복귀 mission을 실행할 수 있는 payload 생성",
            reason="keyword:return_home",
        )

    if is_object_delivery_text(normalized):
        target_object = extract_target_object(normalized)
        if target_object:
            return RouteDecision(
                task_type=TaskType.ROBOT_ACTION.value,
                intent=Intent.DELIVER_OBJECT.value,
                entities={**base_entities, "target_object": target_object},
                problem_definition="환자가 특정 물품 전달을 요청했다.",
                required_outcome="Spring이 로봇 물품 전달 mission을 실행할 수 있는 payload 생성",
                reason="keyword:object_delivery",
            )

    if is_opinion_or_recommendation_chat(normalized):
        return RouteDecision(
            task_type=TaskType.SMALL_TALK.value,
            intent=Intent.SMALL_TALK.value,
            entities=base_entities,
            problem_definition="환자가 의견, 생각, 추천 등 가벼운 대화를 요청했다.",
            required_outcome="현재 발화에 맞춰 짧은 자연어 응답 생성",
            reason="keyword:opinion_or_recommendation_small_talk",
        )

    if is_info_request_text(normalized):
        info_kind = None
        problem_definition = "환자가 정보성 답변을 요청했다."
        required_outcome = "정보 검색 결과를 바탕으로 응답 생성"
        if is_current_time_request(normalized):
            info_kind = "CURRENT_TIME"
            required_outcome = "요청 시각 또는 서버 현재 시각을 바탕으로 현재 시간 응답 생성"
        elif is_current_date_request(normalized):
            info_kind = "CURRENT_DATE"
            required_outcome = "요청 시각 또는 서버 현재 시각을 바탕으로 오늘 날짜 응답 생성"
        if is_finance_quote_request(normalized):
            info_kind = "FINANCE_QUOTE"
            problem_definition = "환자가 주가, 지수, 환율 같은 금융 숫자 정보를 요청했다."
            required_outcome = "검색 결과에서 종목과 현재가를 함께 확인하고, 확인되지 않으면 가격을 추정하지 않는다."
        return RouteDecision(
            task_type=TaskType.INFO_REQUEST.value,
            intent=Intent.INFO_REQUEST.value,
            entities={
                **base_entities,
                "query": text,
                "info_kind": info_kind,
                "finance_symbol": extract_finance_symbol(normalized) if info_kind == "FINANCE_QUOTE" else None,
                "finance_metric": "CURRENT_PRICE" if info_kind == "FINANCE_QUOTE" else None,
            },
            problem_definition=problem_definition,
            required_outcome=required_outcome,
            reason="keyword:info_request",
        )

    if is_small_talk_text(normalized):
        return RouteDecision(
            task_type=TaskType.SMALL_TALK.value,
            intent=Intent.SMALL_TALK.value,
            entities=base_entities,
            problem_definition="환자가 일반 대화 또는 정서적 대화를 요청했다.",
            required_outcome="자연어 응답 생성",
            reason="keyword:small_talk",
        )

    return None


def is_info_search_follow_up_text(text: str) -> bool:
    normalized = normalize_text(text)
    return any(keyword in normalized for keyword in INFO_SEARCH_FOLLOW_UP_KEYWORDS)


def recent_context_indicates_info_search(context: Any) -> bool:
    if not isinstance(context, list):
        return False
    for item in reversed(context[-8:]):
        if not isinstance(item, dict):
            continue
        text = normalize_text(str(item.get("text") or ""))
        if not text:
            continue
        if is_info_request_text(text):
            return True
        if any(keyword in text for keyword in INFO_CONTEXT_FAILURE_KEYWORDS):
            return True
    return False


def info_search_follow_up_decision(
    text: str,
    context: Any,
    entities: dict[str, Any] | None = None,
) -> RouteDecision | None:
    normalized = normalize_text(text)
    if not is_info_search_follow_up_text(normalized):
        return None
    if not recent_context_indicates_info_search(context):
        return None
    base_entities = entities or {}
    return RouteDecision(
        task_type=TaskType.INFO_REQUEST.value,
        intent=Intent.INFO_REQUEST.value,
        entities={**base_entities, "query": text, "needs_recent_context": True},
        problem_definition="환자가 직전 정보 검색 흐름에 대한 재검색 또는 정정을 요청했다.",
        required_outcome="최근 대화 문맥을 반영해 정보 검색을 다시 수행하고 응답 생성",
        reason="context:info_search_follow_up",
    )


def is_object_delivery_text(text: str) -> bool:
    normalized = normalize_text(text)
    # 다른 의도와 겹치는지 먼저 확인하여 오탐을 방지합니다.
    if (
        is_info_request_text(normalized)
        or is_staff_message_text(normalized)
        or is_nurse_call_text(normalized)
        or is_small_talk_text(normalized)
    ):
        return False

    # 물품 전달 요청은 반드시 추출된 물품명이 있어야 합니다.
    if not extract_target_object(normalized):
        return False

    # 명시적인 전달 키워드가 있거나, 일반적인 요청 접미사로 끝나는 경우 True를 반환합니다.
    return any(keyword in normalized for keyword in DELIVERY_KEYWORDS) or any(
        normalized.endswith(suffix) for suffix in GENERIC_DELIVERY_SUFFIXES
    )


def needs_recent_context(text: str) -> bool:
    normalized = normalize_text(text)
    return any(re.search(pattern, normalized) for pattern in CONTEXT_REFERENCE_PATTERNS)

def has_context_reference(text: str) -> bool:
    return needs_recent_context(text)

def is_context_reference_delivery_text(text: str) -> bool:
    normalized = normalize_text(text)
    return needs_recent_context(normalized) and any(
        keyword in normalized for keyword in (*DELIVERY_KEYWORDS, *GENERIC_DELIVERY_SUFFIXES)
    )

def extract_target_object(text: str) -> str:
    candidate = normalize_text(text)
    for token in DELIVERY_REMOVE_TOKENS:
        candidate = candidate.replace(token, " ")
    cleaned_tokens = []
    for token in candidate.split():
        if token in PARTICLES:
            continue
        cleaned_tokens.append(_strip_trailing_particle(token))
    return normalize_text(" ".join(cleaned_tokens))


def _strip_trailing_particle(token: str) -> str:
    for particle in ("을", "를", "이", "가", "은", "는"):
        if token.endswith(particle) and len(token) > len(particle):
            return token[: -len(particle)]
    return token


def is_return_home_text(text: str) -> bool:
    normalized = normalize_text(text)
    return any(keyword in normalized for keyword in RETURN_HOME_KEYWORDS)


def is_emergency_stop_text(text: str) -> bool:
    normalized = normalize_text(text)
    if normalized in STOP_KEYWORDS:
        return True
    tokens = normalized.split()
    # "로봇 멈춰" 와 같은 2-3 단어 조합을 고려합니다.
    if 1 < len(tokens) <= 3 and tokens[-1] in STOP_KEYWORDS:
        return True
    return False


def is_nurse_call_text(text: str) -> bool:
    normalized = normalize_text(text)
    if any(keyword in normalized for keyword in NURSE_CALL_KEYWORDS) or is_urgent_symptom_text(normalized):
        return True
    if _PHYSICAL_HELP_RE.search(normalized) and not any(kw in normalized for kw in DELIVERY_KEYWORDS):
        return True
    return False


def is_staff_message_text(text: str) -> bool:
    normalized = normalize_text(text)
    if requires_staff_message_routing(normalized):
        return True
    if not any(keyword in normalized for keyword in STAFF_MESSAGE_KEYWORDS):
        return False
    return bool(extract_staff_message_content(normalized))


_INFO_VERB_ENDING_RE = re.compile(
    r"(?:^|\s)(?:알려|설명해|검색해)\s*(?:줘|주세요|달라|달라고)?\s*$"
)
_INFO_VERB_FILLER_TOKENS = frozenset({"알려", "설명해", "검색해", "줘", "주세요", "달라", "달라고", "좀", "제발", "그냥"})
_PHYSICAL_HELP_RE = re.compile(r"도와\s*(?:줘|주세요|달라|달라고|주길|주면)")


def is_info_request_text(text: str) -> bool:
    normalized = normalize_text(text)
    if is_opinion_or_recommendation_chat(normalized):
        return False
    if _has_sports_query_signal(normalized) or _has_finance_query_signal(normalized):
        return True
    if _has_public_issue_query_signal(normalized):
        return True
    if is_current_time_request(normalized) or is_current_date_request(normalized):
        return True
    if is_finance_quote_request(normalized):
        return True
    if is_current_web_info_request(normalized):
        return True
    if _INFO_VERB_ENDING_RE.search(normalized):
        topic_tokens = [t for t in normalized.split() if t not in _INFO_VERB_FILLER_TOKENS]
        if len(topic_tokens) >= 2:
            return True
    if not any(keyword in normalized for keyword in INFO_KEYWORDS):
        return _looks_like_targeted_knowledge_question(normalized)
    if any(keyword in normalized for keyword in INFO_REQUEST_KEYWORDS):
        return True
    if _looks_like_targeted_knowledge_question(normalized):
        return True
    if requires_external_knowledge(normalized) and _is_explicit_information_question(text):
        return True
    return _looks_like_short_info_query(normalized)


def is_current_time_request(text: str) -> bool:
    normalized = normalize_text(text)
    return any(keyword in normalized for keyword in CURRENT_TIME_KEYWORDS)


def is_current_date_request(text: str) -> bool:
    normalized = normalize_text(text)
    return any(keyword in normalized for keyword in CURRENT_DATE_KEYWORDS)


def is_small_talk_text(text: str) -> bool:
    normalized = normalize_text(text)
    if is_opinion_or_recommendation_chat(normalized):
        return True
    if requires_external_knowledge(normalized):
        return False
    return any(keyword in normalized for keyword in SMALL_TALK_KEYWORDS) or is_service_complaint_text(
        normalized
    )


def is_opinion_or_recommendation_chat(text: str) -> bool:
    normalized = normalize_text(text)
    return any(keyword in normalized for keyword in OPINION_OR_RECOMMENDATION_KEYWORDS)


def _has_sports_query_signal(text: str) -> bool:
    return bool(
        re.search(
            r"(?:\bt1\b|\bdk\b|"
            r"\uacbd\uae30|"          # 경기
            r"\uc694\uc57d|"          # 요약
            r"\uc694\uc57d\ud574\uc8fc|"   # 요약해줘
            r"\uc2a4\ucf54\uc5b4|"    # 스코어
            r"\uc810\uc218|"          # 점수
            r"\uc2b9\ubd80|"          # 승부
            r"\ub9ac\uae30|"          # 리그
            r"\uc815\uaddc\ub9ac\uadf8|" # 정규리그
            r"\ud50c\ub808\uc774\uc624\ud504|" # 플레이오프
            r"\uc6b0\uc218|"
            r"\ud328\ubc30|"
            r"\uc131",
            text,
        )
    )


def _has_finance_query_signal(text: str) -> bool:
    return bool(
        re.search(
            r"(?:\uc8fc\uc2dd|"   # 주식
            r"\uc8fc\uac00|"      # 주가
            r"\uc2dc\uc138|"      # 시세
            r"\uac00\uaca9|"     # 가격
            r"\ud604\uc7ac\uac00|" # 현재가
            r"\uc885\ubaa9|"      # 종목
            r"\uc7ac\ud14c\ud06c|" # 재테크
            r"\ud22c\uc790|"      # 투자
            r"\uac70\ub798\ub7c9|" # 거래량
            r"\uc0bc\uc131\uc804\uc790|" # 삼성전자
            r"sk\ud558\uc774\ub2dd\uc2a4|" # sk하이닉스
            r"\ud604\ub300\ucc28)", # 현대차
            text,
        )
    )


def _has_sports_query_signal(text: str) -> bool:
    normalized = normalize_text(text)
    tokens = (
        "t1",
        "dk",
        "\uacbd\uae30",
        "\uc694\uc57d",
        "\uc694\uc57d\ud574\uc8fc",
        "\uc2a4\ucf54\uc5b4",
        "\uc810\uc218",
        "\uc2b9\ubd80",
        "\ub9ac\uae30",
        "\uc815\uaddc\ub9ac\uadf8",
        "\ud50c\ub808\uc774\uc624\ud504",
        "\uc6b0\uc218",
        "\ud328\ubc30",
        "\uc131",
    )
    return any(token in normalized for token in tokens)


def _has_public_issue_query_signal(text: str) -> bool:
    normalized = normalize_text(text)
    tokens = (
        "정치",
        "대통령",
        "국회",
        "정부",
        "정당",
        "선거",
        "사회 이슈",
        "사회이슈",
        "논란",
        "사건",
        "국제 정세",
        "국제정세",
        "국제",
        "해외 뉴스",
        "해외뉴스",
        "세계 뉴스",
        "세계뉴스",
        "경제",
        "증시",
        "코스피",
        "코스닥",
        "금리",
    )
    return any(token in normalized for token in tokens) and (
        any(keyword in normalized for keyword in INFO_REQUEST_KEYWORDS)
        or any(keyword in normalized for keyword in CURRENT_INFO_TIME_KEYWORDS)
        or _is_explicit_information_question(normalized)
        or _looks_like_short_info_query(normalized)
    )


def _has_finance_query_signal(text: str) -> bool:
    normalized = normalize_text(text)
    tokens = (
        "\uc8fc\uc2dd",
        "\uc8fc\uac00",
        "\uc2dc\uc138",
        "\uac00\uaca9",
        "\ud604\uc7ac\uac00",
        "\uc885\ubaa9",
        "\uc7ac\ud14c\ud06c",
        "\ud22c\uc790",
        "\uac70\ub798\ub7c9",
        "\uc0bc\uc131\uc804\uc790",
        "sk\ud558\uc774\ub2dd\uc2a4",
        "\ud604\ub300\ucc28",
    )
    return any(token in normalized for token in tokens)


def requires_external_knowledge(text: str) -> bool:
    normalized = normalize_text(text)
    if is_current_time_request(normalized) or is_current_date_request(normalized):
        return True
    if is_finance_quote_request(normalized):
        return True
    if is_current_web_info_request(normalized):
        return True
    if any(keyword in normalized for keyword in EXTERNAL_KNOWLEDGE_KEYWORDS):
        return True
    if _looks_like_targeted_knowledge_question(normalized):
        return True
    return False


def requires_staff_message_routing(text: str) -> bool:
    normalized = normalize_text(text)
    if is_urgent_symptom_text(normalized):
        return False
    if is_symptom_report_text(normalized):
        return True
    if any(keyword in normalized for keyword in STAFF_RELAY_KEYWORDS):
        return True
    if any(keyword in normalized for keyword in STAFF_TARGET_KEYWORDS) and any(
        keyword in normalized for keyword in ("물어", "전달", "전해", "기록", "메모", "남겨")
    ):
        return True
    return needs_medical_staff_followup(normalized)


def should_repair_nurse_call_to_staff_message(text: str) -> bool:
    normalized = normalize_text(text)
    if not requires_staff_message_routing(normalized):
        return False
    if is_urgent_symptom_text(normalized):
        return False
    if any(keyword in normalized for keyword in ("불러", "와달라고", "호출벨", "호출 벨", "콜벨")):
        return False
    return True


def needs_medical_staff_followup(text: str) -> bool:
    normalized = normalize_text(text)
    if any(keyword in normalized for keyword in PERSONAL_MEDICAL_KEYWORDS):
        if "약" in normalized or "복용" in normalized:
            return True
        if any(pronoun in normalized for pronoun in PERSONAL_PRONOUNS):
            return True
        if any(keyword in normalized for keyword in STAFF_TARGET_KEYWORDS):
            return True
    return False


def extract_staff_target_role(text: str) -> str:
    normalized = normalize_text(text)
    if any(keyword in normalized for keyword in ("의사", "의사선생님", "담당의", "주치의", "회진")):
        return "DOCTOR"
    return "NURSE"


def is_finance_quote_request(text: str) -> bool:
    normalized = normalize_text(text)
    if _has_finance_query_signal(normalized):
        return True
    if not any(keyword in normalized for keyword in FINANCE_QUOTE_KEYWORDS):
        return False
    return any(
        token in normalized
        for token in ("얼마", "몇", "현재가", "주가", "시세", "가격", "quote", "price")
    )


def extract_finance_symbol(text: str) -> str | None:
    normalized = normalize_text(text)
    candidate = normalized
    for token in (
        "오늘",
        "지금",
        "요즘",
        "최근",
        "현재",
        "주식",
        "주가",
        "현재가",
        "시세",
        "가격",
        "얼마야",
        "얼마",
        "몇",
        "알려줘",
        "알아",
        "어때",
    ):
        candidate = candidate.replace(token, " ")
    candidate = normalize_text(candidate)
    return candidate or None


def is_symptom_report_text(text: str) -> bool:
    normalized = normalize_text(text)
    if _is_explicit_information_question(normalized):
        return False
    strong_keywords = tuple(keyword for keyword in SYMPTOM_REPORT_KEYWORDS if keyword != "불편")
    if any(keyword in normalized for keyword in strong_keywords):
        return True
    if "불편" not in normalized:
        return False
    return bool(
        infer_body_part(normalized)
        or any(keyword in normalized for keyword in ("몸", "속", "아파", "쑤셔", "뻐근", "메스꺼", "어지러", "답답"))
    )


def is_urgent_symptom_text(text: str) -> bool:
    normalized = normalize_text(text)
    return any(keyword in normalized for keyword in URGENT_SYMPTOM_KEYWORDS)


def infer_symptom_message_type(text: str) -> str:
    normalized = normalize_text(text)
    if any(keyword in normalized for keyword in ("어지러", "메스꺼", "숨", "열", "속이 안 좋아", "속이 안좋아")):
        return "SYMPTOM_REPORT"
    if any(keyword in normalized for keyword in ("불편", "뻐근", "쑤셔", "쑤시는")):
        return "DISCOMFORT_REPORT"
    return "SYMPTOM_REPORT"


def infer_symptom_urgency(text: str) -> str:
    normalized = normalize_text(text)
    if any(keyword in normalized for keyword in ("숨쉬기 힘들어", "숨이 차", "가슴이 아파")):
        return "EMERGENCY"
    if is_urgent_symptom_text(normalized):
        return "HIGH"
    return "NORMAL"


def infer_body_part(text: str) -> str | None:
    normalized = normalize_text(text)
    for body_part in ("허리", "배", "속", "가슴", "머리", "목", "어깨", "등", "무릎", "다리"):
        if body_part in normalized:
            return body_part
    return None


def _is_explicit_information_question(text: str) -> bool:
    normalized = normalize_text(text)
    if "?" in text:
        return True
    return any(keyword in normalized for keyword in INFO_QUESTION_KEYWORDS)


def is_service_complaint_text(text: str) -> bool:
    normalized = normalize_text(text)
    return any(keyword in normalized for keyword in COMPLAINT_KEYWORDS)


def extract_staff_message_content(text: str) -> str:
    candidate = normalize_text(text)
    for keyword in STAFF_MESSAGE_KEYWORDS:
        candidate = candidate.replace(keyword, " ")
    return normalize_text(candidate)


def normalize_text(text: str) -> str:
    # .lower()를 추가하여 대소문자를 통일하고, 양 끝의 불필요한 문자를 제거합니다.
    normalized = text.lower().strip(" .,!?\t\r\n")
    return " ".join(normalized.split())


def is_current_web_info_request(text: str) -> bool:
    normalized = normalize_text(text)
    has_topic = any(keyword in normalized for keyword in CURRENT_INFO_TOPIC_KEYWORDS)
    if not has_topic:
        return False
    has_time_signal = any(keyword in normalized for keyword in CURRENT_INFO_TIME_KEYWORDS)
    if _is_explicit_information_question(normalized):
        return True
    return has_time_signal and any(
        keyword in normalized for keyword in ("누구", "누구랑", "누구와", "일정", "얼마", "어때")
    )


def _looks_like_short_info_query(text: str) -> bool:
    if not text or len(text.split()) > 3:
        return False
    return any(text == keyword or text.endswith(f" {keyword}") for keyword in INFO_KEYWORDS)


def _looks_like_targeted_knowledge_question(text: str) -> bool:
    if not any(token in text for token in ("뭐야", "뭔지", "어때", "알아", "뜻", "설명")):
        return False
    tokens = [token for token in text.split() if token not in {"뭐야", "뭔지", "어때", "알아", "뜻", "설명", "좀", "이거", "그거", "저거"}]
    return bool(tokens)
