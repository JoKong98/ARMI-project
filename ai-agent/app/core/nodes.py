from __future__ import annotations

import asyncio
import json
import re
import threading
import time
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from app.builders.action_plan_builder import build_action_plan
from app.builders.fast_path_builder import (
    build_emergency_stop_response,
    build_nurse_call_response,
    build_object_not_registered_response,
    build_policy_blocked_response,
    build_robot_delivery_response,
    build_staff_message_response,
)
from app.builders.payload_builder import build_payloads
from app.builders.response_builder import (
    build_info_answer_draft,
    build_response_text,
    safe_response_text,
)
from app.clients.llm_client import LLMJsonParseError
from app.config import AgentDependencies
from app.prompts.action_selection import ACTION_SELECTION_PROMPT
from app.prompts.payload_builder import PAYLOAD_BUILDER_PROMPT
from app.prompts.planning import PLANNING_PROMPT
from app.prompts.reference_resolution import REFERENCE_RESOLUTION_PROMPT
from app.prompts.reflection import REFLECTION_PROMPT
from app.prompts.response_generation import (
    INFO_ANSWER_POLISH_PROMPT,
    SMALL_TALK_RESPONSE_PROMPT,
)
from app.schemas.enums import (
    AgentStateStatus,
    FinalReason,
    Intent,
    NextAction,
    RuntimeTool,
    TaskType,
)
from app.validators.action_validator import validate_action_plan
from app.validators.object_policy_validator import get_policy_data, validate_object_policy_response
from app.validators.policy_guard import extract_direct_dangerous_object, is_direct_medical_request
from app.validators.route_guard import (
    extract_target_object,
    has_context_reference,
    is_context_reference_delivery_text,
    is_info_request_text,
    is_object_delivery_text,
    is_small_talk_text,
    needs_recent_context,
    route_override_for_text,
)
from app.validators.schema_validator import validate_payload_schema

