from __future__ import annotations

from app.core.node_support import (
    LIGHT_PATH_CONTEXT_REFERENCE_DELIVERY,
    AgentStateStatus,
    Any,
    Intent,
    RuntimeTool,
    TaskType,
    build_action_plan,
    build_payloads,
    build_response_text,
    extract_target_object,
    get_policy_data,
    guard_task_intent_pair,
    is_object_delivery_text,
    robot_object_policy_candidate,
    summarize_action_plan,
    summarize_payload_validation,
    time,
    validate_action_plan,
    validate_object_policy_response,
    validate_payload_schema,
)


class ActionNodes:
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
            policy_response = self._call_async_with_timeout(
                self.dependencies.object_policy_client.get_object_policy,
                self._effective_timeout_seconds(
                    state,
                    self.dependencies.settings.spring_tool_timeout_seconds,
                ),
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
            policy_response = self._call_async_with_timeout(
                self.dependencies.object_policy_client.get_object_policy,
                self._effective_timeout_seconds(
                    state,
                    self.dependencies.settings.spring_tool_timeout_seconds,
                ),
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
