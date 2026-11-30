from __future__ import annotations

from app.core.async_runtime import get_async_runtime
from app.core.node_support import (
    LATENCY_KEYS,
    AgentDependencies,
    AgentStateStatus,
    Any,
    Awaitable,
    Callable,
    FinalReason,
    Intent,
    RuntimeBudget,
    T,
    TaskType,
    _graph_nodes_type,
    build_response_text,
    log_llm_call,
    time,
)


class NodeRuntime:
    def __init__(self, dependencies: AgentDependencies) -> None:
        self.dependencies = dependencies
        self._runtime_budget = RuntimeBudget(
            total_timeout_seconds=dependencies.settings.agent_total_timeout_seconds,
            max_llm_calls=dependencies.settings.max_llm_call_count,
        )
        self._async_runtime = get_async_runtime()

    def _reasoning_client(self) -> Any:
        return self.dependencies.reasoning_client or self.dependencies.llm_client

    def _response_client(self) -> Any:
        return self.dependencies.response_client or self._reasoning_client()

    def _info_answer_client(self) -> Any:
        return self.dependencies.info_answer_client or self._response_client()

    def _reference_resolution_client(self) -> Any:
        return self.dependencies.reference_resolution_client or self._reasoning_client()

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
            self._ensure_llm_call_available(state)
            effective_timeout = self._effective_timeout_seconds(
                state,
                timeout_seconds or self.dependencies.settings.llm_timeout_seconds,
            )
            result = self._call_async_with_timeout(
                client.complete_json,
                effective_timeout,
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
            self._ensure_llm_call_available(state)
            effective_timeout = self._effective_timeout_seconds(
                state,
                timeout_seconds or self.dependencies.settings.llm_timeout_seconds,
            )
            result = self._call_async_with_timeout(
                client.complete_text,
                effective_timeout,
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

    def _call_async_with_timeout(
        self,
        method: Callable[..., Awaitable[T]],
        timeout_seconds: float,
        *args: Any,
        **kwargs: Any,
    ) -> T:
        return self._async_runtime.run(
            method(*args, **kwargs),
            timeout_seconds=timeout_seconds,
        )

    def _timeout_budget_snapshot(self, state: dict[str, Any]) -> dict[str, Any]:
        return self._runtime_budget.snapshot(
            state,
            web_search_timeout_seconds=(
                self.dependencies.settings.web_search_timeout_seconds
            ),
            validation_timeout_seconds=(
                self.dependencies.settings.validation_timeout_seconds
            ),
        )

    def _ensure_llm_call_available(self, state: dict[str, Any]) -> None:
        self._runtime_budget.ensure_llm_call_available(state)

    def _effective_timeout_seconds(
        self,
        state: dict[str, Any],
        configured_timeout_seconds: float,
    ) -> float:
        return self._runtime_budget.effective_timeout_seconds(
            state,
            configured_timeout_seconds,
        )

    @staticmethod
    def _coerce_string_list(value: Any, default: list[str]) -> list[str]:
        if not isinstance(value, list):
            return default
        result = [str(item).strip() for item in value if str(item).strip()]
        return result or default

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
    def _ignore_llm_error(exc: Exception) -> None:
        del exc

    @staticmethod
    def _trace_update(state: dict[str, Any], node_name: str) -> dict[str, Any]:
        return {"loop_trace": [*state.get("loop_trace", []), node_name]}

    @staticmethod
    def _used_tool_update(state: dict[str, Any], tool_name: str) -> dict[str, Any]:
        used_tools = _graph_nodes_type()._append_unique(state.get("used_tools", []), tool_name)
        tool_plan = _graph_nodes_type()._append_unique(state.get("tool_plan", []), tool_name)
        return {
            "used_tools": used_tools,
            "tool_plan": tool_plan,
            "runtime_tool_call_count": state.get("runtime_tool_call_count", 0) + 1,
        }

    def _llm_count_update(self, state: dict[str, Any], count: int = 1) -> dict[str, int]:
        return self._runtime_budget.llm_count_update(state, count=count)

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
        latency[key] = _graph_nodes_type()._elapsed_ms(started_at)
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
