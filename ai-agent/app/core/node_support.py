# ruff: noqa: F401

from __future__ import annotations

import asyncio
import json
import logging
import re
import threading
import time
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from typing import Any, TypeVar

from app.builders.action_plan_builder import build_action_plan
from app.builders.fast_path_builder import (
    build_emergency_stop_response,
    build_nurse_call_response,
    build_policy_blocked_response,
    build_robot_delivery_response,
    build_staff_message_response,
)
from app.builders.payload_builder import build_payloads
from app.builders.response_builder import (
    BANNED_COMPLETION_CLAIMS,
    build_info_answer_draft,
    build_info_request_fallback_text,
    build_response_text,
    normalize_expected_answer_type,
    safe_info_answer_fallback,
    safe_response_text,
    sanitize_info_response_text,
    search_results_need_polish,
    unwrap_response_text,
    validate_info_answer_matches_expected_type,
    validate_polish_preserves_draft_facts,
)
from app.clients.llm_client import LLMJsonParseError
from app.config import AgentDependencies
from app.core.runtime_budget import (
    LLMCallBudgetExceeded,
    RuntimeBudget,
)
from app.core.state import KST_LOCALE, KST_TIMEZONE, KST_TIMEZONE_NAME
from app.monitoring.loop_logger import log_llm_call
from app.prompting.input_builders import (
    build_final_answer_input,
    build_reference_resolution_input,
    build_router_input,
    summarize_action_plan,
    summarize_context,
    summarize_payload_validation,
    summarize_search_results,
)
from app.prompting.message_builder import build_json_messages
from app.prompting.token_budget import truncate_text
from app.prompts.final_answer import FINAL_ANSWER_PROMPT
from app.prompts.info_search import INFO_SEARCH_VALIDATION_PROMPT
from app.prompts.reference_resolution import REFERENCE_RESOLUTION_PROMPT
from app.prompts.response_generation import (
    INFO_ANSWER_POLISH_PROMPT,
    SMALL_TALK_RESPONSE_PROMPT,
)
from app.prompts.router import (
    DELIVERY_SLOT_PROMPT,
    INFO_SLOT_PROMPT,
    INTENT_ROUTER_PROMPT,
    NURSE_CALL_SLOT_PROMPT,
    RETURN_HOME_SLOT_PROMPT,
    STAFF_MESSAGE_SLOT_PROMPT,
    SYSTEM_CONTROL_SLOT_PROMPT,
)
from app.robot_objects import robot_object_alias_map, robot_object_policy_candidate
from app.schemas.enums import (
    ActionType,
    AgentStateStatus,
    Channel,
    FinalReason,
    Intent,
    NextAction,
    RuntimeTool,
    SearchFallbackReason,
    TaskType,
)
from app.schemas.node_outputs import (
    ReflectionOutput,
    RouterOutput,
    router_output_from_raw,
)
from app.schemas.search_plan import SearchPlan, SearchValidation
from app.search_source_policy import (
    SOURCE_POLICIES,
    filter_excluded_results,
    normalize_policy_tier,
    select_source_policy,
    source_policy_payload,
)
from app.validators.action_validator import validate_action_plan
from app.validators.object_policy_validator import get_policy_data, validate_object_policy_response
from app.validators.policy_guard import extract_direct_dangerous_object, is_direct_medical_request
from app.validators.route_guard import (
    RouteDecision,
    extract_finance_symbol,
    extract_staff_target_role,
    extract_target_object,
    has_context_reference,
    infer_body_part,
    infer_symptom_message_type,
    infer_symptom_urgency,
    info_search_follow_up_decision,
    is_context_reference_delivery_text,
    is_current_date_request,
    is_current_time_request,
    is_current_web_info_request,
    is_finance_quote_request,
    is_info_request_text,
    is_object_delivery_text,
    is_opinion_or_recommendation_chat,
    is_personal_memory_recall,
    is_service_complaint_text,
    is_small_talk_text,
    is_symptom_report_text,
    needs_recent_context,
    requires_staff_message_routing,
    route_override_for_text,
    should_repair_nurse_call_to_staff_message,
)
from app.validators.schema_validator import validate_payload_schema
from app.validators.task_intent_validator import guard_task_intent_pair

T = TypeVar("T")
logger = logging.getLogger(__name__)


