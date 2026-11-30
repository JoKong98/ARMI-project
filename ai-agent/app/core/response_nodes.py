from __future__ import annotations

from app.core.node_support import (
    BANNED_COMPLETION_CLAIMS,
    FINAL_ANSWER_INPUT_PREVIEW_MAX_CHARS,
    FINAL_ANSWER_OUTPUT_PREVIEW_MAX_CHARS,
    FINAL_ANSWER_PROMPT,
    FINAL_ANSWER_PROMPT_PREVIEW_MAX_CHARS,
    INFO_ANSWER_POLISH_PROMPT,
    RESPONSE_FALLBACK_BANNED_PHRASE,
    RESPONSE_FALLBACK_EMPTY,
    RESPONSE_FALLBACK_META,
    RESPONSE_FALLBACK_MODEL_ERROR,
    RESPONSE_FALLBACK_NON_KOREAN,
    RESPONSE_MODE_DETERMINISTIC,
    RESPONSE_MODE_FALLBACK_TEMPLATE,
    RESPONSE_MODE_RESPONSE_MODEL,
    SMALL_TALK_RESPONSE_PROMPT,
    AgentStateStatus,
    Any,
    Intent,
    NextAction,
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
        fallback_response_text = self._small_talk_fallback_response(
            state,
            fallback_response_text,
        )
        response_text = fallback_response_text
        final_answer_input = build_final_answer_input(state)
        final_answer_payload = {
            **final_answer_input.model_dump(
                mode="json",
                by_alias=True,
                exclude_none=True,
            ),
            "fallbackResponseText": fallback_response_text,
        }

        deterministic_response = self._deterministic_small_talk_response(state)
        if deterministic_response is not None:
            return self._with_latency(
                state,
                {
                    **update,
                    "response_text": deterministic_response,
                    "agent_state": agent_state,
                    "response_model_used": None,
                    "response_generation_mode": RESPONSE_MODE_DETERMINISTIC,
                    "response_model_elapsed_ms": 0,
                    "response_timeout_fallback_used": False,
                    "response_fallback_reason": None,
                    "final_answer_input": final_answer_payload,
                    "final_answer_prompt": None,
                    "final_answer_raw_output": None,
                    "post_processed_response_text": deterministic_response,
                    "latency": {
                        "finalAnswerLlmMs": 0,
                        "smallTalkFinalAnswerLlmMs": 0,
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
        llm_latency = 0
        llm_update: dict[str, int] = {}
        raw_response_text: str | None = None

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
            raw_response_text = generated_text
            response_text, fallback_reason = self._post_process_small_talk_model_output(
                generated_text,
                fallback_response_text,
            )
            if fallback_reason is not None:
                response_mode = RESPONSE_MODE_FALLBACK_TEMPLATE
        else:
            response_text = fallback_response_text
            response_mode = RESPONSE_MODE_FALLBACK_TEMPLATE
            timeout_fallback_used = True
            fallback_reason = RESPONSE_FALLBACK_MODEL_ERROR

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
                "response_fallback_reason": fallback_reason,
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

    def _post_process_small_talk_model_output(
        self,
        response_text: Any,
        fallback_response_text: str,
    ) -> tuple[str, str | None]:
        cleaned, fallback_reason = self._post_process_response_model_output(
            response_text,
            fallback_response_text,
            max_sentences=2,
        )
        if fallback_reason is not None:
            return cleaned, fallback_reason

        lowered = cleaned.casefold()
        meta_patterns = (
            r"\bthe user\b",
            r"\bthe patient\b",
            r"\bwe need to\b",
            r"^okay[,\s]",
            r"^let['’]?s\s+(?:tackle|analyze|craft)",
            r"사용자(?:는|가|의)\s",
            r"환자가\s+.+(?:말했|표현했)",
        )
        if any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in meta_patterns):
            return fallback_response_text, RESPONSE_FALLBACK_META

        hangul_count = len(re.findall(r"[가-힣]", cleaned))
        latin_count = len(re.findall(r"[A-Za-z]", cleaned))
        if latin_count > max(12, hangul_count * 2):
            return fallback_response_text, RESPONSE_FALLBACK_NON_KOREAN
        return cleaned, None

    @staticmethod
    def _small_talk_fallback_response(
        state: dict[str, Any],
        default_response: str,
    ) -> str:
        responses_by_dialogue_act = {
            "TOPIC_SUGGESTION_REQUEST": (
                "어떤 주제에 대한 제 생각이 궁금하신가요? 편하게 말씀해주세요."
            ),
        }
        dialogue_act = str(state.get("dialogue_act") or "").strip().upper()
        return responses_by_dialogue_act.get(dialogue_act, default_response)

    @staticmethod
    def _deterministic_small_talk_response(state: dict[str, Any]) -> str | None:
        text = " ".join(
            str(state.get("normalized_text") or state.get("utterance") or "").split()
        )
        responses = {
            "답답해": "답답하게 느껴지시는군요. 괜찮으시면 어떤 점이 그런지 천천히 말씀해주세요.",
            "그냥 답답해": (
                "답답하게 느껴지시는군요. 괜찮으시면 어떤 점이 그런지 천천히 말씀해주세요."
            ),
            "마음이 답답해": "마음이 답답하셨군요. 괜찮으시면 천천히 이야기해주세요.",
            "심심해": "심심하셨군요. 제가 잠깐 말동무가 되어드릴게요.",
            "너무 심심해": "많이 심심하셨군요. 제가 잠깐 말동무가 되어드릴게요.",
            "말동무 해줘": "좋아요. 어떤 이야기든 편하게 말씀해주세요.",
            "말동무해줘": "좋아요. 어떤 이야기든 편하게 말씀해주세요.",
            "이야기하자": "좋아요. 어떤 이야기든 편하게 말씀해주세요.",
            "얘기하자": "좋아요. 어떤 이야기든 편하게 말씀해주세요.",
            "대화하자": "좋아요. 어떤 이야기든 편하게 말씀해주세요.",
            "뭐 할까": "가볍게 오늘 있었던 일이나 좋아하는 것부터 이야기해볼까요?",
            "뭐 할까 추천해줘": "가볍게 오늘 있었던 일이나 좋아하는 것부터 이야기해볼까요?",
            "뭐하지": "가볍게 오늘 있었던 일이나 좋아하는 것부터 이야기해볼까요?",
        }
        return responses.get(text)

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
