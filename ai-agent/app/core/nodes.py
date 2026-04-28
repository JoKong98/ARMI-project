from __future__ import annotations

import asyncio
import json
import threading
import time
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from app.builders.action_plan_builder import build_action_plan
from app.builders.payload_builder import build_payloads
from app.builders.response_builder import build_response_text, safe_response_text
from app.clients.llm_client import LLMJsonParseError
from app.config import AgentDependencies
from app.prompts.action_selection import ACTION_SELECTION_PROMPT
from app.prompts.final_answer import FINAL_ANSWER_PROMPT
from app.prompts.payload_builder import PAYLOAD_BUILDER_PROMPT
from app.prompts.planning import PLANNING_PROMPT
from app.prompts.reflection import REFLECTION_PROMPT
from app.schemas.enums import (
    AgentStateStatus,
    FinalReason,
    Intent,
    NextAction,
    RuntimeTool,
    TaskType,
)
from app.validators.action_validator import validate_action_plan
from app.validators.object_policy_validator import validate_object_policy_response
from app.validators.policy_guard import extract_direct_dangerous_object, is_direct_medical_request
from app.validators.route_guard import (
    extract_target_object,
    is_object_delivery_text,
    route_override_for_text,
)
from app.validators.schema_validator import validate_payload_schema

T = TypeVar("T")


