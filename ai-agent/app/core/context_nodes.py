from __future__ import annotations

from app.core.node_support import (
    REFERENCE_RESOLUTION_PROMPT,
    AgentStateStatus,
    Any,
    Intent,
    RuntimeTool,
    TaskType,
    _graph_nodes_type,
    build_json_messages,
    build_reference_resolution_input,
    build_response_text,
    extract_target_object,
    info_search_follow_up_decision,
    is_context_reference_delivery_text,
    is_info_request_text,
    is_small_talk_text,
    logger,
    needs_recent_context,
    robot_object_alias_map,
    route_override_for_text,
    summarize_context,
    time,
)


class ContextNodes:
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
            result = self._call_async_with_timeout(
                self.dependencies.context_client.get_recent_context,
                self._effective_timeout_seconds(
                    state,
                    self.dependencies.settings.spring_tool_timeout_seconds,
                ),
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
            memories = self._call_async_with_timeout(
                self.dependencies.memory_client.query,
                self._effective_timeout_seconds(
                    state,
                    self.dependencies.settings.memory_query_timeout_seconds,
                ),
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

    @staticmethod
    def _context_data(result: dict[str, Any]) -> dict[str, Any]:
        data = result.get("data")
        return data if isinstance(data, dict) else result

    @staticmethod
    def _recent_context_from_tool(result: dict[str, Any]) -> list[dict[str, Any]]:
        if not result.get("success"):
            return []
        data = _graph_nodes_type()._context_data(result)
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
    def _deterministic_reference_target(state: dict[str, Any]) -> str | None:
        alias_map = _graph_nodes_type()._allowed_object_alias_map(state)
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
        if not _graph_nodes_type()._route_override_enabled():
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
