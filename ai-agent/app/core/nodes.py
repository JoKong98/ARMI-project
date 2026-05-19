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
    info_answer_needs_polish,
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
from app.core.state import KST_LOCALE, KST_TIMEZONE, KST_TIMEZONE_NAME
from app.monitoring.loop_logger import log_llm_call
from app.prompting.input_builders import (
    build_final_answer_input,
    build_reference_resolution_input,
    build_reflection_input,
    build_router_input,
    summarize_action_plan,
    summarize_context,
    summarize_payload_validation,
    summarize_search_results,
)
from app.prompting.message_builder import build_json_messages
from app.prompting.token_budget import truncate_text
from app.prompts.action_selection import ACTION_SELECTION_PROMPT
from app.prompts.final_answer import FINAL_ANSWER_PROMPT
from app.prompts.info_search import INFO_SEARCH_VALIDATION_PROMPT
from app.prompts.planning import PLANNING_PROMPT
from app.prompts.reference_resolution import REFERENCE_RESOLUTION_PROMPT
from app.prompts.reflection import REFLECTION_PROMPT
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
from app.search_source_policy import (
    SOURCE_POLICIES,
    filter_excluded_results,
    normalize_policy_tier,
    select_source_policy,
    source_policy_payload,
)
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
    reflection_output_from_raw,
    router_output_from_raw,
)
from app.schemas.search_plan import SearchPlan, SearchValidation
from app.validators.action_validator import validate_action_plan
from app.validators.object_policy_validator import get_policy_data, validate_object_policy_response
from app.validators.policy_guard import extract_direct_dangerous_object, is_direct_medical_request
from app.validators.route_guard import (
    extract_finance_symbol,
    extract_staff_target_role,
    extract_target_object,
    has_context_reference,
    info_search_follow_up_decision,
    infer_body_part,
    infer_symptom_message_type,
    infer_symptom_urgency,
    is_context_reference_delivery_text,
    is_current_date_request,
    is_current_time_request,
    is_current_web_info_request,
    is_finance_quote_request,
    is_info_request_text,
    is_object_delivery_text,
    is_personal_memory_recall,
    is_service_complaint_text,
    is_small_talk_text,
    is_symptom_report_text,
    needs_recent_context,
    requires_staff_message_routing,
    RouteDecision,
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


class GraphNodes:
    def __init__(self, dependencies: AgentDependencies) -> None:
        self.dependencies = dependencies
        self._thread_local = threading.local()

    def _reasoning_client(self) -> Any:
        return self.dependencies.reasoning_client or self.dependencies.llm_client

    def _response_client(self) -> Any:
        return self.dependencies.response_client or self._reasoning_client()

    def _info_answer_client(self) -> Any:
        return self.dependencies.info_answer_client or self._response_client()

    def _reference_resolution_client(self) -> Any:
        return self.dependencies.reference_resolution_client or self._reasoning_client()

    def state_init(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        normalized_text = " ".join(state["utterance"].strip().split())
        blocked_object = extract_direct_dangerous_object(normalized_text)
        update = {
            **self._trace_update(state, "state_init"),
            "normalized_text": normalized_text,
            "context_required": False,
            "fast_path_used": False,
            "fast_path_reason": None,
            "light_path_used": False,
            "light_path_reason": None,
            "latency": {"fastPathMs": 0},
        }
        if blocked_object:
            update.update(
                {
                    "pre_policy_guard_applied": True,
                    "pre_policy_guard_reason": "direct_dangerous_object_delivery",
                    "problem_type": TaskType.ROBOT_ACTION.value,
                    "problem_definition": (
                        "명백한 위험 물품 전달 후보가 LLM 호출 전에 감지되었다."
                    ),
                    "task_type": TaskType.ROBOT_ACTION.value,
                    "intent": Intent.DELIVER_OBJECT.value,
                    "intent_confidence": 0.95,
                    "urgency": "NORMAL",
                    "entities": {**state.get("entities", {}), "target_object": blocked_object},
                    "required_tools": [RuntimeTool.GET_OBJECT_POLICY.value],
                    "required_actions": [
                        ActionType.SAVE_REQUEST_MISSION.value,
                        ActionType.INVOKE_CONTROL_PC.value,
                    ],
                    "requires_spring_action": True,
                    "required_outcome": "물품 정책 확인 후 차단 또는 전달 payload/actionPlan 생성",
                    "constraints": ["Agent is planner; Spring executes actionPlan."],
                    "detected_intent": Intent.DELIVER_OBJECT.value,
                    "target_object_validation": "PENDING_POLICY_CHECK",
                }
            )
        return self._with_latency(state, update, "stateInitMs", node_start)

    def router(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        update = self._trace_update(state, "router")
        if state.get("pre_policy_guard_applied"):
            return self._with_latency(
                state,
                {
                    **update,
                    "latency": {"problemDefinitionLlmMs": 0},
                },
                "problemDefinitionLlmMs",
                node_start,
            )
        quick_update = self._quick_button_router_update(state)
        if quick_update is not None:
            return self._with_latency(
                state,
                {
                    **update,
                    **quick_update,
                    "latency": {"problemDefinitionLlmMs": 0},
                },
                "problemDefinitionLlmMs",
                node_start,
            )
        deterministic_update = self._deterministic_router_update(state)
        if deterministic_update is not None:
            return self._with_latency(
                state,
                {
                    **update,
                    **deterministic_update,
                    "latency": {"problemDefinitionLlmMs": 0},
                },
                "problemDefinitionLlmMs",
                node_start,
            )
        router_input = build_router_input(state)
        router_messages = build_json_messages(
            INTENT_ROUTER_PROMPT,
            router_input,
            node_name="router",
        )
        raw_result, trace_entry, llm_error = self._call_llm_json_with_trace(
            state,
            node_name="router",
            schema_name="router",
            client=self._reasoning_client(),
            messages=router_messages,
            timeout_seconds=self.dependencies.settings.router_llm_timeout_seconds,
        )
        llm_trace_update = self._llm_trace_update(state, trace_entry)
        llm_latency = int(trace_entry.get("elapsedMs", 0) or 0)
        if llm_error is not None:
            exc = llm_error
            recovered_update = self._router_failure_recovery_update(
                state,
                error=exc,
                llm_trace_update=llm_trace_update,
                llm_latency=llm_latency,
            )
            if recovered_update is not None:
                return self._with_latency(
                    state,
                    {
                        **update,
                        **recovered_update,
                    },
                    "problemDefinitionLlmMs",
                    node_start,
                )
            if isinstance(exc, LLMJsonParseError):
                return self._with_latency(
                    state,
                    {
                        **update,
                        **self._fallback_update(
                            state,
                            "LLM_JSON_PARSE_FAILED",
                            str(exc),
                            validation="ERROR",
                        ),
                        "problem_type": TaskType.FALLBACK.value,
                        "problem_definition": "Router LLM response could not be parsed as JSON.",
                        "task_type": TaskType.FALLBACK.value,
                        "intent": Intent.UNKNOWN.value,
                        "intent_confidence": 0.0,
                        "entities": {},
                        **self._llm_count_update(state),
                        **llm_trace_update,
                        "latency": {"problemDefinitionLlmMs": llm_latency},
                    },
                    "problemDefinitionLlmMs",
                    node_start,
                )
            return self._with_latency(
                state,
                {
                    **update,
                    **self._fallback_update(
                        state,
                        "LLM_REQUEST_FAILED",
                        str(exc),
                        validation="ERROR",
                    ),
                    "problem_type": TaskType.FALLBACK.value,
                    "problem_definition": "Router LLM call failed.",
                    "task_type": TaskType.FALLBACK.value,
                    "intent": Intent.UNKNOWN.value,
                    "intent_confidence": 0.0,
                    "entities": {},
                    **self._llm_count_update(state),
                    **llm_trace_update,
                    "latency": {"problemDefinitionLlmMs": llm_latency},
                },
                "problemDefinitionLlmMs",
                node_start,
            )

        raw_result = raw_result or {}
        router_output = self._normalize_intent_router_output(state, raw_result)
        needs_context = self._coerce_bool(raw_result.get("needsContext"), False)
        llm_update = self._llm_count_update(
            state,
            count=len(llm_trace_update.get("llm_trace", [])) - len(state.get("llm_trace", [])),
        )

        return self._with_latency(
            state,
            {
                **update,
                **llm_update,
                **llm_trace_update,
                **self._router_state_update(
                    state,
                    router_output,
                    raw_result=raw_result,
                    needs_context=needs_context,
                ),
                "latency": {"problemDefinitionLlmMs": llm_latency},
            },
            "problemDefinitionLlmMs",
            node_start,
        )

    def _router_failure_recovery_update(
        self,
        state: dict[str, Any],
        *,
        error: Exception,
        llm_trace_update: dict[str, list[dict[str, Any]]],
        llm_latency: int,
    ) -> dict[str, Any] | None:
        normalized_text = str(state.get("normalized_text") or state.get("utterance") or "")
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        decision = route_override_for_text(normalized_text, entities)
        if decision is None:
            return None
        if self._should_defer_for_context_reference(normalized_text, entities, decision):
            return None

        update = self._route_decision_router_update(
            state,
            decision,
            route_override_reason=f"router_llm_failure:{decision.reason}",
        )
        return {
            **update,
            **self._llm_count_update(state),
            **llm_trace_update,
            "router_recovery_reason": "LLM_REQUEST_FAILED",
            "router_recovery_error": str(error),
            "latency": {"problemDefinitionLlmMs": llm_latency},
        }

    def slot_fill(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        update = self._trace_update(state, "slot_fill")
        if state.get("agent_state") in {
            AgentStateStatus.FALLBACK.value,
            AgentStateStatus.POLICY_BLOCKED.value,
            AgentStateStatus.ERROR.value,
        }:
            return self._with_latency(
                state,
                {**update, "slot_fill_completed": True, "latency": {"slotFillLlmMs": 0}},
                "slotFillLlmMs",
                node_start,
            )
        if state.get("pre_policy_guard_applied"):
            return self._with_latency(
                state,
                {**update, "slot_fill_completed": True, "latency": {"slotFillLlmMs": 0}},
                "slotFillLlmMs",
                node_start,
            )

        slot_config = self._slot_fill_config(state.get("intent"))
        if slot_config is None:
            return self._with_latency(
                state,
                {
                    **update,
                    **self._slot_state_update(state, {}),
                    "slot_fill_completed": True,
                    "latency": {"slotFillLlmMs": 0},
                },
                "slotFillLlmMs",
                node_start,
            )

        rule_slots = self._rule_based_info_slots(state)
        if rule_slots is not None:
            slot_update = self._slot_state_update(state, rule_slots)
            return self._with_latency(
                state,
                {
                    **update,
                    **slot_update,
                    "slot_fill_completed": True,
                    "rule_based_slot_fill": True,
                    "latency": {"slotFillLlmMs": 0},
                },
                "slotFillLlmMs",
                node_start,
            )

        prompt, schema_name = slot_config
        slot_payload = self._slot_fill_payload(state)
        slot_result, trace_entry, llm_error = self._call_llm_json_with_trace(
            state,
            node_name="slot_fill",
            schema_name=schema_name,
            client=self._reasoning_client(),
            messages=build_json_messages(
                prompt,
                slot_payload,
                node_name="slot_fill",
            ),
        )
        llm_trace_update = self._llm_trace_update(state, trace_entry)
        llm_latency = int(trace_entry.get("elapsedMs", 0) or 0)
        llm_update = self._llm_count_update(state)
        if llm_error is not None:
            slot_result = {}

        slot_update = self._slot_state_update(state, slot_result or {})
        return self._with_latency(
            state,
            {
                **update,
                **llm_update,
                **llm_trace_update,
                **slot_update,
                "slot_fill_completed": True,
                "latency": {"slotFillLlmMs": llm_latency},
            },
            "slotFillLlmMs",
            node_start,
        )

    @staticmethod
    def _light_path_candidate_update(text: str) -> dict[str, Any]:
        if is_context_reference_delivery_text(text):
            return {
                "light_path_used": True,
                "light_path_reason": LIGHT_PATH_CONTEXT_REFERENCE_DELIVERY,
                "context_required": True,
            }
        if is_info_request_text(text):
            return {
                "light_path_used": True,
                "light_path_reason": LIGHT_PATH_CLEAR_INFO_REQUEST,
                "context_required": False,
            }
        if is_small_talk_text(text):
            return {
                "light_path_used": True,
                "light_path_reason": LIGHT_PATH_CLEAR_SMALL_TALK,
                "context_required": needs_recent_context(text),
            }
        return {}

    def _fast_path_update(self, state: dict[str, Any]) -> dict[str, Any] | None:
        if not self._route_override_enabled():
            return None
        normalized_text = state["normalized_text"]
        blocked_object = extract_direct_dangerous_object(normalized_text)
        if blocked_object:
            return {
                **build_policy_blocked_response(state, target_object=blocked_object),
                "fast_path_reason": "policy_blocked_direct_dangerous_object",
                "detected_intent": Intent.DELIVER_OBJECT.value,
                "target_object_validation": "DANGEROUS",
            }

        decision = route_override_for_text(normalized_text, state.get("entities", {}))
        if self._should_defer_for_context_reference(
            normalized_text,
            state.get("entities") if isinstance(state.get("entities"), dict) else {},
            decision,
        ):
            return None
        if decision is None:
            return None

        if decision.intent == Intent.EMERGENCY_STOP.value:
            return {
                **build_emergency_stop_response(state),
                "fast_path_reason": "emergency_stop_keyword",
            }

        if decision.intent == Intent.CALL_NURSE.value:
            return {
                **build_nurse_call_response(state),
                "fast_path_reason": "nurse_call_keyword",
            }

        if decision.intent == Intent.SAVE_STAFF_MESSAGE.value:
            return {
                **build_staff_message_response(state),
                "fast_path_reason": "staff_message_keyword",
            }

        if decision.intent != Intent.DELIVER_OBJECT.value:
            return None

        target_object = decision.entities.get("target_object") or extract_target_object(
            normalized_text
        )
        if not target_object:
            return None

        policy_start = time.perf_counter()
        policy_update = self._lookup_object_policy(state, target_object)
        policy_ms = self._elapsed_ms(policy_start)
        if policy_update.get("target_object_validation") == "ALLOWED":
            return {
                **build_robot_delivery_response(
                    {**state, **policy_update},
                    target_object=target_object,
                    object_policy=policy_update["object_policy"],
                ),
                **self._used_tool_update(state, RuntimeTool.GET_OBJECT_POLICY.value),
                "tool_results": policy_update.get("tool_results", state.get("tool_results", {})),
                "object_policy": policy_update["object_policy"],
                "object_policy_loaded": True,
                "allowed_objects": policy_update.get("allowed_objects", []),
                "dangerous_objects": policy_update.get("dangerous_objects", []),
                "object_aliases": policy_update.get("object_aliases", []),
                "target_object_validation": "ALLOWED",
                "fast_path_reason": "object_delivery_keyword_allowed",
                "detected_intent": Intent.DELIVER_OBJECT.value,
                "latency": {"objectPolicyMs": policy_ms},
            }

        common_update = {
            **self._used_tool_update(state, RuntimeTool.GET_OBJECT_POLICY.value),
            "tool_results": policy_update.get("tool_results", state.get("tool_results", {})),
            "object_policy": policy_update.get("object_policy"),
            "object_policy_loaded": policy_update.get("object_policy_loaded", False),
            "allowed_objects": policy_update.get("allowed_objects", []),
            "dangerous_objects": policy_update.get("dangerous_objects", []),
            "object_aliases": policy_update.get("object_aliases", []),
            "target_object_validation": policy_update.get("target_object_validation"),
            "detected_intent": Intent.DELIVER_OBJECT.value,
            "latency": {"objectPolicyMs": policy_ms},
        }
        if policy_update.get("target_object_validation") == "DANGEROUS":
            return {
                **build_policy_blocked_response(state, target_object=target_object),
                **common_update,
                "fast_path_reason": "object_delivery_policy_dangerous",
            }
        if policy_update.get("target_object_validation") == "NOT_REGISTERED":
            return None
        return {
            **self._fallback_update(
                state,
                policy_update.get("error_code") or "OBJECT_POLICY_LOOKUP_FAILED",
                policy_update.get("error_message") or "물품 정책을 확인하지 못했습니다.",
                validation=policy_update.get("target_object_validation") or "ERROR",
            ),
            **common_update,
            "agent_state": AgentStateStatus.ERROR.value,
            "task_type": TaskType.ROBOT_ACTION.value,
            "intent": Intent.DELIVER_OBJECT.value,
            "response_text": build_response_text(
                {
                    **state,
                    "agent_state": AgentStateStatus.ERROR.value,
                    "error_code": policy_update.get("error_code")
                    or "OBJECT_POLICY_LOOKUP_FAILED",
                }
            ),
            "fast_path_reason": "object_delivery_policy_error",
        }

    def get_recent_context(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        if RuntimeTool.GET_RECENT_CONTEXT.value in state.get("used_tools", []):
            return self._with_latency(
                state,
                {
                    **self._trace_update(state, "get_recent_context"),
                    "recent_context": state.get("recent_context", []),
                },
                "contextFetchMs",
                node_start,
            )

        payload = {
            "requestId": state["request_id"],
            "sessionId": state["session_id"],
            "tabletId": state["tablet_id"],
            "patientId": state["patient_id"],
            "contextWindowSize": state["context_window_size"],
            "includeConversationHistory": True,
            "includeActiveMission": True,
            "includeActiveNurseCall": True,
            "includeTabletRuntime": True,
        }
        update = {
            **self._trace_update(state, "get_recent_context"),
            **self._used_tool_update(state, RuntimeTool.GET_RECENT_CONTEXT.value),
        }
        try:
            result = self._call_async(
                self.dependencies.context_client.get_recent_context,
                payload,
            )
            context_data = self._context_data(result)
            recent_context = self._merge_recent_context(
                state.get("recent_context", []),
                self._recent_context_from_tool(result),
                limit=state["context_window_size"],
            )
            context_update = {
                "recent_context": recent_context,
                "active_mission": context_data.get("activeMission"),
                "active_nurse_call": context_data.get("activeNurseCall"),
                "tablet_runtime": context_data.get("tabletRuntime"),
            }
            return self._with_latency(
                state,
                {
                **update,
                "tool_results": self._tool_result_update(
                    state,
                    RuntimeTool.GET_RECENT_CONTEXT.value,
                    result,
                ),
                **context_update,
                "context_summary": summarize_context({**state, **context_update}),
                },
                "contextFetchMs",
                node_start,
            )
        except Exception as exc:  # Runtime context is helpful but not required for MVP planning.
            result = {"success": False, "error": str(exc)}
            return self._with_latency(
                state,
                {
                **update,
                "tool_results": self._tool_result_update(
                    state,
                    RuntimeTool.GET_RECENT_CONTEXT.value,
                    result,
                ),
                "recent_context": state.get("recent_context", []),
                },
                "contextFetchMs",
                node_start,
            )

    def get_long_term_memory(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        update = self._trace_update(state, "get_long_term_memory")
        if RuntimeTool.GET_LONG_TERM_MEMORY.value in state.get("used_tools", []):
            return self._with_latency(
                state,
                {**update, "long_term_memories": state.get("long_term_memories", [])},
                "longTermMemoryMs",
                node_start,
            )
        memories: list[dict] = []
        try:
            memories = self._call_async(
                self.dependencies.memory_client.query,
                query_text=state.get("utterance", ""),
                patient_id=int(state["patient_id"]),
            )
        except Exception:
            logger.exception(
                "Long-term memory query failed: patientId=%s", state.get("patient_id")
            )
        return self._with_latency(
            state,
            {
                **update,
                **self._used_tool_update(state, RuntimeTool.GET_LONG_TERM_MEMORY.value),
                "long_term_memories": memories,
            },
            "longTermMemoryMs",
            node_start,
        )

    def reference_resolution(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        update = {
            **self._trace_update(state, "reference_resolution"),
            "context_summary": summarize_context(state),
        }
        if state.get("agent_state") in {
            AgentStateStatus.FALLBACK.value,
            AgentStateStatus.POLICY_BLOCKED.value,
            AgentStateStatus.ERROR.value,
        }:
            return self._with_latency(state, update, "resolveReferenceLlmMs", node_start)

        utterance_text = str(state.get("normalized_text") or state.get("utterance") or "")
        is_delivery_recovery = (
            state.get("intent") == Intent.UNKNOWN.value
            and is_context_reference_delivery_text(utterance_text)
        )
        if state.get("intent") != Intent.DELIVER_OBJECT.value and not is_delivery_recovery:
            return self._with_latency(state, update, "resolveReferenceLlmMs", node_start)

        follow_up_decision = info_search_follow_up_decision(
            utterance_text,
            state.get("recent_context", []),
            state.get("entities") if isinstance(state.get("entities"), dict) else {},
        )
        if follow_up_decision is not None:
            reroute_update = self._route_decision_router_update(
                state,
                follow_up_decision,
                route_override_reason=follow_up_decision.reason,
            )
            return self._with_latency(
                state,
                {
                    **update,
                    **reroute_update,
                    "reference_resolution_mode": "CONTEXT_ROUTE_REPAIR",
                    "latency": {"resolveReferenceLlmMs": 0},
                },
                "resolveReferenceLlmMs",
                node_start,
            )
        if is_delivery_recovery:
            update["intent"] = Intent.DELIVER_OBJECT.value
            update["task_type"] = TaskType.ROBOT_ACTION.value
            update["intent_confidence"] = 0.8

        entities = state.get("entities", {})
        if isinstance(entities, dict) and entities.get("target_object"):
            return self._with_latency(state, update, "resolveReferenceLlmMs", node_start)

        explicit_target = self._explicit_target_from_reference_text(
            state.get("normalized_text", state.get("utterance", ""))
        )
        if explicit_target:
            return self._with_latency(
                state,
                {
                    **update,
                    "entities": {
                        **state.get("entities", {}),
                        "target_object": explicit_target,
                    },
                    "replace_active_robot_mission": self._has_active_robot_mission(state),
                    "reference_resolution_mode": "DETERMINISTIC",
                    "latency": {"resolveReferenceLlmMs": 0},
                },
                "resolveReferenceLlmMs",
                node_start,
            )

        deterministic_target = self._deterministic_reference_target({**state, **update})
        if deterministic_target:
            return self._with_latency(
                state,
                {
                    **update,
                    "entities": {
                        **state.get("entities", {}),
                        "target_object": deterministic_target,
                    },
                    "replace_active_robot_mission": self._has_active_robot_mission(state),
                    "reference_resolution_mode": "DETERMINISTIC",
                    "latency": {"resolveReferenceLlmMs": 0},
                },
                "resolveReferenceLlmMs",
                node_start,
            )

        llm_start = time.perf_counter()
        resolution_messages = build_json_messages(
            REFERENCE_RESOLUTION_PROMPT,
            build_reference_resolution_input({**state, **update}),
            node_name="reference_resolution",
        )
        resolution, trace_entry, llm_error = self._call_llm_json_with_trace(
            state,
            node_name="reference_resolution",
            schema_name="reference_resolution",
            client=self._reference_resolution_client(),
            messages=resolution_messages,
            timeout_seconds=self.dependencies.settings.reference_model_timeout_seconds,
        )
        llm_update = self._llm_count_update(state)
        llm_trace_update = self._llm_trace_update(state, trace_entry)
        if llm_error is not None:
            resolution = {
                "resolvedTargetObject": None,
                "confidence": 0.0,
                "reason": "reference resolution LLM failed",
            }
        llm_latency = self._elapsed_ms(llm_start)
        target_object = self._coerce_optional_string(
            resolution.get("resolvedTargetObject") or resolution.get("resolved_target_object")
        )
        confidence = self._coerce_float(resolution.get("confidence"), default=0.0)
        if not target_object or confidence < 0.6:
            fallback_state = {
                **state,
                "agent_state": AgentStateStatus.FALLBACK.value,
                "task_type": TaskType.FALLBACK.value,
                "intent": Intent.UNKNOWN.value,
                "error_code": "REFERENCE_RESOLUTION_FAILED",
            }
            return self._with_latency(
                state,
                {
                    **update,
                    **self._fallback_update(
                        state,
                        "REFERENCE_RESOLUTION_FAILED",
                        "Could not resolve the referenced object from recent context.",
                        validation="ERROR",
                    ),
                    "task_type": TaskType.FALLBACK.value,
                    "intent": Intent.UNKNOWN.value,
                    "intent_confidence": confidence,
                    "problem_type": TaskType.FALLBACK.value,
                    "problem_definition": "Reference target object could not be resolved.",
                    "required_outcome": "Ask for a clearer object request.",
                    "entities": state.get("entities", {}),
                    "response_text": build_response_text(fallback_state),
                    "reference_resolution_mode": "LLM",
                    **llm_update,
                    **llm_trace_update,
                    "latency": {"resolveReferenceLlmMs": llm_latency},
                },
                "resolveReferenceLlmMs",
                node_start,
            )

        return self._with_latency(
            state,
            {
                **update,
                "entities": {**state.get("entities", {}), "target_object": target_object},
                "replace_active_robot_mission": self._has_active_robot_mission(state),
                "intent_confidence": max(
                    float(state.get("intent_confidence", 0.0) or 0.0),
                    confidence,
                ),
                "reference_resolution_mode": "LLM",
                **llm_update,
                **llm_trace_update,
                "latency": {"resolveReferenceLlmMs": llm_latency},
            },
            "resolveReferenceLlmMs",
            node_start,
        )

    def planning(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        update = self._trace_update(state, "planning")
        if not state.get("planning_required"):
            return self._with_latency(
                state,
                {**update, "plan": state.get("plan", []), "latency": {"planningLlmMs": 0}},
                "planningLlmMs",
                node_start,
            )
        if (
            state.get("fast_path_used")
            or state.get("light_path_used")
            or state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value
        ):
            return self._with_latency(
                state,
                {**update, "plan": []},
                "planningLlmMs",
                node_start,
            )

        if is_direct_medical_request(state["normalized_text"]):
            return self._with_latency(
                state,
                {
                    **update,
                    **self._policy_block_update(state, "POLICY_BLOCKED"),
                },
                "planningLlmMs",
                node_start,
            )

        deterministic_plan = self._deterministic_plan(state)
        llm_start = time.perf_counter()
        planning_messages = self._llm_messages(
            PLANNING_PROMPT,
            state,
            {"deterministic_plan": deterministic_plan},
            node_name="planning",
        )
        planning, trace_entry, llm_error = self._call_llm_json_with_trace(
            state,
            node_name="planning",
            schema_name="planning",
            client=self._reasoning_client(),
            messages=planning_messages,
        )
        llm_update = self._llm_count_update(state)
        llm_trace_update = self._llm_trace_update(state, trace_entry)
        llm_latency = self._elapsed_ms(llm_start)
        if llm_error is None and planning is not None:
            plan = self._coerce_string_list(planning.get("plan"), deterministic_plan)
        else:
            plan = deterministic_plan

        return self._with_latency(
            state,
            {
                **update,
                **llm_update,
                **llm_trace_update,
                "plan": plan,
                "latency": {"planningLlmMs": llm_latency},
            },
            "planningLlmMs",
            node_start,
        )

    def _deterministic_plan(self, state: dict[str, Any]) -> list[str]:
        task_type = state.get("task_type")
        intent = state.get("intent")
        if intent == Intent.DELIVER_OBJECT.value:
            return [
                "target object extraction",
                "GET_OBJECT_POLICY runtime lookup",
                "request record payload build",
                "robot task payload build",
            ]
        if intent == Intent.RETURN_HOME.value:
            return ["request record payload build", "robot return-home payload build"]
        if task_type == TaskType.INFO_REQUEST.value:
            entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
            if entities.get("info_kind") in {"CURRENT_TIME", "CURRENT_DATE"}:
                return ["deterministic system time answer generation"]
            return ["WEB_SEARCH runtime lookup", "answer generation"]
        if task_type == TaskType.STAFF_MESSAGE.value:
            return ["staff message payload build"]
        if task_type == TaskType.NURSE_CALL.value:
            return ["nurse call payload build"]
        if task_type == TaskType.SYSTEM_CONTROL.value:
            # TODO: 응급 키워드 목록 확정 후 EMERGENCY_STOP 분류 기준을 보강한다.
            return ["system control payload build"]
        return ["fallback response"]

    def _normalize_router_output(
        self,
        state: dict[str, Any],
        raw_result: dict[str, Any],
    ) -> RouterOutput:
        data = dict(raw_result)
        inferred_tools = self._required_tools_for_router_result(state, data)
        existing_tools = list(data.get("requiredTools") or data.get("required_tools") or [])
        data["requiredTools"] = list(set(existing_tools) | set(inferred_tools))
        if "requiredActions" not in data and "required_actions" not in data:
            data["requiredActions"] = self._required_actions_for_intent(
                data.get("intent") or Intent.UNKNOWN.value
            )
        if "urgency" not in data:
            data["urgency"] = self._urgency_for_router_result(data)
        if "requiresSpringAction" not in data and "requires_spring_action" not in data:
            data["requiresSpringAction"] = bool(data.get("requiredActions"))
        if "reason" not in data:
            data["reason"] = "router structured output"
        return router_output_from_raw(data)

    def _normalize_intent_router_output(
        self,
        state: dict[str, Any],
        raw_result: dict[str, Any],
    ) -> RouterOutput:
        data = dict(raw_result)
        intent = data.get("intent") or Intent.UNKNOWN.value
        if "taskType" not in data and "task_type" not in data:
            data["taskType"] = self._task_type_for_intent(intent)
        if "problemDefinition" not in data and "problem_definition" not in data:
            data["problemDefinition"] = self._problem_definition_for_intent(intent)
        if "intentConfidence" not in data and "intent_confidence" not in data:
            data["intentConfidence"] = 0.0 if intent == Intent.UNKNOWN.value else 0.5
        data.setdefault("entities", {})
        inferred_tools = self._required_tools_for_router_result(state, data)
        existing_tools = list(data.get("requiredTools") or data.get("required_tools") or [])
        if self._coerce_bool(data.pop("needsLongTermMemory", None), False):
            existing_tools.append(RuntimeTool.GET_LONG_TERM_MEMORY.value)
        data["requiredTools"] = list(set(existing_tools) | set(inferred_tools))
        data.setdefault("requiredActions", [])
        data.setdefault("requiresSpringAction", False)
        data.setdefault("urgency", self._urgency_for_router_result(data))
        data.setdefault("reason", "intent router structured output")
        data.pop("needsContext", None)
        data.pop("needs_context", None)
        try:
            return router_output_from_raw(data)
        except Exception:
            fallback = {
                "problemDefinition": "환자 요청의 의도를 확정하기 어렵다.",
                "taskType": TaskType.FALLBACK.value,
                "intent": Intent.UNKNOWN.value,
                "intentConfidence": 0.0,
                "entities": {},
                "requiredTools": [],
                "requiredActions": [],
                "requiresSpringAction": False,
                "urgency": "NORMAL",
                "reason": "intent router output validation failed",
            }
            return router_output_from_raw(fallback)

    @staticmethod
    def _task_type_for_intent(intent: Any) -> str:
        mapping = {
            Intent.DELIVER_OBJECT.value: TaskType.ROBOT_ACTION.value,
            Intent.RETURN_HOME.value: TaskType.ROBOT_ACTION.value,
            Intent.EMERGENCY_STOP.value: TaskType.SYSTEM_CONTROL.value,
            Intent.CALL_NURSE.value: TaskType.NURSE_CALL.value,
            Intent.SAVE_STAFF_MESSAGE.value: TaskType.STAFF_MESSAGE.value,
            Intent.INFO_REQUEST.value: TaskType.INFO_REQUEST.value,
            Intent.SMALL_TALK.value: TaskType.SMALL_TALK.value,
            Intent.UNKNOWN.value: TaskType.FALLBACK.value,
        }
        return mapping.get(_enum_text(intent), TaskType.FALLBACK.value)

    @staticmethod
    def _problem_definition_for_intent(intent: Any) -> str:
        mapping = {
            Intent.DELIVER_OBJECT.value: "환자가 물품 전달을 요청했다.",
            Intent.RETURN_HOME.value: "환자가 로봇 복귀를 요청했다.",
            Intent.EMERGENCY_STOP.value: "환자가 동작 중지를 요청했다.",
            Intent.CALL_NURSE.value: "환자가 간호사 호출을 요청했다.",
            Intent.SAVE_STAFF_MESSAGE.value: "환자가 의료진에게 전달할 내용 기록을 요청했다.",
            Intent.INFO_REQUEST.value: "환자가 정보성 답변을 요청했다.",
            Intent.SMALL_TALK.value: "환자가 일반 대화를 요청했다.",
        }
        return mapping.get(_enum_text(intent), "환자 요청의 의도를 확정하기 어렵다.")

    def _router_state_update(
        self,
        state: dict[str, Any],
        router_output: RouterOutput,
        *,
        raw_result: dict[str, Any] | None = None,
        needs_context: bool = False,
    ) -> dict[str, Any]:
        entities = router_output.entities.model_dump(mode="json", exclude_none=True)
        intent = _enum_text(router_output.intent)
        task_type = _enum_text(router_output.task_type)
        normalized_entities = self._legacy_entities(intent, entities)
        required_tools = [_enum_text(item) for item in router_output.required_tools]
        problem_definition = router_output.problem_definition
        required_outcome = self._required_outcome_for_slot(intent, task_type)
        urgency = router_output.urgency
        dialogue_act = self._dialogue_act_for_router_result(
            state,
            raw_result=raw_result,
            task_type=task_type,
            intent=intent,
        )
        user_goal = self._user_goal_for_router_result(
            state,
            raw_result=raw_result,
            dialogue_act=dialogue_act,
            task_type=task_type,
            intent=intent,
        )
        response_strategy = self._response_strategy_for_router_result(
            state,
            raw_result=raw_result,
            dialogue_act=dialogue_act,
            task_type=task_type,
        )
        route_override_applied = False
        route_override_reason = None

        staff_message_candidate_intents = {
            Intent.SMALL_TALK.value,
            Intent.INFO_REQUEST.value,
            Intent.UNKNOWN.value,
        }
        staff_message_repair_required = (
            requires_staff_message_routing(state.get("utterance", ""))
            and intent in staff_message_candidate_intents
        ) or (
            intent == Intent.CALL_NURSE.value
            and should_repair_nurse_call_to_staff_message(state.get("utterance", ""))
        )

        if staff_message_repair_required:
            original_intent = intent
            route_override_applied = True
            route_override_reason = (
                "post_router_guard:nurse_call_to_staff_message"
                if original_intent == Intent.CALL_NURSE.value
                else "post_router_guard:staff_message_priority"
            )
            intent = Intent.SAVE_STAFF_MESSAGE.value
            task_type = TaskType.STAFF_MESSAGE.value
            normalized_entities = {
                **normalized_entities,
                "message": state.get("utterance", ""),
                "target_role": extract_staff_target_role(state.get("utterance", "")),
                "message_type": (
                    normalized_entities.get("message_type")
                    or (
                        infer_symptom_message_type(state.get("utterance", ""))
                        if is_symptom_report_text(state.get("utterance", ""))
                        else "PATIENT_QUESTION"
                    )
                ),
                "body_part": normalized_entities.get("body_part")
                or infer_body_part(state.get("utterance", "")),
                "urgency": normalized_entities.get("urgency")
                or (
                    infer_symptom_urgency(state.get("utterance", ""))
                    if is_symptom_report_text(state.get("utterance", ""))
                    else "NORMAL"
                ),
            }
            required_tools = self._required_tools_for_router_result(
                state,
                {
                    "intent": intent,
                    "taskType": task_type,
                },
            )
            problem_definition = "환자가 의료진에게 전달하거나 확인받고 싶은 내용을 요청했다."
            required_outcome = self._required_outcome_for_slot(intent, task_type)
            urgency = str(normalized_entities.get("urgency") or "NORMAL")
        pair_guard = guard_task_intent_pair(task_type, intent)
        pair_fallback_update: dict[str, Any] = {}
        if pair_guard.fallback_required:
            task_type = pair_guard.task_type
            intent = pair_guard.intent
            normalized_entities = {}
            required_tools = []
            required_outcome = "추가 확인 요청"
            urgency = "NORMAL"
            pair_fallback_update = self._fallback_update(
                state,
                "INVALID_TASK_INTENT_PAIR",
                "taskType-intent 조합이 허용되지 않습니다.",
                validation="ERROR",
            )
        elif pair_guard.repaired:
            task_type = pair_guard.task_type
            intent = pair_guard.intent
        if (
            RuntimeTool.GET_RECENT_CONTEXT.value not in required_tools
            and needs_context
        ):
            required_tools.append(RuntimeTool.GET_RECENT_CONTEXT.value)
        search_decision = self._search_decision_for_router_result(
            state,
            raw_result=raw_result,
            dialogue_act=dialogue_act,
            task_type=task_type,
            intent=intent,
            needs_context=needs_context,
        )
        if search_decision.get("needs_recent_context") and (
            RuntimeTool.GET_RECENT_CONTEXT.value not in required_tools
        ):
            required_tools.append(RuntimeTool.GET_RECENT_CONTEXT.value)
        required_tools = [
            tool
            for tool in required_tools
            if tool in {
                RuntimeTool.GET_RECENT_CONTEXT.value,
                RuntimeTool.SYSTEM_TIME.value,
                RuntimeTool.GET_LONG_TERM_MEMORY.value,
            }
        ]

        update: dict[str, Any] = {
            "problem_type": task_type,
            "problem_definition": problem_definition,
            "task_type": task_type,
            "intent": intent,
            "intent_confidence": router_output.intent_confidence,
            "urgency": urgency,
            "entities": normalized_entities,
            "required_tools": required_tools,
            "required_actions": [],
            "requires_spring_action": False,
            "requires_confirmation": router_output.requires_confirmation,
            "confirmation_question": router_output.confirmation_question,
            "replace_active_robot_mission": router_output.replace_active_robot_mission,
            "required_outcome": required_outcome,
            "constraints": ["Agent is planner; Spring executes actionPlan."],
            "detected_intent": intent,
            "dialogue_act": dialogue_act,
            "user_goal": user_goal,
            "response_strategy": response_strategy,
            "search_decision": search_decision,
            "context_required": RuntimeTool.GET_RECENT_CONTEXT.value in required_tools,
            "route_override_applied": route_override_applied,
            "route_override_reason": route_override_reason,
            "task_intent_pair_repaired": pair_guard.repaired,
            "task_intent_pair_error": pair_guard.reason if pair_guard.fallback_required else None,
        }
        if pair_fallback_update:
            return {**update, **pair_fallback_update}
        if self._router_policy_block_required({**state, **update}):
            return {
                **update,
                **self._policy_block_update({**state, **update}, "POLICY_BLOCKED"),
            }
        return update

    _QUICK_BUTTON_CODE_MAP: dict[str, tuple[str, str]] = {
        "CALL_NURSE": (TaskType.NURSE_CALL.value, Intent.CALL_NURSE.value),
        "EMERGENCY_STOP": (TaskType.SYSTEM_CONTROL.value, Intent.EMERGENCY_STOP.value),
    }

    def _quick_button_router_update(self, state: dict[str, Any]) -> dict[str, Any] | None:
        if state.get("input_type") != Channel.QUICK_BUTTON.value:
            return None
        code = str(state.get("quick_action_code") or "").upper().strip()
        mapped = self._QUICK_BUTTON_CODE_MAP.get(code)
        if mapped is None:
            return None
        task_type, intent = mapped
        entities: dict[str, Any] = {}
        if intent == Intent.CALL_NURSE.value:
            entities = {"call_reason": f"퀵 버튼 요청: {code}"}
        elif intent == Intent.EMERGENCY_STOP.value:
            entities = {"system_command": "EMERGENCY_STOP"}
        decision = RouteDecision(
            task_type=task_type,
            intent=intent,
            entities=entities,
            problem_definition=self._problem_definition_for_intent(intent),
            required_outcome="퀵 버튼 요청에 맞는 payload 생성",
            reason=f"quick_button:{code}",
        )
        return self._route_decision_router_update(
            state,
            decision,
            route_override_reason=f"quick_button:{code}",
        )

    def _deterministic_router_update(self, state: dict[str, Any]) -> dict[str, Any] | None:
        if not self._route_override_enabled():
            return None
        normalized_text = str(state.get("normalized_text") or state.get("utterance") or "")
        if is_personal_memory_recall(normalized_text):
            return None
        decision = route_override_for_text(normalized_text, state.get("entities", {}))
        if self._should_defer_for_context_reference(
            normalized_text,
            state.get("entities") if isinstance(state.get("entities"), dict) else {},
            decision,
        ):
            return None
        if decision is None:
            return None
        if decision.task_type in {
            TaskType.SYSTEM_CONTROL.value,
            TaskType.ROBOT_ACTION.value,
            TaskType.NURSE_CALL.value,
            TaskType.STAFF_MESSAGE.value,
        }:
            return self._route_decision_router_update(
                state,
                decision,
                route_override_reason=decision.reason,
            )
        if decision.task_type != TaskType.INFO_REQUEST.value:
            return None
        if not self._should_use_rule_based_info_router(normalized_text, state):
            return None

        return self._route_decision_router_update(
            state,
            decision,
            route_override_reason=decision.reason,
        )

    def _should_use_rule_based_info_router(
        self,
        text: str,
        state: dict[str, Any],
    ) -> bool:
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        domain_category = self._infer_domain_category(
            text,
            entities=entities,
            base_payload={},
            info_kind=str(entities.get("info_kind") or entities.get("infoKind") or ""),
        )
        return domain_category in {"weather", "finance", "sports", "esports", "entertainment"}

    def _route_decision_router_update(
        self,
        state: dict[str, Any],
        decision: Any,
        *,
        route_override_reason: str,
    ) -> dict[str, Any]:
        task_type = decision.task_type
        intent = decision.intent
        entities = dict(decision.entities)
        required_tools = self._required_tools_for_router_result(
            state,
            {
                "intent": intent,
                "taskType": task_type,
            },
        )
        urgency = self._urgency_for_router_result({"intent": intent, "entities": entities})

        pair_guard = guard_task_intent_pair(task_type, intent)
        pair_fallback_update: dict[str, Any] = {}
        if pair_guard.fallback_required:
            task_type = pair_guard.task_type
            intent = pair_guard.intent
            entities = {}
            required_tools = []
            urgency = "NORMAL"
            pair_fallback_update = self._fallback_update(
                state,
                "INVALID_TASK_INTENT_PAIR",
                "taskType-intent 조합이 허용되지 않습니다.",
                validation="ERROR",
            )
        elif pair_guard.repaired:
            task_type = pair_guard.task_type
            intent = pair_guard.intent
        required_tools = [
            tool
            for tool in required_tools
            if tool in {
                RuntimeTool.GET_RECENT_CONTEXT.value,
                RuntimeTool.SYSTEM_TIME.value,
                RuntimeTool.GET_LONG_TERM_MEMORY.value,
            }
        ]
        dialogue_act = self._dialogue_act_for_router_result(
            state,
            raw_result=None,
            task_type=task_type,
            intent=intent,
        )
        search_decision = self._search_decision_for_router_result(
            state,
            raw_result=None,
            dialogue_act=dialogue_act,
            task_type=task_type,
            intent=intent,
            needs_context=RuntimeTool.GET_RECENT_CONTEXT.value in required_tools,
        )
        if search_decision.get("needs_recent_context") and (
            RuntimeTool.GET_RECENT_CONTEXT.value not in required_tools
        ):
            required_tools.append(RuntimeTool.GET_RECENT_CONTEXT.value)

        update = {
            "problem_type": task_type,
            "problem_definition": decision.problem_definition,
            "task_type": task_type,
            "intent": intent,
            "intent_confidence": self._route_confidence(intent, entities),
            "urgency": urgency,
            "entities": entities,
            "required_tools": required_tools,
            "required_actions": [],
            "requires_spring_action": False,
            "requires_confirmation": False,
            "confirmation_question": None,
            "replace_active_robot_mission": bool(state.get("replace_active_robot_mission", False)),
            "required_outcome": self._required_outcome_for_slot(intent, task_type),
            "constraints": ["Agent is planner; Spring executes actionPlan."],
            "detected_intent": intent,
            "dialogue_act": dialogue_act,
            "user_goal": self._user_goal_for_router_result(
                state,
                raw_result=None,
                dialogue_act=dialogue_act,
                task_type=task_type,
                intent=intent,
            ),
            "response_strategy": self._response_strategy_for_router_result(
                state,
                raw_result=None,
                dialogue_act=dialogue_act,
                task_type=task_type,
            ),
            "search_decision": search_decision,
            "context_required": RuntimeTool.GET_RECENT_CONTEXT.value in required_tools,
            "route_override_applied": True,
            "route_override_reason": route_override_reason,
            "task_intent_pair_repaired": pair_guard.repaired,
            "task_intent_pair_error": pair_guard.reason if pair_guard.fallback_required else None,
        }
        if pair_fallback_update:
            return {**update, **pair_fallback_update}
        if self._router_policy_block_required({**state, **update}):
            return {
                **update,
                **self._policy_block_update({**state, **update}, "POLICY_BLOCKED"),
            }
        return update

    @staticmethod
    def _legacy_entities(intent: str, entities: dict[str, Any]) -> dict[str, Any]:
        normalized = {
            _camel_to_snake(key): value
            for key, value in entities.items()
            if value is not None and value != ""
        }
        if intent == Intent.SAVE_STAFF_MESSAGE.value:
            message = normalized.get("staff_message") or normalized.get("message")
            if message:
                normalized["message"] = message
        if intent == Intent.CALL_NURSE.value:
            reason = normalized.get("call_reason")
            if reason:
                normalized["call_reason"] = reason
        if intent == Intent.INFO_REQUEST.value and "query" not in normalized:
            normalized["query"] = normalized.get("staff_message")
        return normalized

    @staticmethod
    def _router_result_needs_analyze_fallback(data: dict[str, Any]) -> bool:
        if not data:
            return True
        task_type = data.get("taskType") or data.get("task_type") or data.get("problem_type")
        intent = data.get("intent")
        return not task_type or not intent

    @staticmethod
    def _slot_fill_config(intent: Any) -> tuple[str, str] | None:
        if intent == Intent.DELIVER_OBJECT.value:
            return DELIVERY_SLOT_PROMPT, "delivery_slots"
        if intent == Intent.INFO_REQUEST.value:
            return INFO_SLOT_PROMPT, "info_slots"
        if intent == Intent.SAVE_STAFF_MESSAGE.value:
            return STAFF_MESSAGE_SLOT_PROMPT, "staff_message_slots"
        if intent == Intent.CALL_NURSE.value:
            return NURSE_CALL_SLOT_PROMPT, "nurse_call_slots"
        if intent == Intent.EMERGENCY_STOP.value:
            return SYSTEM_CONTROL_SLOT_PROMPT, "system_control_slots"
        if intent == Intent.RETURN_HOME.value:
            return RETURN_HOME_SLOT_PROMPT, "return_home_slots"
        return None

    @staticmethod
    def _slot_fill_payload(state: dict[str, Any]) -> dict[str, Any]:
        def _compact_entities(entities: Any) -> dict[str, Any]:
            if not isinstance(entities, dict):
                return {}
            allow_keys = {
                "target_object",
                "target_object_id",
                "target_object_alias",
                "target_object_aliases",
                "target_location_hint",
                "handover_target_location",
                "call_reason",
                "query",
                "info_kind",
                "message",
                "message_type",
                "body_part",
                "target_role",
                "urgency",
                "info_topic",
                "system_command",
                "finance_symbol",
                "finance_metric",
                "exact_terms",
                "alias_terms",
                "backup_queries",
                "search_intent",
                "domain_category",
                "country",
                "language",
                "expected_answer_type",
                "must_include_concepts",
                "avoid_concepts",
                "preferred_domains",
                "absolute_date_hint",
                "timezone",
                "max_results",
                "search_depth",
                "include_images",
            }
            compacted: dict[str, Any] = {}
            for key, value in entities.items():
                if key not in allow_keys or value in (None, "", []):
                    continue
                compacted_value = GraphNodes._compact_slot_entity_value(value)
                if compacted_value in (None, "", []):
                    continue
                compacted[key] = compacted_value
            return compacted

        context_summary = state.get("context_summary")
        if isinstance(context_summary, str):
            context_summary = truncate_text(context_summary, max_chars=SLOT_FILL_CONTEXT_SUMMARY_MAX_CHARS)

        return {
            "utterance": truncate_text(state.get("utterance"), max_chars=SLOT_FILL_UTTERANCE_MAX_CHARS),
            "normalizedText": truncate_text(
                state.get("normalized_text"),
                max_chars=SLOT_FILL_NORMALIZED_TEXT_MAX_CHARS,
            ),
            "taskType": state.get("task_type"),
            "intent": state.get("intent"),
            "intentConfidence": state.get("intent_confidence"),
            "contextSummary": context_summary,
            "existingEntities": _compact_entities(state.get("entities", {})),
            "activeMissionSummary": GraphNodes._compact_slot_payload_summary(
                state.get("active_mission"),
                SLOT_FILL_ACTIVE_STATE_KEYS,
            ),
            "activeNurseCallSummary": GraphNodes._compact_slot_payload_summary(
                state.get("active_nurse_call"),
                SLOT_FILL_ACTIVE_NURSE_CALL_KEYS,
            ),
        }

    @staticmethod
    def _compact_slot_payload_summary(value: Any, keys: tuple[str, ...]) -> dict[str, Any] | None:
        if not isinstance(value, dict) or not value:
            return None
        summary: dict[str, Any] = {}
        for key in keys:
            if key in value:
                summary[key] = truncate_text(value.get(key), max_chars=SLOT_FILL_ENTITY_TEXT_MAX_CHARS)
        if not summary:
            for key in list(value.keys())[:SLOT_FILL_ENTITY_LIST_MAX]:
                summary[key] = truncate_text(value[key], max_chars=SLOT_FILL_ENTITY_TEXT_MAX_CHARS)
        return summary or None

    @staticmethod
    def _compact_slot_entity_value(value: Any) -> Any:
        if isinstance(value, str):
            return truncate_text(value, max_chars=SLOT_FILL_ENTITY_TEXT_MAX_CHARS)
        if isinstance(value, bool):
            return value
        if value is None or isinstance(value, (int, float)):
            return value
        if isinstance(value, list):
            compacted = [
                GraphNodes._compact_slot_entity_value(item)
                for item in value[:SLOT_FILL_ENTITY_LIST_MAX]
            ]
            compacted = [item for item in compacted if item not in (None, "", [])]
            if len(value) > SLOT_FILL_ENTITY_LIST_MAX:
                compacted.append(f"...truncatedItems:{len(value) - SLOT_FILL_ENTITY_LIST_MAX}")
            return compacted
        if isinstance(value, dict):
            compacted: dict[str, Any] = {}
            for key, item in list(value.items())[:SLOT_FILL_ENTITY_LIST_MAX]:
                compacted_value = GraphNodes._compact_slot_entity_value(item)
                if compacted_value not in (None, "", []):
                    compacted[str(key)] = compacted_value
            if len(value) > SLOT_FILL_ENTITY_LIST_MAX:
                compacted["...truncatedKeys"] = len(value) - SLOT_FILL_ENTITY_LIST_MAX
            return compacted
        return truncate_text(str(value), max_chars=SLOT_FILL_ENTITY_LIST_ITEM_MAX_CHARS)

    def _rule_based_info_slots(self, state: dict[str, Any]) -> dict[str, Any] | None:
        if state.get("intent") != Intent.INFO_REQUEST.value:
            return None
        if not (state.get("route_override_applied") or state.get("light_path_used")):
            return None
        if self._info_request_needs_context_clarification(state):
            return None

        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        raw_query = self._coerce_optional_string(entities.get("query")) or str(
            state.get("utterance") or ""
        )
        if not raw_query.strip():
            return None

        query = self._normalize_info_request_query(raw_query, info_kind="")
        if len(query) < 2:
            return None

        if is_current_time_request(query):
            return {
                "query": query,
                "infoKind": "CURRENT_TIME",
                "requiresWebSearch": False,
                "missingFields": [],
                "ruleBased": True,
            }
        if is_current_date_request(query):
            return {
                "query": query,
                "infoKind": "CURRENT_DATE",
                "requiresWebSearch": False,
                "missingFields": [],
                "ruleBased": True,
            }

        base_payload: dict[str, Any] = {}
        domain_category = self._infer_domain_category(
            query,
            entities=entities,
            base_payload=base_payload,
            info_kind=str(entities.get("info_kind") or entities.get("infoKind") or ""),
        )
        expected_answer_type = self._infer_expected_answer_type(
            query,
            entities=entities,
            base_payload=base_payload,
        )
        info_kind = self._rule_based_info_kind(domain_category, expected_answer_type)
        search_topic = "news" if domain_category in {
            "politics",
            "social_issue",
            "international_affairs",
        } or self._looks_like_news_info_request(state, query) else None
        search_time_range = "day" if search_topic == "news" else None
        requires_web_search = not self._is_deterministic_current_info_request(
            {**state, "entities": {**entities, "query": query}}
        )

        slots: dict[str, Any] = {
            "query": query,
            "infoKind": info_kind,
            "domainCategory": domain_category,
            "expectedAnswerType": expected_answer_type,
            "requiresWebSearch": requires_web_search,
            "missingFields": [],
            "ruleBased": True,
        }
        exact_terms, alias_terms = self._rule_based_exact_alias_terms(query)
        if exact_terms:
            slots["exactTerms"] = exact_terms
        if alias_terms:
            slots["aliasTerms"] = alias_terms
        if search_topic:
            slots["searchTopic"] = search_topic
        if search_time_range:
            slots["searchTimeRange"] = search_time_range
        if domain_category == "finance" and expected_answer_type == "numeric_value":
            symbol = entities.get("finance_symbol") or entities.get("financeSymbol")
            if symbol:
                slots["financeSymbol"] = symbol
            slots["financeMetric"] = "CURRENT_PRICE"
        return slots

    @staticmethod
    def _rule_based_info_kind(
        domain_category: str | None,
        expected_answer_type: str | None,
    ) -> str:
        if domain_category == "weather":
            return "WEATHER"
        if domain_category == "finance" and expected_answer_type == "numeric_value":
            return "FINANCE_QUOTE"
        if domain_category == "finance":
            return "FINANCE"
        if domain_category in {"sports", "esports"}:
            return "SPORTS"
        if domain_category in {"politics", "social_issue", "international_affairs"}:
            return "NEWS"
        if domain_category == "entertainment":
            return "ENTERTAINMENT"
        return "GENERAL"

    @staticmethod
    def _rule_based_exact_alias_terms(query: str) -> tuple[list[str], list[str]]:
        exact_terms = [
            match.group(0)
            for match in re.finditer(r"\b[A-Z][A-Z0-9]*(?:\.[A-Z0-9]+)*\b", str(query or ""))
        ]
        return GraphNodes._dedupe_strings(exact_terms), []

    def _slot_state_update(
        self,
        state: dict[str, Any],
        raw_slots: dict[str, Any],
    ) -> dict[str, Any]:
        intent = state.get("intent")
        task_type = state.get("task_type")
        slot_entities = self._legacy_entities(intent, raw_slots)
        entities = {
            **state.get("entities", {}),
            **{
                key: value
                for key, value in slot_entities.items()
                if key != "missing_fields" and value is not None and value != ""
            },
        }
        required_tools = list(state.get("required_tools", []))
        required_actions = self._required_actions_for_intent(intent)
        urgency = self._slot_urgency(intent, raw_slots, state.get("urgency", "NORMAL"))
        search_decision = state.get("search_decision")

        if intent == Intent.DELIVER_OBJECT.value:
            required_tools = self._append_unique(
                required_tools,
                RuntimeTool.GET_OBJECT_POLICY.value,
            )
        elif intent == Intent.INFO_REQUEST.value:
            required_tools = [
                tool
                for tool in required_tools
                if tool not in {RuntimeTool.WEB_SEARCH.value, RuntimeTool.SYSTEM_TIME.value}
            ]
            info_kind = str(
                entities.get("info_kind")
                or raw_slots.get("infoKind")
                or raw_slots.get("info_kind")
                or ""
            )
            search_topic_hint = self._normalize_search_topic(
                entities.get("search_topic")
                or entities.get("searchTopic")
                or raw_slots.get("searchTopic")
                or raw_slots.get("search_topic")
            )
            query_text = str(entities.get("query") or state.get("utterance") or "")
            if (
                info_kind == "FINANCE_QUOTE"
                or (
                    search_topic_hint != "news"
                    and not self._looks_like_news_info_request(state, query_text)
                    and is_finance_quote_request(query_text)
                )
            ):
                entities["info_kind"] = "FINANCE_QUOTE"
                entities["finance_symbol"] = entities.get("finance_symbol") or entities.get(
                    "financeSymbol"
                ) or extract_finance_symbol(query_text)
                entities["finance_metric"] = "CURRENT_PRICE"
                entities["query"] = self._finance_quote_search_query(entities)
            entities = self._normalize_info_request_entities(entities)
            deterministic_current_info = self._is_deterministic_current_info_request(
                {**state, "entities": entities}
            ) or info_kind in {"CURRENT_TIME", "CURRENT_DATE"}
            search_decision = self._slot_search_decision(
                state,
                entities=entities,
                raw_slots=raw_slots,
                deterministic_current_info=deterministic_current_info,
            )
            if deterministic_current_info:
                required_tools = self._append_unique(required_tools, RuntimeTool.SYSTEM_TIME.value)
            elif search_decision.get("should_search"):
                required_tools = self._append_unique(required_tools, RuntimeTool.WEB_SEARCH.value)
        else:
            search_decision = state.get("search_decision")

        update = {
            "entities": entities,
            "urgency": urgency,
            "required_tools": required_tools,
            "required_actions": required_actions,
            "requires_spring_action": bool(required_actions),
            "required_outcome": self._required_outcome_for_slot(intent, task_type),
            "search_decision": search_decision,
            "replace_active_robot_mission": self._slot_replace_active_mission(
                state,
                raw_slots,
            ),
            "context_required": RuntimeTool.GET_RECENT_CONTEXT.value in required_tools,
        }
        update["planning_required"] = self._should_use_planning({**state, **update})
        return update

    @staticmethod
    def _slot_urgency(intent: Any, raw_slots: dict[str, Any], default: str) -> str:
        urgency = raw_slots.get("urgency")
        if isinstance(urgency, str) and urgency:
            return urgency
        if intent == Intent.EMERGENCY_STOP.value:
            return "EMERGENCY"
        if intent == Intent.CALL_NURSE.value:
            return "HIGH"
        return default or "NORMAL"

    @staticmethod
    def _slot_replace_active_mission(
        state: dict[str, Any],
        raw_slots: dict[str, Any],
    ) -> bool:
        if "replaceActiveRobotMission" in raw_slots:
            return bool(raw_slots.get("replaceActiveRobotMission"))
        if "replace_active_robot_mission" in raw_slots:
            return bool(raw_slots.get("replace_active_robot_mission"))
        return bool(state.get("replace_active_robot_mission", False))

    @staticmethod
    def _required_outcome_for_slot(intent: Any, task_type: Any) -> str:
        if intent in {
            Intent.DELIVER_OBJECT.value,
            Intent.RETURN_HOME.value,
            Intent.EMERGENCY_STOP.value,
            Intent.SAVE_STAFF_MESSAGE.value,
            Intent.CALL_NURSE.value,
        }:
            return "Build deterministic payload/actionPlan for Spring execution."
        if task_type == TaskType.INFO_REQUEST.value or intent == Intent.INFO_REQUEST.value:
            return "Use selected runtime information tool and generate a safe answer."
        if task_type == TaskType.SMALL_TALK.value:
            return "Generate a conversational response."
        return "Produce a safe final response without Spring actionPlan."

    def _should_use_planning(self, state: dict[str, Any]) -> bool:
        if state.get("agent_state") in {
            AgentStateStatus.POLICY_BLOCKED.value,
            AgentStateStatus.FALLBACK.value,
            AgentStateStatus.ERROR.value,
        }:
            return False
        if state.get("fast_path_used") or state.get("light_path_used"):
            return False
        if state.get("pre_policy_guard_applied"):
            return False

        normalized_text = str(state.get("normalized_text") or state.get("utterance") or "")
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        if self._should_defer_for_context_reference(
            normalized_text,
            entities if isinstance(entities, dict) else {},
        ):
            return True
        if state.get("reference_resolution_mode"):
            return True

        task_type = state.get("task_type")
        intent = state.get("intent")
        confidence = self._coerce_float(state.get("intent_confidence"), default=0.0)

        if task_type == TaskType.FALLBACK.value or intent == Intent.UNKNOWN.value:
            return True
        if intent == Intent.DELIVER_OBJECT.value and not entities.get("target_object"):
            return True
        if task_type == TaskType.INFO_REQUEST.value:
            query = str(entities.get("query") or state.get("utterance") or "").strip()
            if len(query) < 2:
                return True
        if task_type in {
            TaskType.ROBOT_ACTION.value,
            TaskType.NURSE_CALL.value,
            TaskType.STAFF_MESSAGE.value,
            TaskType.SYSTEM_CONTROL.value,
        }:
            return confidence < 0.85 and not state.get("route_override_applied")
        return confidence < 0.6 and not state.get("route_override_applied")

    @staticmethod
    def _candidate_next_actions(state: dict[str, Any]) -> list[str]:
        task_type = state.get("task_type")
        intent = state.get("intent")
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        planning_required = bool(state.get("planning_required"))
        required_tools = set(state.get("required_tools", []))
        search_decision = (
            state.get("search_decision") if isinstance(state.get("search_decision"), dict) else {}
        )
        should_search = bool(
            search_decision.get("should_search", task_type == TaskType.INFO_REQUEST.value)
        )

        if task_type == TaskType.INFO_REQUEST.value:
            if (
                RuntimeTool.SYSTEM_TIME.value in required_tools
                and RuntimeTool.WEB_SEARCH.value not in required_tools
            ):
                return [NextAction.GENERATE_ANSWER.value]
            if state.get("search_results"):
                return [NextAction.GENERATE_ANSWER.value]
            if not should_search:
                return [NextAction.GENERATE_ANSWER.value]
            if planning_required:
                return [NextAction.WEB_SEARCH.value, NextAction.FALLBACK.value]
            return [NextAction.WEB_SEARCH.value]
        if task_type == TaskType.SMALL_TALK.value:
            return [NextAction.GENERATE_ANSWER.value]
        if intent == Intent.DELIVER_OBJECT.value:
            if not entities.get("target_object"):
                return [NextAction.FALLBACK.value]
            if planning_required:
                return [NextAction.BUILD_PAYLOAD.value, NextAction.FALLBACK.value]
            return [NextAction.BUILD_PAYLOAD.value]
        if intent in {
            Intent.SAVE_STAFF_MESSAGE.value,
            Intent.CALL_NURSE.value,
            Intent.EMERGENCY_STOP.value,
            Intent.RETURN_HOME.value,
        }:
            if planning_required:
                return [NextAction.BUILD_PAYLOAD.value, NextAction.FALLBACK.value]
            return [NextAction.BUILD_PAYLOAD.value]
        return [NextAction.FALLBACK.value]

    @staticmethod
    def _required_tools_for_router_result(
        state: dict[str, Any],
        data: dict[str, Any],
    ) -> list[str]:
        intent = data.get("intent")
        task_type = data.get("task_type") or data.get("taskType")
        tools: list[str] = []
        raw_search_decision = data.get("searchDecision")
        if not isinstance(raw_search_decision, dict):
            raw_search_decision = data.get("search_decision")
        if has_context_reference(state.get("normalized_text", state.get("utterance", ""))):
            tools.append(RuntimeTool.GET_RECENT_CONTEXT.value)
        if isinstance(raw_search_decision, dict):
            needs_recent_context = bool(
                raw_search_decision.get("needsRecentContext")
                if "needsRecentContext" in raw_search_decision
                else raw_search_decision.get("needs_recent_context")
            )
            if needs_recent_context and RuntimeTool.GET_RECENT_CONTEXT.value not in tools:
                tools.append(RuntimeTool.GET_RECENT_CONTEXT.value)
        if intent == Intent.DELIVER_OBJECT.value:
            tools.append(RuntimeTool.GET_OBJECT_POLICY.value)
        if task_type == TaskType.INFO_REQUEST.value or intent == Intent.INFO_REQUEST.value:
            if GraphNodes._is_deterministic_current_info_request(state):
                tools.append(RuntimeTool.SYSTEM_TIME.value)
        return tools

    def _dialogue_act_for_router_result(
        self,
        state: dict[str, Any],
        *,
        raw_result: dict[str, Any] | None,
        task_type: str,
        intent: str,
    ) -> str:
        if isinstance(raw_result, dict):
            value = self._coerce_optional_string(
                raw_result.get("dialogueAct") or raw_result.get("dialogue_act")
            )
            if value:
                return value
        utterance = str(state.get("utterance") or "")
        if intent == Intent.INFO_REQUEST.value:
            return "EXPLICIT_INFO_QUESTION"
        if intent == Intent.SAVE_STAFF_MESSAGE.value:
            return "STAFF_RELAY_REQUEST"
        if intent in {
            Intent.DELIVER_OBJECT.value,
            Intent.RETURN_HOME.value,
            Intent.CALL_NURSE.value,
            Intent.EMERGENCY_STOP.value,
        }:
            return "ACTION_REQUEST"
        if needs_recent_context(utterance):
            return "CONVERSATION_REPAIR"
        if is_service_complaint_text(utterance):
            return "LIGHT_COMPLAINT"
        if task_type == TaskType.SMALL_TALK.value:
            return "GENERAL_SMALL_TALK"
        return "GENERAL_SMALL_TALK"

    def _user_goal_for_router_result(
        self,
        state: dict[str, Any],
        *,
        raw_result: dict[str, Any] | None,
        dialogue_act: str,
        task_type: str,
        intent: str,
    ) -> str:
        if isinstance(raw_result, dict):
            value = self._coerce_optional_string(
                raw_result.get("userGoal") or raw_result.get("user_goal")
            )
            if value:
                return value
        utterance = str(state.get("utterance") or "").strip()
        if dialogue_act == "CONVERSATION_REPAIR":
            return "Repair the flow after the previous reply felt off."
        if dialogue_act == "TOPIC_SUGGESTION_REQUEST":
            return "Get a natural topic suggestion that fits the current conversation."
        if dialogue_act in {"LIGHT_COMPLAINT", "EMOTION_EXPRESSION"}:
            return "Be understood and receive a brief empathetic response."
        if intent == Intent.INFO_REQUEST.value:
            return "Get a direct factual answer."
        if task_type == TaskType.SMALL_TALK.value:
            return "Continue the conversation naturally."
        return utterance or "Handle the current request safely."

    def _response_strategy_for_router_result(
        self,
        state: dict[str, Any],
        *,
        raw_result: dict[str, Any] | None,
        dialogue_act: str,
        task_type: str,
    ) -> list[str]:
        default_by_act = {
            "LIGHT_COMPLAINT": [
                "Acknowledge the complaint first.",
                "Stay on the same topic and avoid unsolicited explanations.",
            ],
            "EMOTION_EXPRESSION": [
                "Reflect the user's feeling briefly.",
                "Keep the response short and calm.",
            ],
            "TOPIC_SUGGESTION_REQUEST": [
                "Suggest one or two conversation directions tied to recent context.",
                "If context is weak, ask a brief preference question instead of inventing a random topic.",
            ],
            "CONVERSATION_REPAIR": [
                "Acknowledge that the previous reply missed the point.",
                "Realign naturally without defending the system or changing the topic.",
            ],
            "EXPLICIT_INFO_QUESTION": [
                "Answer directly and only with requested facts.",
            ],
            "GENERAL_SMALL_TALK": [
                "Keep the tone natural and connected to the latest turn.",
            ],
        }
        default_strategy = default_by_act.get(dialogue_act, [])
        if task_type == TaskType.SMALL_TALK.value and not default_strategy:
            default_strategy = default_by_act["GENERAL_SMALL_TALK"]
        if isinstance(raw_result, dict):
            value = raw_result.get("responseStrategy") or raw_result.get("response_strategy")
            strategy = self._coerce_string_list(value, default_strategy)
            return strategy or default_strategy
        return default_strategy

    def _search_decision_for_router_result(
        self,
        state: dict[str, Any],
        *,
        raw_result: dict[str, Any] | None,
        dialogue_act: str,
        task_type: str,
        intent: str,
        needs_context: bool,
    ) -> dict[str, Any]:
        raw_decision = {}
        if isinstance(raw_result, dict):
            raw_decision = raw_result.get("searchDecision") or raw_result.get("search_decision") or {}
        if not isinstance(raw_decision, dict):
            raw_decision = {}
        deterministic_time = self._is_deterministic_current_info_request(state)
        current_web_info = self._is_current_web_search_request(state)
        default_should_search = intent == Intent.INFO_REQUEST.value and not deterministic_time
        if dialogue_act in {
            "EMOTION_EXPRESSION",
            "LIGHT_COMPLAINT",
            "TOPIC_SUGGESTION_REQUEST",
            "CONVERSATION_REPAIR",
            "GENERAL_SMALL_TALK",
        }:
            default_should_search = False
        elif current_web_info:
            default_should_search = True
        needs_recent_context_default = needs_context or dialogue_act == "CONVERSATION_REPAIR"
        should_search = self._coerce_bool(
            raw_decision.get("shouldSearch")
            if "shouldSearch" in raw_decision
            else raw_decision.get("should_search"),
            default_should_search,
        )
        if deterministic_time:
            should_search = False
        elif current_web_info:
            should_search = True
        needs_recent_context_value = self._coerce_bool(
            raw_decision.get("needsRecentContext")
            if "needsRecentContext" in raw_decision
            else raw_decision.get("needs_recent_context"),
            needs_recent_context_default,
        )
        reason = self._coerce_optional_string(raw_decision.get("reason"))
        if reason is None:
            if deterministic_time:
                reason = "Current time/date can be answered deterministically."
            elif should_search:
                reason = "User is explicitly asking for factual information."
            elif dialogue_act == "CONVERSATION_REPAIR":
                reason = "This is a repair of the previous reply, not a retrieval request."
            else:
                reason = "A conversational reply is more appropriate than external search."
        return {
            "should_search": should_search,
            "needs_recent_context": needs_recent_context_value,
            "reason": reason,
        }

    def _slot_search_decision(
        self,
        state: dict[str, Any],
        *,
        entities: dict[str, Any],
        raw_slots: dict[str, Any],
        deterministic_current_info: bool,
    ) -> dict[str, Any]:
        current = (
            dict(state.get("search_decision"))
            if isinstance(state.get("search_decision"), dict)
            else {}
        )
        if deterministic_current_info:
            return {
                **current,
                "should_search": False,
                "needs_recent_context": False,
                "reason": "Current time/date can be answered deterministically.",
            }
        requires_web_search = self._coerce_bool(
            raw_slots.get("requiresWebSearch")
            if "requiresWebSearch" in raw_slots
            else raw_slots.get("requires_web_search"),
            current.get("should_search", True),
        )
        if state.get("dialogue_act") == "EXPLICIT_INFO_QUESTION":
            requires_web_search = True
        if state.get("dialogue_act") in {
            "EMOTION_EXPRESSION",
            "LIGHT_COMPLAINT",
            "TOPIC_SUGGESTION_REQUEST",
            "CONVERSATION_REPAIR",
            "GENERAL_SMALL_TALK",
        }:
            requires_web_search = False
        elif self._is_current_web_search_request({**state, "entities": entities}):
            requires_web_search = True
        return {
            **current,
            "should_search": requires_web_search,
            "needs_recent_context": bool(current.get("needs_recent_context", False)),
            "reason": current.get("reason")
            or (
                "User is explicitly asking for factual information."
                if requires_web_search
                else "A conversational reply is more appropriate than web search."
            ),
        }

    @staticmethod
    def _required_actions_for_intent(intent: Any) -> list[str]:
        if intent == Intent.DELIVER_OBJECT.value:
            return [ActionType.SAVE_REQUEST_MISSION.value, ActionType.INVOKE_CONTROL_PC.value]
        if intent == Intent.RETURN_HOME.value:
            return [ActionType.SAVE_REQUEST_MISSION.value, ActionType.INVOKE_CONTROL_PC.value]
        if intent == Intent.EMERGENCY_STOP.value:
            return [ActionType.INVOKE_CONTROL_PC.value]
        if intent == Intent.SAVE_STAFF_MESSAGE.value:
            return [
                ActionType.SAVE_REQUEST_MISSION.value,
                ActionType.SAVE_STAFF_MESSAGE.value,
            ]
        if intent == Intent.CALL_NURSE.value:
            return [
                ActionType.SAVE_REQUEST_MISSION.value,
                ActionType.TRIGGER_NURSE_CALL.value,
            ]
        return []

    @staticmethod
    def _urgency_for_router_result(data: dict[str, Any]) -> str:
        intent = data.get("intent")
        if intent == Intent.EMERGENCY_STOP.value:
            return "EMERGENCY"
        if intent == Intent.CALL_NURSE.value:
            return "HIGH"
        entities = data.get("entities")
        if isinstance(entities, dict):
            urgency = entities.get("urgency")
            if isinstance(urgency, str) and urgency:
                return urgency
        return "NORMAL"

    @staticmethod
    def _required_outcome_for_router(router_output: RouterOutput) -> str:
        if router_output.required_actions:
            actions = ", ".join(_enum_text(item) for item in router_output.required_actions)
            return f"Build deterministic payload/actionPlan for Spring actions: {actions}."
        if router_output.required_tools:
            tools = ", ".join(_enum_text(item) for item in router_output.required_tools)
            return f"Use runtime tools if needed, then produce a safe response: {tools}."
        return "Produce a safe final response without Spring actionPlan."

    @staticmethod
    def _router_policy_block_required(update: dict[str, Any]) -> bool:
        text = str(update.get("normalized_text") or "")
        if update.get("intent") == Intent.DELIVER_OBJECT.value:
            return False
        if update.get("intent") in {Intent.SAVE_STAFF_MESSAGE.value, Intent.CALL_NURSE.value}:
            return False
        return is_direct_medical_request(text)

    @staticmethod
    def _has_context_reference(text: str) -> bool:
        return has_context_reference(text) or any(
            keyword in text for keyword in ("그거", "아까", "방금", "그 물건")
        )

    @staticmethod
    def _should_defer_for_context_reference(
        text: str,
        entities: dict[str, Any] | None = None,
        decision: Any | None = None,
    ) -> bool:
        if not GraphNodes._has_context_reference(text):
            return False
        if not GraphNodes._route_override_enabled():
            return True
        route_decision = decision or route_override_for_text(text, entities or {})
        if route_decision is None:
            return True
        return route_decision.intent not in {
            Intent.SAVE_STAFF_MESSAGE.value,
            Intent.CALL_NURSE.value,
            Intent.EMERGENCY_STOP.value,
        }

    @staticmethod
    def _route_override_enabled() -> bool:
        return True

    def action_selection(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        update = self._trace_update(state, "action_selection")
        if state.get("fast_path_used"):
            return self._with_latency(
                state,
                {**update, "next_action": NextAction.FINAL.value},
                "actionSelectionLlmMs",
                node_start,
            )
        if state.get("light_path_used"):
            return self._with_latency(
                state,
                {**update, **self._light_path_action_selection(state)},
                "actionSelectionLlmMs",
                node_start,
            )
        if state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value:
            return self._with_latency(
                state,
                {**update, "next_action": NextAction.FINAL.value},
                "actionSelectionLlmMs",
                node_start,
            )

        deterministic_update = self._deterministic_action_selection(state)
        preferred_next_action = deterministic_update["next_action"]
        candidate_next_actions = deterministic_update.get("candidate_next_actions", [])
        llm_required = bool(deterministic_update.get("llm_action_selection_required"))
        if not llm_required or len(candidate_next_actions) <= 1:
            return self._with_latency(
                state,
                {
                    **update,
                    **deterministic_update,
                    "next_action": preferred_next_action,
                    "latency": {"actionSelectionLlmMs": 0},
                },
                "actionSelectionLlmMs",
                node_start,
            )
        llm_start = time.perf_counter()
        selection_messages = self._llm_messages(
            ACTION_SELECTION_PROMPT,
            state,
            {
                "preferred_next_action": preferred_next_action,
                "candidate_next_actions": candidate_next_actions,
            },
            node_name="action_selection",
        )
        selection, trace_entry, llm_error = self._call_llm_json_with_trace(
            state,
            node_name="action_selection",
            schema_name="action_selection",
            client=self._reasoning_client(),
            messages=selection_messages,
        )
        llm_update = self._llm_count_update(state)
        llm_trace_update = self._llm_trace_update(state, trace_entry)
        llm_latency = self._elapsed_ms(llm_start)
        if llm_error is None and selection is not None:
            selected_next_action = self._coerce_next_action(
                selection.get("next_action") or selection.get("nextAction"),
                candidate_next_actions,
                preferred_next_action,
            )
        else:
            selected_next_action = preferred_next_action

        return self._with_latency(
            state,
            {
                **update,
                **deterministic_update,
                **llm_update,
                **llm_trace_update,
                "next_action": selected_next_action,
                "latency": {"actionSelectionLlmMs": llm_latency},
            },
            "actionSelectionLlmMs",
            node_start,
        )

    @staticmethod
    def _light_path_action_selection(state: dict[str, Any]) -> dict[str, Any]:
        if state.get("agent_state") in {
            AgentStateStatus.FALLBACK.value,
            AgentStateStatus.POLICY_BLOCKED.value,
            AgentStateStatus.ERROR.value,
        }:
            return {"next_action": NextAction.FINAL.value}
        if state.get("next_action") == NextAction.GENERATE_ANSWER.value:
            return {"next_action": NextAction.GENERATE_ANSWER.value}
        if state.get("task_type") == TaskType.INFO_REQUEST.value:
            if state.get("search_results"):
                return {"next_action": NextAction.GENERATE_ANSWER.value}
            return {"next_action": NextAction.WEB_SEARCH.value}
        if state.get("task_type") == TaskType.SMALL_TALK.value:
            return {"next_action": NextAction.GENERATE_ANSWER.value}
        if state.get("intent") == Intent.DELIVER_OBJECT.value:
            return {"next_action": NextAction.BUILD_PAYLOAD.value}
        return {"next_action": NextAction.FALLBACK.value}

    def _deterministic_action_selection(self, state: dict[str, Any]) -> dict[str, Any]:
        confidence = state.get("intent_confidence", 0.0)
        task_type = state.get("task_type")
        intent = state.get("intent")
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        execution_tasks = {
            TaskType.ROBOT_ACTION.value,
            TaskType.NURSE_CALL.value,
            TaskType.STAFF_MESSAGE.value,
            TaskType.SYSTEM_CONTROL.value,
        }
        planning_required = bool(state.get("planning_required"))
        candidate_next_actions = self._candidate_next_actions(state)

        if not state.get("route_override_applied") and (
            confidence < 0.5 or (task_type in execution_tasks and confidence < 0.8)
        ):
            if planning_required and len(candidate_next_actions) > 1:
                return {
                    "next_action": NextAction.FALLBACK.value,
                    "candidate_next_actions": candidate_next_actions,
                    "llm_action_selection_required": True,
                    "error_code": state.get("error_code") or "LOW_CONFIDENCE",
                    "error_message": state.get("error_message") or "의도 신뢰도가 낮습니다.",
                }
            return {
                "next_action": NextAction.FALLBACK.value,
                "candidate_next_actions": [NextAction.FALLBACK.value],
                "llm_action_selection_required": False,
                "error_code": state.get("error_code") or "LOW_CONFIDENCE",
                "error_message": state.get("error_message") or "의도 신뢰도가 낮습니다.",
            }

        next_action = candidate_next_actions[0] if candidate_next_actions else NextAction.FALLBACK.value
        llm_action_selection_required = planning_required and len(candidate_next_actions) > 1

        if intent == Intent.DELIVER_OBJECT.value and not entities.get("target_object"):
            next_action = NextAction.FALLBACK.value
            candidate_next_actions = [NextAction.FALLBACK.value]
            llm_action_selection_required = False

        return {
            "next_action": next_action,
            "candidate_next_actions": candidate_next_actions,
            "llm_action_selection_required": llm_action_selection_required,
        }

    def fetch_object_policy(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        update = self._trace_update(state, "fetch_object_policy")
        if state.get("intent") != Intent.DELIVER_OBJECT.value:
            return self._with_latency(state, update, "objectPolicyMs", node_start)

        return self._with_latency(
            state,
            self._object_policy_update(state, update),
            "objectPolicyMs",
            node_start,
        )

    def _object_policy_update(
        self,
        state: dict[str, Any],
        update: dict[str, Any],
    ) -> dict[str, Any]:
        candidate_object = state.get("entities", {}).get("target_object")
        if not candidate_object:
            return {
                **update,
                **self._fallback_update(
                    state,
                    "TARGET_OBJECT_MISSING",
                    "전달할 물품을 확인할 수 없습니다.",
                    validation="ERROR",
                ),
                "task_type": TaskType.FALLBACK.value,
                "intent": Intent.UNKNOWN.value,
            }

        policy_candidate = robot_object_policy_candidate(candidate_object)
        metadata = {
            **(state.get("metadata", {}) if isinstance(state.get("metadata"), dict) else {}),
            "requestedObject": candidate_object,
        }
        if policy_candidate != candidate_object:
            metadata["robotObjectPolicyCandidate"] = policy_candidate
        payload = {
            "requestId": state["request_id"],
            "sessionId": state["session_id"],
            "tabletId": state["tablet_id"],
            "patientId": state["patient_id"],
            "candidateObject": policy_candidate,
            "metadata": metadata,
        }
        update = {
            **update,
            **self._used_tool_update(state, RuntimeTool.GET_OBJECT_POLICY.value),
        }

        try:
            policy_response = self._call_async(
                self.dependencies.object_policy_client.get_object_policy,
                payload,
            )
        except Exception as exc:
            return {
                **update,
                "object_policy_error": str(exc),
                "task_type": TaskType.ROBOT_ACTION.value,
                "intent": Intent.DELIVER_OBJECT.value,
                **self._fallback_update(
                    state,
                    "OBJECT_POLICY_LOOKUP_FAILED",
                    "물품 정책을 확인하지 못했습니다.",
                    validation="ERROR",
                ),
                "agent_state": AgentStateStatus.ERROR.value,
                "detected_intent": Intent.DELIVER_OBJECT.value,
                "error_message": "\ubb3c\ud488 \uc815\ucc45\uc744 \ud655\uc778\ud558\uc9c0 \ubabb\ud588\uc2b5\ub2c8\ub2e4.",
                "robot_task_payload": None,
                "request_record_payload": None,
                "staff_payload": None,
                "nurse_call_payload": None,
                "system_control_payload": None,
            }

        validation = validate_object_policy_response(policy_response)
        safe_policy_response = policy_response if isinstance(policy_response, dict) else {}
        policy_objects = self._policy_objects(safe_policy_response)
        base_policy_update = {
            "object_policy": policy_response,
            "tool_results": self._tool_result_update(
                state,
                RuntimeTool.GET_OBJECT_POLICY.value,
                policy_response,
            ),
            "object_policy_loaded": bool(safe_policy_response.get("success")),
            "allowed_objects": policy_objects["allowed"],
            "dangerous_objects": policy_objects["dangerous"],
            "object_aliases": [
                alias
                for item in policy_objects["allowed"] + policy_objects["dangerous"]
                for alias in item.get("aliases", [])
            ],
            "target_object_validation": validation.validation,
            "detected_intent": Intent.DELIVER_OBJECT.value,
        }

        if validation.status == AgentStateStatus.POLICY_BLOCKED:
            matched_object = validation.matched_object or {}
            blocked_state = {
                **state,
                "entities": {
                    **state.get("entities", {}),
                    "target_object": matched_object.get("displayName", candidate_object),
                },
            }
            return {
                **update,
                **base_policy_update,
                **self._policy_block_update(
                    blocked_state,
                    validation.error_code or "POLICY_BLOCKED",
                ),
            }

        if validation.status in {AgentStateStatus.FALLBACK, AgentStateStatus.ERROR}:
            return {
                **update,
                **base_policy_update,
                **self._fallback_update(
                    state,
                    validation.error_code or "OBJECT_POLICY_UNKNOWN",
                    validation.error_message or "물품 정책을 확인할 수 없습니다.",
                    validation=validation.validation,
                ),
                "agent_state": validation.status.value,
                "task_type": TaskType.ROBOT_ACTION.value,
                "intent": Intent.DELIVER_OBJECT.value,
                "detected_intent": Intent.DELIVER_OBJECT.value,
                "robot_task_payload": None,
                "request_record_payload": None,
                "staff_payload": None,
                "nurse_call_payload": None,
                "system_control_payload": None,
            }

        matched_object = validation.matched_object or {}
        entities = {
            **state.get("entities", {}),
            "target_object": matched_object.get("displayName", candidate_object),
            "target_object_id": matched_object.get("objectId"),
        }
        return {
            **update,
            **base_policy_update,
            "entities": entities,
        }

    def _lookup_object_policy(
        self,
        state: dict[str, Any],
        candidate_object: str,
    ) -> dict[str, Any]:
        policy_candidate = robot_object_policy_candidate(candidate_object)
        metadata = {
            **(state.get("metadata", {}) if isinstance(state.get("metadata"), dict) else {}),
            "requestedObject": candidate_object,
        }
        if policy_candidate != candidate_object:
            metadata["robotObjectPolicyCandidate"] = policy_candidate
        payload = {
            "requestId": state["request_id"],
            "sessionId": state["session_id"],
            "tabletId": state["tablet_id"],
            "patientId": state["patient_id"],
            "candidateObject": policy_candidate,
            "metadata": metadata,
        }
        try:
            policy_response = self._call_async(
                self.dependencies.object_policy_client.get_object_policy,
                payload,
            )
        except Exception as exc:
            return {
                "object_policy_error": str(exc),
                "object_policy_loaded": False,
                "target_object_validation": "ERROR",
                "error_code": "OBJECT_POLICY_LOOKUP_FAILED",
                "error_message": "물품 정책을 확인하지 못했습니다.",
            }

        validation = validate_object_policy_response(policy_response)
        safe_policy_response = policy_response if isinstance(policy_response, dict) else {}
        policy_objects = self._policy_objects(safe_policy_response)
        return {
            "object_policy": policy_response,
            "tool_results": self._tool_result_update(
                state,
                RuntimeTool.GET_OBJECT_POLICY.value,
                policy_response,
            ),
            "object_policy_loaded": bool(safe_policy_response.get("success")),
            "allowed_objects": policy_objects["allowed"],
            "dangerous_objects": policy_objects["dangerous"],
            "object_aliases": [
                alias
                for item in policy_objects["allowed"] + policy_objects["dangerous"]
                for alias in item.get("aliases", [])
            ],
            "target_object_validation": validation.validation,
            "error_code": validation.error_code,
            "error_message": validation.error_message,
        }

    def internal_tool_execution(self, state: dict[str, Any]) -> dict[str, Any]:
        update = self._trace_update(state, "internal_tool_execution")
        if (
            state.get("next_action") != NextAction.WEB_SEARCH.value
            and RuntimeTool.WEB_SEARCH.value not in state.get("required_tools", [])
        ):
            return update
        if RuntimeTool.WEB_SEARCH.value in state.get("used_tools", []):
            return update

        if self._info_request_needs_context_clarification(state):
            return {
                **update,
                **self._fallback_update(
                    state,
                    "INFO_REQUEST_CONTEXT_REQUIRED",
                    "Recent context is required before searching.",
                    validation="ERROR",
                ),
                "task_type": TaskType.INFO_REQUEST.value,
                "intent": Intent.INFO_REQUEST.value,
                "response_text": self._info_request_clarification_text(state, None),
                "search_attempt_count": 0,
                "search_queries_tried": [],
                "search_validation": {
                    "needsContext": True,
                    "needsClarification": True,
                    "reason": "recent context missing for follow-up information question",
                },
                "progress_state": PROGRESS_STATE_PROCESSING,
                "interim_response_text": WEB_SEARCH_INTERIM_RESPONSE,
            }

        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        normalized_query = self._normalize_info_request_query(
            str(entities.get("query") or state.get("utterance") or ""),
            info_kind=str(entities.get("info_kind") or entities.get("infoKind") or ""),
        )
        base_payload = {
            "requestId": state["request_id"],
            "sessionId": state["session_id"],
            "patientId": state["patient_id"],
            "query": normalized_query or state.get("utterance"),
            "metadata": self._search_metadata(state),
        }
        search_topic = self._normalize_search_topic(
            entities.get("search_topic") or entities.get("searchTopic")
        )
        if not search_topic and self._looks_like_news_info_request(
            state,
            normalized_query or str(state.get("utterance") or ""),
        ):
            search_topic = "news"
        if search_topic:
            base_payload["topic"] = search_topic
        search_time_range = self._coerce_optional_string(
            entities.get("search_time_range") or entities.get("searchTimeRange")
        )
        if search_topic == "news" and not search_time_range:
            search_time_range = "day"
        if search_time_range:
            base_payload["timeRange"] = search_time_range
        search_plan = self._build_search_plan(
            state,
            entities=entities,
            base_payload=base_payload,
        )
        if search_plan.get("country"):
            base_payload["country"] = search_plan.get("country")
        if search_plan.get("expectedAnswerType"):
            base_payload["expectedAnswerType"] = search_plan.get("expectedAnswerType")
        elif search_plan.get("expected_answer_type"):
            base_payload["expectedAnswerType"] = search_plan.get("expected_answer_type")
        if search_plan.get("language"):
            base_payload["language"] = search_plan.get("language")
        if search_plan.get("domainCategory"):
            base_payload["domainCategory"] = search_plan.get("domainCategory")
        update = {
            **update,
            **self._used_tool_update(state, RuntimeTool.WEB_SEARCH.value),
            "progress_state": PROGRESS_STATE_SEARCHING,
            "interim_response_text": WEB_SEARCH_INTERIM_RESPONSE,
            "search_plan": search_plan,
        }
        search_attempt_count = 0
        rewritten_search_query: str | None = None
        search_queries_tried: list[str] = []
        llm_trace = state.get("llm_trace", [])
        llm_call_count = state.get("llm_call_count", 0)
        search_debug: list[dict[str, Any]] = []
        last_validation: dict[str, Any] | None = None
        last_payload = dict(base_payload)
        last_result: dict[str, Any] = {
            "success": False,
            "provider": "tavily",
            "query": "",
            "answer": None,
            "results": [],
            "error": "NO_QUERY_ATTEMPTED",
        }
        try:
            candidate_queries: list[tuple[str, str]] = [
                (self._coerce_optional_string(query) or "", "originalSearchPlan")
                for query in search_plan.get("queries") or []
            ]
            candidate_queries = [
                (query, source)
                for query, source in candidate_queries
                if query
            ]
            attempted_query_keys: set[str] = set()
            previous_validation: dict[str, Any] | None = None

            while candidate_queries and search_attempt_count < SEARCH_PLAN_MAX_CANDIDATES:
                current_query, retry_source = candidate_queries.pop(0)
                if not current_query:
                    continue

                query_key = self._search_attempt_key(current_query, retry_source)
                if query_key in attempted_query_keys:
                    continue

                search_attempt_count += 1
                attempted_query_keys.add(query_key)
                payload = self._rebuild_search_payload(
                    base_payload=base_payload,
                    query=current_query,
                    search_plan=search_plan,
                    recovery_plan=(
                        previous_validation.get("recovery_search_plan") if previous_validation is not None else None
                    ),
                    retry_source=retry_source,
                )
                last_payload = payload
                search_queries_tried.append(current_query)
                timeout_budget = self._timeout_budget_snapshot(state)
                logger.info(
                    "Agent timeout budgets before web search: agent_total_timeout=%s web_search_timeout=%s validation_timeout=%s agent_elapsed_ms=%s agent_remaining_ms=%s attempt=%s query=%s",
                    timeout_budget["agent_total_timeout_seconds"],
                    timeout_budget["web_search_timeout_seconds"],
                    timeout_budget["validation_timeout_seconds"],
                    timeout_budget["agent_elapsed_ms"],
                    timeout_budget["agent_remaining_ms"],
                    search_attempt_count,
                    current_query,
                )
                search_started_at = time.perf_counter()
                try:
                    result = self._call_async_with_timeout(
                        self.dependencies.web_search_client.search,
                        self.dependencies.settings.web_search_timeout_seconds,
                        payload,
                    )
                except TimeoutError:
                    logger.warning(
                        "Web search timeout: elapsed_ms=%s web_search_timeout=%s agent_remaining_ms_before_search=%s attempt=%s query=%s",
                        GraphNodes._elapsed_ms(search_started_at),
                        timeout_budget["web_search_timeout_seconds"],
                        timeout_budget["agent_remaining_ms"],
                        search_attempt_count,
                        current_query,
                    )
                    raise
                last_result = result
                if isinstance(result, dict):
                    result = self._filter_search_result_by_source_policy(result, payload)
                    last_result = result
                search_elapsed_ms = GraphNodes._elapsed_ms(search_started_at)
                logger.info(
                    "Web search completed: elapsed_ms=%s web_search_timeout=%s agent_remaining_ms_before_search=%s attempt=%s query=%s",
                    search_elapsed_ms,
                    timeout_budget["web_search_timeout_seconds"],
                    timeout_budget["agent_remaining_ms"],
                    search_attempt_count,
                    current_query,
                )
                validation_started_at = time.perf_counter()
                validation, trace_entry, llm_error = self._assess_info_search_result(
                    state,
                    query=current_query,
                    search_results=result,
                )
                validation_elapsed_ms = GraphNodes._elapsed_ms(validation_started_at)
                logger.info(
                    "Search validation completed: elapsed_ms=%s validation_timeout=%s attempt=%s query=%s",
                    validation_elapsed_ms,
                    timeout_budget["validation_timeout_seconds"],
                    search_attempt_count,
                    current_query,
                )
                if trace_entry:
                    llm_trace = [*llm_trace, trace_entry]
                    llm_call_count += 1
                if llm_error is not None:
                    if self._is_search_timeout_error(llm_error):
                        logger.warning(
                            "Search validation timeout: elapsed_ms=%s validation_timeout=%s attempt=%s query=%s",
                            validation_elapsed_ms,
                            timeout_budget["validation_timeout_seconds"],
                            search_attempt_count,
                            current_query,
                        )
                    self._ignore_llm_error(llm_error)
                last_validation = validation
                if isinstance(result, dict):
                    result = self._search_results_with_validation_answer_fields(result, validation, payload)
                    last_result = result
                results = result.get("results") if isinstance(result, dict) else []
                result_count = len(results) if isinstance(results, list) else 0
                result_preview = []
                if isinstance(results, list):
                    for item in results[:2]:
                        if not isinstance(item, dict):
                            continue
                        result_preview.append(
                            {
                                "title": truncate_text(item.get("title"), max_chars=140),
                                "snippet": truncate_text(item.get("snippet"), max_chars=180),
                            }
                        )
                previous_failure_type = None
                previous_bad_matches = []
                previous_missing_concepts = []
                if previous_validation is not None:
                    previous_failure_type = previous_validation.get("failure_type")
                    previous_bad_matches = previous_validation.get("bad_matches") or []
                    previous_missing_concepts = previous_validation.get("missing_concepts") or []
                provider_metadata = result.get("metadata") if isinstance(result, dict) else {}
                provider_internal_metadata = (
                    provider_metadata.get("internalMetadata")
                    if isinstance(provider_metadata, dict)
                    and isinstance(provider_metadata.get("internalMetadata"), dict)
                    else {}
                )
                search_debug.append(
                    {
                        "attempt": search_attempt_count,
                        "query": current_query,
                        "search_elapsed_ms": search_elapsed_ms,
                        "validation_elapsed_ms": validation_elapsed_ms,
                        "timeout_budget": timeout_budget,
                        "result_count": result_count,
                        "provider": result.get("provider") if isinstance(result, dict) else None,
                        "search_summary": summarize_search_results(result),
                        "top_results": result_preview,
                        "validation": {
                            "is_relevant": bool(validation.get("is_relevant")),
                            "is_answerable": bool(validation.get("is_answerable")),
                            "needs_context": bool(validation.get("needs_context")),
                            "needs_clarification": bool(validation.get("needs_clarification")),
                            "failure_type": validation.get("failure_type"),
                            "should_retry": bool(validation.get("should_retry")),
                            "final_fallback_reason": validation.get("final_fallback_reason"),
                            "decisive": bool(validation.get("decisive")),
                            "validation_mode": validation.get("validation_mode"),
                            "reason": validation.get("reason"),
                            "rewrite_query": self._coerce_optional_string(validation.get("rewrite_query")),
                            "missing_concepts": validation.get("missing_concepts", []),
                            "bad_matches": validation.get("bad_matches", []),
                        },
                        "internalMetadata": {
                            **provider_internal_metadata,
                            "retrySource": retry_source,
                            "recoveryApplied": retry_source == "recoverySearchPlan",
                            "previousFailureType": previous_failure_type,
                            "previousBadMatches": previous_bad_matches,
                            "previousMissingConcepts": previous_missing_concepts,
                            "executedQuery": current_query,
                            "country": payload.get("country"),
                            "includeDomainsApplied": payload.get("includeDomainsApplied")
                            or payload.get("includeDomains")
                            or [],
                            "excludeDomainsApplied": payload.get("excludeDomainsApplied")
                            or payload.get("excludeDomains")
                            or [],
                        },
                    }
                )

                if self._info_search_result_is_usable(validation):
                    return {
                        **update,
                        "search_payload": payload,
                        "search_results": result,
                        "search_summary": summarize_search_results(result),
                        "search_attempt_count": search_attempt_count,
                        "rewritten_search_query": rewritten_search_query,
                        "search_queries_tried": search_queries_tried,
                        "search_validation": validation,
                        "search_debug": search_debug,
                        "llm_trace": llm_trace,
                        "llm_call_count": llm_call_count,
                        "tool_results": self._tool_result_update(
                            state,
                            RuntimeTool.WEB_SEARCH.value,
                            result,
                        ),
                    }

                if not bool(validation.get("should_retry")):
                    if self._should_try_planned_backup_before_fallback(
                        validation=validation,
                        search_plan=search_plan,
                        candidate_queries=candidate_queries,
                        result_count=result_count,
                    ):
                        previous_validation = validation
                        continue
                    source_policy_retry = self._build_source_policy_retry_queries(
                        current_query=current_query,
                        payload=payload,
                        validation=validation,
                    )
                    if source_policy_retry:
                        existing_query_keys = {
                            self._search_attempt_key(item[0], item[1])
                            for item in candidate_queries
                        } | attempted_query_keys
                        retry_query_items = [
                            item
                            for item in source_policy_retry
                            if self._search_attempt_key(item[0], item[1])
                            not in existing_query_keys
                        ]
                        if retry_query_items:
                            candidate_queries = retry_query_items + candidate_queries
                            previous_validation = validation
                            continue
                    break

                if self._should_continue_with_planned_search_candidate(
                    validation=validation,
                    candidate_queries=candidate_queries,
                ):
                    previous_validation = validation
                    continue

                retry_queries = self._build_retry_queries(
                    current_query=current_query,
                    search_plan=search_plan,
                    validation=validation,
                )
                source_policy_retry = self._build_source_policy_retry_queries(
                    current_query=current_query,
                    payload=payload,
                    validation=validation,
                )
                if source_policy_retry:
                    retry_queries = source_policy_retry + retry_queries
                existing_query_keys = {
                    self._search_attempt_key(item[0], item[1]) for item in candidate_queries
                } | attempted_query_keys
                retry_query_items: list[tuple[str, str]] = []
                for retry_query, retry_query_source in retry_queries:
                    normalized_retry_key = self._search_attempt_key(
                        retry_query,
                        retry_query_source,
                    )
                    if not normalized_retry_key:
                        continue
                    if normalized_retry_key in existing_query_keys:
                        continue
                    if retry_query_source == "rewriteQuery":
                        rewritten_search_query = retry_query
                    retry_query_items.append((retry_query, retry_query_source))
                    existing_query_keys.add(normalized_retry_key)
                if not retry_query_items:
                    for retry_query, retry_query_source in self._build_source_policy_retry_queries(
                        current_query=current_query,
                        payload=payload,
                        validation=validation,
                    ):
                        normalized_retry_key = self._search_attempt_key(
                            retry_query,
                            retry_query_source,
                        )
                        if normalized_retry_key and normalized_retry_key not in existing_query_keys:
                            retry_query_items.append((retry_query, retry_query_source))
                            existing_query_keys.add(normalized_retry_key)
                candidate_queries = retry_query_items + candidate_queries

                previous_validation = validation

            return self._info_search_fallback_update(
                state,
                update=update,
                search_results=last_result,
                search_payload=last_payload,
                search_attempt_count=search_attempt_count,
                rewritten_search_query=rewritten_search_query,
                search_queries_tried=search_queries_tried,
                validation=last_validation or {},
                search_debug=search_debug,
                llm_trace=llm_trace,
                llm_call_count=llm_call_count,
            )
        except Exception as exc:
            result = {
                "success": False,
                "query": last_payload.get("query", ""),
                "error": str(exc),
            }
            last_validation = self._preserve_info_search_fallback_reason(
                validation=last_validation,
                search_results=result,
                search_attempt_count=search_attempt_count,
                error=exc,
            )
            search_debug = self._search_debug_with_fallback_reason(
                search_debug,
                self._coerce_optional_string(
                    last_validation.get("final_fallback_reason")
                    if isinstance(last_validation, dict)
                    else None
                ),
            )
            fallback_task_type = (
                TaskType.INFO_REQUEST.value
                if state.get("intent") == Intent.INFO_REQUEST.value
                else TaskType.FALLBACK.value
            )
            fallback_intent = (
                Intent.INFO_REQUEST.value
                if state.get("intent") == Intent.INFO_REQUEST.value
                else Intent.UNKNOWN.value
            )
            response_text, info_fallback_reason = self._info_request_fallback_response_text(
                state,
                validation=last_validation,
                search_attempt_count=search_attempt_count,
            )
            if fallback_intent != Intent.INFO_REQUEST.value:
                response_text = build_response_text(
                    {
                        **state,
                        "agent_state": AgentStateStatus.FALLBACK.value,
                        "error_code": "WEB_SEARCH_FAILED",
                    }
                )
                info_fallback_reason = None
            return {
                **update,
                **self._fallback_update(state, "WEB_SEARCH_FAILED", str(exc), validation="ERROR"),
                "task_type": fallback_task_type,
                "intent": fallback_intent,
                "search_results": result,
                "search_payload": last_payload,
                "search_attempt_count": search_attempt_count,
                "rewritten_search_query": rewritten_search_query,
                "search_queries_tried": search_queries_tried,
                "search_validation": last_validation,
                "info_fallback_reason": info_fallback_reason,
                "search_debug": search_debug,
                "llm_trace": llm_trace,
                "llm_call_count": llm_call_count,
                "tool_results": self._tool_result_update(
                    state,
                    RuntimeTool.WEB_SEARCH.value,
                    result,
                ),
                "response_text": response_text,
            }

    def _assess_info_search_result(
        self,
        state: dict[str, Any],
        *,
        query: str,
        search_results: dict[str, Any],
    ) -> tuple[dict[str, Any], dict[str, Any] | None, Exception | None]:
        deterministic = self._deterministic_info_search_assessment(
            state,
            query=query,
            search_results=search_results,
        )
        if deterministic.get("decisive"):
            return deterministic, None, None

        payload = self._info_search_validation_payload(
            state,
            query=query,
            search_results=search_results,
            deterministic=deterministic,
        )
        raw_result, trace_entry, llm_error = self._call_llm_json_with_trace(
            state,
            node_name="info_search_validation",
            schema_name="info_search_validation",
            client=self._reasoning_client(),
            messages=build_json_messages(
                INFO_SEARCH_VALIDATION_PROMPT,
                payload,
                node_name="info_search_validation",
            ),
            timeout_seconds=self.dependencies.settings.validation_timeout_seconds,
        )
        normalized = self._normalize_info_search_validation(
            raw_result or {},
            deterministic=deterministic,
            query=query,
            state=state,
        )
        return normalized, trace_entry, llm_error

    def _info_search_validation_payload(
        self,
        state: dict[str, Any],
        *,
        query: str,
        search_results: dict[str, Any],
        deterministic: dict[str, Any],
    ) -> dict[str, Any]:
        results = search_results.get("results") if isinstance(search_results, dict) else []
        compact_results: list[dict[str, Any]] = []
        if isinstance(results, list):
            for item in results[:3]:
                if not isinstance(item, dict):
                    continue
                compact_results.append(
                    {
                        "title": truncate_text(item.get("title"), max_chars=120),
                        "snippet": truncate_text(item.get("snippet"), max_chars=220),
                    }
                )
        return {
            "utterance": state.get("utterance"),
            "searchQuery": query,
            "infoKind": (
                state.get("entities", {}).get("info_kind")
                if isinstance(state.get("entities"), dict)
                else None
            ),
            "searchPlan": state.get("search_plan"),
            "expectedAnswerType": (
                state.get("search_plan", {}).get("expectedAnswerType")
                if isinstance(state.get("search_plan"), dict)
                else None
            ),
            "domainCategory": (
                state.get("search_plan", {}).get("domainCategory")
                if isinstance(state.get("search_plan"), dict)
                else None
            ),
            "recentContextSummary": state.get("context_summary"),
            "recentContextAvailable": bool(state.get("recent_context")),
            "searchSummary": summarize_search_results(search_results),
            "searchResults": compact_results,
            "deterministicCheck": {
                "anchorTerms": deterministic.get("anchor_terms", []),
                "matchedAnchorTerms": deterministic.get("matched_anchor_terms", []),
                "requestedDates": deterministic.get("requested_dates", []),
                "resultDates": deterministic.get("result_dates", []),
                "dateMatched": deterministic.get("date_matched"),
                "weatherLikeQuery": deterministic.get("weather_like_query", False),
                "financeQuoteQuery": deterministic.get("finance_quote_query", False),
                "preliminaryReason": deterministic.get("reason"),
            },
        }

    def _search_results_with_validation_answer_fields(
        self,
        search_results: dict[str, Any],
        validation: dict[str, Any],
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        enriched = dict(search_results)
        for source_key, target_key in (
            ("grounded_summary", "groundedSummary"),
            ("groundedSummary", "groundedSummary"),
            ("direct_answer", "directAnswer"),
            ("directAnswer", "directAnswer"),
            ("expected_answer_type", "expectedAnswerType"),
            ("expectedAnswerType", "expectedAnswerType"),
        ):
            value = validation.get(source_key)
            if isinstance(value, str) and value.strip():
                enriched[target_key] = value.strip()
        if payload.get("expectedAnswerType") and not enriched.get("expectedAnswerType"):
            enriched["expectedAnswerType"] = payload.get("expectedAnswerType")
        if payload.get("domainCategory") and not enriched.get("domainCategory"):
            enriched["domainCategory"] = payload.get("domainCategory")
        return enriched

    def _deterministic_info_search_assessment(
        self,
        state: dict[str, Any],
        *,
        query: str,
        search_results: dict[str, Any],
    ) -> dict[str, Any]:
        if self._info_request_needs_context_clarification(state):
            clarification = self._info_request_clarification_text(state, None)
            return {
                "is_relevant": False,
                "is_answerable": False,
                "needs_clarification": True,
                "needs_context": True,
                "clarification_question": clarification,
                "rewrite_query": None,
                "reason": "recent context missing for follow-up information question",
                "decisive": True,
            }

        content = self._search_result_corpus(search_results)
        weather_like_query = self._looks_like_weather_query_text(query)
        finance_quote_query = self._looks_like_finance_quote_query(state, query)
        requested_dates = self._requested_info_dates(state, query=query)
        requested_at = self._requested_datetime(state)
        result_dates = self._search_result_dates(
            content,
            reference_year=requested_at.year,
            reference_month=requested_at.month,
        )
        date_matched = bool(requested_dates and result_dates and requested_dates & result_dates)
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        anchor_terms = self._info_request_anchor_terms(query)
        exact_anchor_terms = self._info_request_anchor_terms(
            " ".join(self._normalize_string_list(entities.get("exact_terms") or entities.get("exactTerms")))
        )
        alias_anchor_terms = self._info_request_anchor_terms(
            " ".join(self._normalize_string_list(entities.get("alias_terms") or entities.get("aliasTerms")))
        )
        anchor_terms = self._dedupe_strings(anchor_terms + exact_anchor_terms + alias_anchor_terms)
        matched_anchor_terms = [term for term in anchor_terms if term in content]

        if not content:
            error_code = self._coerce_optional_string(search_results.get("error"))
            failure_type = (
                "SEARCH_RESULT_UNTRUSTED"
                if error_code == "SEARCH_RESULT_UNTRUSTED"
                else "SEARCH_NO_RESULTS"
            )
            return {
                "is_relevant": False,
                "is_answerable": False,
                "needs_clarification": False,
                "needs_context": False,
                "clarification_question": None,
                "rewrite_query": None,
                "reason": "search results do not contain usable text",
                "failure_type": failure_type,
                "should_retry": True,
                "decisive": False,
                "anchor_terms": anchor_terms,
                "matched_anchor_terms": matched_anchor_terms,
                "requested_dates": sorted(requested_dates),
                "result_dates": sorted(result_dates),
                "date_matched": date_matched if requested_dates and result_dates else None,
                "weather_like_query": weather_like_query,
                "finance_quote_query": finance_quote_query,
            }

        if (
            requested_dates
            and result_dates
            and not date_matched
            and finance_quote_query
            and self._finance_quote_target_matches(
                query,
                content,
                anchor_terms=anchor_terms,
            )
            and self._looks_like_finance_quote_answerable_text(content, anchor_terms=[])
        ):
            return {
                "is_relevant": True,
                "is_answerable": True,
                "needs_clarification": False,
                "needs_context": False,
                "clarification_question": None,
                "rewrite_query": None,
                "reason": "finance quote result contains the requested entity and a numeric price candidate; page dates can be unrelated",
                "decisive": False,
                "anchor_terms": anchor_terms,
                "matched_anchor_terms": matched_anchor_terms,
                "requested_dates": sorted(requested_dates),
                "result_dates": sorted(result_dates),
                "date_matched": False,
                "weather_like_query": weather_like_query,
                "finance_quote_query": finance_quote_query,
            }

        if requested_dates and result_dates and not date_matched:
            return {
                "is_relevant": False,
                "is_answerable": False,
                "needs_clarification": False,
                "needs_context": False,
                "clarification_question": None,
                "rewrite_query": None,
                "reason": "search result date does not match the requested date",
                "failure_type": "DATE_MISMATCH",
                "should_retry": True,
                "decisive": True,
                "anchor_terms": anchor_terms,
                "matched_anchor_terms": matched_anchor_terms,
                "requested_dates": sorted(requested_dates),
                "result_dates": sorted(result_dates),
                "date_matched": False,
                "weather_like_query": weather_like_query,
                "finance_quote_query": finance_quote_query,
            }

        if anchor_terms and not matched_anchor_terms:
            if finance_quote_query and self._finance_quote_target_matches(
                query,
                content,
                anchor_terms=anchor_terms,
            ):
                if self._looks_like_finance_quote_answerable_text(content, anchor_terms=[]):
                    return {
                        "is_relevant": True,
                        "is_answerable": True,
                        "needs_clarification": False,
                        "needs_context": False,
                        "clarification_question": None,
                        "rewrite_query": None,
                        "reason": "finance quote result contains the requested entity and a numeric price candidate",
                        "decisive": False,
                        "anchor_terms": anchor_terms,
                        "matched_anchor_terms": matched_anchor_terms,
                        "weather_like_query": weather_like_query,
                        "finance_quote_query": finance_quote_query,
                    }
                code_retry_query = self._finance_code_retry_query(query, content)
                if code_retry_query:
                    return {
                        "is_relevant": True,
                        "is_answerable": False,
                        "needs_clarification": False,
                        "needs_context": False,
                        "clarification_question": None,
                        "rewrite_query": code_retry_query,
                        "reason": "finance quote result identifies a market code but lacks a reliable current price",
                        "failure_type": "ANSWER_EXTRACTION_FAILED",
                        "should_retry": True,
                        "decisive": False,
                        "anchor_terms": anchor_terms,
                        "matched_anchor_terms": matched_anchor_terms,
                        "weather_like_query": weather_like_query,
                        "finance_quote_query": finance_quote_query,
                    }
                return {
                    "is_relevant": True,
                    "is_answerable": False,
                    "needs_clarification": False,
                    "needs_context": False,
                    "clarification_question": None,
                    "rewrite_query": None,
                    "reason": "finance quote result matches the target but lacks a reliable current price",
                    "failure_type": "ANSWER_EXTRACTION_FAILED",
                    "should_retry": True,
                    "raw_content_retry": "needed",
                    "decisive": False,
                    "anchor_terms": anchor_terms,
                    "matched_anchor_terms": matched_anchor_terms,
                    "weather_like_query": weather_like_query,
                    "finance_quote_query": finance_quote_query,
                }
            if self._looks_like_sports_query_text(query) and (
                any(hint in content for hint in ("경기", "결과", "점수", "스코어", "승", "패", "무", "시즌"))
                or re.search(r"\b\d+\s*[:\-]\s*\d+\b", content)
            ):
                return {
                    "is_relevant": True,
                    "is_answerable": True,
                    "needs_clarification": False,
                    "needs_context": False,
                    "clarification_question": None,
                    "rewrite_query": None,
                    "reason": "sports result query has game/score signals in search content",
                    "decisive": False,
                    "anchor_terms": anchor_terms,
                    "matched_anchor_terms": matched_anchor_terms,
                    "weather_like_query": weather_like_query,
                    "finance_quote_query": finance_quote_query,
                }
            return {
                "is_relevant": False,
                "is_answerable": False,
                "needs_clarification": True,
                "needs_context": False,
                "clarification_question": self._info_request_clarification_text(state, None),
                "rewrite_query": None,
                "reason": "search results do not match the main target in the query",
                "decisive": False,
                "anchor_terms": anchor_terms,
                "matched_anchor_terms": matched_anchor_terms,
                "weather_like_query": weather_like_query,
                "finance_quote_query": finance_quote_query,
            }

        if weather_like_query and not self._looks_like_weather_answerable_text(content):
            return {
                "is_relevant": True,
                "is_answerable": False,
                "needs_clarification": False,
                "needs_context": False,
                "clarification_question": None,
                "rewrite_query": None,
                "reason": "weather results do not contain answerable conditions",
                "failure_type": "ANSWER_EXTRACTION_FAILED",
                "should_retry": True,
                "decisive": False,
                "anchor_terms": anchor_terms,
                "matched_anchor_terms": matched_anchor_terms,
                "weather_like_query": weather_like_query,
                "finance_quote_query": finance_quote_query,
            }

        if finance_quote_query and not self._looks_like_finance_quote_answerable_text(
            content,
            anchor_terms=anchor_terms,
        ):
            code_retry_query = self._finance_code_retry_query(query, content)
            return {
                "is_relevant": True,
                "is_answerable": False,
                "needs_clarification": False,
                "needs_context": False,
                "clarification_question": None,
                "rewrite_query": code_retry_query,
                "reason": (
                    "finance quote result identifies a market code but lacks a reliable current price"
                    if code_retry_query
                    else "finance quote results do not contain a reliable current price"
                ),
                "failure_type": "ANSWER_EXTRACTION_FAILED",
                "should_retry": True,
                "raw_content_retry": "needed",
                "decisive": False,
                "anchor_terms": anchor_terms,
                "matched_anchor_terms": matched_anchor_terms,
                "weather_like_query": weather_like_query,
                "finance_quote_query": finance_quote_query,
            }

        if len(content) < 24 and not re.search(r"\d", content):
            return {
                "is_relevant": True,
                "is_answerable": False,
                "needs_clarification": False,
                "needs_context": False,
                "clarification_question": None,
                "rewrite_query": None,
                "reason": "search results are too short to answer confidently",
                "decisive": False,
                "anchor_terms": anchor_terms,
                "matched_anchor_terms": matched_anchor_terms,
                "weather_like_query": weather_like_query,
                "finance_quote_query": finance_quote_query,
            }

        rule_fast_path = self._rule_based_search_validation_accepts(
            state,
            query=query,
            search_results=search_results,
            content=content,
            anchor_terms=anchor_terms,
            matched_anchor_terms=matched_anchor_terms,
            weather_like_query=weather_like_query,
            finance_quote_query=finance_quote_query,
        )
        return {
            "is_relevant": True,
            "is_answerable": True,
            "needs_clarification": False,
            "needs_context": False,
            "clarification_question": None,
            "rewrite_query": None,
            "reason": (
                "rule-based validation accepted search result"
                if rule_fast_path
                else "deterministic checks did not find an obvious mismatch"
            ),
            "decisive": rule_fast_path,
            "validation_mode": "rule_fast_path" if rule_fast_path else "deterministic_precheck",
            "anchor_terms": anchor_terms,
            "matched_anchor_terms": matched_anchor_terms,
            "weather_like_query": weather_like_query,
            "finance_quote_query": finance_quote_query,
        }

    def _rule_based_search_validation_accepts(
        self,
        state: dict[str, Any],
        *,
        query: str,
        search_results: dict[str, Any],
        content: str,
        anchor_terms: list[str],
        matched_anchor_terms: list[str],
        weather_like_query: bool,
        finance_quote_query: bool,
    ) -> bool:
        if not isinstance(search_results, dict) or not search_results.get("success"):
            return False
        results = search_results.get("results")
        if not isinstance(results, list) or not results:
            return False
        if not state.get("rule_based_slot_fill"):
            return False
        if not content or len(content) < 24:
            return False
        if anchor_terms and not matched_anchor_terms:
            return False
        search_plan = state.get("search_plan") if isinstance(state.get("search_plan"), dict) else {}
        domain_category = self._coerce_optional_string(
            search_plan.get("domainCategory") or search_plan.get("domain_category")
        ) or self._infer_domain_category(
            query,
            entities=state.get("entities") if isinstance(state.get("entities"), dict) else {},
            base_payload={},
            info_kind="",
        )
        expected_answer_type = normalize_expected_answer_type(
            self._coerce_optional_string(
                search_plan.get("expectedAnswerType")
                or search_plan.get("expected_answer_type")
            )
        )
        if weather_like_query or domain_category == "weather":
            return self._looks_like_weather_answerable_text(content)
        if finance_quote_query or (
            domain_category == "finance" and expected_answer_type == "numeric_value"
        ):
            return self._looks_like_finance_quote_answerable_text(
                content,
                anchor_terms=anchor_terms,
            )
        if domain_category in {
            "sports",
            "esports",
            "finance",
            "politics",
            "social_issue",
            "international_affairs",
            "entertainment",
            "general",
        }:
            return True
        metadata = search_results.get("metadata") if isinstance(search_results.get("metadata"), dict) else {}
        internal_metadata = (
            metadata.get("internalMetadata") if isinstance(metadata.get("internalMetadata"), dict) else {}
        )
        return bool(internal_metadata.get("selectedSourcePolicy"))

    def _normalize_info_search_validation(
        self,
        raw_result: dict[str, Any],
        *,
        deterministic: dict[str, Any],
        query: str,
        state: dict[str, Any],
    ) -> dict[str, Any]:
        raw_result = raw_result or {}
        is_relevant = self._coerce_bool(
            raw_result.get("isRelevant") if "isRelevant" in raw_result else raw_result.get("is_relevant"),
            deterministic.get("is_relevant", True),
        )
        is_answerable = self._coerce_bool(
            raw_result.get("isAnswerable")
            if "isAnswerable" in raw_result
            else raw_result.get("is_answerable"),
            deterministic.get("is_answerable", True),
        )
        needs_context = self._coerce_bool(
            raw_result.get("needsContext") if "needsContext" in raw_result else raw_result.get("needs_context"),
            deterministic.get("needs_context", False),
        )
        needs_clarification = self._coerce_bool(
            raw_result.get("needsClarification")
            if "needsClarification" in raw_result
            else raw_result.get("needs_clarification"),
            deterministic.get("needs_clarification", False),
        )
        clarification_question = self._coerce_optional_string(
            raw_result.get("clarificationQuestion")
            or raw_result.get("clarification_question")
            or deterministic.get("clarification_question")
        )
        rewrite_query = self._coerce_optional_string(
            raw_result.get("rewriteQuery")
            or raw_result.get("rewrite_query")
            or deterministic.get("rewrite_query")
            or deterministic.get("rewriteQuery")
        )
        rewrite_invalid = False
        if rewrite_query:
            rewrite_query = self._normalize_info_request_query(
                rewrite_query,
                info_kind=str(
                    state.get("entities", {}).get("info_kind")
                    if isinstance(state.get("entities"), dict)
                    else ""
                ),
            )
            if rewrite_query == query:
                rewrite_query = None
            elif not self._validation_rewrite_preserves_request(
                original_query=query,
                rewrite_query=rewrite_query,
                state=state,
            ):
                rewrite_query = None
                rewrite_invalid = True

        should_retry = self._coerce_bool(
            raw_result.get("shouldRetry")
            if "shouldRetry" in raw_result
            else raw_result.get("should_retry"),
            bool(deterministic.get("should_retry", False)),
        )
        if not should_retry and rewrite_query:
            should_retry = True
        if deterministic.get("raw_content_retry") and not deterministic.get("is_answerable", True):
            should_retry = True

        missing_concepts = self._normalize_string_list(
            raw_result.get("missingConcepts")
            if "missingConcepts" in raw_result
            else raw_result.get("missing_concepts")
        )
        bad_matches = self._normalize_string_list(
            raw_result.get("badMatches")
            if "badMatches" in raw_result
            else raw_result.get("bad_matches")
        )
        recovery_plan_raw = raw_result.get("recoverySearchPlan") if isinstance(
            raw_result.get("recoverySearchPlan"), dict
        ) else raw_result.get("recovery_search_plan")
        failure_type = self._coerce_optional_string(
            raw_result.get("failureType") if "failureType" in raw_result else raw_result.get("failure_type")
        )
        if rewrite_invalid and not failure_type:
            failure_type = "VALIDATION_REWRITE_INVALID"
        final_fallback_reason = self._coerce_optional_string(
            raw_result.get("finalFallbackReason")
            if "finalFallbackReason" in raw_result
            else raw_result.get("final_fallback_reason")
        )
        expected_answer_type = normalize_expected_answer_type(
            self._coerce_optional_string(
                raw_result.get("expectedAnswerType")
                if "expectedAnswerType" in raw_result
                else raw_result.get("expected_answer_type")
            )
        )
        if expected_answer_type is None:
            plan = state.get("search_plan") if isinstance(state.get("search_plan"), dict) else {}
            expected_answer_type = normalize_expected_answer_type(
                self._coerce_optional_string(
                    plan.get("expectedAnswerType") or plan.get("expected_answer_type")
                )
            )
        direct_answer = self._coerce_optional_string(
            raw_result.get("directAnswer")
            if "directAnswer" in raw_result
            else raw_result.get("direct_answer")
        )
        grounded_summary = self._coerce_optional_string(
            raw_result.get("groundedSummary")
            if "groundedSummary" in raw_result
            else raw_result.get("grounded_summary")
        )
        model_marked_unusable = not is_relevant or not is_answerable
        has_explicit_failure_detail = bool(
            failure_type
            or missing_concepts
            or bad_matches
            or rewrite_invalid
        )
        has_supported_answer = bool(
            (direct_answer or grounded_summary)
            and not needs_context
            and not needs_clarification
            and not should_retry
            and not has_explicit_failure_detail
        )

        is_relevant = bool(deterministic.get("is_relevant", True) and is_relevant)
        is_answerable = bool(deterministic.get("is_answerable", True) and is_answerable)
        if has_supported_answer:
            is_relevant = True
            is_answerable = True
            should_retry = False
            failure_type = None
            final_fallback_reason = None

        if needs_context:
            is_relevant = False
            is_answerable = False

        if needs_context and not clarification_question:
            clarification_question = self._info_request_clarification_text(state, None)

        recovery_search_plan = self._build_recovery_search_plan(
            state=state,
            should_retry=should_retry,
            query=query,
            rewrite_query=rewrite_query,
            raw_recovery_plan=recovery_plan_raw,
            missing_concepts=missing_concepts,
            bad_matches=bad_matches,
        )
        reason = self._coerce_optional_string(raw_result.get("reason")) or deterministic.get("reason")
        if has_supported_answer and model_marked_unusable:
            reason = "validation returned a supported answer but marked the result unusable"
        normalized = SearchValidation.model_validate(
            {
                "decisive": bool(deterministic.get("decisive", False)),
                "is_answerable": bool(is_answerable),
                "is_relevant": bool(is_relevant),
                "needs_clarification": bool(needs_clarification),
                "needs_context": bool(needs_context),
                "reason": reason,
                "rewrite_query": rewrite_query,
                "clarification_question": clarification_question,
                "failure_type": failure_type,
                "missing_concepts": missing_concepts,
                "bad_matches": bad_matches,
                "should_retry": should_retry,
                "recovery_search_plan": recovery_search_plan,
                "final_fallback_reason": final_fallback_reason,
                "expected_answer_type": expected_answer_type,
                "direct_answer": direct_answer,
                "grounded_summary": grounded_summary,
            }
        ).model_dump()
        if deterministic.get("raw_content_retry"):
            normalized["raw_content_retry"] = deterministic.get("raw_content_retry")

        return normalized

    def _infer_info_search_fallback_reason(
        self,
        *,
        validation: dict[str, Any] | None,
        search_results: dict[str, Any] | None,
        search_attempt_count: int,
        error: Exception | None = None,
    ) -> str | None:
        validation = validation if isinstance(validation, dict) else {}
        explicit_reason = self._coerce_optional_string(
            validation.get("final_fallback_reason") or validation.get("finalFallbackReason")
        )
        if explicit_reason:
            return explicit_reason

        failure_type = self._coerce_optional_string(
            validation.get("failure_type") or validation.get("failureType")
        )
        if failure_type == "PROVIDER_ERROR":
            return SearchFallbackReason.SEARCH_PROVIDER_ERROR.value
        if failure_type == "TIMEOUT":
            return SearchFallbackReason.SEARCH_TIMEOUT.value

        if self._is_search_timeout_error(error):
            return SearchFallbackReason.SEARCH_TIMEOUT.value
        if error is not None:
            return SearchFallbackReason.SEARCH_PROVIDER_ERROR.value

        search_error = self._coerce_optional_string(
            search_results.get("error") if isinstance(search_results, dict) else None
        )
        if self._is_search_timeout_error(search_error):
            return SearchFallbackReason.SEARCH_TIMEOUT.value
        if search_error and search_error not in {"EMPTY_QUERY", "NO_QUERY_ATTEMPTED"}:
            return SearchFallbackReason.SEARCH_PROVIDER_ERROR.value

        needs_context = self._coerce_bool(
            validation.get("needs_context")
            if "needs_context" in validation
            else validation.get("needsContext"),
            False,
        )
        needs_clarification = self._coerce_bool(
            validation.get("needs_clarification")
            if "needs_clarification" in validation
            else validation.get("needsClarification"),
            False,
        )
        should_retry = self._coerce_bool(
            validation.get("should_retry")
            if "should_retry" in validation
            else validation.get("shouldRetry"),
            False,
        )
        if needs_context or needs_clarification:
            if should_retry:
                return SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value
            return SearchFallbackReason.USER_QUERY_UNCLEAR.value

        if failure_type in {
            "NO_RESULTS",
            "TOO_BROAD_QUERY",
            "WRONG_DOMAIN",
            "SEARCH_NO_RESULTS",
            "SEARCH_RESULT_UNTRUSTED",
        }:
            return SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value
        if failure_type in {"ANSWER_EXTRACTION_FAILED", "VALIDATION_REWRITE_INVALID"}:
            return SearchFallbackReason.ANSWER_UNSUPPORTED_BY_RESULTS.value

        is_answerable = self._coerce_bool(
            validation.get("is_answerable")
            if "is_answerable" in validation
            else validation.get("isAnswerable"),
            True,
        )
        if search_attempt_count > 0 and not is_answerable:
            return SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value

        is_relevant = self._coerce_bool(
            validation.get("is_relevant")
            if "is_relevant" in validation
            else validation.get("isRelevant"),
            True,
        )
        if search_attempt_count > 0 and not is_relevant:
            return SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value
        return None

    @staticmethod
    def _is_search_timeout_error(value: Any) -> bool:
        if value is None:
            return False
        if isinstance(value, TimeoutError):
            return True
        text = f"{type(value).__name__} {value}".lower()
        return "timeout" in text or "timed out" in text

    def _preserve_info_search_fallback_reason(
        self,
        *,
        validation: dict[str, Any] | None,
        search_results: dict[str, Any] | None,
        search_attempt_count: int,
        error: Exception | None = None,
    ) -> dict[str, Any] | None:
        updated = dict(validation) if isinstance(validation, dict) else {}
        fallback_reason = self._infer_info_search_fallback_reason(
            validation=updated,
            search_results=search_results,
            search_attempt_count=search_attempt_count,
            error=error,
        )
        if fallback_reason:
            updated["final_fallback_reason"] = fallback_reason
        return updated or None

    @staticmethod
    def _search_debug_with_fallback_reason(
        search_debug: list[dict[str, Any]],
        fallback_reason: str | None,
    ) -> list[dict[str, Any]]:
        if not fallback_reason or not search_debug:
            return search_debug
        updated_debug = [*search_debug]
        last_item = dict(updated_debug[-1])
        validation = (
            dict(last_item.get("validation"))
            if isinstance(last_item.get("validation"), dict)
            else {}
        )
        validation["final_fallback_reason"] = fallback_reason
        last_item["validation"] = validation
        updated_debug[-1] = last_item
        return updated_debug

    def _select_info_request_fallback_reason(
        self,
        state: dict[str, Any],
        *,
        validation: dict[str, Any] | None,
        search_attempt_count: int,
    ) -> str | None:
        validation = validation if isinstance(validation, dict) else {}

        reason = self._coerce_optional_string(
            validation.get("final_fallback_reason") or validation.get("finalFallbackReason")
        )
        if reason:
            return reason

        state_validation = (
            state.get("search_validation") if isinstance(state.get("search_validation"), dict) else {}
        )
        reason = self._coerce_optional_string(
            state_validation.get("final_fallback_reason")
            or state_validation.get("finalFallbackReason")
            or state.get("info_fallback_reason")
        )
        if reason:
            return reason

        is_answerable = self._coerce_bool(
            validation.get("is_answerable")
            if "is_answerable" in validation
            else validation.get("isAnswerable"),
            True,
        )
        if search_attempt_count > 0 and not is_answerable:
            return SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value

        return None

    def _info_request_fallback_response_text(
        self,
        state: dict[str, Any],
        *,
        validation: dict[str, Any] | None,
        search_attempt_count: int,
    ) -> tuple[str, str | None]:
        if search_attempt_count <= 0:
            return self._info_request_clarification_text(state, validation), None

        reason = self._select_info_request_fallback_reason(
            state,
            validation=validation,
            search_attempt_count=search_attempt_count,
        )
        if not reason:
            return self._info_request_clarification_text(state, validation), None

        return build_info_request_fallback_text(reason), reason

    def _build_recovery_search_plan(
        self,
        *,
        state: dict[str, Any],
        should_retry: bool,
        query: str,
        rewrite_query: str | None,
        raw_recovery_plan: Any,
        missing_concepts: list[str],
        bad_matches: list[str],
    ) -> dict[str, Any] | None:
        if not should_retry:
            return None
        if not isinstance(raw_recovery_plan, dict):
            return None
        if not raw_recovery_plan:
            return None

        base_plan_raw = state.get("search_plan")
        base_plan = None
        if isinstance(base_plan_raw, dict):
            try:
                base_plan = SearchPlan.model_validate(base_plan_raw)
            except Exception:
                base_plan = None

        recovery_plan = None
        if isinstance(raw_recovery_plan, dict):
            try:
                recovery_plan = SearchPlan.model_validate(raw_recovery_plan)
            except Exception:
                recovery_plan = None

        if recovery_plan is None:
            if base_plan is not None:
                recovery_plan = base_plan.model_copy(deep=True)
            else:
                recovery_plan = SearchPlan()

        if base_plan is not None:
            if not recovery_plan.country:
                recovery_plan.country = base_plan.country
            if not recovery_plan.topic:
                recovery_plan.topic = base_plan.topic
            if not recovery_plan.time_range:
                recovery_plan.time_range = base_plan.time_range
            if not recovery_plan.search_depth:
                recovery_plan.search_depth = base_plan.search_depth
            if not recovery_plan.max_results:
                recovery_plan.max_results = base_plan.max_results
            if not recovery_plan.include_domains:
                recovery_plan.include_domains = base_plan.include_domains
            if not recovery_plan.exclude_domains:
                recovery_plan.exclude_domains = base_plan.exclude_domains

        effective_rewrite_query = rewrite_query or query
        if effective_rewrite_query and effective_rewrite_query not in recovery_plan.queries:
            recovery_plan.queries = self._dedupe_strings([effective_rewrite_query] + recovery_plan.queries)
        if rewrite_query and rewrite_query not in recovery_plan.backup_queries:
            recovery_plan.backup_queries = self._dedupe_strings([rewrite_query] + recovery_plan.backup_queries)
        del missing_concepts, bad_matches

        if rewrite_query:
            recovery_plan.primary_query = rewrite_query
            recovery_plan.query = rewrite_query

        return recovery_plan.model_dump()

    @staticmethod
    def _extend_concept_groups(
        groups: list[list[str]],
        additions: list[str],
    ) -> list[list[str]]:
        normalized = [GraphNodes._normalize_string_list(group) for group in groups]
        normalized = [group for group in normalized if group]
        existing = {tuple(term.lower() for term in group) for group in normalized}
        for item in additions:
            text = item.strip()
            if not text:
                continue
            key = (text.lower(),)
            if key in existing:
                continue
            existing.add(key)
            normalized.append([text])
        return normalized

    @staticmethod
    def _info_search_result_is_usable(validation: dict[str, Any]) -> bool:
        return bool(
            validation.get("is_relevant")
            and validation.get("is_answerable")
            and not validation.get("needs_context")
        )

    @staticmethod
    def _normalize_query_for_retry_key(value: str | None) -> str:
        return str(value or "").strip().lower()

    @staticmethod
    def _search_attempt_key(query: str | None, retry_source: str | None) -> str:
        key = GraphNodes._normalize_query_for_retry_key(query)
        if not key:
            return ""
        if retry_source in {"sourcePolicyTier2", "sourcePolicyTier3"}:
            return f"{key}|{retry_source}"
        if retry_source == "rawContentRetry":
            return f"{key}|raw"
        if retry_source == "financeTopicRetry":
            return f"{key}|finance"
        return key

    def _rebuild_search_payload(
        self,
        *,
        base_payload: dict[str, Any],
        query: str,
        search_plan: dict[str, Any],
        recovery_plan: Any,
        retry_source: str,
    ) -> dict[str, Any]:
        query = self._query_with_absolute_date_context(
            {
                "metadata": base_payload.get("metadata") if isinstance(base_payload.get("metadata"), dict) else {},
                "utterance": base_payload.get("query"),
            },
            query,
            reference_text=" ".join(
                str(value or "") for value in (base_payload.get("query"), query)
            ),
        )
        payload = {**base_payload, "query": query}
        primary_plan = self._coerce_plan_metadata(source_plan=search_plan)
        if retry_source == "recoverySearchPlan" and isinstance(recovery_plan, dict):
            recovery_metadata = self._coerce_plan_metadata(source_plan=recovery_plan)
        else:
            recovery_metadata = None

        metadata = recovery_metadata or primary_plan
        if not metadata:
            if retry_source == "rawContentRetry":
                payload["searchDepth"] = "advanced"
                payload["includeRawContent"] = True
                payload["chunksPerSource"] = 3
            if retry_source == "financeTopicRetry":
                payload["topic"] = "finance"
            return payload

        if metadata.get("country"):
            payload["country"] = metadata.get("country")
        if metadata.get("topic"):
            payload["topic"] = metadata.get("topic")
        if metadata.get("timeRange"):
            payload["timeRange"] = metadata.get("timeRange")
        elif metadata.get("time_range"):
            payload["timeRange"] = metadata.get("time_range")
        if metadata.get("searchDepth"):
            payload["searchDepth"] = metadata.get("searchDepth")
        elif metadata.get("search_depth"):
            payload["searchDepth"] = metadata.get("search_depth")
        if metadata.get("maxResults"):
            payload["maxResults"] = metadata.get("maxResults")
        elif metadata.get("max_results"):
            payload["maxResults"] = metadata.get("max_results")
        if metadata.get("includeImages") is not None:
            payload["includeImages"] = metadata.get("includeImages")
        elif metadata.get("include_images") is not None:
            payload["includeImages"] = metadata.get("include_images")
        if metadata.get("includeImageDescriptions") is not None:
            payload["includeImageDescriptions"] = metadata.get("includeImageDescriptions")
        elif metadata.get("include_image_descriptions") is not None:
            payload["includeImageDescriptions"] = metadata.get("include_image_descriptions")
        if metadata.get("chunksPerSource"):
            payload["chunksPerSource"] = metadata.get("chunksPerSource")
        elif metadata.get("chunks_per_source"):
            payload["chunksPerSource"] = metadata.get("chunks_per_source")
        include_domains = metadata.get("includeDomains") or metadata.get("include_domains")
        if include_domains:
            payload["includeDomains"] = include_domains
        exclude_domains = metadata.get("excludeDomains") or metadata.get("exclude_domains")
        if exclude_domains:
            payload["excludeDomains"] = exclude_domains
        if retry_source in {"sourcePolicyTier2", "sourcePolicyTier3"}:
            self._apply_source_policy_retry_to_payload(
                payload,
                metadata=metadata,
                retry_source=retry_source,
            )
        if retry_source == "rawContentRetry":
            payload["searchDepth"] = "advanced"
            payload["includeRawContent"] = True
            payload["chunksPerSource"] = 3
        if retry_source == "financeTopicRetry":
            payload["topic"] = "finance"
        return payload

    def _apply_source_policy_retry_to_payload(
        self,
        payload: dict[str, Any],
        *,
        metadata: dict[str, Any],
        retry_source: str,
    ) -> None:
        source_category = self._coerce_optional_string(
            metadata.get("sourcePolicyCategory")
            or metadata.get("source_policy_category")
            or payload.get("sourcePolicyCategory")
            or payload.get("source_policy_category")
            or payload.get("domainCategory")
            or payload.get("domain_category")
        )
        if not source_category:
            source_category = self._infer_source_policy_category_from_domains(
                metadata.get("includeDomains")
                or metadata.get("include_domains")
                or payload.get("includeDomains")
                or payload.get("include_domains")
            )
        if not source_category:
            return

        expected_answer_type = self._coerce_optional_string(
            payload.get("expectedAnswerType") or payload.get("expected_answer_type")
        )
        policy = select_source_policy(
            domain_category=source_category,
            expected_answer_type=expected_answer_type,
            language=self._coerce_optional_string(payload.get("language")),
            country=self._coerce_optional_string(payload.get("country")),
            topic=self._coerce_optional_string(payload.get("topic")),
        )
        policy_request = source_policy_payload(
            policy,
            tier=self._source_policy_tier_for_retry(
                retry_source=retry_source,
                base_tier=metadata.get("sourcePolicyTier") or payload.get("sourcePolicyTier"),
            ),
            expected_answer_type=expected_answer_type,
        )
        include_domains = policy_request["includeDomains"]
        if include_domains:
            payload["includeDomains"] = include_domains
        else:
            payload.pop("includeDomains", None)
        payload["excludeDomains"] = policy_request["excludeDomains"]
        payload["selectedSourcePolicy"] = policy_request["selectedSourcePolicy"]
        payload["sourcePolicyCategory"] = policy_request["sourcePolicyCategory"]
        payload["sourcePolicyTier"] = policy_request["sourcePolicyTier"]
        payload["searchDomain"] = policy_request["searchDomain"]
        payload["includeDomainsApplied"] = policy_request["includeDomainsApplied"]
        payload["excludeDomainsApplied"] = policy_request["excludeDomainsApplied"]

    @staticmethod
    def _infer_source_policy_category_from_domains(domains: Any) -> str | None:
        normalized_domains = {
            str(domain or "").strip().lower().lstrip("www.")
            for domain in domains or []
            if str(domain or "").strip()
        }
        if not normalized_domains:
            return None
        best_category: str | None = None
        best_score = 0
        for category, policy in SOURCE_POLICIES.items():
            policy_domains = {
                str(domain or "").strip().lower().lstrip("www.")
                for domain in (*policy.official_domains, *policy.trusted_domains)
            }
            score = len(normalized_domains & policy_domains)
            if score > best_score:
                best_category = category
                best_score = score
        return best_category

    def _apply_source_policy_to_payload(
        self,
        payload: dict[str, Any],
        *,
        retry_source: str,
        base_tier: Any,
    ) -> None:
        expected_answer_type = self._coerce_optional_string(
            payload.get("expectedAnswerType") or payload.get("expected_answer_type")
        )
        policy = select_source_policy(
            domain_category=self._coerce_optional_string(
                payload.get("domainCategory") or payload.get("domain_category")
            ),
            expected_answer_type=expected_answer_type,
            language=self._coerce_optional_string(payload.get("language")),
            country=self._coerce_optional_string(payload.get("country")),
            topic=self._coerce_optional_string(payload.get("topic")),
        )
        tier = self._source_policy_tier_for_retry(
            retry_source=retry_source,
            base_tier=base_tier,
        )
        policy_request = source_policy_payload(
            policy,
            tier=tier,
            expected_answer_type=expected_answer_type,
        )
        include_domains = policy_request["includeDomains"]
        if include_domains:
            payload["includeDomains"] = include_domains
        else:
            payload.pop("includeDomains", None)
        payload["excludeDomains"] = policy_request["excludeDomains"]
        payload["selectedSourcePolicy"] = policy_request["selectedSourcePolicy"]
        payload["sourcePolicyCategory"] = policy_request["sourcePolicyCategory"]
        payload["sourcePolicyTier"] = policy_request["sourcePolicyTier"]
        payload["searchDomain"] = policy_request["searchDomain"]
        payload["includeDomainsApplied"] = policy_request["includeDomainsApplied"]
        payload["excludeDomainsApplied"] = policy_request["excludeDomainsApplied"]
        payload["includeAnswer"] = False
        payload["includeRawContent"] = False
        payload["deterministicExtractionPreferred"] = policy_request[
            "deterministicExtractionPreferred"
        ]

    @staticmethod
    def _source_policy_tier_for_retry(*, retry_source: str, base_tier: Any) -> int:
        if retry_source == "sourcePolicyTier2":
            return 2
        if retry_source == "sourcePolicyTier3":
            return 3
        return normalize_policy_tier(base_tier)

    def _filter_search_result_by_source_policy(
        self,
        result: dict[str, Any],
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        exclude_domains = payload.get("excludeDomains") or payload.get("exclude_domains") or []
        results = result.get("results")
        kept_results, removed_results = filter_excluded_results(
            results,
            exclude_domains=exclude_domains,
        )
        if not removed_results:
            return result

        filtered = dict(result)
        filtered["results"] = kept_results
        metadata = dict(filtered.get("metadata")) if isinstance(filtered.get("metadata"), dict) else {}
        internal_metadata = (
            dict(metadata.get("internalMetadata"))
            if isinstance(metadata.get("internalMetadata"), dict)
            else {}
        )
        internal_metadata["excludedResultCount"] = len(removed_results)
        internal_metadata["excludedDomainsApplied"] = list(exclude_domains)
        internal_metadata["searchResultPolicyFiltered"] = True
        metadata["internalMetadata"] = internal_metadata
        filtered["metadata"] = metadata
        if not kept_results:
            filtered["success"] = False
            filtered["answer"] = None
            filtered["error"] = "SEARCH_RESULT_UNTRUSTED"
        return filtered

    def _coerce_plan_metadata(self, *, source_plan: dict[str, Any]) -> dict[str, Any]:
        metadata: dict[str, Any] = {}
        if not isinstance(source_plan, dict):
            return metadata
        country = source_plan.get("country")
        if country:
            metadata["country"] = country
        topic = source_plan.get("topic")
        if topic:
            metadata["topic"] = topic
        time_range = source_plan.get("timeRange") or source_plan.get("time_range")
        if time_range:
            metadata["timeRange"] = time_range
        search_depth = source_plan.get("searchDepth") or source_plan.get("search_depth")
        if search_depth:
            metadata["searchDepth"] = search_depth
        max_results = source_plan.get("maxResults") or source_plan.get("max_results")
        if max_results:
            metadata["maxResults"] = max_results
        include_images = (
            source_plan.get("includeImages")
            if "includeImages" in source_plan
            else source_plan.get("include_images")
        )
        if include_images is not None:
            metadata["includeImages"] = include_images
        include_image_descriptions = (
            source_plan.get("includeImageDescriptions")
            if "includeImageDescriptions" in source_plan
            else source_plan.get("include_image_descriptions")
        )
        if include_image_descriptions is not None:
            metadata["includeImageDescriptions"] = include_image_descriptions
        chunks_per_source = source_plan.get("chunksPerSource") or source_plan.get("chunks_per_source")
        if chunks_per_source:
            metadata["chunksPerSource"] = chunks_per_source
        include_domains = source_plan.get("includeDomains") or source_plan.get("include_domains")
        if include_domains:
            metadata["includeDomains"] = include_domains
        exclude_domains = source_plan.get("excludeDomains") or source_plan.get("exclude_domains")
        if exclude_domains:
            metadata["excludeDomains"] = exclude_domains
        return metadata

    def _should_try_planned_backup_before_fallback(
        self,
        *,
        validation: dict[str, Any],
        search_plan: dict[str, Any],
        candidate_queries: list[tuple[str, str]],
        result_count: int = 0,
    ) -> bool:
        if not candidate_queries:
            return False
        needs_clarification = self._coerce_bool(
            validation.get("needs_clarification")
            if "needs_clarification" in validation
            else validation.get("needsClarification"),
            False,
        )
        final_fallback_reason = self._coerce_optional_string(
            validation.get("final_fallback_reason")
            or validation.get("finalFallbackReason")
        )
        is_news_search = self._normalize_search_topic(search_plan.get("topic")) == "news"
        if is_news_search:
            if (
                not needs_clarification
                and final_fallback_reason != SearchFallbackReason.USER_QUERY_UNCLEAR.value
            ):
                return False
            return any(source in {"backupQuery", "originalSearchPlan"} for _, source in candidate_queries)

        if needs_clarification or final_fallback_reason == SearchFallbackReason.USER_QUERY_UNCLEAR.value:
            return False
        failure_type = self._coerce_optional_string(
            validation.get("failure_type") or validation.get("failureType")
        )
        retryable_failure = failure_type in {
            "NO_RESULTS",
            "SEARCH_NO_RESULTS",
            "SEARCH_RESULT_UNTRUSTED",
            "ANSWER_EXTRACTION_FAILED",
            "WRONG_DOMAIN",
            "TOO_BROAD_QUERY",
            "INSUFFICIENT_RESULTS",
            "DATE_MISMATCH",
        }
        retryable_fallback = final_fallback_reason in {
            SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value,
            SearchFallbackReason.ANSWER_UNSUPPORTED_BY_RESULTS.value,
        }
        if result_count > 0 or (not retryable_failure and not retryable_fallback):
            return False
        return any(source in {"backupQuery", "originalSearchPlan"} for _, source in candidate_queries)

    def _should_continue_with_planned_search_candidate(
        self,
        *,
        validation: dict[str, Any],
        candidate_queries: list[tuple[str, str]],
    ) -> bool:
        if not candidate_queries:
            return False
        if validation.get("needs_context") or validation.get("needs_clarification"):
            return False
        if validation.get("rewrite_query") or validation.get("recovery_search_plan"):
            return False
        if self._coerce_optional_string(validation.get("raw_content_retry")) == "needed":
            return False
        failure_type = self._coerce_optional_string(
            validation.get("failure_type") or validation.get("failureType")
        )
        if failure_type not in {
            "NO_RESULTS",
            "SEARCH_NO_RESULTS",
            "DATE_MISMATCH",
            "SEARCH_RESULT_UNTRUSTED",
            "INSUFFICIENT_RESULTS",
        }:
            return False
        return any(source in {"backupQuery", "originalSearchPlan"} for _, source in candidate_queries)

    def _build_retry_queries(
        self,
        *,
        current_query: str,
        search_plan: dict[str, Any],
        validation: dict[str, Any],
    ) -> list[tuple[str, str]]:
        if not bool(validation.get("should_retry")):
            return []

        candidates: list[tuple[str, str]] = []

        if self._should_retry_with_finance_topic(
            search_plan=search_plan,
            validation=validation,
        ):
            candidates.append((current_query, "financeTopicRetry"))

        recovery_plan = validation.get("recovery_search_plan")
        if isinstance(recovery_plan, dict):
            primary_query = self._coerce_optional_string(recovery_plan.get("primary_query"))
            if primary_query:
                candidates.append((primary_query, "recoverySearchPlan"))
            for backup_query in recovery_plan.get("backup_queries") or []:
                backup_query_text = self._coerce_optional_string(backup_query)
                if backup_query_text:
                    candidates.append((backup_query_text, "recoverySearchPlan"))

        rewrite_query = self._coerce_optional_string(validation.get("rewrite_query"))
        if rewrite_query:
            candidates.append((rewrite_query, "rewriteQuery"))

        if self._should_retry_with_raw_content(
            current_query=current_query,
            search_plan=search_plan,
            validation=validation,
        ):
            candidates.append((current_query, "rawContentRetry"))

        for query in search_plan.get("backupQueries") or search_plan.get("backup_queries") or []:
            backup = self._coerce_optional_string(query)
            if backup:
                candidates.append((backup, "backupQuery"))

        normalized_candidates = []
        seen: set[str] = set()
        for candidate_query, candidate_source in candidates:
            candidate_query = self._trim_finance_numeric_retry_query(
                candidate_query,
                search_plan=search_plan,
            )
            key = self._normalize_query_for_retry_key(candidate_query)
            if not key or key == self._normalize_query_for_retry_key(current_query):
                if candidate_source not in {"rawContentRetry", "financeTopicRetry"}:
                    continue
            if key in seen:
                continue
            normalized_candidates.append((candidate_query, candidate_source))
            seen.add(key)
        return normalized_candidates

    def _trim_finance_numeric_retry_query(
        self,
        query: str,
        *,
        search_plan: dict[str, Any],
    ) -> str:
        domain_category = self._coerce_optional_string(
            search_plan.get("domainCategory") or search_plan.get("domain_category")
        )
        expected_answer_type = self._coerce_optional_string(
            search_plan.get("expectedAnswerType") or search_plan.get("expected_answer_type")
        )
        if domain_category != "finance" or expected_answer_type != "numeric_value":
            return query
        normalized = " ".join(str(query or "").split())
        for noisy_term in ("실시간", "가격"):
            normalized = re.sub(re.escape(noisy_term), " ", normalized, flags=re.IGNORECASE)
        return re.sub(r"\s+", " ", normalized).strip()

    def _should_retry_with_finance_topic(
        self,
        *,
        search_plan: dict[str, Any],
        validation: dict[str, Any],
    ) -> bool:
        if self._coerce_bool(validation.get("is_answerable"), False):
            return False
        domain_category = self._coerce_optional_string(
            search_plan.get("domainCategory") or search_plan.get("domain_category")
        )
        if domain_category != "finance":
            return False
        if self._coerce_optional_string(search_plan.get("topic")) == "finance":
            return False
        failure_type = self._coerce_optional_string(
            validation.get("failure_type") or validation.get("failureType")
        )
        fallback_reason = self._coerce_optional_string(
            validation.get("final_fallback_reason") or validation.get("finalFallbackReason")
        )
        return failure_type in {
            "NO_RESULTS",
            "SEARCH_NO_RESULTS",
            "SEARCH_RESULT_UNTRUSTED",
            "ANSWER_EXTRACTION_FAILED",
            "WRONG_DOMAIN",
            "TOO_BROAD_QUERY",
            "INSUFFICIENT_RESULTS",
        } or fallback_reason in {
            SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value,
            SearchFallbackReason.ANSWER_UNSUPPORTED_BY_RESULTS.value,
        }

    def _should_retry_with_raw_content(
        self,
        *,
        current_query: str,
        search_plan: dict[str, Any],
        validation: dict[str, Any],
    ) -> bool:
        if self._coerce_bool(validation.get("is_answerable"), False):
            return False
        if not self._coerce_bool(validation.get("is_relevant"), False):
            return False
        if self._coerce_optional_string(validation.get("raw_content_retry")) != "needed":
            return False
        if search_plan.get("includeRawContent") or search_plan.get("include_raw_content"):
            return False
        if not current_query.strip():
            return False
        return True

    def _build_source_policy_retry_queries(
        self,
        *,
        current_query: str,
        payload: dict[str, Any],
        validation: dict[str, Any],
    ) -> list[tuple[str, str]]:
        if not current_query.strip():
            return []
        if validation.get("needs_context") or validation.get("needs_clarification"):
            return []
        if not bool(validation.get("should_retry")):
            return []
        current_tier = normalize_policy_tier(payload.get("sourcePolicyTier"))
        if current_tier >= 3:
            return []
        has_source_policy = bool(
            payload.get("selectedSourcePolicy")
            or payload.get("sourcePolicyCategory")
            or payload.get("source_policy_category")
            or payload.get("includeDomains")
            or payload.get("includeDomainsApplied")
        )
        if not has_source_policy:
            return []
        source_category = self._coerce_optional_string(
            payload.get("sourcePolicyCategory") or payload.get("source_policy_category")
        ) or self._infer_source_policy_category_from_domains(
            payload.get("includeDomains") or payload.get("includeDomainsApplied")
        )
        if source_category not in {"sports", "esports", "finance"}:
            return []
        failure_type = self._coerce_optional_string(
            validation.get("failure_type") or validation.get("failureType")
        )
        if source_category == "finance" and failure_type not in {
            "DATE_MISMATCH",
            "ANSWER_EXTRACTION_FAILED",
            "SEARCH_RESULT_UNTRUSTED",
        }:
            return []
        if failure_type not in {
            "SEARCH_NO_RESULTS",
            "NO_RESULTS",
            "SEARCH_RESULT_UNTRUSTED",
            "DATE_MISMATCH",
            "ANSWER_EXTRACTION_FAILED",
        }:
            return []
        next_tier = current_tier + 1
        return [(current_query, f"sourcePolicyTier{next_tier}")]

    def _validation_rewrite_preserves_request(
        self,
        *,
        original_query: str,
        rewrite_query: str,
        state: dict[str, Any],
    ) -> bool:
        original = str(original_query or "")
        rewrite = str(rewrite_query or "")
        if not rewrite.strip():
            return False

        original_numbers = self._rewrite_guard_numbers(original)
        rewrite_numbers = self._rewrite_guard_numbers(rewrite)
        if not original_numbers.issubset(rewrite_numbers):
            return False

        original_dates = self._extract_explicit_dates(
            original,
            reference_year=self._requested_datetime(state).year,
            reference_month=self._requested_datetime(state).month,
        )
        rewrite_dates = self._extract_explicit_dates(
            rewrite,
            reference_year=self._requested_datetime(state).year,
            reference_month=self._requested_datetime(state).month,
        )
        if not original_dates.issubset(rewrite_dates):
            return False

        original_terms = self._rewrite_guard_terms(original, state)
        rewrite_compact = re.sub(r"\s+", "", rewrite).lower()
        for term in original_terms:
            if re.sub(r"\s+", "", term).lower() not in rewrite_compact:
                return False
        return True

    @staticmethod
    def _rewrite_guard_numbers(text: str) -> set[str]:
        return {
            match.group(0).replace(",", "")
            for match in re.finditer(r"(?<![\d.])\d+(?:,\d{3})*(?:\.\d+)?(?![\d.])", text)
        }

    def _rewrite_guard_terms(self, text: str, state: dict[str, Any]) -> set[str]:
        terms = {
            match.group(0)
            for match in re.finditer(r"\b[A-Z][A-Z0-9.&-]{1,}\b", str(text or ""))
        }
        search_plan = state.get("search_plan") if isinstance(state.get("search_plan"), dict) else {}
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        for source in (search_plan, entities):
            for key in (
                "exactTerms",
                "exact_terms",
                "aliasTerms",
                "alias_terms",
            ):
                for term in self._normalize_string_list(source.get(key)):
                    if term and term in text:
                        terms.add(term)
            concept_groups = source.get("mustIncludeConcepts") or source.get("must_include_concepts")
            for group in self._normalize_concept_groups(concept_groups):
                for term in group:
                    if term and term in text:
                        terms.add(term)
        return {term for term in terms if term.strip()}

    @staticmethod
    def _next_retry_query(
        *,
        original_query: str,
        current_query: str,
        validation: dict[str, Any],
        attempt: int,
    ) -> str | None:
        if attempt >= SEARCH_PLAN_MAX_CANDIDATES:
            return None
        if validation.get("needs_context"):
            return None
        rewrite_query = validation.get("rewrite_query")
        if not isinstance(rewrite_query, str):
            return None
        rewrite_query = rewrite_query.strip()
        if not rewrite_query or rewrite_query == current_query or rewrite_query == original_query:
            return None
        return rewrite_query

    def _info_search_fallback_update(
        self,
        state: dict[str, Any],
        *,
        update: dict[str, Any],
        search_results: dict[str, Any],
        search_payload: dict[str, Any],
        search_attempt_count: int,
        rewritten_search_query: str | None,
        search_queries_tried: list[str],
        validation: dict[str, Any],
        search_debug: list[dict[str, Any]],
        llm_trace: list[dict[str, Any]],
        llm_call_count: int,
    ) -> dict[str, Any]:
        validation = self._preserve_info_search_fallback_reason(
            validation=validation,
            search_results=search_results,
            search_attempt_count=search_attempt_count,
        ) or {}
        response_text, info_fallback_reason = self._info_request_fallback_response_text(
            state,
            validation=validation,
            search_attempt_count=search_attempt_count,
        )
        search_debug = self._search_debug_with_fallback_reason(
            search_debug,
            self._coerce_optional_string(validation.get("final_fallback_reason")),
        )
        error_code = (
            "INFO_REQUEST_CLARIFICATION_REQUIRED"
            if validation.get("needs_clarification") or validation.get("needs_context")
            else "WEB_SEARCH_ANSWER_INSUFFICIENT"
        )
        return {
            **update,
            **self._fallback_update(
                state,
                error_code,
                validation.get("reason") or "Search results were not sufficient to answer the request.",
                validation="ERROR",
            ),
            "task_type": TaskType.INFO_REQUEST.value,
            "intent": Intent.INFO_REQUEST.value,
            "search_payload": search_payload,
            "search_results": search_results,
            "search_summary": summarize_search_results(search_results),
            "search_attempt_count": search_attempt_count,
            "rewritten_search_query": rewritten_search_query,
            "search_queries_tried": search_queries_tried,
            "search_debug": search_debug,
            "search_validation": validation,
            "info_fallback_reason": info_fallback_reason,
            "llm_trace": llm_trace,
            "llm_call_count": llm_call_count,
            "tool_results": self._tool_result_update(
                state,
                RuntimeTool.WEB_SEARCH.value,
                search_results,
            ),
            "response_text": response_text,
        }

    def _info_request_clarification_text(
        self,
        state: dict[str, Any],
        validation: dict[str, Any] | None,
    ) -> str:
        if validation:
            clarification = validation.get("clarification_question")
            if isinstance(clarification, str) and clarification.strip():
                return clarification.strip()
        query = self._coerce_optional_string(
            state.get("entities", {}).get("query")
            if isinstance(state.get("entities"), dict)
            else None
        ) or str(state.get("utterance") or "")
        if needs_recent_context(query):
            return "어떤 내용을 이어서 묻는 건지 조금 더 구체적으로 말씀해주시겠어요?"
        return "원하시는 정보를 바로 답하기엔 내용이 조금 부족해요. 무엇을 알고 싶은지 조금만 더 구체적으로 말씀해주시겠어요?"

    def _info_request_needs_context_clarification(self, state: dict[str, Any]) -> bool:
        if state.get("intent") != Intent.INFO_REQUEST.value:
            return False
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        query = self._coerce_optional_string(entities.get("query")) or str(state.get("utterance") or "")
        if not needs_recent_context(query):
            return False
        recent_context = state.get("recent_context")
        return not isinstance(recent_context, list) or not any(
            isinstance(item, dict) and str(item.get("text") or "").strip()
            for item in recent_context
        )

    def _info_request_query_text(self, state: dict[str, Any]) -> str:
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        return self._coerce_optional_string(entities.get("query")) or str(
            state.get("utterance") or ""
        )

    def _looks_like_news_info_request(self, state: dict[str, Any], query: str) -> bool:
        haystack = " ".join(
            str(value or "")
            for value in (
                query,
                state.get("utterance"),
                state.get("problem_definition"),
            )
        ).lower()
        return any(hint in haystack for hint in SEARCH_QUERY_NEWS_HINTS)

    def _normalize_info_request_entities(self, entities: dict[str, Any]) -> dict[str, Any]:
        normalized = dict(entities)
        info_kind = str(normalized.get("info_kind") or normalized.get("infoKind") or "")
        query = self._normalize_info_request_query(
            str(normalized.get("query") or ""),
            info_kind=info_kind,
        )
        if query:
            normalized["query"] = query

        normalized["backup_queries"] = self._normalize_query_candidates(
            normalized.get("backup_queries") or normalized.get("backupQueries"),
            info_kind=info_kind,
        )
        normalized["exact_terms"] = self._normalize_string_list(
            normalized.get("exact_terms") or normalized.get("exactTerms")
        )
        normalized["alias_terms"] = self._normalize_string_list(
            normalized.get("alias_terms") or normalized.get("aliasTerms")
        )
        normalized["search_intent"] = self._coerce_optional_string(
            normalized.get("search_intent") or normalized.get("searchIntent")
        )
        normalized["domain_category"] = self._coerce_optional_string(
            normalized.get("domain_category") or normalized.get("domainCategory")
        )
        normalized["country"] = self._coerce_optional_string(
            normalized.get("country")
        )
        normalized["language"] = self._coerce_optional_string(
            normalized.get("language")
        )
        normalized["expected_answer_type"] = self._coerce_optional_string(
            normalized.get("expected_answer_type") or normalized.get("expectedAnswerType")
        )
        normalized["must_include_concepts"] = self._normalize_concept_groups(
            normalized.get("must_include_concepts")
            or normalized.get("mustIncludeConcepts")
        )
        normalized["avoid_concepts"] = self._normalize_concept_groups(
            normalized.get("avoid_concepts") or normalized.get("avoidConcepts")
        )
        normalized["preferred_domains"] = self._normalize_string_list(
            normalized.get("preferred_domains") or normalized.get("preferredDomains")
        )
        normalized["max_results"] = self._coerce_int(
            normalized.get("max_results") or normalized.get("maxResults")
        )
        normalized["search_depth"] = self._coerce_optional_string(
            normalized.get("search_depth") or normalized.get("searchDepth")
        )
        normalized["include_images"] = self._coerce_bool(
            normalized.get("include_images") or normalized.get("includeImages"),
            False,
        )
        normalized["absolute_date_hint"] = self._coerce_optional_string(
            normalized.get("absolute_date_hint")
            or normalized.get("absoluteDateHint")
        )
        normalized["timezone"] = self._coerce_optional_string(
            normalized.get("timezone")
            or normalized.get("timeZone")
            or normalized.get("time_zone")
        )
        search_topic = self._normalize_search_topic(
            normalized.get("search_topic") or normalized.get("searchTopic")
        )
        search_time_range = self._normalize_search_time_range(
            normalized.get("search_time_range") or normalized.get("searchTimeRange")
        )
        if not search_topic and (
            info_kind == "NEWS" or any(hint in query.lower() for hint in SEARCH_QUERY_NEWS_HINTS)
        ):
            search_topic = "news"
        if search_topic == "news" and not search_time_range:
            search_time_range = "day"
        if search_topic:
            normalized["search_topic"] = search_topic
        if search_time_range:
            normalized["search_time_range"] = search_time_range
        return normalized

    @staticmethod
    def _normalize_info_request_query(query: str, *, info_kind: str = "") -> str:
        original_text = re.sub(r"\s+", " ", str(query or "")).strip()
        text = original_text
        if not text:
            return ""
        text = text.strip(" \"'")
        text = GraphNodes._normalize_korean_attached_particles(text)
        for pattern in SEARCH_QUERY_PREFIX_PATTERNS:
            text = re.sub(pattern, "", text, flags=re.IGNORECASE).strip()
        for pattern in SEARCH_QUERY_SUFFIX_PATTERNS:
            text = re.sub(pattern, "", text, flags=re.IGNORECASE).strip()
        text = GraphNodes._trim_korean_request_fillers(text)
        text = re.sub(r"\s+", " ", text).strip(" ,.")
        if info_kind in {"CURRENT_TIME", "CURRENT_DATE"}:
            return GraphNodes._restore_protected_search_keywords(original_text, text)
        text = re.sub(r"[!?]+$", "", text).strip()
        if len(text) > SEARCH_QUERY_MAX_CHARS:
            shortened = text[:SEARCH_QUERY_MAX_CHARS].rstrip()
            last_space = shortened.rfind(" ")
            if last_space >= int(SEARCH_QUERY_MAX_CHARS * 0.6):
                shortened = shortened[:last_space]
            text = shortened.strip()
        return GraphNodes._restore_protected_search_keywords(original_text, text)

    def _normalize_query_candidates(self, value: Any, *, info_kind: str) -> list[str]:
        if not isinstance(value, list):
            return []
        candidates: list[str] = []
        for item in value:
            normalized = self._normalize_info_request_query(str(item or ""), info_kind=info_kind)
            if normalized:
                candidates.append(normalized)
        return self._dedupe_strings(candidates)

    def _query_with_absolute_date_context(
        self,
        state: dict[str, Any],
        query: str,
        *,
        reference_text: str | None = None,
    ) -> str:
        normalized_query = str(query or "").strip()
        if not normalized_query:
            return ""
        absolute_hint = self._absolute_calendar_date_query_hint(
            state,
            text=" ".join(
                part for part in (reference_text, normalized_query) if part
            ),
        )
        hint = self._relative_date_query_hint(
            state,
            text=" ".join(
                part for part in (reference_text, normalized_query) if part
            ),
        )
        hint = absolute_hint or hint
        if not hint or hint.lower() in normalized_query.lower():
            return normalized_query
        if not absolute_hint and self._extract_explicit_dates(
            normalized_query,
            reference_year=self._requested_datetime(state).year,
            reference_month=self._requested_datetime(state).month,
        ):
            return normalized_query
        with_hint = f"{normalized_query} {hint}".strip()
        if len(with_hint) <= SEARCH_QUERY_MAX_CHARS:
            return with_hint
        keep_chars = max(20, SEARCH_QUERY_MAX_CHARS - len(hint) - 1)
        shortened = normalized_query[:keep_chars].rstrip()
        last_space = shortened.rfind(" ")
        if last_space >= int(keep_chars * 0.6):
            shortened = shortened[:last_space].rstrip()
        return f"{shortened} {hint}".strip()

    @staticmethod
    def _relative_date_query_hint(state: dict[str, Any], *, text: str) -> str | None:
        normalized = str(text or "").lower()
        if not normalized:
            return None
        reference = GraphNodes._requested_datetime(state).date()
        if GraphNodes._extract_explicit_dates(
            normalized,
            reference_year=reference.year,
            reference_month=reference.month,
        ):
            return None
        compact = re.sub(r"\s+", "", normalized)
        if any(token in normalized for token in ("today", "오늘")):
            return reference.isoformat()
        if any(token in normalized for token in ("yesterday", "어제")):
            return (reference - timedelta(days=1)).isoformat()
        if any(token in normalized for token in ("tomorrow", "내일")):
            return (reference + timedelta(days=1)).isoformat()
        if "this week" in normalized or "이번주" in compact or "이번 주" in normalized:
            week_start = reference - timedelta(days=reference.weekday())
            week_end = week_start + timedelta(days=6)
            return f"{week_start.isoformat()} to {week_end.isoformat()}"
        if any(token in normalized for token in ("recent", "latest", "최근", "최신")):
            return f"as of {reference.isoformat()}"
        return None

    @staticmethod
    def _absolute_calendar_date_query_hint(state: dict[str, Any], *, text: str) -> str | None:
        normalized = str(text or "").lower()
        if not normalized:
            return None
        if re.search(r"\b20\d{2}[-./년]\s*\d{1,2}[-./월]\s*\d{1,2}", normalized):
            return None
        match = re.search(r"(?<!\d)(\d{1,2})\s*월\s*(\d{1,2})\s*일", normalized)
        if not match:
            return None
        reference = GraphNodes._requested_datetime(state).date()
        try:
            month = int(match.group(1))
            day = int(match.group(2))
            candidates = [
                datetime(reference.year + offset, month, day).date()
                for offset in (-1, 0, 1)
            ]
        except ValueError:
            return None

        past_markers = (
            "있었",
            "했어",
            "했던",
            "결과",
            "기준",
            "어제",
            "지난",
            "끝난",
            "누가 잘",
            "제일 잘",
        )
        future_markers = (
            "있어?",
            "있나",
            "예정",
            "일정",
            "언제",
            "다음",
            "앞으로",
        )
        if any(marker in normalized for marker in past_markers):
            past_candidates = [candidate for candidate in candidates if candidate <= reference]
            if past_candidates:
                return max(past_candidates).isoformat()
        if any(marker in normalized for marker in future_markers):
            future_candidates = [candidate for candidate in candidates if candidate >= reference]
            if future_candidates:
                return min(future_candidates).isoformat()
        return min(candidates, key=lambda candidate: abs((candidate - reference).days)).isoformat()

    @staticmethod
    def _normalize_korean_attached_particles(text: str) -> str:
        def replace_particle(match: re.Match[str]) -> str:
            stem = match.group(1)
            particle = match.group(2)
            full = f"{stem}{particle}"
            if full in INFO_SEARCH_INTERROGATIVE_PARTICLE_TERMS:
                return full
            if any(full.endswith(keyword) for keyword in INFO_SEARCH_PROTECTED_KEYWORDS):
                return full
            return f"{stem} "

        text = re.sub(
            r"([0-9A-Za-z가-힣]+?)(이랑|랑|과|와|에서|에|으로|로|에게|한테)\b",
            replace_particle,
            text,
        )
        text = re.sub(r"\s+", " ", text).strip()
        return text

    @staticmethod
    def _restore_protected_search_keywords(original_text: str, normalized_text: str) -> str:
        restored = normalized_text
        for keyword in INFO_SEARCH_PROTECTED_KEYWORDS:
            if keyword not in original_text or keyword in restored:
                continue
            stem = keyword[:-1]
            if len(stem) < 1:
                continue
            restored = re.sub(
                rf"(?<![0-9A-Za-z가-힣]){re.escape(stem)}(?![0-9A-Za-z가-힣])",
                keyword,
                restored,
            )
            if keyword not in restored:
                restored = f"{restored} {keyword}".strip()
        return re.sub(r"\s+", " ", restored).strip()

    @staticmethod
    def _trim_korean_request_fillers(text: str) -> str:
        text = re.sub(
            r"\b(?:좀\s+)?(?:알려\s*주\s*세요|알려\s*주\s*십시요|알려\s*주\s*면|알려\s*주|알려\s*줘|"
            r"말해\s*주\s*세요|말해\s*주\s*거나|말해\s*줘)\b",
            "",
            text,
        ).strip()
        text = re.sub(r"\s+", " ", text).strip()
        return text

    @staticmethod
    def _normalize_string_list(value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        normalized: list[str] = []
        for item in value:
            text = re.sub(r"\s+", " ", str(item or "")).strip(" \"'")
            if text:
                normalized.append(text)
        return GraphNodes._dedupe_strings(normalized)

    @staticmethod
    def _normalize_concept_groups(value: Any) -> list[list[str]]:
        if not isinstance(value, list):
            return []
        normalized: list[list[str]] = []
        for item in value:
            if isinstance(item, (list, tuple)):
                terms = GraphNodes._normalize_string_list(item)
                if terms:
                    normalized.append(terms)
                continue
            if isinstance(item, str):
                text = item.strip()
                if text:
                    normalized.append([text])
        return normalized

    @staticmethod
    def _normalize_search_topic(value: Any) -> str | None:
        topic = str(value or "").strip().lower()
        if topic in {"general", "news"}:
            return topic
        return None

    @staticmethod
    def _normalize_search_time_range(value: Any) -> str | None:
        time_range = str(value or "").strip().lower()
        if time_range in {"day", "week", "month", "year"}:
            return time_range
        return None

    def _build_search_plan(
        self,
        state: dict[str, Any],
        *,
        entities: dict[str, Any],
        base_payload: dict[str, Any],
    ) -> dict[str, Any]:
        info_kind = str(entities.get("info_kind") or entities.get("infoKind") or "")
        raw_primary_query = self._normalize_info_request_query(
            str(base_payload.get("query") or state.get("utterance") or ""),
            info_kind=info_kind,
        )
        inferred_expected_answer_type = self._infer_expected_answer_type(
            raw_primary_query,
            entities=entities,
            base_payload=base_payload,
        )
        inferred_domain_category = self._infer_domain_category(
            raw_primary_query,
            entities=entities,
            base_payload=base_payload,
            info_kind=info_kind,
        )
        finance_numeric_search = (
            inferred_domain_category == "finance"
            and inferred_expected_answer_type == "numeric_value"
        )
        if finance_numeric_search:
            raw_primary_query = (
                self._finance_numeric_search_query(raw_primary_query, entities=entities)
                or raw_primary_query
            )
            primary_query = raw_primary_query
        else:
            primary_query = self._query_with_absolute_date_context(
                state,
                raw_primary_query,
                reference_text=str(state.get("utterance") or raw_primary_query),
            )
        inferred_country = self._coerce_optional_string(entities.get("country"))
        if (
            not inferred_country
            and inferred_domain_category == "finance"
            and inferred_expected_answer_type == "numeric_value"
        ):
            inferred_country = "south korea"
        tavily_topic = self._tavily_topic_for_search_plan(
            base_topic=self._coerce_optional_string(base_payload.get("topic")),
            domain_category=inferred_domain_category,
            query=raw_primary_query,
        )
        source_policy = select_source_policy(
            domain_category=inferred_domain_category,
            expected_answer_type=inferred_expected_answer_type,
            language=self._coerce_optional_string(entities.get("language")),
            country=inferred_country,
            topic=tavily_topic,
        )
        _schedule_result_types = {"schedule", "result"}
        _open_domain_categories = {"esports", "sports", "weather"}
        _initial_tier = (
            3
            if inferred_domain_category in _open_domain_categories
            and inferred_expected_answer_type not in _schedule_result_types
            else 1
        )
        source_policy_request = source_policy_payload(
            source_policy,
            tier=_initial_tier,
            expected_answer_type=inferred_expected_answer_type,
        )
        include_domains = self._dedupe_strings(
            self._normalize_string_list(
                entities.get("preferred_domains")
                or entities.get("preferredDomains")
            )
            + self._normalize_string_list(source_policy_request.get("includeDomains"))
        )
        llm_backup_queries = self._normalize_query_candidates(
            entities.get("backup_queries") or entities.get("backupQueries"),
            info_kind=info_kind,
        )
        if not finance_numeric_search:
            llm_backup_queries = [
                self._query_with_absolute_date_context(
                    state,
                    query,
                    reference_text=" ".join(
                        str(value or "")
                        for value in (query, raw_primary_query, state.get("utterance"))
                    ),
                )
                for query in llm_backup_queries
            ]
        heuristic_backup_queries = self._heuristic_backup_queries(
            state,
            primary_query=raw_primary_query,
            info_kind=info_kind,
        )
        if not finance_numeric_search:
            heuristic_backup_queries = [
                self._query_with_absolute_date_context(
                    state,
                    query,
                    reference_text=" ".join(
                        str(value or "")
                        for value in (query, raw_primary_query, state.get("utterance"))
                    ),
                )
                for query in heuristic_backup_queries
            ]
        backup_queries = self._dedupe_strings(
            heuristic_backup_queries + llm_backup_queries
        )
        exact_terms = self._normalize_string_list(
            entities.get("exact_terms") or entities.get("exactTerms")
        )
        alias_terms = self._normalize_string_list(
            entities.get("alias_terms") or entities.get("aliasTerms")
        )
        if inferred_domain_category == "esports" and inferred_expected_answer_type in {
            "schedule",
            "current_status",
            "summary",
        }:
            backup_queries = self._dedupe_strings(
                self._esports_schedule_backup_queries(
                    state,
                    primary_query=raw_primary_query,
                    exact_terms=exact_terms,
                    alias_terms=alias_terms,
                )
                + backup_queries
            )
        for alias_term in alias_terms:
            if alias_term:
                backup_queries.append(alias_term)
        queries = self._candidate_search_queries(
            primary_query=primary_query,
            backup_queries=backup_queries,
            exact_terms=exact_terms,
            alias_terms=alias_terms,
        )
        search_plan = SearchPlan(
            query=primary_query,
            primary_query=primary_query,
            backup_queries=backup_queries,
            queries=queries,
            topic=tavily_topic,
            time_range=base_payload.get("timeRange"),
            country=inferred_country,
            search_depth=(
                self._coerce_optional_string(
                    entities.get("search_depth")
                    or entities.get("searchDepth")
                    or base_payload.get("searchDepth")
                    or base_payload.get("search_depth")
                )
            ),
            max_results=(
                self._coerce_int(
                    entities.get("max_results")
                    or entities.get("maxResults")
                    or base_payload.get("maxResults")
                    or base_payload.get("max_results")
                )
            ),
            include_images=self._coerce_bool(
                entities.get("include_images")
                or entities.get("includeImages")
                or base_payload.get("includeImages")
                or base_payload.get("include_images"),
                False,
            ),
            include_domains=include_domains,
        )
        return search_plan.model_dump(
            by_alias=True,
        )

    def _tavily_topic_for_search_plan(
        self,
        *,
        base_topic: str | None,
        domain_category: str | None,
        query: str,
    ) -> str:
        normalized_topic = str(base_topic or "").strip().lower()
        if domain_category == "finance":
            return "finance"
        if normalized_topic in {"general", "news", "finance"}:
            return normalized_topic
        if domain_category in {"politics", "social_issue", "international_affairs"}:
            return "news"
        if self._looks_like_news_info_request({}, query):
            return "news"
        return "general"

    @classmethod
    def _finance_numeric_search_query(
        cls,
        query: str,
        *,
        entities: dict[str, Any],
    ) -> str:
        text = re.sub(r"\s+", " ", str(query or "")).strip()
        symbol = str(
            entities.get("finance_symbol")
            or entities.get("financeSymbol")
            or extract_finance_symbol(text)
            or text
        ).strip()
        subject = cls._finance_numeric_subject(symbol or text)
        if not subject:
            return text
        lowered_subject = subject.lower()
        if re.fullmatch(r"[A-Z]{1,6}(?:\.[A-Z]{1,4})?", subject):
            return f"{subject} stock price"
        if cls._looks_like_finance_index_subject(subject):
            return f"{subject} index current price"
        if "지수" in subject and not any(token in text for token in ("주가", "현재가", "시세", "오늘", "지금", "현재")):
            return subject
        return f"{subject} 주가 현재가"

    @classmethod
    def _should_add_finance_numeric_backup_queries(cls, query: str) -> bool:
        normalized = str(query or "").lower()
        if not cls._looks_like_finance_numeric_query_text(normalized):
            return False
        return any(
            token in normalized
            for token in (
                "오늘",
                "지금",
                "현재",
                "주가",
                "현재가",
                "시세",
                "kospi",
                "kosdaq",
                "코스피",
                "코스닥",
            )
        )

    @staticmethod
    def _looks_like_finance_index_subject(text: str) -> bool:
        lowered = str(text or "").lower()
        return any(
            token in lowered
            for token in (
                "index",
                "kospi",
                "kosdaq",
                "nasdaq",
                "s&p",
                "dow",
                "지수",
                "코스피",
                "코스닥",
                "나스닥",
            )
        )

    @staticmethod
    def _finance_numeric_subject(text: str) -> str:
        subject = re.sub(r"\s+", " ", str(text or "")).strip()
        if not subject:
            return ""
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
            "?",
        ):
            subject = re.sub(re.escape(token), " ", subject, flags=re.IGNORECASE)
        subject = re.sub(r"\b(?:stock|share|price|quote|current|index)\b", " ", subject, flags=re.IGNORECASE)
        subject = re.sub(r"\s+", " ", subject).strip()
        subject = re.sub(r"(?:은|는|이|가|을|를|의)$", "", subject).strip()
        return subject

    def _infer_expected_answer_type(
        self,
        text: str,
        *,
        entities: dict[str, Any],
        base_payload: dict[str, Any],
    ) -> str | None:
        raw_explicit = self._coerce_optional_string(
            entities.get("expected_answer_type")
            or entities.get("expectedAnswerType")
            or base_payload.get("expectedAnswerType")
            or base_payload.get("expected_answer_type")
        )
        explicit = normalize_expected_answer_type(raw_explicit)
        if raw_explicit and raw_explicit.strip().lower() in {
            "current_status",
            "schedule",
            "result",
            "numeric_value",
            "summary",
            "reason",
            "forecast",
            "list",
            "definition",
            "how_to",
        }:
            return explicit
        normalized_text = str(text or "")
        if self._looks_like_finance_numeric_query_text(normalized_text):
            return "numeric_value"
        lowered_text = normalized_text.lower()
        result_terms = next(
            terms for answer_type, terms in RULE_BASED_EXPECTED_TYPE_RULES if answer_type == "result"
        )
        if any(term in lowered_text for term in result_terms):
            return "result"
        for answer_type, terms in RULE_BASED_EXPECTED_TYPE_RULES:
            if answer_type == "result":
                continue
            if any(term in lowered_text for term in terms):
                return answer_type
        for answer_type, terms in INFO_EXPECTED_TYPE_RULES:
            if any(term in normalized_text for term in terms):
                return answer_type
        if explicit:
            return explicit
        return "summary" if normalized_text else None

    def _infer_domain_category(
        self,
        text: str,
        *,
        entities: dict[str, Any],
        base_payload: dict[str, Any],
        info_kind: str,
    ) -> str | None:
        explicit = self._coerce_optional_string(
            entities.get("domain_category")
            or entities.get("domainCategory")
            or base_payload.get("domainCategory")
            or base_payload.get("domain_category")
        )
        explicit = self._normalize_domain_category(explicit)
        if explicit == "esports":
            return explicit
        normalized_text = str(text or "")
        lowered_text = normalized_text.lower()
        if self._looks_like_finance_numeric_query_text(normalized_text):
            return "finance"
        for domain, terms in RULE_BASED_INFO_DOMAIN_RULES:
            if any(term in lowered_text for term in terms):
                return domain
        for domain, terms in INFO_DOMAIN_RULES:
            if any(term in normalized_text for term in terms):
                return domain
        info_kind_lower = info_kind.lower()
        if info_kind_lower == "weather":
            return "weather"
        if info_kind_lower in {"stock", "finance"}:
            return "finance"
        return explicit or "general"

    @staticmethod
    def _looks_like_finance_numeric_query_text(text: str) -> bool:
        lowered = str(text or "").lower()
        return any(
            hint in lowered
            for hint in (
                "stock price",
                "share price",
                "current price",
                "quote",
                "exchange rate",
                "kospi",
                "kosdaq",
                "주가",
                "현재가",
                "시세",
                "코스피",
                "코스닥",
                "환율",
                "지수",
            )
        )

    @staticmethod
    def _normalize_domain_category(value: str | None) -> str | None:
        normalized = str(value or "").strip().lower()
        aliases = {
            "korean_baseball": "sports",
            "korean_esports": "esports",
            "general_news": "social_issue",
            "news": "social_issue",
        }
        normalized = aliases.get(normalized, normalized)
        allowed = {
            "sports",
            "esports",
            "finance",
            "politics",
            "international_affairs",
            "weather",
            "datetime",
            "social_issue",
            "entertainment",
            "general",
        }
        return normalized if normalized in allowed else None

    def _candidate_search_queries(
        self,
        *,
        primary_query: str,
        backup_queries: list[str],
        exact_terms: list[str],
        alias_terms: list[str],
    ) -> list[str]:
        queries: list[str] = []
        if primary_query:
            queries.append(primary_query)

        facet_query = primary_query
        for term in exact_terms + alias_terms:
            facet_query = re.sub(re.escape(term), " ", facet_query, flags=re.IGNORECASE)
        facet_query = re.sub(r"\s+", " ", facet_query).strip()
        facet_tokens = [
            token
            for token in facet_query.split()
            if token.lower() not in SEARCH_QUERY_RECENCY_HINTS
        ]
        facet_text = " ".join(facet_tokens).strip()

        for backup_query in backup_queries:
            queries.append(backup_query)

        for term in exact_terms:
            exact_query = self._merge_search_term_with_facet(term, facet_text, quoted=True)
            if exact_query:
                queries.append(exact_query)

        for term in alias_terms:
            alias_query = self._merge_search_term_with_facet(term, facet_text, quoted=False)
            if alias_query:
                queries.append(alias_query)

        deduped = self._dedupe_strings(queries)
        return deduped[:SEARCH_PLAN_MAX_CANDIDATES]

    def _heuristic_backup_queries(
        self,
        state: dict[str, Any],
        *,
        primary_query: str,
        info_kind: str,
    ) -> list[str]:
        if not primary_query or info_kind in {"CURRENT_TIME", "CURRENT_DATE"}:
            return []
        normalized = self._normalize_info_request_query(primary_query, info_kind=info_kind)
        if not normalized:
            return []

        backups: list[str] = []
        if self._should_add_finance_numeric_backup_queries(normalized):
            return self._dedupe_strings(self._finance_numeric_backup_queries(normalized))
        if self._is_current_web_search_request({**state, "entities": {"query": normalized}}):
            anchor_terms = self._info_request_anchor_terms(normalized)
            simplified = " ".join(anchor_terms).strip()
            lowered = normalized.lower()
            if simplified and simplified != normalized:
                backups.append(simplified)
            dated_query = self._dated_current_query(normalized, state=state)
            if dated_query:
                backups.append(dated_query)
            if "경기" in lowered or "일정" in lowered:
                team_terms = [
                    term for term in anchor_terms if term not in {"경기", "일정"}
                ]
                if team_terms:
                    team_phrase = " ".join(team_terms[:2]).strip()
                    if self._looks_like_kbo_team_query(normalized) and "kbo" not in lowered:
                        backups.append(f"KBO {team_phrase} 경기 일정")
                        if dated_query:
                            backups.append(f"{dated_query} KBO")
                    if "월드컵" in normalized and "한국" in normalized:
                        backups.append("2026 FIFA World Cup South Korea fixtures")
                        backups.append("2026 월드컵 대한민국 경기 일정")
                        backups.append("2026 월드컵 한국 첫 경기 상대")
                    backups.append(f"{team_phrase} 경기 일정")
                    backups.append(f"{team_phrase} 오늘 경기")
            if "월드컵" in normalized and "한국" in normalized:
                backups.append("2026 FIFA World Cup South Korea fixtures")
                backups.append("2026 월드컵 대한민국 경기 일정")
                if "첫 경기" in normalized or "첫경기" in normalized or "상대" in normalized:
                    backups.append("2026 월드컵 한국 첫 경기 상대")
                if (
                    "예선조" in normalized
                    or "조편성" in normalized
                    or re.search(r"\b조\b", normalized)
                ):
                    backups.append("2026 월드컵 한국 조편성")
        return self._dedupe_strings(backups)

    @classmethod
    def _finance_numeric_backup_queries(cls, query: str) -> list[str]:
        text = re.sub(r"\s+", " ", str(query or "")).strip()
        subject = cls._finance_numeric_subject(text)
        if not subject:
            return []
        if cls._looks_like_finance_index_subject(subject):
            return [
                f"{subject} 지수 현재가",
                f"{subject} index current price",
                f"{subject} 네이버 증권",
            ]
        if re.fullmatch(r"[A-Z]{1,6}(?:\.[A-Z]{1,4})?", subject):
            return [
                f"{subject} stock quote",
                f"{subject} stock price",
                f"{subject} finance quote",
            ]
        return [
            f"{subject} 종목코드 현재가",
            f"{subject} 네이버 증권 현재가",
            f"{subject} 주가 현재가",
        ]

    def _esports_schedule_backup_queries(
        self,
        state: dict[str, Any],
        *,
        primary_query: str,
        exact_terms: list[str],
        alias_terms: list[str],
    ) -> list[str]:
        lowered = str(primary_query or "").lower()
        game_label = self._esports_game_label(primary_query)
        if not game_label and "esports" not in lowered and "\uc774\uc2a4\ud3ec\uce20" not in lowered:
            return []
        if not any(
            term in lowered
            for term in ("schedule", "match", "fixture", "game", "\uacbd\uae30", "\uc77c\uc815", "\uc624\ub298")
        ):
            return []

        subjects = self._esports_subject_terms(
            primary_query,
            exact_terms=exact_terms,
            alias_terms=alias_terms,
        )
        requested = self._requested_datetime(state)
        date_iso = f"{requested:%Y-%m-%d}"
        year = f"{requested:%Y}"
        game_text = game_label or "esports"
        queries: list[str] = []
        if subjects:
            for subject in subjects[:3]:
                queries.extend(
                    [
                        f"{date_iso} {subject} {game_text} schedule",
                        f"{subject} esports match schedule {date_iso}",
                        f"{year} {game_text} fixtures {subject} {date_iso}",
                    ]
                )
        else:
            queries.extend(
                [
                    f"{date_iso} {game_text} esports schedule",
                    f"{year} {game_text} fixtures {date_iso}",
                ]
            )
        return self._dedupe_strings(queries)

    @staticmethod
    def _esports_game_label(query: str) -> str:
        lowered = str(query or "").lower()
        game_rules = (
            ("LCK League of Legends", ("lck", "league of legends", "lol", "\ub864")),
            ("VCT Valorant", ("vct", "valorant", "\ubc1c\ub85c\ub780\ud2b8")),
            ("OWCS Overwatch", ("owcs", "overwatch", "\uc624\ubc84\uc6cc\uce58")),
            (
                "PUBG",
                ("pubg", "battlegrounds", "\ubc30\ud2c0\uadf8\ub77c\uc6b4\ub4dc", "\ubc30\uadf8"),
            ),
        )
        for label, terms in game_rules:
            if any(term in lowered for term in terms):
                return label
        return ""

    @classmethod
    def _esports_subject_terms(
        cls,
        query: str,
        *,
        exact_terms: list[str],
        alias_terms: list[str],
    ) -> list[str]:
        candidates = [*alias_terms, *exact_terms]
        candidates.extend(
            match.group(0)
            for match in re.finditer(r"\b[A-Z][A-Z0-9]*(?:\.[A-Z0-9]+)*\b", str(query or ""))
        )
        ignored = {
            "LCK",
            "LOL",
            "VCT",
            "OWCS",
            "PUBG",
            "ESPORTS",
            "FIFA",
            "KBO",
            "MLB",
            "NBA",
            "NFL",
            "NHL",
            "UFC",
        }
        subjects: list[str] = []
        seen: set[str] = set()
        for candidate in candidates:
            subject = re.sub(r"\s+", " ", str(candidate or "")).strip(" \"'")
            if not subject:
                continue
            key = subject.lower()
            if subject.upper() in ignored or key in seen:
                continue
            seen.add(key)
            subjects.append(subject)
        return subjects

    @staticmethod
    def _looks_like_kbo_team_query(query: str) -> bool:
        normalized = str(query or "").lower()
        kbo_terms = (
            "kbo",
            "롯데 자이언츠",
            "기아 타이거즈",
            "기아타이거즈",
            "kia 타이거즈",
            "kia타이거즈",
            "두산 베어스",
            "lg 트윈스",
            "kt 위즈",
            "ssg 랜더스",
            "nc 다이노스",
            "삼성 라이온즈",
            "한화 이글스",
            "키움 히어로즈",
        )
        return any(term in normalized for term in kbo_terms)

    def _dated_current_query(self, query: str, *, state: dict[str, Any]) -> str:
        lowered = query.lower()
        if not any(hint in lowered for hint in SEARCH_QUERY_CURRENT_TIME_HINTS):
            return ""
        requested = self._requested_datetime(state)
        core = query
        for hint in SEARCH_QUERY_CURRENT_TIME_HINTS:
            core = re.sub(re.escape(hint), " ", core, flags=re.IGNORECASE)
        core = re.sub(r"\s+", " ", core).strip()
        if not core:
            core = query
        return f"{requested:%Y-%m-%d} {core}".strip()

    @staticmethod
    def _merge_search_term_with_facet(term: str, facet_text: str, *, quoted: bool) -> str:
        base_term = term.strip()
        if not base_term:
            return ""
        rendered_term = f'"{base_term}"' if quoted else base_term
        if not facet_text:
            return rendered_term
        return f"{rendered_term} {facet_text}".strip()

    @staticmethod
    def _dedupe_strings(values: list[str]) -> list[str]:
        deduped: list[str] = []
        seen: set[str] = set()
        for value in values:
            key = value.strip().lower()
            if not key or key in seen:
                continue
            seen.add(key)
            deduped.append(value.strip())
        return deduped

    @staticmethod
    def _finance_quote_search_query(entities: dict[str, Any]) -> str:
        symbol = str(
            entities.get("finance_symbol")
            or entities.get("financeSymbol")
            or entities.get("query")
            or ""
        ).strip()
        if not symbol:
            return "주가 현재가"
        if "현재가" in symbol or "주가" in symbol:
            return symbol
        return f"{symbol} 주가 현재가"

    @staticmethod
    def _search_result_corpus(search_results: dict[str, Any]) -> str:
        if not isinstance(search_results, dict):
            return ""
        pieces: list[str] = []
        answer = search_results.get("answer")
        if isinstance(answer, str) and answer.strip():
            pieces.append(answer.strip().lower())
        results = search_results.get("results")
        if isinstance(results, list):
            for item in results[:3]:
                if not isinstance(item, dict):
                    continue
                for key in ("title", "snippet", "content", "rawContent", "url"):
                    value = item.get(key)
                    if isinstance(value, str) and value.strip():
                        pieces.append(value.strip().lower())
        return " ".join(pieces)

    @staticmethod
    def _requested_info_dates(state: dict[str, Any], *, query: str) -> set[str]:
        reference = GraphNodes._requested_datetime(state)
        pieces = [str(query or ""), str(state.get("utterance") or "")]
        search_plan = state.get("search_plan") if isinstance(state.get("search_plan"), dict) else {}
        absolute_hint = search_plan.get("absoluteDateHint") or search_plan.get("absolute_date_hint")
        if absolute_hint:
            pieces.append(str(absolute_hint))
        text = " ".join(piece for piece in pieces if piece).lower()
        dates = GraphNodes._extract_explicit_dates(
            text,
            reference_year=reference.year,
            reference_month=reference.month,
        )
        if any(token in text for token in ("오늘", "today")):
            dates.add(reference.date().isoformat())
        if any(token in text for token in ("어제", "yesterday")):
            dates.add((reference - timedelta(days=1)).date().isoformat())
        if any(token in text for token in ("내일", "tomorrow")):
            dates.add((reference + timedelta(days=1)).date().isoformat())
        return dates

    @staticmethod
    def _search_result_dates(
        content: str,
        *,
        reference_year: int,
        reference_month: int | None = None,
    ) -> set[str]:
        return GraphNodes._extract_explicit_dates(
            content,
            reference_year=reference_year,
            reference_month=reference_month,
        )

    @staticmethod
    def _extract_explicit_dates(
        text: str,
        *,
        reference_year: int,
        reference_month: int | None = None,
    ) -> set[str]:
        dates: set[str] = set()
        value = str(text or "")
        for match in re.finditer(r"\b(20\d{2})[-./년]\s*(\d{1,2})[-./월]\s*(\d{1,2})", value):
            GraphNodes._add_iso_date(dates, match.group(1), match.group(2), match.group(3))
        for match in re.finditer(r"(?<!\d)(\d{1,2})\s*월\s*(\d{1,2})\s*일", value):
            GraphNodes._add_iso_date(dates, reference_year, match.group(1), match.group(2))
        for match in re.finditer(r"(?<![\d./:-])(\d{1,2})\s*일(?!\s*(?:전|간|째))", value):
            if "월" in value[max(0, match.start() - 4) : match.start()]:
                continue
            if reference_month:
                GraphNodes._add_iso_date(dates, reference_year, reference_month, match.group(1))
        return dates

    @staticmethod
    def _add_iso_date(dates: set[str], year: Any, month: Any, day: Any) -> None:
        try:
            y = int(year)
            m = int(month)
            d = int(day)
            if m == 0:
                return
            dates.add(datetime(y, m, d).date().isoformat())
        except (TypeError, ValueError):
            return

    @staticmethod
    def _info_request_anchor_terms(query: str) -> list[str]:
        tokens = re.findall(r"[0-9a-z가-힣]+", query.lower())
        anchors: list[str] = []
        for token in tokens:
            if len(token) < 2:
                continue
            if token.isdigit():
                continue
            if token in INFO_REQUEST_SEARCH_STOPWORDS:
                continue
            anchors.append(token)
        return anchors

    @staticmethod
    def _looks_like_sports_query_text(query: str) -> bool:
        lowered = query.lower()
        if any(
            hint in lowered
            for hint in (
                "경기",
                "결과",
                "야구",
                "game",
                "match",
                "score",
                "sports",
                "baseball",
                "soccer",
                "basketball",
                "kbo",
                "mlb",
                "lck",
                "nba",
            )
        ):
            return True
        return bool(
            re.search(
                r"\b(?:t1|dk|kia|lotte|ssg|nc|lg|kt|doosan|hanwha|samsung|heroes|bears|tigers|duals|giants)\b",
                lowered,
            )
        )

    @staticmethod
    def _looks_like_weather_query_text(query: str) -> bool:
        lowered = query.lower()
        return "날씨" in query or "weather" in lowered

    @staticmethod
    def _looks_like_weather_answerable_text(text: str) -> bool:
        if re.search(r"\d", text):
            return True
        return any(hint in text for hint in INFO_REQUEST_ANSWERABILITY_HINTS)

    @staticmethod
    def _looks_like_finance_quote_query(state: dict[str, Any], query: str) -> bool:
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        info_kind = str(entities.get("info_kind") or entities.get("infoKind") or "")
        if info_kind == "FINANCE_QUOTE":
            return True
        return is_finance_quote_request(query) or GraphNodes._looks_like_finance_numeric_query_text(query)

    @staticmethod
    def _finance_quote_target_matches(
        query: str,
        text: str,
        *,
        anchor_terms: list[str],
    ) -> bool:
        lowered_query = query.lower()
        lowered_text = text.lower()
        if anchor_terms and any(term in lowered_text for term in anchor_terms):
            return True
        alias_groups = (
            (("코스피", "kospi"), ("kospi",)),
            (("코스닥", "kosdaq"), ("kosdaq",)),
            (("환율", "exchange rate", "usd", "krw"), ("exchange rate", "usd", "krw")),
        )
        for query_aliases, text_aliases in alias_groups:
            if any(alias in lowered_query for alias in query_aliases):
                return any(alias in lowered_text for alias in text_aliases)
        ticker_match = re.search(r"\b[A-Z]{1,6}\b", query)
        return bool(ticker_match and ticker_match.group(0).lower() in lowered_text)

    @staticmethod
    def _finance_code_retry_query(query: str, text: str) -> str | None:
        lowered = str(text or "").lower()
        if not any(
            hint in lowered
            for hint in (
                "code",
                "ticker",
                "quote",
                "stock",
                "price",
                "finance",
                "증권",
                "종목",
                "종목코드",
                "단축코드",
                "주가",
                "현재가",
                "시세",
                "code=",
            )
        ):
            return None
        for match in re.finditer(r"(?<!\d)(\d{6})(?:\.(ks|kq))?(?!\d)", str(text or ""), re.IGNORECASE):
            window = lowered[max(0, match.start() - 80) : match.end() + 80]
            if not any(
                hint in window
                for hint in (
                    "code",
                    "ticker",
                    "quote",
                    "stock",
                    "price",
                    "finance",
                    "증권",
                    "종목",
                    "단축코드",
                    "주가",
                    "현재가",
                    "시세",
                    "code=",
                )
            ):
                continue
            suffix = f".{match.group(2).upper()}" if match.group(2) else ""
            subject = GraphNodes._finance_numeric_subject(query)
            if subject and not re.search(rf"(?<!\d){re.escape(match.group(1))}(?!\d)", subject):
                return f"{subject} {match.group(1)}{suffix} 주가 현재가"
            return f"{match.group(1)}{suffix} 주가 현재가"
        return None

    @staticmethod
    def _looks_like_finance_quote_answerable_text(
        text: str,
        *,
        anchor_terms: list[str],
    ) -> bool:
        lowered = text.lower()
        if anchor_terms and not any(term in lowered for term in anchor_terms):
            return False
        has_number = bool(
            re.search(r"(?:₩|\$)?\s?\d[\d,]*(?:\.\d+)?\s*(?:원|달러|usd|krw)?", text)
        )
        if not has_number:
            return False
        if any(
            keyword in lowered
            for keyword in (
                "주가",
                "현재가",
                "시세",
                "코스피",
                "코스닥",
                "환율",
                "지수",
                "index",
                "exchange rate",
                "kospi",
                "kosdaq",
            )
        ):
            return True
        return any(
            keyword in lowered
            for keyword in ("주가", "현재가", "stock", "share", "quote", "price", "원", "달러", "usd", "krw")
        )

    @staticmethod
    def _is_current_web_search_request(state: dict[str, Any]) -> bool:
        if GraphNodes._is_deterministic_current_info_request(state):
            return False
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        query = str(entities.get("query") or state.get("normalized_text") or state.get("utterance") or "")
        normalized = query.lower()
        if is_current_web_info_request(query):
            return True
        if not any(keyword in normalized for keyword in CURRENT_INFO_SEARCH_TOPIC_HINTS):
            return False
        if needs_recent_context(query):
            return False
        return bool(re.search(r"\?|누구|누구랑|누구와|얼마|어때|일정|경기", normalized))

    @staticmethod
    def _search_metadata(state: dict[str, Any]) -> dict[str, Any]:
        metadata = dict(state.get("metadata") or {}) if isinstance(state.get("metadata"), dict) else {}
        metadata["timeZone"] = str(metadata.get("timeZone") or metadata.get("timezone") or KST_TIMEZONE_NAME)
        metadata["locale"] = str(metadata.get("locale") or KST_LOCALE)
        requested = GraphNodes._requested_datetime({**state, "metadata": metadata})
        metadata["requestedAt"] = requested.isoformat()
        metadata["timestamp"] = requested.isoformat()
        return metadata

    def payload_build(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        update = self._trace_update(state, "payload_build")
        pair_guard = guard_task_intent_pair(state.get("task_type"), state.get("intent"))
        if pair_guard.fallback_required:
            return self._with_latency(
                state,
                {
                    **update,
                    **self._fallback_update(
                        state,
                        "INVALID_TASK_INTENT_PAIR",
                        "taskType-intent 조합이 허용되지 않습니다.",
                        validation="ERROR",
                    ),
                    "task_type": TaskType.FALLBACK.value,
                    "intent": Intent.UNKNOWN.value,
                    "task_intent_pair_error": pair_guard.reason,
                },
                "payloadBuildMs",
                node_start,
            )
        if pair_guard.repaired:
            state = {
                **state,
                "task_type": pair_guard.task_type,
                "intent": pair_guard.intent,
                "task_intent_pair_repaired": True,
            }

        payloads = build_payloads(state)
        try:
            validate_payload_schema(payloads)
            action_plan = build_action_plan(state)
            validate_action_plan(action_plan, payloads)
            payload_validation_summary = summarize_payload_validation({**state, **payloads})
            action_plan_summary = summarize_action_plan({"action_plan": action_plan})
        except ValueError as exc:
            return self._with_latency(
                state,
                {
                    **update,
                    **self._fallback_update(
                        state,
                        "ACTION_PLAN_INVALID",
                        str(exc),
                        validation="ERROR",
                    ),
                },
                "payloadBuildMs",
                node_start,
            )

        return self._with_latency(
            state,
            {
                **update,
                **payloads,
                "action_plan": action_plan,
                "payload_validation_summary": payload_validation_summary,
                "action_plan_summary": action_plan_summary,
                "response_text": build_response_text(
                    {**state, **payloads, "action_plan": action_plan}
                ),
                "agent_state": AgentStateStatus.SUCCESS.value,
            },
            "payloadBuildMs",
            node_start,
        )

    def reflection(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        update = self._trace_update(state, "reflection")
        max_loop_count = self.dependencies.settings.max_loop_count
        loop_count = min(state.get("loop_count", 0) + 1, max_loop_count)
        deterministic = self._deterministic_reflection(state, loop_count, max_loop_count)

        if deterministic.is_problem_solved and deterministic.next_action == NextAction.FINAL:
            reflection = deterministic.model_dump(
                mode="json",
                by_alias=True,
                exclude_none=True,
            )
            reflection["isProblemSolved"] = True
            reflection["shouldRetry"] = False
            reflection["nextAction"] = NextAction.FINAL.value
            return self._with_latency(
                state,
                {
                    **update,
                    "loop_count": loop_count,
                    "continue_loop": False,
                    "next_action": NextAction.FINAL.value,
                    "reflections": [*state.get("reflections", []), reflection],
                    "latency": {"reflectionLlmMs": 0},
                },
                "reflectionLlmMs",
                node_start,
            )

        llm_start = time.perf_counter()
        reflection_messages = build_json_messages(
            REFLECTION_PROMPT,
            build_reflection_input(
                {**state, **update, "loop_count": loop_count},
                max_loop_count=max_loop_count,
            ),
            node_name="reflection",
        )
        raw_reflection, trace_entry, llm_error = self._call_llm_json_with_trace(
            state,
            node_name="reflection",
            schema_name="reflection",
            client=self._reasoning_client(),
            messages=reflection_messages,
            timeout_seconds=self.dependencies.settings.llm_timeout_seconds,
        )
        llm_update = self._llm_count_update(state)
        llm_trace_update = self._llm_trace_update(state, trace_entry)
        llm_latency = self._elapsed_ms(llm_start)
        if llm_error is None and raw_reflection is not None:
            reflection_output = self._normalize_reflection_output(raw_reflection, deterministic)
        else:
            reflection_output = deterministic

        if loop_count >= max_loop_count:
            reflection_output.should_retry = False
            if reflection_output.next_action != NextAction.FINAL:
                reflection_output.next_action = NextAction.FALLBACK

        solved = reflection_output.is_problem_solved
        should_retry = reflection_output.should_retry
        next_action = _enum_text(reflection_output.next_action)
        if solved:
            next_action = NextAction.FINAL.value
            should_retry = False
        elif not should_retry:
            next_action = NextAction.FALLBACK.value

        reflection = reflection_output.model_dump(
            mode="json",
            by_alias=True,
            exclude_none=True,
        )
        reflection["isProblemSolved"] = solved
        reflection["shouldRetry"] = should_retry
        reflection["nextAction"] = next_action
        reflections = [*state.get("reflections", []), reflection]

        return self._with_latency(
            state,
            {
                **update,
                **llm_update,
                **llm_trace_update,
                "loop_count": loop_count,
                "continue_loop": should_retry and next_action != NextAction.FINAL.value,
                "next_action": next_action,
                "reflections": reflections,
                "latency": {"reflectionLlmMs": llm_latency},
            },
            "reflectionLlmMs",
            node_start,
        )

    def _legacy_reflection(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        update = self._trace_update(state, "reflection")
        max_loop_count = self.dependencies.settings.max_loop_count
        loop_count = min(state.get("loop_count", 0) + 1, max_loop_count)
        deterministic_solved = bool(state.get("response_text")) or state.get("agent_state") in {
            AgentStateStatus.POLICY_BLOCKED.value,
            AgentStateStatus.FALLBACK.value,
            AgentStateStatus.ERROR.value,
        }
        deterministic_should_retry = not deterministic_solved and loop_count < max_loop_count
        if (
            state.get("light_path_reason") == LIGHT_PATH_CLEAR_INFO_REQUEST
            and state.get("search_results")
            and not state.get("response_text")
        ):
            reflection = {"isProblemSolved": False, "shouldRetry": True}
            return self._with_latency(
                state,
                {
                    **update,
                    "loop_count": loop_count,
                    "continue_loop": True,
                    "next_action": NextAction.GENERATE_ANSWER.value,
                    "reflections": [*state.get("reflections", []), reflection],
                },
                "reflectionLlmMs",
                node_start,
            )
        if deterministic_solved:
            reflection = {"isProblemSolved": True, "shouldRetry": False}
            return self._with_latency(
                state,
                {
                    **update,
                    "loop_count": loop_count,
                    "continue_loop": False,
                    "next_action": NextAction.FINAL.value,
                    "reflections": [*state.get("reflections", []), reflection],
                },
                "reflectionLlmMs",
                node_start,
            )

        try:
            llm_start = time.perf_counter()
            reflection_result = self._call_async(
                self._reasoning_client().complete_json,
                self._llm_messages(
                    REFLECTION_PROMPT,
                    state,
                    {
                        "deterministic_is_problem_solved": deterministic_solved,
                        "deterministic_should_retry": deterministic_should_retry,
                        "loop_count": loop_count,
                        "max_loop_count": max_loop_count,
                    },
                    node_name="reflection_legacy",
                ),
                schema_name="reflection",
            )
            solved = self._coerce_bool(
                reflection_result.get("isProblemSolved"),
                deterministic_solved,
            )
            should_retry = self._coerce_bool(
                reflection_result.get("shouldRetry"),
                deterministic_should_retry,
            )
            llm_update = self._llm_count_update(state)
            llm_latency = self._elapsed_ms(llm_start)
        except Exception:
            solved = deterministic_solved
            should_retry = deterministic_should_retry
            llm_update = self._llm_count_update(state)
            llm_latency = self._elapsed_ms(llm_start)

        if loop_count >= max_loop_count:
            should_retry = False

        reflection = {"isProblemSolved": solved, "shouldRetry": should_retry}
        reflections = [*state.get("reflections", []), reflection]

        # TODO: 동일 action/query 반복 방지 로직을 추가한다.
        if solved:
            next_action = NextAction.FINAL.value
            continue_loop = False
        elif should_retry:
            next_action = state.get("next_action", NextAction.REFLECT.value)
            continue_loop = True
        else:
            next_action = NextAction.FALLBACK.value
            continue_loop = False

        return self._with_latency(
            state,
            {
                **update,
                **llm_update,
                "loop_count": loop_count,
                "continue_loop": continue_loop,
                "next_action": next_action,
                "reflections": reflections,
                "latency": {"reflectionLlmMs": llm_latency},
            },
            "reflectionLlmMs",
            node_start,
        )

    def _deterministic_reflection(
        self,
        state: dict[str, Any],
        loop_count: int,
        max_loop_count: int,
    ) -> ReflectionOutput:
        del loop_count
        has_response = bool(state.get("response_text"))
        terminal_state = state.get("agent_state") in {
            AgentStateStatus.POLICY_BLOCKED.value,
            AgentStateStatus.FALLBACK.value,
            AgentStateStatus.ERROR.value,
        }
        if has_response or terminal_state:
            return ReflectionOutput(
                isProblemSolved=True,
                policyRiskFound=state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value,
                contractValid=state.get("error_code") is None or terminal_state,
                shouldRetry=False,
                nextAction=NextAction.FINAL,
                reason="Terminal response is ready.",
            )

        if state.get("intent") == Intent.INFO_REQUEST.value and state.get("search_results"):
            return ReflectionOutput(
                isProblemSolved=False,
                contractValid=True,
                shouldRetry=True,
                nextAction=NextAction.GENERATE_ANSWER,
                reason="Search result exists but final answer is missing.",
            )

        if state.get("required_actions") and not state.get("action_plan"):
            return ReflectionOutput(
                isProblemSolved=False,
                contractValid=False,
                missingInformation=["actionPlan"],
                shouldRetry=max_loop_count > 1,
                nextAction=NextAction.BUILD_PAYLOAD,
                reason="Spring action payload/actionPlan is missing.",
            )

        return ReflectionOutput(
            isProblemSolved=False,
            contractValid=False,
            missingInformation=["responseText"],
            shouldRetry=False,
            nextAction=NextAction.FALLBACK,
            reason="No response or executable plan is ready.",
        )

    @staticmethod
    def _normalize_reflection_output(
        raw_result: dict[str, Any],
        deterministic: ReflectionOutput,
    ) -> ReflectionOutput:
        if not raw_result:
            return deterministic
        data = dict(raw_result)
        data.setdefault("isProblemSolved", deterministic.is_problem_solved)
        data.setdefault("policyRiskFound", deterministic.policy_risk_found)
        data.setdefault("contractValid", deterministic.contract_valid)
        data.setdefault("missingInformation", deterministic.missing_information)
        data.setdefault("shouldRetry", deterministic.should_retry)
        data.setdefault("nextAction", _enum_text(deterministic.next_action))
        data.setdefault("reason", deterministic.reason)
        try:
            return reflection_output_from_raw(data)
        except Exception:
            return deterministic

    def final_answer(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        update = self._trace_update(state, "final_answer")
        if state.get("agent_state") in {
            AgentStateStatus.FALLBACK.value,
            AgentStateStatus.ERROR.value,
        } and state.get("response_text"):
            return self._with_latency(
                state,
                {
                    **update,
                    "response_text": state["response_text"],
                    "response_model_used": None,
                    "response_generation_mode": RESPONSE_MODE_FALLBACK_TEMPLATE,
                    "response_model_elapsed_ms": 0,
                    "response_timeout_fallback_used": False,
                    "latency": {
                        "finalAnswerLlmMs": 0,
                        "responseModelElapsedMs": 0,
                    },
                },
                "finalAnswerLlmMs",
                node_start,
            )
        agent_state = (
            state.get("agent_state")
            if state.get("error_code")
            else AgentStateStatus.SUCCESS.value
        )
        fallback_response_text = build_response_text(state)
        if state.get("intent") == Intent.SMALL_TALK.value:
            return self._small_talk_final_answer(
                state,
                update,
                node_start,
                fallback_response_text,
                agent_state,
            )

        if state.get("intent") == Intent.INFO_REQUEST.value:
            return self._info_request_final_answer(
                state,
                update,
                node_start,
                fallback_response_text,
                agent_state,
            )

        return self._action_response_final_answer(
            state,
            update,
            node_start,
            fallback_response_text,
            agent_state,
        )

    def _action_response_final_answer(
        self,
        state: dict[str, Any],
        update: dict[str, Any],
        node_start: float,
        fallback_response_text: str,
        agent_state: str,
    ) -> dict[str, Any]:
        response_text = fallback_response_text
        final_answer_input = build_final_answer_input(state)
        prompt_payload = {
            **final_answer_input.model_dump(
                mode="json",
                by_alias=True,
                exclude_none=True,
            ),
            "fallbackResponseText": fallback_response_text,
        }
        if not self.dependencies.settings.action_response_polish_enabled:
            response_text = self._limit_sentences(
                self._safe_response_text(response_text, fallback_response_text),
                max_sentences=2,
            )
            return self._with_latency(
                state,
                {
                    **update,
                    "response_text": response_text,
                    "agent_state": agent_state,
                    "response_model_used": None,
                    "response_generation_mode": RESPONSE_MODE_DETERMINISTIC,
                    "response_model_elapsed_ms": 0,
                    "response_timeout_fallback_used": False,
                    "response_fallback_reason": None,
                    "final_answer_input": self._compact_debug_text(prompt_payload),
                    "final_answer_prompt": None,
                    "final_answer_raw_output": None,
                    "post_processed_response_text": response_text,
                    "latency": {
                        "finalAnswerLlmMs": 0,
                        "responseModelElapsedMs": 0,
                    },
                },
                "finalAnswerLlmMs",
                node_start,
            )

        response_client = self._response_client()
        response_model_used = self._client_model_name(response_client)
        response_mode = RESPONSE_MODE_RESPONSE_MODEL
        timeout_fallback_used = False
        fallback_reason: str | None = None
        raw_response_text: str | None = None
        prompt_messages = build_json_messages(
            FINAL_ANSWER_PROMPT,
            prompt_payload,
            node_name="final_answer",
        )

        generated_text, trace_entry, llm_error = self._call_llm_text_with_trace(
            state,
            node_name="final_answer",
            schema_name="final_answer_text",
            client=response_client,
            messages=prompt_messages,
            timeout_seconds=self.dependencies.settings.response_model_timeout_seconds,
        )
        llm_update = self._llm_count_update(state)
        llm_trace_update = self._llm_trace_update(state, trace_entry)
        llm_latency = int(trace_entry.get("elapsedMs", 0) or 0)
        if llm_error is None and generated_text is not None:
            response_text = generated_text
            raw_response_text = response_text
            response_text, fallback_reason = self._post_process_response_model_output(
                response_text,
                fallback_response_text,
                max_sentences=2,
            )
            if fallback_reason:
                response_mode = RESPONSE_MODE_FALLBACK_TEMPLATE
        else:
            response_text = fallback_response_text
            response_mode = RESPONSE_MODE_FALLBACK_TEMPLATE
            timeout_fallback_used = True
            fallback_reason = RESPONSE_FALLBACK_MODEL_ERROR

        latency_update = {
            "finalAnswerLlmMs": llm_latency,
            "responseModelElapsedMs": llm_latency,
        }
        return self._with_latency(
            state,
            {
                **update,
                **llm_update,
                **llm_trace_update,
                "response_text": response_text,
                "agent_state": agent_state,
                "response_model_used": response_model_used,
                "response_generation_mode": response_mode,
                "response_model_elapsed_ms": llm_latency,
                "response_timeout_fallback_used": timeout_fallback_used,
                "response_fallback_reason": fallback_reason,
                "final_answer_input": self._compact_debug_text(prompt_payload),
                "final_answer_prompt": self._compact_debug_text(
                    self._prompt_debug_text(prompt_messages),
                    max_chars=FINAL_ANSWER_PROMPT_PREVIEW_MAX_CHARS,
                ),
                "final_answer_raw_output": self._compact_debug_text(
                    raw_response_text,
                    max_chars=FINAL_ANSWER_OUTPUT_PREVIEW_MAX_CHARS,
                ),
                "post_processed_response_text": response_text,
                "latency": latency_update,
            },
            "finalAnswerLlmMs",
            node_start,
        )

    def _small_talk_final_answer(
        self,
        state: dict[str, Any],
        update: dict[str, Any],
        node_start: float,
        fallback_response_text: str,
        agent_state: str,
    ) -> dict[str, Any]:
        response_text = fallback_response_text
        response_client = self._response_client()
        response_model_used = self._client_model_name(response_client)
        response_mode = RESPONSE_MODE_RESPONSE_MODEL
        timeout_fallback_used = False
        llm_latency = 0
        llm_update: dict[str, int] = {}
        raw_response_text: str | None = None
        final_answer_input = build_final_answer_input(state)
        final_answer_payload = {
            **final_answer_input.model_dump(
                mode="json",
                by_alias=True,
                exclude_none=True,
            ),
            "fallbackResponseText": fallback_response_text,
        }

        prompt_messages = build_json_messages(
            SMALL_TALK_RESPONSE_PROMPT,
            final_answer_payload,
            node_name="small_talk_final_answer",
        )
        generated_text, trace_entry, llm_error = self._call_llm_text_with_trace(
            state,
            node_name="small_talk_final_answer",
            schema_name="small_talk_text",
            client=response_client,
            messages=prompt_messages,
            timeout_seconds=self.dependencies.settings.response_model_timeout_seconds,
        )
        llm_update = self._llm_count_update(state)
        llm_trace_update = self._llm_trace_update(state, trace_entry)
        llm_latency = int(trace_entry.get("elapsedMs", 0) or 0)
        if llm_error is None and generated_text is not None:
            response_text = generated_text
            raw_response_text = generated_text
        else:
            response_text = fallback_response_text
            response_mode = RESPONSE_MODE_FALLBACK_TEMPLATE
            timeout_fallback_used = True

        response_text = self._limit_sentences(
            self._safe_response_text(response_text, fallback_response_text),
            max_sentences=2,
        )
        latency_update = {
            "finalAnswerLlmMs": llm_latency,
            "smallTalkFinalAnswerLlmMs": llm_latency,
            "responseModelElapsedMs": llm_latency,
        }
        return self._with_latency(
            state,
            {
                **update,
                **llm_update,
                **llm_trace_update,
                "response_text": response_text,
                "agent_state": agent_state,
                "response_model_used": response_model_used,
                "response_generation_mode": response_mode,
                "response_model_elapsed_ms": llm_latency,
                "response_timeout_fallback_used": timeout_fallback_used,
                "final_answer_input": self._compact_debug_text(final_answer_payload),
                "final_answer_prompt": self._compact_debug_text(
                    self._prompt_debug_text(prompt_messages),
                    max_chars=FINAL_ANSWER_PROMPT_PREVIEW_MAX_CHARS,
                ),
                "final_answer_raw_output": self._compact_debug_text(
                    raw_response_text,
                    max_chars=FINAL_ANSWER_OUTPUT_PREVIEW_MAX_CHARS,
                ),
                "post_processed_response_text": response_text,
                "latency": latency_update,
            },
            "finalAnswerLlmMs",
            node_start,
        )

    def _info_request_final_answer(
        self,
        state: dict[str, Any],
        update: dict[str, Any],
        node_start: float,
        fallback_response_text: str,
        agent_state: str,
    ) -> dict[str, Any]:
        if self._is_deterministic_current_info_request(state):
            response_text = self._current_info_response_text(state)
            info_prompt_input = self._compact_debug_text(
                build_final_answer_input(
                    {**state, "response_text": response_text}
                ).model_dump(mode="json", by_alias=True, exclude_none=True)
            )
            used_tools_update = (
                self._used_tool_update(state, RuntimeTool.SYSTEM_TIME.value)
                if RuntimeTool.SYSTEM_TIME.value not in state.get("used_tools", [])
                else {}
            )
            return self._with_latency(
                state,
                {
                    **update,
                    **used_tools_update,
                    "response_text": response_text,
                    "agent_state": agent_state,
                    "response_model_used": None,
                    "response_generation_mode": RESPONSE_MODE_DETERMINISTIC,
                    "response_model_elapsed_ms": 0,
                    "response_timeout_fallback_used": False,
                    "final_answer_input": info_prompt_input,
                    "final_answer_prompt": None,
                    "final_answer_raw_output": self._compact_debug_text(
                        response_text,
                        max_chars=FINAL_ANSWER_OUTPUT_PREVIEW_MAX_CHARS,
                    ),
                    "latency": {
                        "finalAnswerLlmMs": 0,
                        "infoFinalAnswerLlmMs": 0,
                        "responseModelElapsedMs": 0,
                    },
                },
                "finalAnswerLlmMs",
                node_start,
            )

        search_decision = (
            state.get("search_decision") if isinstance(state.get("search_decision"), dict) else {}
        )
        if not bool(search_decision.get("should_search", True)):
            return self._small_talk_final_answer(
                state,
                update,
                node_start,
                fallback_response_text,
                agent_state,
            )

        if not self._search_result_has_content(state.get("search_results")):
            fallback_task_type = (
                TaskType.INFO_REQUEST.value
                if state.get("intent") == Intent.INFO_REQUEST.value
                else TaskType.FALLBACK.value
            )
            fallback_intent = (
                Intent.INFO_REQUEST.value
                if state.get("intent") == Intent.INFO_REQUEST.value
                else Intent.UNKNOWN.value
            )
            fallback_state = {
                **state,
                "agent_state": AgentStateStatus.FALLBACK.value,
                "task_type": fallback_task_type,
                "intent": fallback_intent,
                "error_code": state.get("error_code") or "WEB_SEARCH_NO_RESULT",
            }
            response_text = build_response_text(fallback_state)
            return self._with_latency(
                state,
                {
                    **update,
                    **self._fallback_update(
                        state,
                        fallback_state["error_code"],
                        state.get("error_message")
                        or "Search results were unavailable for the information answer.",
                        validation="ERROR",
                    ),
                    "task_type": fallback_task_type,
                    "intent": fallback_intent,
                    "response_text": response_text,
                    "response_model_used": None,
                    "response_generation_mode": RESPONSE_MODE_FALLBACK_TEMPLATE,
                    "response_model_elapsed_ms": 0,
                    "response_timeout_fallback_used": True,
                    "final_answer_input": self._compact_debug_text(
                        build_final_answer_input(
                            {**state, "response_text": fallback_response_text}
                        ).model_dump(mode="json", by_alias=True, exclude_none=True),
                    ),
                    "final_answer_prompt": None,
                    "final_answer_raw_output": self._compact_debug_text(
                        fallback_response_text,
                        max_chars=FINAL_ANSWER_OUTPUT_PREVIEW_MAX_CHARS,
                    ),
                    "latency": {
                        "finalAnswerLlmMs": 0,
                        "infoFinalAnswerLlmMs": 0,
                        "responseModelElapsedMs": 0,
                    },
                },
                "finalAnswerLlmMs",
                node_start,
            )

        search_results = state.get("search_results") if isinstance(state.get("search_results"), dict) else {}
        expected_answer_type = normalize_expected_answer_type(
            self._coerce_optional_string(
                search_results.get("expectedAnswerType")
                or search_results.get("expected_answer_type")
                or (
                    state.get("search_plan", {}).get("expectedAnswerType")
                    if isinstance(state.get("search_plan"), dict)
                    else None
                )
            )
        )
        search_validation = state.get("search_validation") or {}
        direct_answer = self._coerce_optional_string(
            search_results.get("directAnswer")
            or search_results.get("direct_answer")
            or (search_validation.get("direct_answer") if isinstance(search_validation, dict) else None)
        )
        grounded_summary = self._coerce_optional_string(
            search_results.get("groundedSummary")
            or search_results.get("grounded_summary")
            or (search_validation.get("grounded_summary") if isinstance(search_validation, dict) else None)
        )
        deterministic_draft = build_info_answer_draft(
            state.get("search_results"),
            expected_answer_type=expected_answer_type,
        )
        response_text = deterministic_draft or fallback_response_text
        draft_response_text = response_text
        info_client = self._info_answer_client()
        response_model_used = self._client_model_name(info_client)
        response_mode = RESPONSE_MODE_DETERMINISTIC
        timeout_fallback_used = False
        fallback_reason: str | None = None
        info_polish_used = False
        info_polish_discarded = False
        info_polish_discard_reason: str | None = None
        fallback_to_draft_used = False
        llm_latency = 0
        llm_update: dict[str, int] = {}

        rule_fast_answer = (
            isinstance(state.get("search_validation"), dict)
            and state["search_validation"].get("validation_mode") == "rule_fast_path"
        )
        if rule_fast_answer and not self.dependencies.settings.info_answer_polish_enabled:
            should_polish = False
        else:
            should_polish = (
                RuntimeTool.WEB_SEARCH.value in state.get("used_tools", [])
            ) or self.dependencies.settings.info_answer_polish_enabled or (
                deterministic_draft is not None and info_answer_needs_polish(deterministic_draft)
            ) or search_results_need_polish(state.get("search_results"))

        if not should_polish:
            response_text = self._limit_sentences(
                sanitize_info_response_text(
                    response_text,
                    fallback_response_text,
                    query=self._info_request_query_text(state),
                ),
                max_sentences=2,
            )
            draft_valid, draft_discard_reason = validate_info_answer_matches_expected_type(
                response_text,
                expected_answer_type=expected_answer_type,
                direct_answer=direct_answer,
            )
            if not draft_valid:
                response_text = safe_info_answer_fallback(
                    direct_answer=direct_answer,
                    grounded_summary=grounded_summary,
                    draft_text=deterministic_draft,
                    expected_answer_type=expected_answer_type,
                )
            info_prompt_input = self._compact_debug_text(
                {
                    **build_final_answer_input(
                        {**state, "response_text": response_text}
                    ).model_dump(mode="json", by_alias=True, exclude_none=True),
                    "deterministicAnswerDraft": response_text,
                    "fallbackResponseText": response_text,
                    "expectedAnswerType": expected_answer_type,
                    "groundedSummary": grounded_summary,
                    "bestEvidenceText": grounded_summary or deterministic_draft,
                }
            )
            return self._with_latency(
                state,
                {
                    **update,
                    "response_text": response_text,
                    "agent_state": agent_state,
                    "response_model_used": None,
                    "response_generation_mode": RESPONSE_MODE_DETERMINISTIC,
                    "response_model_elapsed_ms": 0,
                    "response_timeout_fallback_used": False,
                    "info_polish_used": False,
                    "info_polish_discarded": False,
                    "info_polish_discard_reason": None if draft_valid else draft_discard_reason,
                    "fallback_to_draft_used": False,
                    "final_answer_input": info_prompt_input,
                    "final_answer_prompt": None,
                    "final_answer_raw_output": self._compact_debug_text(
                        response_text,
                        max_chars=FINAL_ANSWER_OUTPUT_PREVIEW_MAX_CHARS,
                    ),
                    "latency": {
                        "finalAnswerLlmMs": 0,
                        "infoFinalAnswerLlmMs": 0,
                        "responseModelElapsedMs": 0,
                    },
                },
                "finalAnswerLlmMs",
                node_start,
            )

        info_prompt_input = {
            **build_final_answer_input(
                {**state, "response_text": response_text}
            ).model_dump(mode="json", by_alias=True, exclude_none=True),
            "deterministicAnswerDraft": response_text,
            "fallbackResponseText": response_text,
            "expectedAnswerType": expected_answer_type,
            "directAnswer": direct_answer,
            "groundedSummary": grounded_summary,
            "bestEvidenceText": grounded_summary or deterministic_draft,
        }
        prompt_messages = build_json_messages(
            INFO_ANSWER_POLISH_PROMPT,
            info_prompt_input,
            node_name="info_final_answer",
        )
        polished_text, trace_entry, llm_error = self._call_llm_text_with_trace(
            state,
            node_name="info_final_answer",
            schema_name="info_answer_polish",
            client=info_client,
            messages=prompt_messages,
            timeout_seconds=self.dependencies.settings.info_model_timeout_seconds,
        )
        llm_update = self._llm_count_update(state)
        llm_trace_update = self._llm_trace_update(state, trace_entry)
        llm_latency = max(1, int(trace_entry.get("elapsedMs", 0) or 0))
        if llm_error is None and polished_text is not None:
            polished_response_text = sanitize_info_response_text(
                polished_text,
                draft_response_text,
                query=self._info_request_query_text(state),
            )
            polish_valid, polish_discard_reason = validate_polish_preserves_draft_facts(
                draft_response_text,
                polished_response_text,
            )
            if polish_valid:
                polish_valid, polish_discard_reason = validate_info_answer_matches_expected_type(
                    polished_response_text,
                    expected_answer_type=expected_answer_type,
                    direct_answer=direct_answer,
                )
            if polish_valid:
                response_text = polished_response_text
                response_mode = RESPONSE_MODE_RESPONSE_MODEL
                info_polish_used = True
            else:
                response_text = safe_info_answer_fallback(
                    direct_answer=direct_answer,
                    grounded_summary=grounded_summary,
                    draft_text=draft_response_text,
                    expected_answer_type=expected_answer_type,
                )
                response_mode = RESPONSE_MODE_DETERMINISTIC
                info_polish_discarded = True
                info_polish_discard_reason = polish_discard_reason
                fallback_to_draft_used = True
        else:
            timeout_fallback_used = True
            fallback_reason = trace_entry.get("errorMessage")
            fallback_to_draft_used = deterministic_draft is not None

        response_text = self._limit_sentences(
            sanitize_info_response_text(
                response_text,
                fallback_response_text,
                query=self._info_request_query_text(state),
            ),
            max_sentences=2,
        )
        final_valid, final_discard_reason = validate_info_answer_matches_expected_type(
            response_text,
            expected_answer_type=expected_answer_type,
            direct_answer=direct_answer,
        )
        if not final_valid:
            response_text = safe_info_answer_fallback(
                direct_answer=direct_answer,
                grounded_summary=grounded_summary,
                draft_text=draft_response_text,
                expected_answer_type=expected_answer_type,
            )
            info_polish_discarded = True
            info_polish_discard_reason = final_discard_reason
            fallback_to_draft_used = True
        latency_update = {
            "finalAnswerLlmMs": llm_latency,
            "infoFinalAnswerLlmMs": llm_latency,
            "responseModelElapsedMs": llm_latency,
        }
        return self._with_latency(
            state,
            {
                **update,
                **llm_update,
                **llm_trace_update,
                "response_text": response_text,
                "agent_state": agent_state,
                "response_model_used": response_model_used,
                "response_generation_mode": response_mode,
                "response_model_elapsed_ms": llm_latency,
                "response_timeout_fallback_used": timeout_fallback_used,
                "response_fallback_reason": fallback_reason,
                "info_polish_used": info_polish_used,
                "info_polish_discarded": info_polish_discarded,
                "info_polish_discard_reason": info_polish_discard_reason,
                "fallback_to_draft_used": fallback_to_draft_used,
                "final_answer_input": self._compact_debug_text(info_prompt_input),
                "final_answer_prompt": self._compact_debug_text(
                    self._prompt_debug_text(prompt_messages),
                    max_chars=FINAL_ANSWER_PROMPT_PREVIEW_MAX_CHARS,
                ),
                "final_answer_raw_output": self._compact_debug_text(
                    polished_text if polished_text is not None else response_text,
                    max_chars=FINAL_ANSWER_OUTPUT_PREVIEW_MAX_CHARS,
                ),
                "latency": latency_update,
            },
            "finalAnswerLlmMs",
            node_start,
        )

    def fallback(self, state: dict[str, Any]) -> dict[str, Any]:
        update = self._trace_update(state, "fallback")
        agent_state = state.get("agent_state")
        if agent_state != AgentStateStatus.POLICY_BLOCKED.value:
            agent_state = AgentStateStatus.FALLBACK.value

        fallback_state = {
            **state,
            "agent_state": agent_state,
            "task_type": TaskType.FALLBACK.value,
            "intent": Intent.UNKNOWN.value,
            "action_plan": [],
            "robot_task_payload": None,
            "request_record_payload": None,
            "staff_payload": None,
            "nurse_call_payload": None,
            "system_control_payload": None,
        }
        return {
            **update,
            "agent_state": agent_state,
            "task_type": TaskType.FALLBACK.value,
            "intent": Intent.UNKNOWN.value,
            "action_plan": [],
            "robot_task_payload": None,
            "request_record_payload": None,
            "staff_payload": None,
            "nurse_call_payload": None,
            "system_control_payload": None,
            "response_text": build_response_text(fallback_state),
        }

    def finalization(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        update = self._trace_update(state, "finalization")
        final_state = {**state, **update}
        if not final_state.get("response_text"):
            final_state["response_text"] = build_response_text(final_state)
        final_state["response_text"] = safe_response_text(
            final_state["response_text"],
            build_response_text(final_state),
        )
        if not final_state.get("response_generation_mode"):
            final_state["response_generation_mode"] = (
                RESPONSE_MODE_FALLBACK_TEMPLATE
                if final_state.get("agent_state") in {
                    AgentStateStatus.FALLBACK.value,
                    AgentStateStatus.ERROR.value,
                }
                else RESPONSE_MODE_DETERMINISTIC
            )
        final_state["response_model_elapsed_ms"] = int(
            final_state.get("response_model_elapsed_ms", 0) or 0
        )
        final_state["response_timeout_fallback_used"] = bool(
            final_state.get("response_timeout_fallback_used", False)
        )
        elapsed_ms = int((time.perf_counter() - state.get("_started_monotonic", 0)) * 1000)
        latency = self._complete_latency(
            {
                **state.get("latency", {}),
                **final_state.get("latency", {}),
                "finalizationMs": self._elapsed_ms(node_start),
                "totalElapsedMs": elapsed_ms,
            }
        )
        loop = getattr(self._thread_local, "event_loop", None)
        if loop is not None:
            self._close_thread_loop(loop)
        return {
            **update,
            "response_text": final_state["response_text"],
            "elapsed_ms": elapsed_ms,
            "latency": latency,
            "final_reason": self._final_reason(final_state),
            "response_model_used": final_state.get("response_model_used"),
            "response_generation_mode": final_state.get("response_generation_mode"),
            "response_model_elapsed_ms": final_state.get("response_model_elapsed_ms"),
            "response_timeout_fallback_used": final_state.get("response_timeout_fallback_used"),
            "response_fallback_reason": final_state.get("response_fallback_reason"),
            "continue_loop": False,
            "loop_count": min(
                state.get("loop_count", 0),
                self.dependencies.settings.max_loop_count,
            ),
        }

    @staticmethod
    def _context_data(result: dict[str, Any]) -> dict[str, Any]:
        data = result.get("data")
        return data if isinstance(data, dict) else result

    @staticmethod
    def _recent_context_from_tool(result: dict[str, Any]) -> list[dict[str, Any]]:
        if not result.get("success"):
            return []
        data = GraphNodes._context_data(result)
        if isinstance(data.get("recentContext"), list):
            return data["recentContext"]

        history = data.get("conversationHistory")
        if not isinstance(history, list):
            return []
        normalized: list[dict[str, Any]] = []
        for item in history:
            if not isinstance(item, dict):
                continue
            speaker = str(item.get("speaker", "")).upper()
            normalized.append(
                {
                    "role": "assistant" if speaker == "AI" else "user",
                    "text": item.get("text", ""),
                    "timestamp": item.get("createdAt"),
                }
            )
        return normalized

    @staticmethod
    def _merge_recent_context(
        existing: Any,
        fetched: list[dict[str, Any]],
        *,
        limit: int,
    ) -> list[dict[str, Any]]:
        merged: list[dict[str, Any]] = []
        seen: set[tuple[str, str, str]] = set()
        for item in [*(existing if isinstance(existing, list) else []), *fetched]:
            if not isinstance(item, dict):
                continue
            role = str(item.get("role") or "").lower()
            text = str(item.get("text") or "").strip()
            timestamp = str(item.get("timestamp") or item.get("createdAt") or "")
            if not text:
                continue
            if role not in {"user", "assistant"}:
                speaker = str(item.get("speaker") or "").upper()
                role = "assistant" if speaker == "AI" else "user"
            key = (role, text, timestamp)
            if key in seen:
                continue
            seen.add(key)
            merged.append({"role": role, "text": text, "timestamp": timestamp or None})
        return merged[-max(0, limit) :]

    @staticmethod
    def _policy_objects(policy_response: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
        data = get_policy_data(policy_response)
        allowed = policy_response.get("allowedObjects") or data.get("allowedObjects") or []
        dangerous = policy_response.get("dangerousObjects") or data.get("dangerousObjects") or []
        matched_object = data.get("matchedObject")
        if isinstance(matched_object, dict):
            policy = matched_object.get("policy")
            if policy == "ALLOWED" and not allowed:
                allowed = [matched_object]
            if policy in {"BLOCKED", "RESTRICTED", "DANGEROUS"} and not dangerous:
                dangerous = [matched_object]
        return {
            "allowed": allowed if isinstance(allowed, list) else [],
            "dangerous": dangerous if isinstance(dangerous, list) else [],
        }

    def _llm_messages(
        self,
        prompt: str,
        state: dict[str, Any],
        extra: dict[str, Any] | None = None,
        node_name: str | None = None,
    ) -> list[dict[str, str]]:
        """Deprecated compatibility wrapper; prefer node input builders."""
        payload = {
            "utterance": state.get("utterance"),
            "normalized_text": state.get("normalized_text"),
            "context_summary": state.get("context_summary"),
            "problem_definition": state.get("problem_definition"),
            "task_type": state.get("task_type"),
            "intent": state.get("intent"),
            "intent_confidence": state.get("intent_confidence"),
            "entities": state.get("entities", {}),
            "plan": state.get("plan", []),
            "next_action": state.get("next_action"),
            "agent_state": state.get("agent_state"),
            "search_summary": state.get("search_summary"),
            "action_plan_summary": state.get("action_plan_summary"),
            "error_code": state.get("error_code"),
            "error_message": state.get("error_message"),
        }
        if extra:
            payload.update(extra)
        return build_json_messages(prompt, payload, node_name=node_name)

    def _call_async(
        self,
        method: Callable[..., Awaitable[T]],
        *args: Any,
        **kwargs: Any,
    ) -> T:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            try:
                loop = self._get_or_create_event_loop()
            except (OSError, AttributeError):
                coroutine = method(*args, **kwargs)
                return self._run_coroutine_without_loop(coroutine)
            return loop.run_until_complete(method(*args, **kwargs))
        raise RuntimeError(
            "Synchronous graph.invoke cannot call async clients inside an event loop."
        )

    def _call_llm_json_with_trace(
        self,
        state: dict[str, Any],
        *,
        node_name: str,
        schema_name: str,
        client: Any,
        messages: list[dict[str, str]],
        timeout_seconds: float | None = None,
    ) -> tuple[dict[str, Any] | None, dict[str, Any], Exception | None]:
        started_at = time.perf_counter()
        try:
            if timeout_seconds is None:
                result = self._call_async(
                    client.complete_json,
                    messages,
                    schema_name=schema_name,
                )
            else:
                result = self._call_async_with_timeout(
                    client.complete_json,
                    timeout_seconds,
                    messages,
                    schema_name=schema_name,
                )
            trace = self._llm_trace_entry(
                state,
                node_name=node_name,
                schema_name=schema_name,
                client=client,
                started_at=started_at,
                success=True,
                messages=messages,
                output=result,
            )
            log_llm_call(
                node_name=node_name,
                schema_name=schema_name,
                state=state,
                messages=messages,
                trace=trace,
            )
            return result, trace, None
        except Exception as exc:
            trace = self._llm_trace_entry(
                state,
                node_name=node_name,
                schema_name=schema_name,
                client=client,
                started_at=started_at,
                success=False,
                messages=messages,
                error=exc,
            )
            log_llm_call(
                node_name=node_name,
                schema_name=schema_name,
                state=state,
                messages=messages,
                trace=trace,
            )
            return None, trace, exc

    def _call_llm_text_with_trace(
        self,
        state: dict[str, Any],
        *,
        node_name: str,
        schema_name: str,
        client: Any,
        messages: list[dict[str, str]],
        timeout_seconds: float | None = None,
    ) -> tuple[str | None, dict[str, Any], Exception | None]:
        started_at = time.perf_counter()
        try:
            if timeout_seconds is None:
                result = self._call_async(client.complete_text, messages)
            else:
                result = self._call_async_with_timeout(
                    client.complete_text,
                    timeout_seconds,
                    messages,
                )
            trace = self._llm_trace_entry(
                state,
                node_name=node_name,
                schema_name=schema_name,
                client=client,
                started_at=started_at,
                success=True,
                messages=messages,
                output=result,
            )
            log_llm_call(
                node_name=node_name,
                schema_name=schema_name,
                state=state,
                messages=messages,
                trace=trace,
            )
            return result, trace, None
        except Exception as exc:
            trace = self._llm_trace_entry(
                state,
                node_name=node_name,
                schema_name=schema_name,
                client=client,
                started_at=started_at,
                success=False,
                messages=messages,
                error=exc,
            )
            log_llm_call(
                node_name=node_name,
                schema_name=schema_name,
                state=state,
                messages=messages,
                trace=trace,
            )
            return None, trace, exc

    def _call_analyze_with_trace(
        self,
        state: dict[str, Any],
        *,
        node_name: str,
        schema_name: str,
        client: Any,
    ) -> tuple[dict[str, Any] | None, dict[str, Any], Exception | None]:
        started_at = time.perf_counter()
        try:
            result = self._call_async(client.analyze, state)
            trace = self._llm_trace_entry(
                state,
                node_name=node_name,
                schema_name=schema_name,
                client=client,
                started_at=started_at,
                success=True,
                messages=[],
                output=result,
            )
            return result, trace, None
        except Exception as exc:
            trace = self._llm_trace_entry(
                state,
                node_name=node_name,
                schema_name=schema_name,
                client=client,
                started_at=started_at,
                success=False,
                messages=[],
                error=exc,
            )
            return None, trace, exc

    def _call_async_with_timeout(
        self,
        method: Callable[..., Awaitable[T]],
        timeout_seconds: float,
        *args: Any,
        **kwargs: Any,
    ) -> T:
        async def _runner() -> T:
            return await asyncio.wait_for(method(*args, **kwargs), timeout=timeout_seconds)

        try:
            asyncio.get_running_loop()
        except RuntimeError:
            try:
                loop = self._get_or_create_event_loop()
            except (OSError, AttributeError):
                return self._run_coroutine_without_loop(method(*args, **kwargs))
            return loop.run_until_complete(_runner())
        raise RuntimeError(
            "Synchronous graph.invoke cannot call async clients inside an event loop."
        )

    def _timeout_budget_snapshot(self, state: dict[str, Any]) -> dict[str, Any]:
        agent_total_timeout_seconds = self.dependencies.settings.agent_total_timeout_seconds
        web_search_timeout_seconds = self.dependencies.settings.web_search_timeout_seconds
        validation_timeout_seconds = self.dependencies.settings.validation_timeout_seconds
        started_at = state.get("_started_monotonic")
        agent_elapsed_ms = (
            int((time.perf_counter() - started_at) * 1000)
            if isinstance(started_at, (int, float))
            else None
        )
        agent_total_timeout_ms = (
            int(agent_total_timeout_seconds * 1000)
            if agent_total_timeout_seconds and agent_total_timeout_seconds > 0
            else None
        )
        agent_remaining_ms = (
            max(0, agent_total_timeout_ms - agent_elapsed_ms)
            if agent_total_timeout_ms is not None and agent_elapsed_ms is not None
            else None
        )
        return {
            "agent_total_timeout_seconds": agent_total_timeout_seconds,
            "web_search_timeout_seconds": web_search_timeout_seconds,
            "validation_timeout_seconds": validation_timeout_seconds,
            "agent_elapsed_ms": agent_elapsed_ms,
            "agent_remaining_ms": agent_remaining_ms,
        }

    def _get_or_create_event_loop(self) -> asyncio.AbstractEventLoop:
        loop = getattr(self._thread_local, "event_loop", None)
        if loop is None or loop.is_closed():
            loop = asyncio.new_event_loop()
            self._thread_local.event_loop = loop
        return loop

    def _close_thread_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        try:
            if not loop.is_closed():
                loop.close()
        finally:
            self._thread_local.event_loop = None

    @staticmethod
    def _run_coroutine_without_loop(coroutine: Awaitable[T]) -> T:
        sender = getattr(coroutine, "send", None)
        closer = getattr(coroutine, "close", None)
        if sender is None:
            raise RuntimeError("Async call requires an event loop.")

        completed = False
        try:
            sender(None)
        except StopIteration as exc:
            completed = True
            return exc.value
        finally:
            if not completed and closer is not None:
                closer()
        raise RuntimeError("Async call requires an event loop.")

    @staticmethod
    def _coerce_string_list(value: Any, default: list[str]) -> list[str]:
        if not isinstance(value, list):
            return default
        result = [str(item).strip() for item in value if str(item).strip()]
        return result or default

    @staticmethod
    def _coerce_next_action(
        value: Any,
        allowed_next_actions: list[str],
        default_next_action: str,
    ) -> str:
        if not isinstance(value, str):
            return default_next_action
        try:
            candidate = NextAction(value).value
        except ValueError:
            return default_next_action
        if candidate not in allowed_next_actions:
            return default_next_action
        return candidate

    @staticmethod
    def _coerce_bool(value: Any, default: bool) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            lowered = value.strip().lower()
            if lowered in {"true", "1", "yes", "y"}:
                return True
            if lowered in {"false", "0", "no", "n"}:
                return False
        return default

    @staticmethod
    def _coerce_float(value: Any, *, default: float) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _coerce_int(value: Any) -> int | None:
        if value in (None, ""):
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _coerce_optional_string(value: Any) -> str | None:
        if not isinstance(value, str):
            return None
        stripped = value.strip()
        if not stripped or stripped.lower() == "null":
            return None
        return stripped

    @staticmethod
    def _safe_response_text(response_text: Any, fallback_response_text: str) -> str:
        return safe_response_text(response_text, fallback_response_text)

    @staticmethod
    def _is_deterministic_current_info_request(state: dict[str, Any]) -> bool:
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        info_kind = str(entities.get("info_kind") or entities.get("infoKind") or "")
        if info_kind in {"CURRENT_TIME", "CURRENT_DATE"}:
            return True
        text = str(state.get("normalized_text") or state.get("utterance") or "")
        return is_current_time_request(text) or is_current_date_request(text)

    @staticmethod
    def _current_info_response_text(state: dict[str, Any]) -> str:
        now = GraphNodes._requested_datetime(state)
        text = str(state.get("normalized_text") or state.get("utterance") or "")
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        info_kind = str(entities.get("info_kind") or entities.get("infoKind") or "")
        if info_kind == "CURRENT_DATE" or is_current_date_request(text):
            return f"오늘은 {now.year}년 {now.month}월 {now.day}일이에요."
        return f"지금은 {now.hour}시 {now.minute:02d}분이에요."

    @staticmethod
    def _requested_datetime(state: dict[str, Any]) -> datetime:
        metadata = state.get("metadata") if isinstance(state.get("metadata"), dict) else {}
        raw_value = metadata.get("requestedAt") or metadata.get("timestamp")
        if isinstance(raw_value, str) and raw_value.strip():
            try:
                return datetime.fromisoformat(raw_value.strip().replace("Z", "+00:00")).astimezone(
                    KST_TIMEZONE
                )
            except ValueError:
                pass
        return datetime.now(KST_TIMEZONE)

    def _post_process_response_model_output(
        self,
        response_text: Any,
        fallback_response_text: str,
        *,
        max_sentences: int,
    ) -> tuple[str, str | None]:
        if not isinstance(response_text, str):
            return fallback_response_text, RESPONSE_FALLBACK_EMPTY

        cleaned = unwrap_response_text(response_text).strip()
        if not cleaned:
            return fallback_response_text, RESPONSE_FALLBACK_EMPTY

        if any(claim in cleaned for claim in BANNED_COMPLETION_CLAIMS):
            return fallback_response_text, RESPONSE_FALLBACK_BANNED_PHRASE

        return self._limit_sentences(cleaned, max_sentences=max_sentences), None

    @staticmethod
    def _prompt_debug_text(messages: list[dict[str, str]]) -> str:
        return "\n\n".join(
            f"{message.get('role', 'unknown')}:\n{message.get('content', '')}"
            for message in messages
        )

    def _compact_debug_text(
        self,
        value: Any,
        *,
        max_chars: int = FINAL_ANSWER_INPUT_PREVIEW_MAX_CHARS,
    ) -> str | None:
        if value is None:
            return None
        if isinstance(value, str):
            return truncate_text(value, max_chars=max_chars)
        try:
            serialized = json.dumps(value, ensure_ascii=False, default=str)
        except TypeError:
            serialized = str(value)
        return truncate_text(serialized, max_chars=max_chars)

    @staticmethod
    def _client_model_name(client: Any) -> str | None:
        model = getattr(client, "model", None)
        if isinstance(model, str) and model.strip():
            return model.strip()
        provider = getattr(client, "provider", None)
        if isinstance(provider, str) and provider.strip():
            return provider.strip()
        if client.__class__.__name__ == "MockLLMClient":
            return "mock"
        return None

    @staticmethod
    def _limit_sentences(text: str, *, max_sentences: int) -> str:
        stripped = " ".join(text.split())
        if max_sentences <= 0 or not stripped:
            return stripped
        decimal_safe_pieces: list[str] = []
        start = 0
        for index, char in enumerate(stripped):
            if char not in ".!?":
                continue
            if (
                char == "."
                and index > 0
                and index + 1 < len(stripped)
                and stripped[index - 1].isdigit()
                and stripped[index + 1].isdigit()
            ):
                continue
            decimal_safe_pieces.append(stripped[start : index + 1])
            start = index + 1
        if start < len(stripped):
            decimal_safe_pieces.append(stripped[start:])
        decimal_safe_sentences = [
            piece.strip() for piece in decimal_safe_pieces if piece.strip()
        ]
        if decimal_safe_sentences:
            return " ".join(decimal_safe_sentences[:max_sentences]).strip()
        pieces = re.findall(r"[^.!?\n。！？]+[.!?。！？]?", stripped)
        sentences = [piece.strip() for piece in pieces if piece.strip()]
        if not sentences:
            return stripped
        return " ".join(sentences[:max_sentences]).strip()

    @staticmethod
    def _search_result_has_content(search_results: Any) -> bool:
        if not isinstance(search_results, dict) or not search_results.get("success"):
            return False
        answer = search_results.get("answer")
        if isinstance(answer, str) and answer.strip():
            return True
        results = search_results.get("results")
        if not isinstance(results, list):
            return False
        return any(
            isinstance(item, dict) and str(item.get("snippet", "")).strip()
            for item in results
        )

    @staticmethod
    def _deterministic_reference_target(state: dict[str, Any]) -> str | None:
        alias_map = GraphNodes._allowed_object_alias_map(state)
        if not alias_map:
            return None

        recent_context = state.get("recent_context", [])
        if not isinstance(recent_context, list):
            return None

        for item in reversed(recent_context):
            if not isinstance(item, dict):
                continue
            role = str(item.get("role", "")).lower()
            if role not in {"user", "assistant"}:
                continue
            text = str(item.get("text", ""))
            for alias in sorted(alias_map, key=len, reverse=True):
                if alias and alias in text:
                    return alias_map[alias]
        return None

    @staticmethod
    def _explicit_target_from_reference_text(text: str) -> str | None:
        if "말고" not in text:
            return None
        target_text = text.split("말고", 1)[1]
        target_object = extract_target_object(target_text)
        return target_object or None

    @staticmethod
    def _has_active_robot_mission(state: dict[str, Any]) -> bool:
        active_mission = state.get("active_mission")
        return bool(isinstance(active_mission, dict) and active_mission.get("hasActiveMission"))

    @staticmethod
    def _allowed_object_alias_map(state: dict[str, Any]) -> dict[str, str]:
        alias_map = robot_object_alias_map(use_display_name=True)
        allowed_objects = state.get("allowed_objects", [])
        if not isinstance(allowed_objects, list):
            return alias_map
        for item in allowed_objects:
            if not isinstance(item, dict):
                continue
            display_name = str(item.get("displayName") or item.get("display_name") or "").strip()
            if not display_name:
                continue
            alias_map[display_name] = display_name
            aliases = item.get("aliases", [])
            if isinstance(aliases, list):
                for alias in aliases:
                    alias_text = str(alias).strip()
                    if alias_text:
                        alias_map[alias_text] = display_name
        return alias_map

    @staticmethod
    def _should_fetch_context(text: str) -> bool:
        if not GraphNodes._route_override_enabled():
            if needs_recent_context(text):
                return True
            if is_small_talk_text(text):
                return True
            if is_info_request_text(text):
                return False
            return True
        if needs_recent_context(text):
            decision = route_override_for_text(text, {})
            if decision is not None and decision.intent in {
                Intent.SAVE_STAFF_MESSAGE.value,
                Intent.CALL_NURSE.value,
                Intent.EMERGENCY_STOP.value,
            }:
                return False
            return True
        if is_small_talk_text(text):
            return True
        if is_info_request_text(text):
            return False
        if route_override_for_text(text, {}) is not None:
            return False
        return True

    @staticmethod
    def _route_confidence(intent: str, entities: dict[str, Any]) -> float:
        if intent == Intent.EMERGENCY_STOP.value:
            return 0.98
        if intent == Intent.CALL_NURSE.value:
            reason = str(entities.get("call_reason", ""))
            return 0.93 if "호출벨" in reason else 0.95
        if intent == Intent.SAVE_STAFF_MESSAGE.value:
            return 0.92
        if intent == Intent.DELIVER_OBJECT.value:
            return 0.95
        if intent == Intent.INFO_REQUEST.value:
            return 0.9
        if intent == Intent.SMALL_TALK.value:
            return 0.9
        return 0.3

    @staticmethod
    def _route_guard_update(state: dict[str, Any], analysis: dict[str, Any]) -> dict[str, Any]:
        if not GraphNodes._route_override_enabled():
            return analysis
        normalized_text = state.get("normalized_text", state.get("utterance", ""))
        decision = route_override_for_text(
            normalized_text,
            analysis.get("entities") if isinstance(analysis.get("entities"), dict) else {},
        )
        if GraphNodes._should_defer_for_context_reference(
            normalized_text,
            analysis.get("entities") if isinstance(analysis.get("entities"), dict) else {},
            decision,
        ):
            return analysis
        if decision is None:
            return analysis

        confidence = analysis.get("intent_confidence", 0.0)
        try:
            confidence = max(
                float(confidence),
                GraphNodes._route_confidence(decision.intent, decision.entities),
            )
        except (TypeError, ValueError):
            confidence = GraphNodes._route_confidence(decision.intent, decision.entities)
        return {
            **analysis,
            "problem_type": decision.task_type,
            "problem_definition": decision.problem_definition,
            "task_type": decision.task_type,
            "intent": decision.intent,
            "intent_confidence": confidence,
            "entities": decision.entities,
            "required_outcome": decision.required_outcome,
            "route_override_applied": True,
            "route_override_reason": decision.reason,
        }

    def _force_object_policy_before_action(self, state: dict[str, Any]) -> dict[str, Any] | None:
        text = state.get("normalized_text", state.get("utterance", ""))
        if not is_object_delivery_text(text):
            return None

        target_object = state.get("entities", {}).get("target_object") or extract_target_object(
            text
        )
        if not target_object:
            return self._fallback_update(
                state,
                "TARGET_OBJECT_MISSING",
                "전달할 물품을 확인할 수 없습니다.",
                validation="ERROR",
            )

        confidence_floor = (
            0.85
            if state.get("light_path_reason") == LIGHT_PATH_CONTEXT_REFERENCE_DELIVERY
            else 0.95
        )
        delivery_state = {
            **state,
            "task_type": TaskType.ROBOT_ACTION.value,
            "intent": Intent.DELIVER_OBJECT.value,
            "intent_confidence": max(
                float(state.get("intent_confidence", 0.0) or 0.0),
                confidence_floor,
            ),
            "entities": {**state.get("entities", {}), "target_object": target_object},
        }
        if delivery_state.get("target_object_validation") == "ALLOWED":
            return {
                "task_type": delivery_state["task_type"],
                "intent": delivery_state["intent"],
                "intent_confidence": delivery_state["intent_confidence"],
                "entities": delivery_state["entities"],
            }
        policy_update = self._object_policy_update(delivery_state, {})
        if policy_update.get("agent_state") in {
            AgentStateStatus.FALLBACK.value,
            AgentStateStatus.POLICY_BLOCKED.value,
        }:
            return policy_update
        return {
            **policy_update,
            "task_type": delivery_state["task_type"],
            "intent": delivery_state["intent"],
            "intent_confidence": delivery_state["intent_confidence"],
        }

    @staticmethod
    def _ignore_llm_error(exc: Exception) -> None:
        del exc

    @staticmethod
    def _trace_update(state: dict[str, Any], node_name: str) -> dict[str, Any]:
        return {"loop_trace": [*state.get("loop_trace", []), node_name]}

    @staticmethod
    def _used_tool_update(state: dict[str, Any], tool_name: str) -> dict[str, Any]:
        used_tools = GraphNodes._append_unique(state.get("used_tools", []), tool_name)
        tool_plan = GraphNodes._append_unique(state.get("tool_plan", []), tool_name)
        return {
            "used_tools": used_tools,
            "tool_plan": tool_plan,
            "runtime_tool_call_count": state.get("runtime_tool_call_count", 0) + 1,
        }

    @staticmethod
    def _llm_count_update(state: dict[str, Any], count: int = 1) -> dict[str, int]:
        return {"llm_call_count": state.get("llm_call_count", 0) + count}

    @staticmethod
    def _llm_trace_update(
        state: dict[str, Any],
        entry: dict[str, Any],
    ) -> dict[str, list[dict[str, Any]]]:
        return {"llm_trace": [*state.get("llm_trace", []), entry]}

    def _llm_trace_entry(
        self,
        state: dict[str, Any],
        *,
        node_name: str,
        schema_name: str,
        client: Any,
        started_at: float,
        success: bool,
        messages: list[dict[str, str]],
        output: Any | None = None,
        error: Exception | None = None,
    ) -> dict[str, Any]:
        input_chars = sum(len(str(message.get("content", ""))) for message in messages)
        output_chars = len(str(output)) if output is not None else 0
        entry: dict[str, Any] = {
            "node": node_name,
            "schemaName": schema_name,
            "modelRole": self._model_role_for_node(node_name),
            "model": self._client_model_name(client),
            "provider": getattr(client, "provider", None),
            "elapsedMs": self._elapsed_ms(started_at),
            "success": success,
            "inputChars": input_chars,
            "outputChars": output_chars,
            "loopCount": state.get("loop_count", 0),
        }
        if error is not None:
            entry["errorType"] = type(error).__name__
            entry["errorMessage"] = str(error)
        return entry

    @staticmethod
    def _model_role_for_node(node_name: str) -> str:
        if node_name in {"final_answer", "small_talk_final_answer"}:
            return "response"
        if node_name == "info_final_answer":
            return "info"
        if node_name == "reference_resolution":
            return "reference"
        return "reasoning"

    @staticmethod
    def _with_latency(
        state: dict[str, Any],
        update: dict[str, Any],
        key: str,
        started_at: float,
    ) -> dict[str, Any]:
        latency = {**state.get("latency", {}), **update.get("latency", {})}
        latency[key] = GraphNodes._elapsed_ms(started_at)
        return {**update, "latency": latency}

    @staticmethod
    def _complete_latency(latency: dict[str, Any]) -> dict[str, Any]:
        return {key: int(latency.get(key, 0) or 0) for key in LATENCY_KEYS}

    @staticmethod
    def _elapsed_ms(started_at: float) -> int:
        return int((time.perf_counter() - started_at) * 1000)

    @staticmethod
    def _tool_result_update(
        state: dict[str, Any],
        tool_name: str,
        result: dict[str, Any],
    ) -> dict[str, Any]:
        return {**state.get("tool_results", {}), tool_name: result}

    @staticmethod
    def _fallback_update(
        state: dict[str, Any],
        code: str,
        message: str,
        *,
        validation: str | None = None,
    ) -> dict[str, Any]:
        update = {
            "agent_state": AgentStateStatus.FALLBACK.value,
            "error_code": code,
            "error_message": message,
            "action_plan": [],
        }
        if validation:
            update["target_object_validation"] = validation
        return update

    @staticmethod
    def _fallback_final_update(state: dict[str, Any]) -> dict[str, Any]:
        fallback_state = {
            **state,
            "agent_state": AgentStateStatus.FALLBACK.value,
            "task_type": TaskType.FALLBACK.value,
            "intent": Intent.UNKNOWN.value,
            "action_plan": [],
            "robot_task_payload": None,
            "request_record_payload": None,
            "staff_payload": None,
            "nurse_call_payload": None,
            "system_control_payload": None,
        }
        return {
            "agent_state": AgentStateStatus.FALLBACK.value,
            "task_type": TaskType.FALLBACK.value,
            "intent": Intent.UNKNOWN.value,
            "action_plan": [],
            "robot_task_payload": None,
            "request_record_payload": None,
            "staff_payload": None,
            "nurse_call_payload": None,
            "system_control_payload": None,
            "response_text": build_response_text(fallback_state),
            "error_code": state.get("error_code"),
            "error_message": state.get("error_message"),
            "target_object_validation": state.get("target_object_validation"),
        }

    @staticmethod
    def _policy_block_update(state: dict[str, Any], code: str) -> dict[str, Any]:
        return {
            "agent_state": AgentStateStatus.POLICY_BLOCKED.value,
            "task_type": TaskType.FALLBACK.value,
            "intent": Intent.UNKNOWN.value,
            "action_plan": [],
            "error_code": code,
            "error_message": "정책상 Agent가 직접 수행할 수 없는 요청입니다.",
            "robot_task_payload": None,
            "request_record_payload": None,
            "staff_payload": None,
            "nurse_call_payload": None,
            "system_control_payload": None,
            "response_text": build_response_text(
                {**state, "agent_state": AgentStateStatus.POLICY_BLOCKED.value}
            ),
        }

    @staticmethod
    def _final_reason(state: dict[str, Any]) -> str:
        error_code = state.get("error_code")
        if error_code in {
            FinalReason.LOW_INTENT_CONFIDENCE.value,
            FinalReason.UNKNOWN_INTENT.value,
            FinalReason.PAYLOAD_BUILD_FAILED.value,
            FinalReason.OBJECT_NOT_REGISTERED.value,
            FinalReason.OBJECT_POLICY_BLOCKED.value,
            FinalReason.OBJECT_POLICY_LOOKUP_FAILED.value,
            FinalReason.OBJECT_POLICY_INVALID_RESPONSE.value,
            FinalReason.TOOL_TIMEOUT.value,
            FinalReason.TOOL_UNAVAILABLE.value,
        }:
            return error_code
        if state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value:
            return FinalReason.POLICY_BLOCKED.value
        if state.get("agent_state") == AgentStateStatus.FALLBACK.value:
            return FinalReason.FALLBACK.value
        if state.get("agent_state") == AgentStateStatus.ERROR.value:
            return FinalReason.ERROR.value
        if state.get("agent_state") == AgentStateStatus.PARTIAL_SUCCESS.value:
            return FinalReason.PARTIAL_SUCCESS.value
        return FinalReason.SUCCESS.value

    @staticmethod
    def _append_unique(values: list[str], value: str) -> list[str]:
        if value in values:
            return values
        return [*values, value]
