from __future__ import annotations

from app.core.node_support import (
    DELIVERY_SLOT_PROMPT,
    INFO_SLOT_PROMPT,
    INTENT_ROUTER_PROMPT,
    LIGHT_PATH_CLEAR_INFO_REQUEST,
    LIGHT_PATH_CLEAR_SMALL_TALK,
    LIGHT_PATH_CONTEXT_REFERENCE_DELIVERY,
    NURSE_CALL_SLOT_PROMPT,
    RETURN_HOME_SLOT_PROMPT,
    SLOT_FILL_ACTIVE_NURSE_CALL_KEYS,
    SLOT_FILL_ACTIVE_STATE_KEYS,
    SLOT_FILL_CONTEXT_SUMMARY_MAX_CHARS,
    SLOT_FILL_ENTITY_LIST_ITEM_MAX_CHARS,
    SLOT_FILL_ENTITY_LIST_MAX,
    SLOT_FILL_ENTITY_TEXT_MAX_CHARS,
    SLOT_FILL_NORMALIZED_TEXT_MAX_CHARS,
    SLOT_FILL_UTTERANCE_MAX_CHARS,
    STAFF_MESSAGE_SLOT_PROMPT,
    SYSTEM_CONTROL_SLOT_PROMPT,
    ActionType,
    AgentStateStatus,
    Any,
    Channel,
    Intent,
    LLMJsonParseError,
    NextAction,
    RouteDecision,
    RouterOutput,
    RuntimeTool,
    TaskType,
    _camel_to_snake,
    _enum_text,
    _graph_nodes_type,
    build_emergency_stop_response,
    build_json_messages,
    build_nurse_call_response,
    build_policy_blocked_response,
    build_response_text,
    build_robot_delivery_response,
    build_router_input,
    build_staff_message_response,
    extract_direct_dangerous_object,
    extract_finance_symbol,
    extract_staff_target_role,
    extract_target_object,
    guard_task_intent_pair,
    has_context_reference,
    infer_body_part,
    infer_symptom_message_type,
    infer_symptom_urgency,
    is_context_reference_delivery_text,
    is_current_date_request,
    is_current_time_request,
    is_direct_medical_request,
    is_finance_quote_request,
    is_info_request_text,
    is_personal_memory_recall,
    is_service_complaint_text,
    is_small_talk_text,
    is_symptom_report_text,
    needs_recent_context,
    re,
    requires_staff_message_routing,
    route_override_for_text,
    router_output_from_raw,
    should_repair_nurse_call_to_staff_message,
    time,
    truncate_text,
)