class GraphNodes:
    def __init__(self, dependencies: AgentDependencies) -> None:
        self.dependencies = dependencies
        self._thread_local = threading.local()

    def state_init(self, state: dict[str, Any]) -> dict[str, Any]:
        normalized_text = " ".join(state["utterance"].strip().split())
        update = {
            **self._trace_update(state, "state_init"),
            "normalized_text": normalized_text,
        }
        blocked_object = extract_direct_dangerous_object(normalized_text)
        if blocked_object:
            blocked_state = {
                **state,
                **update,
                "entities": {**state.get("entities", {}), "target_object": blocked_object},
            }
            return {
                **update,
                **self._policy_block_update(blocked_state, "POLICY_BLOCKED"),
                "problem_definition": "위험 물품 직접 전달 요청이 정책 가드에서 차단되었다.",
                "required_outcome": "Spring actionPlan 생성 없이 환자 안내",
            }
        return {
            **update,
        }

    def get_recent_context(self, state: dict[str, Any]) -> dict[str, Any]:
        payload = {
            "requestId": state["request_id"],
            "sessionId": state["session_id"],
            "patientId": state["patient_id"],
            "contextWindowSize": state["context_window_size"],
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
            return {
                **update,
                "tool_results": self._tool_result_update(
                    state,
                    RuntimeTool.GET_RECENT_CONTEXT.value,
                    result,
                ),
                "recent_context": result.get("recentContext", []) if result.get("success") else [],
            }
        except Exception as exc:  # Runtime context is helpful but not required for MVP planning.
            result = {"success": False, "error": str(exc)}
            return {
                **update,
                "tool_results": self._tool_result_update(
                    state,
                    RuntimeTool.GET_RECENT_CONTEXT.value,
                    result,
                ),
                "recent_context": [],
            }

    def problem_definition(self, state: dict[str, Any]) -> dict[str, Any]:
        if state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value:
            return self._trace_update(state, "problem_definition")

        try:
            analysis = self._call_async(self.dependencies.llm_client.analyze, state)
        except LLMJsonParseError as exc:
            return {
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
            }
        except Exception as exc:
            return {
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
            }
        guarded_analysis = self._route_guard_update(state, analysis)
        return {
            **self._trace_update(state, "problem_definition"),
            **guarded_analysis,
        }

    def planning(self, state: dict[str, Any]) -> dict[str, Any]:
        update = self._trace_update(state, "planning")
        if state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value:
            return {**update, "plan": []}

        if is_direct_medical_request(state["normalized_text"]):
            return {
                **update,
                **self._policy_block_update(state, "POLICY_BLOCKED"),
            }

        deterministic_plan = self._deterministic_plan(state)
        try:
            planning = self._call_async(
                self.dependencies.llm_client.complete_json,
                self._llm_messages(
                    PLANNING_PROMPT,
                    state,
                    {"deterministic_plan": deterministic_plan},
                ),
                schema_name="planning",
            )
            plan = self._coerce_string_list(planning.get("plan"), deterministic_plan)
        except Exception:
            plan = deterministic_plan

        return {**update, "plan": plan}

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

    def action_selection(self, state: dict[str, Any]) -> dict[str, Any]:
        update = self._trace_update(state, "action_selection")
        if state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value:
            return {**update, "next_action": NextAction.FINAL.value}

        deterministic_update = self._deterministic_action_selection(state)
        allowed_next_action = deterministic_update["next_action"]
        try:
            selection = self._call_async(
                self.dependencies.llm_client.complete_json,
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
        except Exception:
            selected_next_action = allowed_next_action

        return {
            **update,
            **deterministic_update,
            "next_action": selected_next_action,
        }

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
        update = self._trace_update(state, "fetch_object_policy")
        if state.get("intent") != Intent.DELIVER_OBJECT.value:
            return update

        return self._object_policy_update(state, update)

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
        base_policy_update = {
            "object_policy": policy_response,
            "tool_results": self._tool_result_update(
                state,
                RuntimeTool.GET_OBJECT_POLICY.value,
                policy_response,
            ),
            "object_policy_loaded": bool(policy_response.get("success")),
            "allowed_objects": policy_response.get("allowedObjects", []),
            "dangerous_objects": policy_response.get("dangerousObjects", []),
            "object_aliases": [
                alias
                for item in policy_response.get("allowedObjects", [])
                + policy_response.get("dangerousObjects", [])
                for alias in item.get("aliases", [])
            ],
            "target_object_validation": validation.validation,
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
            }

    def payload_build(self, state: dict[str, Any]) -> dict[str, Any]:
        update = self._trace_update(state, "payload_build")
        guarded_update = self._force_object_policy_before_action(state)
        if guarded_update:
            guarded_state = {**state, **guarded_update}
            if guarded_state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value:
                return {**update, **guarded_update}
            if guarded_state.get("agent_state") == AgentStateStatus.FALLBACK.value:
                return {
                    **update,
                    **self._fallback_final_update(guarded_state),
                }
            state = guarded_state

        payloads = build_payloads(state)
        try:
            validate_payload_schema(payloads)
            action_plan = build_action_plan(state)
            validate_action_plan(action_plan, payloads)
        except ValueError as exc:
            return {
                **update,
                **self._fallback_update(state, "ACTION_PLAN_INVALID", str(exc), validation="ERROR"),
            }

        try:
            self._call_async(
                self.dependencies.llm_client.complete_json,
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
        except Exception as exc:
            self._ignore_llm_error(exc)

        return {
            **update,
            **payloads,
            "action_plan": action_plan,
            "response_text": build_response_text({**state, **payloads, "action_plan": action_plan}),
            "agent_state": AgentStateStatus.SUCCESS.value,
        }

    def reflection(self, state: dict[str, Any]) -> dict[str, Any]:
        update = self._trace_update(state, "reflection")
        max_loop_count = self.dependencies.settings.max_loop_count
        loop_count = min(state.get("loop_count", 0) + 1, max_loop_count)
        deterministic_solved = bool(state.get("response_text")) or state.get("agent_state") in {
            AgentStateStatus.POLICY_BLOCKED.value,
            AgentStateStatus.FALLBACK.value,
            AgentStateStatus.ERROR.value,
        }
        deterministic_should_retry = not deterministic_solved and loop_count < max_loop_count
        try:
            reflection_result = self._call_async(
                self.dependencies.llm_client.complete_json,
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
        except Exception:
            solved = deterministic_solved
            should_retry = deterministic_should_retry

        if deterministic_solved:
            solved = True
            should_retry = False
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

        return {
            **update,
            "loop_count": loop_count,
            "continue_loop": continue_loop,
            "next_action": next_action,
            "reflections": reflections,
        }

    def final_answer(self, state: dict[str, Any]) -> dict[str, Any]:
        update = self._trace_update(state, "final_answer")
        agent_state = (
            state.get("agent_state")
            if state.get("error_code")
            else AgentStateStatus.SUCCESS.value
        )
        fallback_response_text = build_response_text(state)
        try:
            response_text = self._call_async(
                self.dependencies.llm_client.complete_text,
                self._llm_messages(
                    FINAL_ANSWER_PROMPT,
                    state,
                    {"fallback_response_text": fallback_response_text},
                ),
            )
        except Exception:
            response_text = fallback_response_text

        return {
            **update,
            "response_text": self._safe_response_text(response_text, fallback_response_text),
            "agent_state": agent_state,
        }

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
        update = self._trace_update(state, "finalization")
        final_state = {**state, **update}
        if not final_state.get("response_text"):
            final_state["response_text"] = build_response_text(final_state)
        final_state["response_text"] = safe_response_text(
            final_state["response_text"],
            build_response_text(final_state),
        )
        elapsed_ms = int((time.perf_counter() - state.get("_started_monotonic", 0)) * 1000)
        return {
            **update,
            "response_text": final_state["response_text"],
            "elapsed_ms": elapsed_ms,
            "final_reason": self._final_reason(final_state),
            "continue_loop": False,
            "loop_count": min(
                state.get("loop_count", 0),
                self.dependencies.settings.max_loop_count,
            ),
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
    def _safe_response_text(response_text: Any, fallback_response_text: str) -> str:
        return safe_response_text(response_text, fallback_response_text)

    @staticmethod
    def _route_guard_update(state: dict[str, Any], analysis: dict[str, Any]) -> dict[str, Any]:
        decision = route_override_for_text(
            state.get("normalized_text", state.get("utterance", "")),
            analysis.get("entities") if isinstance(analysis.get("entities"), dict) else {},
        )
        if decision is None:
            return analysis

        confidence = analysis.get("intent_confidence", 0.0)
        try:
            confidence = max(float(confidence), 0.99)
        except (TypeError, ValueError):
            confidence = 0.99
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

        delivery_state = {
            **state,
            "task_type": TaskType.ROBOT_ACTION.value,
            "intent": Intent.DELIVER_OBJECT.value,
            "intent_confidence": max(float(state.get("intent_confidence", 0.0) or 0.0), 0.99),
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
        return {"used_tools": used_tools, "tool_plan": tool_plan}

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
