from __future__ import annotations

from app.core.node_support import (
    BANNED_COMPLETION_CLAIMS,
    FINAL_ANSWER_INPUT_PREVIEW_MAX_CHARS,
    FINAL_ANSWER_OUTPUT_PREVIEW_MAX_CHARS,
    FINAL_ANSWER_PROMPT,
    FINAL_ANSWER_PROMPT_PREVIEW_MAX_CHARS,
    INFO_ANSWER_POLISH_PROMPT,
    LIGHT_PATH_CLEAR_INFO_REQUEST,
    REFLECTION_PROMPT,
    RESPONSE_FALLBACK_BANNED_PHRASE,
    RESPONSE_FALLBACK_EMPTY,
    RESPONSE_FALLBACK_MODEL_ERROR,
    RESPONSE_MODE_DETERMINISTIC,
    RESPONSE_MODE_FALLBACK_TEMPLATE,
    RESPONSE_MODE_RESPONSE_MODEL,
    SMALL_TALK_RESPONSE_PROMPT,
    AgentStateStatus,
    Any,
    Intent,
    NextAction,
    ReflectionOutput,
    RuntimeTool,
    TaskType,
    _enum_text,
    build_final_answer_input,
    build_info_answer_draft,
    build_json_messages,
    build_response_text,
    json,
    normalize_expected_answer_type,
    re,
    reflection_output_from_raw,
    safe_info_answer_fallback,
    safe_response_text,
    sanitize_info_response_text,
    search_results_need_polish,
    time,
    truncate_text,
    unwrap_response_text,
    validate_info_answer_matches_expected_type,
    validate_polish_preserves_draft_facts,
)


class ResponseNodes:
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
                "loop_count": loop_count,
                "continue_loop": should_retry and next_action != NextAction.FINAL.value,
                "next_action": next_action,
                "reflections": reflections,
                "latency": {"reflectionLlmMs": 0},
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
            self._ensure_llm_call_available(state)
            reflection_result = self._call_async_with_timeout(
                self._reasoning_client().complete_json,
                self._effective_timeout_seconds(
                    state,
                    self.dependencies.settings.llm_timeout_seconds,
                ),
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
                    "final_answer_input": prompt_payload,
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
                "final_answer_input": prompt_payload,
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
                "final_answer_input": final_answer_payload,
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
            info_prompt_input = build_final_answer_input(
                {**state, "response_text": response_text}
            ).model_dump(
                mode="json",
                by_alias=True,
                exclude_none=True,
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
                    "final_answer_input": build_final_answer_input(
                        {**state, "response_text": fallback_response_text}
                    ).model_dump(
                        mode="json",
                        by_alias=True,
                        exclude_none=True,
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
        should_polish = (
            self.dependencies.settings.info_answer_polish_enabled
            or deterministic_draft is None
            or search_results_need_polish(state.get("search_results"))
        )
        if rule_fast_answer and not self.dependencies.settings.info_answer_polish_enabled:
            should_polish = False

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
            info_prompt_input = {
                **build_final_answer_input(
                    {**state, "response_text": response_text}
                ).model_dump(mode="json", by_alias=True, exclude_none=True),
                "deterministicAnswerDraft": response_text,
                "fallbackResponseText": response_text,
                "expectedAnswerType": expected_answer_type,
                "groundedSummary": grounded_summary,
                "bestEvidenceText": grounded_summary or deterministic_draft,
            }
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
                "final_answer_input": info_prompt_input,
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
    def _safe_response_text(response_text: Any, fallback_response_text: str) -> str:
        return safe_response_text(response_text, fallback_response_text)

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
