from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any

from app.builders.action_plan_builder import build_action_plan
from app.builders.payload_builder import build_payloads
from app.builders.response_builder import build_response_text
from app.clients.llm_client import LLMJsonParseError
from app.config import AgentDependencies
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
from app.validators.policy_guard import is_direct_medical_request
from app.validators.schema_validator import validate_payload_schema


class GraphNodes:
    def __init__(self, dependencies: AgentDependencies) -> None:
        self.dependencies = dependencies

    def state_init(self, state: dict[str, Any]) -> dict[str, Any]:
        return {
            **self._trace_update(state, "state_init"),
            "normalized_text": " ".join(state["utterance"].strip().split()),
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
        return {
            **self._trace_update(state, "problem_definition"),
            **analysis,
        }

    def planning(self, state: dict[str, Any]) -> dict[str, Any]:
        update = self._trace_update(state, "planning")
        if is_direct_medical_request(state["normalized_text"]):
            return {
                **update,
                **self._policy_block_update(state, "MEDICAL_DIRECT_ACTION_BLOCKED"),
            }

        task_type = state.get("task_type")
        intent = state.get("intent")
        if intent == Intent.DELIVER_OBJECT.value:
            plan = [
                "target object extraction",
                "GET_OBJECT_POLICY runtime lookup",
                "request record payload build",
                "robot task payload build",
            ]
        elif intent == Intent.RETURN_HOME.value:
            plan = ["robot return-home payload build"]
        elif task_type == TaskType.INFO_REQUEST.value:
            plan = ["WEB_SEARCH runtime lookup", "answer generation"]
        elif task_type == TaskType.STAFF_MESSAGE.value:
            plan = ["staff message payload build"]
        elif task_type == TaskType.NURSE_CALL.value:
            plan = ["nurse call payload build"]
        elif task_type == TaskType.SYSTEM_CONTROL.value:
            # TODO: 응급 키워드 목록 확정 후 EMERGENCY_STOP 분류 기준을 보강한다.
            plan = ["system control payload build"]
        else:
            plan = ["fallback response"]
        return {**update, "plan": plan}

    def action_selection(self, state: dict[str, Any]) -> dict[str, Any]:
        update = self._trace_update(state, "action_selection")
        if state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value:
            return {**update, "next_action": NextAction.FINAL.value}

        confidence = state.get("intent_confidence", 0.0)
        task_type = state.get("task_type")
        intent = state.get("intent")
        execution_tasks = {
            TaskType.ROBOT_ACTION.value,
            TaskType.NURSE_CALL.value,
            TaskType.STAFF_MESSAGE.value,
            TaskType.SYSTEM_CONTROL.value,
        }

        if confidence < 0.5 or (task_type in execution_tasks and confidence < 0.8):
            return {
                **update,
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
        return {**update, "next_action": next_action}

    def fetch_object_policy(self, state: dict[str, Any]) -> dict[str, Any]:
        update = self._trace_update(state, "fetch_object_policy")
        if state.get("intent") != Intent.DELIVER_OBJECT.value:
            return update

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
            return {
                **update,
                **base_policy_update,
                **self._policy_block_update(state, validation.error_code or "POLICY_BLOCKED"),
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
        solved = bool(state.get("response_text")) or state.get("agent_state") in {
            AgentStateStatus.POLICY_BLOCKED.value,
            AgentStateStatus.FALLBACK.value,
            AgentStateStatus.ERROR.value,
        }
        should_retry = not solved and loop_count < max_loop_count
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
        return {
            **update,
            "response_text": build_response_text(state),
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

    def _call_async(
        self,
        method: Callable[[dict[str, Any]], Awaitable[dict[str, Any]]],
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(method(payload))
        raise RuntimeError(
            "Synchronous graph.invoke cannot call async clients inside an event loop."
        )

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
