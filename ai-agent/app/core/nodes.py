from __future__ import annotations

import time
from typing import Any

from app.builders.action_plan_builder import build_action_plan
from app.builders.payload_builder import build_payloads
from app.builders.response_builder import build_response_text
from app.config import AgentDependencies
from app.schemas.enums import AgentStateStatus, Intent, NextAction, RuntimeTool, TaskType
from app.validators.action_validator import validate_action_plan
from app.validators.object_policy_validator import get_matched_object, is_allowed, is_dangerous
from app.validators.policy_guard import is_direct_medical_request


class GraphNodes:
    def __init__(self, dependencies: AgentDependencies) -> None:
        self.dependencies = dependencies

    async def state_init(self, state: dict[str, Any]) -> dict[str, Any]:
        self._trace(state, "state_init")
        state["normalized_text"] = " ".join(state["utterance"].strip().split())
        return state

    async def get_recent_context(self, state: dict[str, Any]) -> dict[str, Any]:
        self._trace(state, "get_recent_context")
        payload = {
            "requestId": state["request_id"],
            "sessionId": state["session_id"],
            "patientId": state["patient_id"],
            "contextWindowSize": state["context_window_size"],
        }
        self._use_tool(state, RuntimeTool.GET_RECENT_CONTEXT.value)
        try:
            result = await self.dependencies.context_client.get_recent_context(payload)
            state["tool_results"][RuntimeTool.GET_RECENT_CONTEXT.value] = result
            state["recent_context"] = (
                result.get("recentContext", []) if result.get("success") else []
            )
        except Exception as exc:  # Runtime context is helpful but not required for MVP planning.
            state["tool_results"][RuntimeTool.GET_RECENT_CONTEXT.value] = {
                "success": False,
                "error": str(exc),
            }
            state["recent_context"] = []
        return state

    async def problem_definition(self, state: dict[str, Any]) -> dict[str, Any]:
        self._trace(state, "problem_definition")
        analysis = await self.dependencies.llm_client.analyze(state)
        state.update(analysis)
        return state

    async def planning(self, state: dict[str, Any]) -> dict[str, Any]:
        self._trace(state, "planning")
        if (
            is_direct_medical_request(state["normalized_text"])
            and state.get("intent") != Intent.DELIVER_OBJECT.value
        ):
            self._mark_policy_blocked(state, "MEDICAL_DIRECT_ACTION_BLOCKED")
            return state

        task_type = state.get("task_type")
        if task_type == TaskType.ROBOT_ACTION.value:
            state["plan"] = [
                "target object extraction",
                "GET_OBJECT_POLICY runtime lookup",
                "request record payload build",
                "robot task payload build",
            ]
        elif task_type == TaskType.INFO_REQUEST.value:
            state["plan"] = ["WEB_SEARCH runtime lookup", "answer generation"]
        elif task_type == TaskType.STAFF_MESSAGE.value:
            state["plan"] = ["staff message payload build"]
        elif task_type == TaskType.NURSE_CALL.value:
            state["plan"] = ["nurse call payload build"]
        elif task_type == TaskType.SYSTEM_CONTROL.value:
            # TODO: 응급 키워드 목록 확정 후 EMERGENCY_STOP 분류 기준을 보강한다.
            state["plan"] = ["system control payload build"]
        else:
            state["plan"] = ["fallback response"]
        return state

    async def action_selection(self, state: dict[str, Any]) -> dict[str, Any]:
        self._trace(state, "action_selection")
        if state.get("agent_state") == AgentStateStatus.POLICY_BLOCKED.value:
            state["next_action"] = NextAction.FINAL.value
            return state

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
            state["next_action"] = NextAction.FALLBACK.value
            state["error_code"] = state.get("error_code") or "LOW_CONFIDENCE"
            state["error_message"] = state.get("error_message") or "의도 신뢰도가 낮습니다."
            return state

        if task_type == TaskType.INFO_REQUEST.value:
            state["next_action"] = (
                NextAction.GENERATE_ANSWER.value
                if state.get("search_results")
                else NextAction.WEB_SEARCH.value
            )
        elif task_type == TaskType.SMALL_TALK.value:
            state["next_action"] = NextAction.GENERATE_ANSWER.value
        elif intent in {
            Intent.DELIVER_OBJECT.value,
            Intent.SAVE_STAFF_MESSAGE.value,
            Intent.CALL_NURSE.value,
            Intent.EMERGENCY_STOP.value,
            Intent.RETURN_HOME.value,
        }:
            state["next_action"] = NextAction.BUILD_PAYLOAD.value
        else:
            state["next_action"] = NextAction.FALLBACK.value
        return state

    async def fetch_object_policy(self, state: dict[str, Any]) -> dict[str, Any]:
        self._trace(state, "fetch_object_policy")
        if state.get("intent") != Intent.DELIVER_OBJECT.value:
            return state

        candidate_object = state.get("entities", {}).get("target_object")
        if not candidate_object:
            self._mark_fallback(state, "TARGET_OBJECT_MISSING", "전달할 물품을 확인할 수 없습니다.")
            return state

        payload = {
            "requestId": state["request_id"],
            "sessionId": state["session_id"],
            "patientId": state["patient_id"],
            "candidateObject": candidate_object,
            "metadata": state.get("metadata", {}),
        }
        self._use_tool(state, RuntimeTool.GET_OBJECT_POLICY.value)

        try:
            policy_response = await self.dependencies.object_policy_client.get_object_policy(
                payload
            )
        except Exception as exc:
            state["object_policy_error"] = str(exc)
            self._mark_fallback(
                state,
                "OBJECT_POLICY_LOOKUP_FAILED",
                "물품 정책을 확인하지 못했습니다.",
            )
            return state

        state["object_policy"] = policy_response
        state["tool_results"][RuntimeTool.GET_OBJECT_POLICY.value] = policy_response
        state["object_policy_loaded"] = bool(policy_response.get("success"))
        state["allowed_objects"] = policy_response.get("allowedObjects", [])
        state["dangerous_objects"] = policy_response.get("dangerousObjects", [])
        state["object_aliases"] = [
            alias
            for item in state["allowed_objects"] + state["dangerous_objects"]
            for alias in item.get("aliases", [])
        ]

        matched_object = get_matched_object(policy_response)
        if not policy_response.get("success"):
            state["object_policy_error"] = str(policy_response.get("error"))
            self._mark_fallback(
                state,
                "OBJECT_POLICY_LOOKUP_FAILED",
                "물품 정책을 확인하지 못했습니다.",
            )
            return state

        if matched_object is None:
            state["target_object_validation"] = "NOT_REGISTERED"
            self._mark_fallback(
                state,
                "OBJECT_NOT_REGISTERED",
                "등록된 전달 가능 물품인지 확인이 필요합니다.",
            )
            return state

        if is_dangerous(policy_response):
            state["target_object_validation"] = "DANGEROUS"
            self._mark_policy_blocked(state, "POLICY_BLOCKED")
            return state

        if is_allowed(policy_response):
            state["target_object_validation"] = "ALLOWED"
            state["entities"]["target_object"] = matched_object.get("displayName", candidate_object)
            state["entities"]["target_object_id"] = matched_object.get("objectId")
            return state

        self._mark_fallback(state, "OBJECT_POLICY_UNKNOWN", "물품 정책을 확인할 수 없습니다.")
        return state

    async def internal_tool_execution(self, state: dict[str, Any]) -> dict[str, Any]:
        self._trace(state, "internal_tool_execution")
        if state.get("next_action") != NextAction.WEB_SEARCH.value:
            return state

        payload = {
            "requestId": state["request_id"],
            "sessionId": state["session_id"],
            "patientId": state["patient_id"],
            "query": state.get("entities", {}).get("query", state["utterance"]),
            "metadata": state.get("metadata", {}),
        }
        state["search_payload"] = payload
        self._use_tool(state, RuntimeTool.WEB_SEARCH.value)
        try:
            result = await self.dependencies.web_search_client.search(payload)
            state["search_results"] = result
            state["tool_results"][RuntimeTool.WEB_SEARCH.value] = result
        except Exception as exc:
            self._mark_fallback(state, "WEB_SEARCH_FAILED", str(exc))
        return state

    async def payload_build(self, state: dict[str, Any]) -> dict[str, Any]:
        self._trace(state, "payload_build")
        payloads = build_payloads(state)
        state.update(payloads)
        state["action_plan"] = build_action_plan(state)
        try:
            validate_action_plan(state["action_plan"], payloads)
        except ValueError as exc:
            state["action_plan"] = []
            self._mark_fallback(state, "ACTION_PLAN_INVALID", str(exc))
            return state
        state["response_text"] = build_response_text(state)
        state["agent_state"] = AgentStateStatus.SUCCESS.value
        return state

    async def reflection(self, state: dict[str, Any]) -> dict[str, Any]:
        self._trace(state, "reflection")
        state["loop_count"] = state.get("loop_count", 0) + 1

        solved = bool(state.get("response_text")) or state.get("agent_state") in {
            AgentStateStatus.POLICY_BLOCKED.value,
            AgentStateStatus.FALLBACK.value,
            AgentStateStatus.ERROR.value,
        }
        should_retry = (
            not solved and state["loop_count"] < self.dependencies.settings.max_loop_count
        )
        state["reflections"].append({"isProblemSolved": solved, "shouldRetry": should_retry})

        if solved:
            state["continue_loop"] = False
            state["next_action"] = NextAction.FINAL.value
        elif should_retry:
            state["continue_loop"] = True
        else:
            state["continue_loop"] = False
            state["next_action"] = NextAction.FALLBACK.value
        return state

    async def final_answer(self, state: dict[str, Any]) -> dict[str, Any]:
        self._trace(state, "final_answer")
        state["response_text"] = build_response_text(state)
        if not state.get("error_code"):
            state["agent_state"] = AgentStateStatus.SUCCESS.value
        return state

    async def fallback(self, state: dict[str, Any]) -> dict[str, Any]:
        self._trace(state, "fallback")
        if state.get("agent_state") != AgentStateStatus.POLICY_BLOCKED.value:
            state["agent_state"] = AgentStateStatus.FALLBACK.value
        state["task_type"] = TaskType.FALLBACK.value
        state["intent"] = Intent.UNKNOWN.value
        state["action_plan"] = []
        state.update(
            {
                "robot_task_payload": None,
                "request_record_payload": None,
                "staff_payload": None,
                "nurse_call_payload": None,
                "system_control_payload": None,
            }
        )
        state["response_text"] = build_response_text(state)
        return state

    async def finalization(self, state: dict[str, Any]) -> dict[str, Any]:
        self._trace(state, "finalization")
        if not state.get("response_text"):
            state["response_text"] = build_response_text(state)
        state["elapsed_ms"] = int((time.perf_counter() - state.get("_started_monotonic", 0)) * 1000)
        return state

    @staticmethod
    def _trace(state: dict[str, Any], node_name: str) -> None:
        state.setdefault("loop_trace", []).append(node_name)

    @staticmethod
    def _use_tool(state: dict[str, Any], tool_name: str) -> None:
        state.setdefault("used_tools", [])
        if tool_name not in state["used_tools"]:
            state["used_tools"].append(tool_name)
        state.setdefault("tool_plan", [])
        if tool_name not in state["tool_plan"]:
            state["tool_plan"].append(tool_name)

    @staticmethod
    def _mark_fallback(state: dict[str, Any], code: str, message: str) -> None:
        state["agent_state"] = AgentStateStatus.FALLBACK.value
        state["error_code"] = code
        state["error_message"] = message
        state["action_plan"] = []

    @staticmethod
    def _mark_policy_blocked(state: dict[str, Any], code: str) -> None:
        state["agent_state"] = AgentStateStatus.POLICY_BLOCKED.value
        state["task_type"] = TaskType.FALLBACK.value
        state["intent"] = Intent.UNKNOWN.value
        state["action_plan"] = []
        state["error_code"] = code
        state["error_message"] = "정책상 Agent가 직접 수행할 수 없는 요청입니다."
        state.update(
            {
                "robot_task_payload": None,
                "request_record_payload": None,
                "staff_payload": None,
                "nurse_call_payload": None,
                "system_control_payload": None,
            }
        )
        state["response_text"] = build_response_text(state)