T = TypeVar("T")
LATENCY_KEYS = (
    "totalElapsedMs",
    "stateInitMs",
    "fastPathMs",
    "contextFetchMs",
    "objectPolicyMs",
    "problemDefinitionLlmMs",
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
LIGHT_PATH_CLEAR_INFO_REQUEST = "CLEAR_INFO_REQUEST"
LIGHT_PATH_CLEAR_SMALL_TALK = "CLEAR_SMALL_TALK"
LIGHT_PATH_CONTEXT_REFERENCE_DELIVERY = "CONTEXT_REFERENCE_DELIVERY"
RESPONSE_MODE_DETERMINISTIC = "DETERMINISTIC"
RESPONSE_MODE_RESPONSE_MODEL = "RESPONSE_MODEL"
RESPONSE_MODE_FALLBACK_TEMPLATE = "FALLBACK_TEMPLATE"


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
        update = {
            **self._trace_update(state, "state_init"),
            "normalized_text": normalized_text,
            "context_required": self._should_fetch_context(normalized_text),
        }
        fast_start = time.perf_counter()
        fast_update = self._fast_path_update({**state, **update})
        fast_path_ms = self._elapsed_ms(fast_start)
        if fast_update:
            update = {
                **update,
                **fast_update,
                "fast_path_used": True,
                "context_required": False,
                "latency": {
                    **update.get("latency", {}),
                    **fast_update.get("latency", {}),
                    "fastPathMs": fast_path_ms,
                },
            }
            return self._with_latency(state, update, "stateInitMs", node_start)

        light_update = self._light_path_candidate_update(normalized_text)
        update = {
            **update,
            **light_update,
            "latency": {**update.get("latency", {}), "fastPathMs": fast_path_ms},
        }
        return self._with_latency(state, update, "stateInitMs", node_start)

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
                "context_required": True,
            }
        return {}

    def _fast_path_update(self, state: dict[str, Any]) -> dict[str, Any] | None:
        normalized_text = state["normalized_text"]
        blocked_object = extract_direct_dangerous_object(normalized_text)
        if blocked_object:
            return {
                **build_policy_blocked_response(state, target_object=blocked_object),
                "fast_path_reason": "policy_blocked_direct_dangerous_object",
                "detected_intent": Intent.DELIVER_OBJECT.value,
                "target_object_validation": "DANGEROUS",
            }

        if has_context_reference(normalized_text):
            return None

        decision = route_override_for_text(normalized_text, state.get("entities", {}))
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
            return {
                **build_object_not_registered_response(state, target_object=target_object),
                **common_update,
                "fast_path_reason": "object_delivery_not_registered",
            }
        return {
            **self._fallback_update(
                state,
                policy_update.get("error_code") or "OBJECT_POLICY_LOOKUP_FAILED",
                policy_update.get("error_message") or "물품 정책을 확인하지 못했습니다.",
                validation=policy_update.get("target_object_validation") or "ERROR",
            ),
            **common_update,
            "task_type": TaskType.FALLBACK.value,
            "intent": Intent.UNKNOWN.value,
            "response_text": build_response_text(
                {
                    **state,
                    "agent_state": AgentStateStatus.FALLBACK.value,
                    "error_code": "OBJECT_NOT_REGISTERED",
                }
            ),
            "fast_path_reason": "object_delivery_policy_error",
        }

    def get_recent_context(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        if state.get("fast_path_used") or not state.get("context_required", True):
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
            return self._with_latency(
                state,
                {
                **update,
                "tool_results": self._tool_result_update(
                    state,
                    RuntimeTool.GET_RECENT_CONTEXT.value,
                    result,
                ),
                "recent_context": self._recent_context_from_tool(result),
                "active_mission": context_data.get("activeMission"),
                "active_nurse_call": context_data.get("activeNurseCall"),
                "tablet_runtime": context_data.get("tabletRuntime"),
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
                "recent_context": [],
                },
                "contextFetchMs",
                node_start,
            )

    def problem_definition(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        if (
            state.get("fast_path_used")
            or state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value
        ):
            return self._with_latency(
                state,
                self._trace_update(state, "problem_definition"),
                "problemDefinitionLlmMs",
                node_start,
            )

        if state.get("light_path_used"):
            return self._light_path_problem_definition(state, node_start)

        try:
            llm_start = time.perf_counter()
            analysis = self._call_async(self._reasoning_client().analyze, state)
        except LLMJsonParseError as exc:
            return self._with_latency(
                state,
                {
                **self._trace_update(state, "problem_definition"),
                "problem_type": TaskType.FALLBACK.value,
                "problem_definition": "LLM 응답을 JSON으로 해석하지 못했다.",
                "task_type": TaskType.FALLBACK.value,
                "intent": Intent.UNKNOWN.value,
                "intent_confidence": 0.0,
                "entities": {},
                "required_outcome": "추가 확인 요청",
                "constraints": ["Agent는 직접 실행하지 않는다."],
                **self._fallback_update(
                    state,
                    "LLM_JSON_PARSE_FAILED",
                    str(exc),
                    validation="ERROR",
                ),
                **self._llm_count_update(state),
                "latency": {"problemDefinitionLlmMs": self._elapsed_ms(llm_start)},
                },
                "problemDefinitionLlmMs",
                node_start,
            )
        except Exception as exc:
            return self._with_latency(
                state,
                {
                **self._trace_update(state, "problem_definition"),
                "problem_type": TaskType.FALLBACK.value,
                "problem_definition": "LLM 호출에 실패했다.",
                "task_type": TaskType.FALLBACK.value,
                "intent": Intent.UNKNOWN.value,
                "intent_confidence": 0.0,
                "entities": {},
                "required_outcome": "추가 확인 요청",
                "constraints": ["Agent는 직접 실행하지 않는다."],
                **self._fallback_update(
                    state,
                    "LLM_REQUEST_FAILED",
                    str(exc),
                    validation="ERROR",
                ),
                **self._llm_count_update(state),
                "latency": {"problemDefinitionLlmMs": self._elapsed_ms(llm_start)},
                },
                "problemDefinitionLlmMs",
                node_start,
            )
        guarded_analysis = self._route_guard_update(state, analysis)
        return self._with_latency(
            state,
            {
                **self._trace_update(state, "problem_definition"),
                **guarded_analysis,
                **self._llm_count_update(state),
                "latency": {"problemDefinitionLlmMs": self._elapsed_ms(llm_start)},
            },
            "problemDefinitionLlmMs",
            node_start,
        )

    def planning(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        update = self._trace_update(state, "planning")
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
        try:
            llm_start = time.perf_counter()
            planning = self._call_async(
                self._reasoning_client().complete_json,
                self._llm_messages(
                    PLANNING_PROMPT,
                    state,
                    {"deterministic_plan": deterministic_plan},
                ),
                schema_name="planning",
            )
            plan = self._coerce_string_list(planning.get("plan"), deterministic_plan)
            llm_update = self._llm_count_update(state)
            llm_latency = self._elapsed_ms(llm_start)
        except Exception:
            plan = deterministic_plan
            llm_update = self._llm_count_update(state)
            llm_latency = self._elapsed_ms(llm_start)

        return self._with_latency(
            state,
            {
                **update,
                **llm_update,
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
            return ["robot return-home payload build"]
        if task_type == TaskType.INFO_REQUEST.value:
            return ["WEB_SEARCH runtime lookup", "answer generation"]
        if task_type == TaskType.STAFF_MESSAGE.value:
            return ["staff message payload build"]
        if task_type == TaskType.NURSE_CALL.value:
            return ["nurse call payload build"]
        if task_type == TaskType.SYSTEM_CONTROL.value:
            # TODO: 응급 키워드 목록 확정 후 EMERGENCY_STOP 분류 기준을 보강한다.
            return ["system control payload build"]
        return ["fallback response"]

    def _light_path_problem_definition(
        self,
        state: dict[str, Any],
        node_start: float,
    ) -> dict[str, Any]:
        reason = state.get("light_path_reason")
        trace = self._trace_update(state, "problem_definition")
        if reason == LIGHT_PATH_CLEAR_INFO_REQUEST:
            return self._with_latency(
                state,
                {
                    **trace,
                    "problem_type": TaskType.INFO_REQUEST.value,
                    "problem_definition": "명확한 정보 요청이 Light Path에서 분류되었다.",
                    "task_type": TaskType.INFO_REQUEST.value,
                    "intent": Intent.INFO_REQUEST.value,
                    "intent_confidence": 0.9,
                    "entities": {**state.get("entities", {}), "query": state["utterance"]},
                    "required_outcome": "검색 결과를 바탕으로 환자에게 자연어로 안내",
                    "constraints": ["Agent는 직접 실행하지 않는다."],
                },
                "problemDefinitionLlmMs",
                node_start,
            )

        if reason == LIGHT_PATH_CLEAR_SMALL_TALK:
            return self._with_latency(
                state,
                {
                    **trace,
                    "problem_type": TaskType.SMALL_TALK.value,
                    "problem_definition": "명확한 일반 대화 요청이 Light Path에서 분류되었다.",
                    "task_type": TaskType.SMALL_TALK.value,
                    "intent": Intent.SMALL_TALK.value,
                    "intent_confidence": 0.9,
                    "entities": state.get("entities", {}),
                    "required_outcome": "환자에게 자연어 대화 응답 생성",
                    "constraints": ["Agent는 직접 실행하지 않는다."],
                },
                "problemDefinitionLlmMs",
                node_start,
            )

        if reason != LIGHT_PATH_CONTEXT_REFERENCE_DELIVERY:
            return self._with_latency(state, trace, "problemDefinitionLlmMs", node_start)

        deterministic_target = self._deterministic_reference_target(state)
        if deterministic_target:
            return self._with_latency(
                state,
                {
                    **trace,
                    "problem_type": TaskType.ROBOT_ACTION.value,
                    "problem_definition": (
                        "최근 대화 맥락의 참조 물품 전달 요청이 "
                        "deterministic shortcut으로 해소되었다."
                    ),
                    "task_type": TaskType.ROBOT_ACTION.value,
                    "intent": Intent.DELIVER_OBJECT.value,
                    "intent_confidence": 0.85,
                    "entities": {
                        **state.get("entities", {}),
                        "target_object": deterministic_target,
                    },
                    "required_outcome": "물품 정책 확인 후 로봇 전달 payload/actionPlan 생성",
                    "constraints": ["Agent는 직접 실행하지 않는다."],
                    "reference_resolution_mode": "DETERMINISTIC",
                    "latency": {"resolveReferenceLlmMs": 0},
                },
                "problemDefinitionLlmMs",
                node_start,
            )

        llm_start = time.perf_counter()
        try:
            resolution = self._call_async_with_timeout(
                self._reference_resolution_client().complete_json,
                self.dependencies.settings.reference_model_timeout_seconds,
                self._llm_messages(REFERENCE_RESOLUTION_PROMPT, state),
                schema_name="reference_resolution",
            )
        except Exception:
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
                    **trace,
                    **self._fallback_update(
                        state,
                        "REFERENCE_RESOLUTION_FAILED",
                        "참조한 물품을 최근 대화에서 확인하지 못했습니다.",
                        validation="ERROR",
                    ),
                    "task_type": TaskType.FALLBACK.value,
                    "intent": Intent.UNKNOWN.value,
                    "intent_confidence": confidence,
                    "problem_type": TaskType.FALLBACK.value,
                    "problem_definition": "참조 표현의 대상 물품을 확인하지 못했다.",
                    "required_outcome": "물품 확인 요청 안내",
                    "entities": state.get("entities", {}),
                    "response_text": build_response_text(fallback_state),
                    "reference_resolution_mode": "LLM",
                    **self._llm_count_update(state),
                    "latency": {"resolveReferenceLlmMs": llm_latency},
                },
                "problemDefinitionLlmMs",
                node_start,
            )

        return self._with_latency(
            state,
            {
                **trace,
                "problem_type": TaskType.ROBOT_ACTION.value,
                "problem_definition": (
                    "최근 대화 맥락의 참조 물품 전달 요청이 Light Path에서 해소되었다."
                ),
                "task_type": TaskType.ROBOT_ACTION.value,
                "intent": Intent.DELIVER_OBJECT.value,
                "intent_confidence": confidence,
                "entities": {**state.get("entities", {}), "target_object": target_object},
                "required_outcome": "물품 정책 확인 후 로봇 전달 payload/actionPlan 생성",
                "constraints": ["Agent는 직접 실행하지 않는다."],
                "reference_resolution_mode": "LLM",
                **self._llm_count_update(state),
                "latency": {"resolveReferenceLlmMs": llm_latency},
            },
            "problemDefinitionLlmMs",
            node_start,
        )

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
        allowed_next_action = deterministic_update["next_action"]
        try:
            llm_start = time.perf_counter()
            selection = self._call_async(
                self._reasoning_client().complete_json,
                self._llm_messages(
                    ACTION_SELECTION_PROMPT,
                    state,
                    {"allowed_next_action": allowed_next_action},
                ),
                schema_name="action_selection",
            )
            selected_next_action = self._coerce_next_action(
                selection.get("next_action") or selection.get("nextAction"),
                allowed_next_action,
            )
            llm_update = self._llm_count_update(state)
            llm_latency = self._elapsed_ms(llm_start)
        except Exception:
            selected_next_action = allowed_next_action
            llm_update = self._llm_count_update(state)
            llm_latency = self._elapsed_ms(llm_start)

        return self._with_latency(
            state,
            {
                **update,
                **deterministic_update,
                **llm_update,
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
        execution_tasks = {
            TaskType.ROBOT_ACTION.value,
            TaskType.NURSE_CALL.value,
            TaskType.STAFF_MESSAGE.value,
            TaskType.SYSTEM_CONTROL.value,
        }

        if not state.get("route_override_applied") and (
            confidence < 0.5 or (task_type in execution_tasks and confidence < 0.8)
        ):
            return {
                "next_action": NextAction.FALLBACK.value,
                "error_code": state.get("error_code") or "LOW_CONFIDENCE",
                "error_message": state.get("error_message") or "의도 신뢰도가 낮습니다.",
            }

        if task_type == TaskType.INFO_REQUEST.value:
            next_action = (
                NextAction.GENERATE_ANSWER.value
                if state.get("search_results")
                else NextAction.WEB_SEARCH.value
            )
        elif task_type == TaskType.SMALL_TALK.value:
            next_action = NextAction.GENERATE_ANSWER.value
        elif intent in {
            Intent.DELIVER_OBJECT.value,
            Intent.SAVE_STAFF_MESSAGE.value,
            Intent.CALL_NURSE.value,
            Intent.EMERGENCY_STOP.value,
            Intent.RETURN_HOME.value,
        }:
            next_action = NextAction.BUILD_PAYLOAD.value
        else:
            next_action = NextAction.FALLBACK.value
        return {"next_action": next_action}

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
            }

        payload = {
            "requestId": state["request_id"],
            "sessionId": state["session_id"],
            "tabletId": state["tablet_id"],
            "patientId": state["patient_id"],
            "candidateObject": candidate_object,
            "metadata": state.get("metadata", {}),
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
                **self._fallback_update(
                    state,
                    "OBJECT_POLICY_LOOKUP_FAILED",
                    "물품 정책을 확인하지 못했습니다.",
                    validation="ERROR",
                ),
            }

        validation = validate_object_policy_response(policy_response)
        policy_objects = self._policy_objects(policy_response)
        base_policy_update = {
            "object_policy": policy_response,
            "tool_results": self._tool_result_update(
                state,
                RuntimeTool.GET_OBJECT_POLICY.value,
                policy_response,
            ),
            "object_policy_loaded": bool(policy_response.get("success")),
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

        if validation.status == AgentStateStatus.FALLBACK:
            return {
                **update,
                **base_policy_update,
                **self._fallback_update(
                    state,
                    validation.error_code or "OBJECT_POLICY_UNKNOWN",
                    validation.error_message or "물품 정책을 확인할 수 없습니다.",
                    validation=validation.validation,
                ),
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
        payload = {
            "requestId": state["request_id"],
            "sessionId": state["session_id"],
            "tabletId": state["tablet_id"],
            "patientId": state["patient_id"],
            "candidateObject": candidate_object,
            "metadata": state.get("metadata", {}),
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
        policy_objects = self._policy_objects(policy_response)
        return {
            "object_policy": policy_response,
            "tool_results": self._tool_result_update(
                state,
                RuntimeTool.GET_OBJECT_POLICY.value,
                policy_response,
            ),
            "object_policy_loaded": bool(policy_response.get("success")),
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
        if state.get("next_action") != NextAction.WEB_SEARCH.value:
            return update

        payload = {
            "requestId": state["request_id"],
            "sessionId": state["session_id"],
            "patientId": state["patient_id"],
            "query": state.get("entities", {}).get("query", state["utterance"]),
            "metadata": state.get("metadata", {}),
        }
        update = {
            **update,
            "search_payload": payload,
            **self._used_tool_update(state, RuntimeTool.WEB_SEARCH.value),
        }
        try:
            result = self._call_async(self.dependencies.web_search_client.search, payload)
            if not self._search_result_has_content(result):
                return {
                    **update,
                    **self._fallback_update(
                        state,
                        "WEB_SEARCH_NO_RESULT",
                        "검색 결과를 확인하지 못했습니다.",
                        validation="ERROR",
                    ),
                    "task_type": TaskType.FALLBACK.value,
                    "intent": Intent.UNKNOWN.value,
                    "search_results": result,
                    "response_text": build_response_text(
                        {
                            **state,
                            "agent_state": AgentStateStatus.FALLBACK.value,
                            "error_code": "WEB_SEARCH_NO_RESULT",
                        }
                    ),
                    "tool_results": self._tool_result_update(
                        state,
                        RuntimeTool.WEB_SEARCH.value,
                        result,
                    ),
                }
            return {
                **update,
                "search_results": result,
                "tool_results": self._tool_result_update(
                    state,
                    RuntimeTool.WEB_SEARCH.value,
                    result,
                ),
            }
        except Exception as exc:
            return {
                **update,
                **self._fallback_update(state, "WEB_SEARCH_FAILED", str(exc), validation="ERROR"),
                "task_type": TaskType.FALLBACK.value,
                "intent": Intent.UNKNOWN.value,
                "response_text": build_response_text(
                    {
                        **state,
                        "agent_state": AgentStateStatus.FALLBACK.value,
                        "error_code": "WEB_SEARCH_FAILED",
                    }
                ),
            }

    def payload_build(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        update = self._trace_update(state, "payload_build")
        guarded_update = self._force_object_policy_before_action(state)
        if guarded_update:
            guarded_state = {**state, **guarded_update}
            if guarded_state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value:
                return self._with_latency(
                    state,
                    {**update, **guarded_update},
                    "payloadBuildMs",
                    node_start,
                )
            if guarded_state.get("agent_state") == AgentStateStatus.FALLBACK.value:
                return self._with_latency(
                    state,
                    {
                        **update,
                        **self._fallback_final_update(guarded_state),
                    },
                    "payloadBuildMs",
                    node_start,
                )
            state = guarded_state

        payloads = build_payloads(state)
        try:
            validate_payload_schema(payloads)
            action_plan = build_action_plan(state)
            validate_action_plan(action_plan, payloads)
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

        llm_update: dict[str, Any] = {}
        if not state.get("light_path_used"):
            try:
                self._call_async(
                    self._reasoning_client().complete_json,
                    self._llm_messages(
                        PAYLOAD_BUILDER_PROMPT,
                        state,
                        {
                            "deterministic_payload": payloads,
                            "deterministic_action_plan": action_plan,
                        },
                    ),
                    schema_name="payload_builder",
                )
                llm_update = self._llm_count_update(state)
            except Exception as exc:
                llm_update = self._llm_count_update(state)
                self._ignore_llm_error(exc)

        return self._with_latency(
            state,
            {
                **update,
                **llm_update,
                **payloads,
                "action_plan": action_plan,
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

    def final_answer(self, state: dict[str, Any]) -> dict[str, Any]:
        node_start = time.perf_counter()
        update = self._trace_update(state, "final_answer")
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

        response_text = self._safe_response_text(fallback_response_text, fallback_response_text)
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
                "latency": {
                    "finalAnswerLlmMs": 0,
                    "responseModelElapsedMs": 0,
                },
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

        try:
            llm_start = time.perf_counter()
            response_text = self._call_async_with_timeout(
                response_client.complete_text,
                self.dependencies.settings.response_model_timeout_seconds,
                self._llm_messages(
                    SMALL_TALK_RESPONSE_PROMPT,
                    state,
                    {"fallback_response_text": fallback_response_text},
                ),
            )
            llm_latency = self._elapsed_ms(llm_start)
            llm_update = self._llm_count_update(state)
        except Exception:
            llm_latency = self._elapsed_ms(llm_start)
            llm_update = self._llm_count_update(state)
            response_text = fallback_response_text
            response_mode = RESPONSE_MODE_FALLBACK_TEMPLATE
            timeout_fallback_used = True

        response_text = self._limit_sentences(
            self._safe_response_text(response_text, fallback_response_text),
            max_sentences=3,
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
                "response_text": response_text,
                "agent_state": agent_state,
                "response_model_used": response_model_used,
                "response_generation_mode": response_mode,
                "response_model_elapsed_ms": llm_latency,
                "response_timeout_fallback_used": timeout_fallback_used,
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
        if not self._search_result_has_content(state.get("search_results")):
            fallback_state = {
                **state,
                "agent_state": AgentStateStatus.FALLBACK.value,
                "task_type": TaskType.FALLBACK.value,
                "intent": Intent.UNKNOWN.value,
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
                    "task_type": TaskType.FALLBACK.value,
                    "intent": Intent.UNKNOWN.value,
                    "response_text": response_text,
                    "response_model_used": None,
                    "response_generation_mode": RESPONSE_MODE_FALLBACK_TEMPLATE,
                    "response_model_elapsed_ms": 0,
                    "response_timeout_fallback_used": True,
                    "latency": {
                        "finalAnswerLlmMs": 0,
                        "infoFinalAnswerLlmMs": 0,
                        "responseModelElapsedMs": 0,
                    },
                },
                "finalAnswerLlmMs",
                node_start,
            )

        deterministic_draft = build_info_answer_draft(state.get("search_results"))
        response_text = deterministic_draft or fallback_response_text
        info_client = self._info_answer_client()
        response_model_used = self._client_model_name(info_client)
        response_mode = RESPONSE_MODE_DETERMINISTIC
        timeout_fallback_used = False
        llm_latency = 0
        llm_update: dict[str, int] = {}

        try:
            llm_start = time.perf_counter()
            polished_text = self._call_async_with_timeout(
                info_client.complete_text,
                self.dependencies.settings.info_model_timeout_seconds,
                self._llm_messages(
                    INFO_ANSWER_POLISH_PROMPT,
                    state,
                    {
                        "deterministic_answer_draft": response_text,
                        "fallback_response_text": response_text,
                    },
                ),
            )
            llm_latency = self._elapsed_ms(llm_start)
            llm_update = self._llm_count_update(state)
            response_text = self._safe_response_text(polished_text, response_text)
            response_mode = RESPONSE_MODE_RESPONSE_MODEL
        except Exception:
            llm_latency = self._elapsed_ms(llm_start)
            llm_update = self._llm_count_update(state)
            timeout_fallback_used = True

        response_text = self._limit_sentences(
            self._safe_response_text(response_text, fallback_response_text),
            max_sentences=2,
        )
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
                "response_text": response_text,
                "agent_state": agent_state,
                "response_model_used": response_model_used,
                "response_generation_mode": response_mode,
                "response_model_elapsed_ms": llm_latency,
                "response_timeout_fallback_used": timeout_fallback_used,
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
    ) -> list[dict[str, str]]:
        payload = {
            "utterance": state.get("utterance"),
            "normalized_text": state.get("normalized_text"),
            "recent_context": state.get("recent_context", []),
            "problem_definition": state.get("problem_definition"),
            "task_type": state.get("task_type"),
            "intent": state.get("intent"),
            "intent_confidence": state.get("intent_confidence"),
            "entities": state.get("entities", {}),
            "plan": state.get("plan", []),
            "next_action": state.get("next_action"),
            "agent_state": state.get("agent_state"),
            "search_results": state.get("search_results"),
            "action_plan": state.get("action_plan", []),
            "error_code": state.get("error_code"),
            "error_message": state.get("error_message"),
        }
        if extra:
            payload.update(extra)
        return [
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False, default=str)},
        ]

    def _call_async(
        self,
        method: Callable[..., Awaitable[T]],
        *args: Any,
        **kwargs: Any,
    ) -> T:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            loop = self._get_or_create_event_loop()
            return loop.run_until_complete(method(*args, **kwargs))
        raise RuntimeError(
            "Synchronous graph.invoke cannot call async clients inside an event loop."
        )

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
            loop = self._get_or_create_event_loop()
            return loop.run_until_complete(_runner())
        raise RuntimeError(
            "Synchronous graph.invoke cannot call async clients inside an event loop."
        )

    def _get_or_create_event_loop(self) -> asyncio.AbstractEventLoop:
        loop = getattr(self._thread_local, "event_loop", None)
        if loop is None or loop.is_closed():
            loop = asyncio.new_event_loop()
            self._thread_local.event_loop = loop
        return loop

    @staticmethod
    def _coerce_string_list(value: Any, default: list[str]) -> list[str]:
        if not isinstance(value, list):
            return default
        result = [str(item).strip() for item in value if str(item).strip()]
        return result or default

    @staticmethod
    def _coerce_next_action(value: Any, allowed_next_action: str) -> str:
        if not isinstance(value, str):
            return allowed_next_action
        try:
            candidate = NextAction(value).value
        except ValueError:
            return allowed_next_action
        if candidate != allowed_next_action:
            return allowed_next_action
        return candidate

    @staticmethod
    def _coerce_bool(value: Any, default: bool) -> bool:
        if isinstance(value, bool):
            return value
        return default

    @staticmethod
    def _coerce_float(value: Any, *, default: float) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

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
    def _allowed_object_alias_map(state: dict[str, Any]) -> dict[str, str]:
        alias_map = {
            "휴대폰": "휴대폰",
            "핸드폰": "휴대폰",
            "폰": "휴대폰",
            "리모컨": "리모컨",
            "휴지": "휴지",
            "티슈": "휴지",
        }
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
        if needs_recent_context(text):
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
        if has_context_reference(state.get("normalized_text", state.get("utterance", ""))):
            return analysis
        decision = route_override_for_text(
            state.get("normalized_text", state.get("utterance", "")),
            analysis.get("entities") if isinstance(analysis.get("entities"), dict) else {},
        )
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