LATENCY_KEYS = (
    "totalElapsedMs",
    "stateInitMs",
    "fastPathMs",
    "contextFetchMs",
    "objectPolicyMs",
    "problemDefinitionLlmMs",
    "slotFillLlmMs",
    "planningLlmMs",
    "actionSelectionLlmMs",
    "payloadBuildMs",
    "reflectionLlmMs",
    "finalAnswerLlmMs",
    "resolveReferenceLlmMs",
    "infoFinalAnswerLlmMs",
    "smallTalkFinalAnswerLlmMs",
    "responseModelElapsedMs",
    "finalizationMs",
)
SLOT_FILL_UTTERANCE_MAX_CHARS = 240
SLOT_FILL_NORMALIZED_TEXT_MAX_CHARS = 180
SLOT_FILL_CONTEXT_SUMMARY_MAX_CHARS = 260
SLOT_FILL_ENTITY_TEXT_MAX_CHARS = 120
SLOT_FILL_ENTITY_LIST_MAX = 8
SLOT_FILL_ENTITY_LIST_ITEM_MAX_CHARS = 160
FINAL_ANSWER_INPUT_PREVIEW_MAX_CHARS = 2200
FINAL_ANSWER_PROMPT_PREVIEW_MAX_CHARS = 2600
FINAL_ANSWER_OUTPUT_PREVIEW_MAX_CHARS = 1400
SLOT_FILL_ACTIVE_STATE_KEYS = (
    "hasActiveMission",
    "missionId",
    "taskType",
    "intent",
    "missionStatus",
    "requestedTarget",
)
SLOT_FILL_ACTIVE_NURSE_CALL_KEYS = (
    "hasActiveNurseCall",
    "nurseCallId",
    "nurseCallStatus",
    "priority",
)
LIGHT_PATH_CLEAR_INFO_REQUEST = "CLEAR_INFO_REQUEST"
LIGHT_PATH_CLEAR_SMALL_TALK = "CLEAR_SMALL_TALK"
LIGHT_PATH_CONTEXT_REFERENCE_DELIVERY = "CONTEXT_REFERENCE_DELIVERY"
RESPONSE_MODE_DETERMINISTIC = "DETERMINISTIC"
RESPONSE_MODE_RESPONSE_MODEL = "RESPONSE_MODEL"
RESPONSE_MODE_FALLBACK_TEMPLATE = "FALLBACK_TEMPLATE"
RESPONSE_FALLBACK_EMPTY = "EMPTY_RESPONSE"
RESPONSE_FALLBACK_BANNED_PHRASE = "BANNED_PHRASE_IN_RESPONSE"
RESPONSE_FALLBACK_MODEL_ERROR = "RESPONSE_MODEL_ERROR_OR_TIMEOUT"
RESPONSE_FALLBACK_NON_KOREAN = "NON_KOREAN_RESPONSE"
RESPONSE_FALLBACK_META = "META_RESPONSE"
INFO_REQUEST_SEARCH_STOPWORDS = {
    "오늘",
    "내일",
    "모레",
    "지금",
    "현재",
    "알려줘",
    "알려",
    "말해줘",
    "말해",
    "검색",
    "찾아줘",
    "찾아",
    "보여줘",
    "요즘",
    "관련",
    "대한",
    "무엇",
    "뭐",
    "누구",
    "언제",
    "어디",
    "어때",
    "어떄",
    "정보",
    "질문",
    "날씨",
    "뉴스",
    "주식",
    "주가",
    "현재가",
    "시세",
    "얼마",
    "누구랑",
    "누구와",
    "해",
    "하나",
    "하니",
    "하냐",
}
INFO_SEARCH_INTERROGATIVE_PARTICLE_TERMS = {
    "누구랑",
    "누구와",
    "누구하고",
    "누구한테",
    "누구에게",
    "팀이랑",
    "팀과",
    "팀와",
}
INFO_SEARCH_PROTECTED_KEYWORDS = (
    "결과",
    "일정",
    "상대",
    "상대팀",
    "누구랑",
    "누구와",
    "첫 경기",
    "첫경기",
    "예선조",
    "조편성",
    "스코어",
    "순위",
    "경기",
    "날짜",
    "시간",
    "장소",
    "선발",
    "라인업",
    "효과",
    "성과",
    "인과",
)
INFO_REQUEST_ANSWERABILITY_HINTS = (
    "맑음",
    "흐림",
    "구름",
    "비",
    "눈",
    "소나기",
    "기온",
    "최저",
    "최고",
    "강수",
    "확률",
    "습도",
    "미세먼지",
    "체감",
    "환율",
    "주가",
    "일정",
    "시간",
    "날짜",
    "뉴스",
)