class RoutingNodes:
    _QUICK_BUTTON_CODE_MAP: dict[str, tuple[str, str]] = {
        "CALL_NURSE": (TaskType.NURSE_CALL.value, Intent.CALL_NURSE.value),
        "EMERGENCY_STOP": (TaskType.SYSTEM_CONTROL.value, Intent.EMERGENCY_STOP.value),
    }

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

    def classification_gate(self, state: dict[str, Any]) -> dict[str, Any]:
        """Classify once and collapse slot/planning/action-selection into one gate."""
        override = self._classification_gate_override(state)
        classified = override if override is not None else self.router(state)
        classified = {
            **classified,
            "loop_trace": [*state.get("loop_trace", []), "classification_gate"],
        }
        combined = {**state, **classified}
        return {**classified, **self._classification_completion_update(combined)}

    def classification_finalize(self, state: dict[str, Any]) -> dict[str, Any]:
        """Finish a pending gate after context or memory retrieval without reclassification."""
        update = self._classification_completion_update(state)
        return {
            **self._trace_update(state, "classification_finalize"),
            **update,
        }

    def _classification_gate_override(self, state: dict[str, Any]) -> dict[str, Any] | None:
        text = str(state.get("normalized_text") or state.get("utterance") or "").strip()
        if text not in {"답답해", "그냥 답답해", "마음이 답답해"}:
            return None
        decision = RouteDecision(
            task_type=TaskType.SMALL_TALK.value,
            intent=Intent.SMALL_TALK.value,
            entities={},
            problem_definition="환자가 짧게 정서적 답답함을 표현했다.",
            required_outcome="감정을 짧게 공감하고 자연스럽게 대화를 이어간다.",
            reason="classification_gate:bare_emotional_expression",
        )
        return {
            **self._route_decision_router_update(
                state,
                decision,
                route_override_reason=decision.reason,
            ),
            "latency": {"problemDefinitionLlmMs": 0},
        }

    def _classification_completion_update(self, state: dict[str, Any]) -> dict[str, Any]:
        terminal_states = {
            AgentStateStatus.FALLBACK.value,
            AgentStateStatus.POLICY_BLOCKED.value,
            AgentStateStatus.ERROR.value,
        }
        if state.get("agent_state") in terminal_states:
            return {
                "classification_gate_completed": True,
                "slot_fill_completed": True,
                "planning_required": False,
                "candidate_next_actions": [NextAction.FINAL.value],
                "llm_action_selection_required": False,
                "next_action": NextAction.FINAL.value,
            }
        if state.get("pre_policy_guard_applied"):
            return {
                "classification_gate_completed": True,
                "slot_fill_completed": True,
                "planning_required": False,
                "candidate_next_actions": [NextAction.GET_OBJECT_POLICY.value],
                "llm_action_selection_required": False,
                "next_action": NextAction.GET_OBJECT_POLICY.value,
            }

        required_tools = set(state.get("required_tools", []))
        used_tools = set(state.get("used_tools", []))
        if (
            RuntimeTool.GET_RECENT_CONTEXT.value in required_tools
            and RuntimeTool.GET_RECENT_CONTEXT.value not in used_tools
        ):
            return {
                "classification_gate_completed": False,
                "slot_fill_completed": False,
                "planning_required": False,
                "candidate_next_actions": [NextAction.GET_RECENT_CONTEXT.value],
                "llm_action_selection_required": False,
                "next_action": NextAction.GET_RECENT_CONTEXT.value,
            }
        if (
            RuntimeTool.GET_LONG_TERM_MEMORY.value in required_tools
            and RuntimeTool.GET_LONG_TERM_MEMORY.value not in used_tools
        ):
            return {
                "classification_gate_completed": False,
                "slot_fill_completed": False,
                "planning_required": False,
                "candidate_next_actions": [],
                "llm_action_selection_required": False,
                "next_action": "",
            }

        if self._classification_needs_llm_slot_fill(state):
            slot_update = dict(self.slot_fill(state))
            slot_update.pop("loop_trace", None)
        else:
            raw_slots = self._deterministic_classification_slots(state)
            slot_update = self._slot_state_update(state, raw_slots)
        completed_state = {
            **state,
            **slot_update,
            "planning_required": False,
        }
        selection_update = self._deterministic_action_selection(completed_state)
        update = {
            **slot_update,
            **selection_update,
            "classification_gate_completed": True,
            "slot_fill_completed": True,
            "planning_required": False,
            "llm_action_selection_required": False,
            "plan": self._deterministic_plan(completed_state),
            "latency": {
                **state.get("latency", {}),
                **slot_update.get("latency", {}),
                "slotFillLlmMs": int(
                    slot_update.get("latency", {}).get("slotFillLlmMs", 0) or 0
                ),
                "planningLlmMs": 0,
                "actionSelectionLlmMs": 0,
            },
        }
        if selection_update.get("next_action") == NextAction.FALLBACK.value:
            fallback_state = {**completed_state, **update}
            return {
                **update,
                **self._fallback_final_update(
                    {
                        **fallback_state,
                        "error_code": fallback_state.get("error_code") or "UNKNOWN_INTENT",
                        "error_message": fallback_state.get("error_message")
                        or "요청 의도를 확정하지 못했습니다.",
                    }
                ),
                "next_action": NextAction.FINAL.value,
            }
        return update

    def _classification_needs_llm_slot_fill(self, state: dict[str, Any]) -> bool:
        if state.get("intent") != Intent.INFO_REQUEST.value:
            return False
        return self._rule_based_info_slots(state) is None

    def _deterministic_classification_slots(self, state: dict[str, Any]) -> dict[str, Any]:
        intent = state.get("intent")
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        utterance = str(state.get("utterance") or "")

        if intent == Intent.INFO_REQUEST.value:
            rule_slots = self._rule_based_info_slots(state)
            if rule_slots is not None:
                return rule_slots
            info_kind = entities.get("info_kind") or entities.get("infoKind") or "GENERAL"
            return {
                **entities,
                "query": entities.get("query") or utterance,
                "infoKind": info_kind,
                "requiresWebSearch": info_kind not in {"CURRENT_TIME", "CURRENT_DATE"},
                "missingFields": [],
            }
        if intent == Intent.DELIVER_OBJECT.value:
            return {
                **entities,
                "targetObject": entities.get("target_object")
                or entities.get("targetObject")
                or extract_target_object(utterance),
                "replaceActiveRobotMission": bool(
                    state.get("replace_active_robot_mission")
                    or (
                        "말고" in utterance
                        and self._has_active_robot_mission(state)
                    )
                ),
                "missingFields": [],
            }
        if intent == Intent.SAVE_STAFF_MESSAGE.value:
            return {
                **entities,
                "message": entities.get("message") or utterance,
                "targetRole": entities.get("target_role") or "NURSE",
                "urgency": entities.get("urgency") or state.get("urgency") or "NORMAL",
                "missingFields": [],
            }
        if intent == Intent.CALL_NURSE.value:
            return {
                **entities,
                "callReason": entities.get("call_reason") or utterance,
                "urgency": entities.get("urgency") or state.get("urgency") or "HIGH",
                "missingFields": [],
            }
        if intent == Intent.EMERGENCY_STOP.value:
            return {
                **entities,
                "systemCommand": entities.get("system_command") or "EMERGENCY_STOP",
                "urgency": "EMERGENCY",
                "missingFields": [],
            }
        if intent == Intent.RETURN_HOME.value:
            return {
                **entities,
                "systemCommand": entities.get("system_command") or "RETURN_HOME",
                "missingFields": [],
            }
        return dict(entities)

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
        return self._with_latency(
            state,
            {
                **update,
                "plan": deterministic_plan,
                "latency": {"planningLlmMs": 0},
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
                compacted_value = _graph_nodes_type()._compact_slot_entity_value(value)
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
            "activeMissionSummary": _graph_nodes_type()._compact_slot_payload_summary(
                state.get("active_mission"),
                SLOT_FILL_ACTIVE_STATE_KEYS,
            ),
            "activeNurseCallSummary": _graph_nodes_type()._compact_slot_payload_summary(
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
                _graph_nodes_type()._compact_slot_entity_value(item)
                for item in value[:SLOT_FILL_ENTITY_LIST_MAX]
            ]
            compacted = [item for item in compacted if item not in (None, "", [])]
            if len(value) > SLOT_FILL_ENTITY_LIST_MAX:
                compacted.append(f"...truncatedItems:{len(value) - SLOT_FILL_ENTITY_LIST_MAX}")
            return compacted
        if isinstance(value, dict):
            compacted: dict[str, Any] = {}
            for key, item in list(value.items())[:SLOT_FILL_ENTITY_LIST_MAX]:
                compacted_value = _graph_nodes_type()._compact_slot_entity_value(item)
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
        return _graph_nodes_type()._dedupe_strings(exact_terms), []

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
        if (
            has_context_reference(
                state.get("normalized_text", state.get("utterance", ""))
            )
            and intent
            not in {
                Intent.SAVE_STAFF_MESSAGE.value,
                Intent.CALL_NURSE.value,
                Intent.EMERGENCY_STOP.value,
            }
        ):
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
            if _graph_nodes_type()._is_deterministic_current_info_request(state):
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
        if not _graph_nodes_type()._has_context_reference(text):
            return False
        if not _graph_nodes_type()._route_override_enabled():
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
        return self._with_latency(
            state,
            {
                **update,
                **deterministic_update,
                "next_action": preferred_next_action,
                "llm_action_selection_required": False,
                "latency": {"actionSelectionLlmMs": 0},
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