INFO_EXPECTED_TYPE_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "schedule",
        (
            "누구랑 해",
            "누구와 해",
            "어느 팀이랑 해",
            "상대팀",
            "상대",
            "첫 경기",
            "첫경기",
            "몇 시",
            "어디서",
            "일정",
            "오늘 경기 있어",
            "방송",
        ),
    ),
    ("result", ("결과", "몇 대 몇", "스코어", "이겼어", "졌어", "당선", "수상", "통과")),
    ("numeric_value", ("얼마야", "몇 퍼센트", "현재가", "주가", "환율", "금리", "기온")),
    ("current_status", ("현재", "지금", "현황", "상태", "어때")),
    ("reason", ("왜", "이유", "원인", "배경")),
    ("summary", ("요약", "무슨 일이야", "논란", "이슈", "상황")),
    ("forecast", ("전망", "예보", "예상", "내일", "이번 주")),
    (
        "list",
        ("누구 있어", "명단", "후보", "출연진", "라인업", "예선조", "조편성", "어느 조", "몇 조"),
    ),
    ("definition", ("뜻", "개념", "설명")),
    ("how_to", ("방법", "절차", "이용법", "어떻게")),
)

INFO_DOMAIN_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("entertainment", ("드라마", "영화", "노래", "유튜브", "youtube", "가수", "배우", "콘텐츠", "OTT", "출연진", "라인업")),
    ("weather", ("날씨", "기온", "비", "눈", "미세먼지", "예보")),
    ("finance", ("주가", "환율", "금리", "현재가", "삼성전자", "코스피", "코스닥")),
    ("sports", ("야구", "축구", "농구", "경기", "월드컵", "FIFA", "올림픽", "KBO", "K리그", "MLB", "NBA", "NFL", "NHL", "UFC", "e스포츠", "e스포츠", "esports", "롤", "리그 오브 레전드", "리그오브레전드", "LOL", "배틀그라운드", "배그", "PUBG")),
    ("politics", ("대통령", "국회", "선거", "지지율", "정당", "정부")),
    ("international_affairs", ("국제", "국제 정세", "국제정세", "해외 뉴스", "해외뉴스", "세계 뉴스", "세계뉴스")),
    ("social_issue", ("논란", "사건", "사고", "이슈")),
)


RULE_BASED_INFO_DOMAIN_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "esports",
        (
            "esports",
            "e-sports",
            "lck",
            "lol",
            "league of legends",
            "t1",
            "valorant",
            "vct",
            "overwatch",
            "owcs",
            "pubg",
            "battlegrounds",
            "\ud2f0\uc6d0",
            "gen.g",
            "dk",
            "\ub514\ucf00\uc774",
            "\ub864",
            "\ubc1c\ub85c\ub780\ud2b8",
            "\uc624\ubc84\uc6cc\uce58",
            "\ubc30\ud2c0\uadf8\ub77c\uc6b4\ub4dc",
            "\ubc30\uadf8",
            "\uc774\uc2a4\ud3ec\uce20",
        ),
    ),
    (
        "weather",
        (
            "weather",
            "temperature",
            "precipitation",
            "rain",
            "snow",
            "\ub0a0\uc528",
            "\uae30\uc628",
            "\uac15\uc218",
            "\ube44",
            "\ub208",
            "\ubbf8\uc138\uba3c\uc9c0",
        ),
    ),
    (
        "finance",
        (
            "stock",
            "stocks",
            "share price",
            "stock price",
            "quote",
            "market",
            "kospi",
            "kosdaq",
            "exchange rate",
            "\uc8fc\uc2dd",
            "\uc8fc\uac00",
            "\ucf54\uc2a4\ud53c",
            "\ucf54\uc2a4\ub2e5",
            "\ud658\uc728",
        ),
    ),
    (
        "sports",
        (
            "sports",
            "baseball",
            "soccer",
            "football",
            "basketball",
            "kbo",
            "mlb",
            "nba",
            "match",
            "score",
            "fixture",
            "\uc2a4\ud3ec\uce20",
            "\uc57c\uad6c",
            "\ucd95\uad6c",
            "\ub18d\uad6c",
            "\uacbd\uae30",
            "\uc810\uc218",
            "\uc2a4\ucf54\uc5b4",
            "\uc77c\uc815",
        ),
    ),
    (
        "entertainment",
        (
            "movie",
            "drama",
            "youtube",
            "song",
            "music",
            "ott",
            "netflix",
            "\uc601\ud654",
            "\ub4dc\ub77c\ub9c8",
            "\ub178\ub798",
            "\uc720\ud29c\ube0c",
            "\uc5d4\ud130",
            "\uc5f0\uc608",
        ),
    ),
    (
        "social_issue",
        (
            "news",
            "headline",
            "breaking",
            "politics",
            "society",
            "economy",
            "\ub274\uc2a4",
            "\uc18d\ubcf4",
            "\uc815\uce58",
            "\uc0ac\ud68c",
            "\uacbd\uc81c",
            "\uc774\uc288",
        ),
    ),
)
RULE_BASED_EXPECTED_TYPE_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "numeric_value",
        (
            "price",
            "quote",
            "rate",
            "index",
            "kospi",
            "kosdaq",
            "\uc8fc\uac00",
            "\ud604\uc7ac\uac00",
            "\ud658\uc728",
            "\uc9c0\uc218",
            "\uac00\uaca9",
        ),
    ),
    (
        "forecast",
        (
            "weather",
            "temperature",
            "precipitation",
            "forecast",
            "\ub0a0\uc528",
            "\uae30\uc628",
            "\uac15\uc218",
            "\uc608\ubcf4",
            "\ubbf8\uc138\uba3c\uc9c0",
        ),
    ),
    (
        "schedule",
        (
            "schedule",
            "fixture",
            "when",
            "opponent",
            "\uc77c\uc815",
            "\uc5b8\uc81c",
            "\uc0c1\ub300",
            "\uc2dc\uac04",
            "\uacbd\uae30",
        ),
    ),
    (
        "result",
        (
            "result",
            "score",
            "won",
            "lost",
            "\uacb0\uacfc",
            "\uc810\uc218",
            "\uc2a4\ucf54\uc5b4",
            "\uc774\uacbc",
            "\uc84c",
        ),
    ),
    (
        "definition",
        ("definition", "meaning", "what is", "\ub73b", "\uc758\ubbf8", "\uc6a9\uc5b4"),
    ),
    (
        "list",
        ("list", "ranking", "rank", "\ubaa9\ub85d", "\uc21c\uc704", "\ub7ad\ud0b9"),
    ),
    (
        "summary",
        ("summary", "news", "issue", "\uc694\uc57d", "\ub274\uc2a4", "\uc774\uc288", "\uadfc\ud669"),
    ),
)

SEARCH_QUERY_MAX_CHARS = 120
SEARCH_QUERY_PREFIX_PATTERNS = (
    r"^(?:please\s+)?(?:tell|show|find|search|explain|summarize)(?:\s+me)?\s+",
    r"^(?:could|can)\s+you\s+(?:please\s+)?",
    r"^(?:please\s+)?",
    r"^(?:혹시\s*)?",
)
SEARCH_QUERY_SUFFIX_PATTERNS = (
    r"\b(?:please|for me|in simple terms|simply|briefly)\s*$",
    r"(?:쉽게|간단히|자세히|자연스럽게)?\s*(?:설명해줘|알려줘|말해줘|찾아줘|검색해줘|정리해줘)\s*$",
)
SEARCH_QUERY_NEWS_HINTS = (
    "news",
    "latest",
    "recent",
    "breaking",
    "headline",
    "headlines",
    "뉴스",
    "최신",
    "최근",
    "속보",
)
SEARCH_QUERY_RECENCY_HINTS = (
    "today",
    "latest",
    "recent",
    "currently",
    "current",
    "오늘",
    "최신",
    "최근",
    "지금",
)
SEARCH_QUERY_CURRENT_TIME_HINTS = (
    "today",
    "latest",
    "recent",
    "currently",
    "current",
    "오늘",
    "최신",
    "최근",
    "지금",
    "요즘",
)
CURRENT_INFO_SEARCH_TOPIC_HINTS = (
    "경기",
    "일정",
    "뉴스",
    "날씨",
    "주가",
    "환율",
    "시세",
    "현재가",
)
SEARCH_PLAN_MAX_CANDIDATES = 4
PROGRESS_STATE_SEARCHING = "SEARCHING"
PROGRESS_STATE_PROCESSING = "PROCESSING"
WEB_SEARCH_INTERIM_RESPONSE = "찾아보고 있어요. 잠시만 기다려주세요."


def _camel_to_snake(value: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", value).lower()


def _enum_text(value: Any) -> str:
    enum_value = getattr(value, "value", None)
    return enum_value if isinstance(enum_value, str) else str(value)

_GRAPH_NODES_TYPE: type[Any] | None = None


def bind_graph_nodes_type(node_type: type[Any]) -> None:
    global _GRAPH_NODES_TYPE
    _GRAPH_NODES_TYPE = node_type


def _graph_nodes_type() -> type[Any]:
    if _GRAPH_NODES_TYPE is None:
        raise RuntimeError("GraphNodes type has not been bound.")
    return _GRAPH_NODES_TYPE


__all__ = [name for name in globals() if not name.startswith("__")]
