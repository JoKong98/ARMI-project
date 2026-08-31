from __future__ import annotations

from app.core.node_support import (
    CURRENT_INFO_SEARCH_TOPIC_HINTS,
    INFO_DOMAIN_RULES,
    INFO_EXPECTED_TYPE_RULES,
    INFO_REQUEST_ANSWERABILITY_HINTS,
    INFO_REQUEST_SEARCH_STOPWORDS,
    INFO_SEARCH_INTERROGATIVE_PARTICLE_TERMS,
    INFO_SEARCH_PROTECTED_KEYWORDS,
    INFO_SEARCH_VALIDATION_PROMPT,
    KST_LOCALE,
    KST_TIMEZONE,
    KST_TIMEZONE_NAME,
    PROGRESS_STATE_PROCESSING,
    PROGRESS_STATE_SEARCHING,
    RULE_BASED_EXPECTED_TYPE_RULES,
    RULE_BASED_INFO_DOMAIN_RULES,
    SEARCH_PLAN_MAX_CANDIDATES,
    SEARCH_QUERY_CURRENT_TIME_HINTS,
    SEARCH_QUERY_MAX_CHARS,
    SEARCH_QUERY_NEWS_HINTS,
    SEARCH_QUERY_PREFIX_PATTERNS,
    SEARCH_QUERY_RECENCY_HINTS,
    SEARCH_QUERY_SUFFIX_PATTERNS,
    SOURCE_POLICIES,
    WEB_SEARCH_INTERIM_RESPONSE,
    AgentStateStatus,
    Any,
    Intent,
    LLMCallBudgetExceeded,
    NextAction,
    RuntimeTool,
    SearchFallbackReason,
    SearchPlan,
    SearchValidation,
    TaskType,
    _graph_nodes_type,
    build_info_request_fallback_text,
    build_json_messages,
    build_response_text,
    datetime,
    extract_finance_symbol,
    filter_excluded_results,
    is_current_date_request,
    is_current_time_request,
    is_current_web_info_request,
    is_finance_quote_request,
    logger,
    needs_recent_context,
    normalize_expected_answer_type,
    normalize_policy_tier,
    re,
    select_source_policy,
    source_policy_payload,
    summarize_search_results,
    time,
    timedelta,
    truncate_text,
)


class InfoNodes:
    def internal_tool_execution(self, state: dict[str, Any]) -> dict[str, Any]:
        update = self._trace_update(state, "internal_tool_execution")
        if (
            state.get("next_action") != NextAction.WEB_SEARCH.value
            and RuntimeTool.WEB_SEARCH.value not in state.get("required_tools", [])
        ):
            return update
        if RuntimeTool.WEB_SEARCH.value in state.get("used_tools", []):
            return update

        if self._info_request_needs_context_clarification(state):
            return {
                **update,
                **self._fallback_update(
                    state,
                    "INFO_REQUEST_CONTEXT_REQUIRED",
                    "Recent context is required before searching.",
                    validation="ERROR",
                ),
                "task_type": TaskType.INFO_REQUEST.value,
                "intent": Intent.INFO_REQUEST.value,
                "response_text": self._info_request_clarification_text(state, None),
                "search_attempt_count": 0,
                "search_queries_tried": [],
                "search_validation": {
                    "needsContext": True,
                    "needsClarification": True,
                    "reason": "recent context missing for follow-up information question",
                },
                "progress_state": PROGRESS_STATE_PROCESSING,
                "interim_response_text": WEB_SEARCH_INTERIM_RESPONSE,
            }

        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        normalized_query = self._normalize_info_request_query(
            str(entities.get("query") or state.get("utterance") or ""),
            info_kind=str(entities.get("info_kind") or entities.get("infoKind") or ""),
        )
        base_payload = {
            "requestId": state["request_id"],
            "sessionId": state["session_id"],
            "patientId": state["patient_id"],
            "query": normalized_query or state.get("utterance"),
            "metadata": self._search_metadata(state),
        }
        search_topic = self._normalize_search_topic(
            entities.get("search_topic") or entities.get("searchTopic")
        )
        if not search_topic and self._looks_like_news_info_request(
            state,
            normalized_query or str(state.get("utterance") or ""),
        ):
            search_topic = "news"
        if search_topic:
            base_payload["topic"] = search_topic
        search_time_range = self._coerce_optional_string(
            entities.get("search_time_range") or entities.get("searchTimeRange")
        )
        if search_topic == "news" and not search_time_range:
            search_time_range = "day"
        if search_time_range:
            base_payload["timeRange"] = search_time_range
        search_plan = self._build_search_plan(
            state,
            entities=entities,
            base_payload=base_payload,
        )
        if search_plan.get("country"):
            base_payload["country"] = search_plan.get("country")
        if search_plan.get("expectedAnswerType"):
            base_payload["expectedAnswerType"] = search_plan.get("expectedAnswerType")
        elif search_plan.get("expected_answer_type"):
            base_payload["expectedAnswerType"] = search_plan.get("expected_answer_type")
        if search_plan.get("language"):
            base_payload["language"] = search_plan.get("language")
        if search_plan.get("domainCategory"):
            base_payload["domainCategory"] = search_plan.get("domainCategory")
        update = {
            **update,
            **self._used_tool_update(state, RuntimeTool.WEB_SEARCH.value),
            "progress_state": PROGRESS_STATE_SEARCHING,
            "interim_response_text": WEB_SEARCH_INTERIM_RESPONSE,
            "search_plan": search_plan,
        }
        search_attempt_count = 0
        rewritten_search_query: str | None = None
        search_queries_tried: list[str] = []
        llm_trace = state.get("llm_trace", [])
        llm_call_count = state.get("llm_call_count", 0)
        search_debug: list[dict[str, Any]] = []
        last_validation: dict[str, Any] | None = None
        last_payload = dict(base_payload)
        last_result: dict[str, Any] = {
            "success": False,
            "provider": "tavily",
            "query": "",
            "answer": None,
            "results": [],
            "error": "NO_QUERY_ATTEMPTED",
        }
        try:
            candidate_queries: list[tuple[str, str]] = [
                (self._coerce_optional_string(query) or "", "originalSearchPlan")
                for query in search_plan.get("queries") or []
            ]
            candidate_queries = [
                (query, source)
                for query, source in candidate_queries
                if query
            ]
            attempted_query_keys: set[str] = set()
            previous_validation: dict[str, Any] | None = None

            while candidate_queries and search_attempt_count < SEARCH_PLAN_MAX_CANDIDATES:
                current_query, retry_source = candidate_queries.pop(0)
                if not current_query:
                    continue

                query_key = self._search_attempt_key(current_query, retry_source)
                if query_key in attempted_query_keys:
                    continue

                search_attempt_count += 1
                attempted_query_keys.add(query_key)
                payload = self._rebuild_search_payload(
                    base_payload=base_payload,
                    query=current_query,
                    search_plan=search_plan,
                    recovery_plan=(
                        previous_validation.get("recovery_search_plan") if previous_validation is not None else None
                    ),
                    retry_source=retry_source,
                )
                last_payload = payload
                search_queries_tried.append(current_query)
                timeout_budget = self._timeout_budget_snapshot(state)
                logger.info(
                    "Agent timeout budgets before web search: agent_total_timeout=%s web_search_timeout=%s validation_timeout=%s agent_elapsed_ms=%s agent_remaining_ms=%s attempt=%s query=%s",
                    timeout_budget["agent_total_timeout_seconds"],
                    timeout_budget["web_search_timeout_seconds"],
                    timeout_budget["validation_timeout_seconds"],
                    timeout_budget["agent_elapsed_ms"],
                    timeout_budget["agent_remaining_ms"],
                    search_attempt_count,
                    current_query,
                )
                search_started_at = time.perf_counter()
                try:
                    result = self._call_async_with_timeout(
                        self.dependencies.web_search_client.search,
                        self._effective_timeout_seconds(
                            state,
                            self.dependencies.settings.web_search_timeout_seconds,
                        ),
                        payload,
                    )
                except TimeoutError:
                    logger.warning(
                        "Web search timeout: elapsed_ms=%s web_search_timeout=%s agent_remaining_ms_before_search=%s attempt=%s query=%s",
                        _graph_nodes_type()._elapsed_ms(search_started_at),
                        timeout_budget["web_search_timeout_seconds"],
                        timeout_budget["agent_remaining_ms"],
                        search_attempt_count,
                        current_query,
                    )
                    raise
                last_result = result
                if isinstance(result, dict):
                    result = self._filter_search_result_by_source_policy(result, payload)
                    last_result = result
                search_elapsed_ms = _graph_nodes_type()._elapsed_ms(search_started_at)
                logger.info(
                    "Web search completed: elapsed_ms=%s web_search_timeout=%s agent_remaining_ms_before_search=%s attempt=%s query=%s",
                    search_elapsed_ms,
                    timeout_budget["web_search_timeout_seconds"],
                    timeout_budget["agent_remaining_ms"],
                    search_attempt_count,
                    current_query,
                )
                validation_started_at = time.perf_counter()
                validation, trace_entry, llm_error = self._assess_info_search_result(
                    {**state, "llm_call_count": llm_call_count},
                    query=current_query,
                    search_results=result,
                )
                validation_elapsed_ms = _graph_nodes_type()._elapsed_ms(validation_started_at)
                logger.info(
                    "Search validation completed: elapsed_ms=%s validation_timeout=%s attempt=%s query=%s",
                    validation_elapsed_ms,
                    timeout_budget["validation_timeout_seconds"],
                    search_attempt_count,
                    current_query,
                )
                llm_budget_exhausted = isinstance(llm_error, LLMCallBudgetExceeded)
                if trace_entry and not llm_budget_exhausted:
                    llm_trace = [*llm_trace, trace_entry]
                    llm_call_count = min(
                        self.dependencies.settings.max_llm_call_count,
                        llm_call_count + 1,
                    )
                if llm_error is not None:
                    if self._is_search_timeout_error(llm_error):
                        logger.warning(
                            "Search validation timeout: elapsed_ms=%s validation_timeout=%s attempt=%s query=%s",
                            validation_elapsed_ms,
                            timeout_budget["validation_timeout_seconds"],
                            search_attempt_count,
                            current_query,
                        )
                    self._ignore_llm_error(llm_error)
                if (
                    llm_budget_exhausted
                    and previous_validation is not None
                    and not self._info_search_result_is_usable(validation)
                ):
                    validation = previous_validation
                last_validation = validation
                if isinstance(result, dict):
                    result = self._search_results_with_validation_answer_fields(result, validation, payload)
                    last_result = result
                results = result.get("results") if isinstance(result, dict) else []
                result_count = len(results) if isinstance(results, list) else 0
                result_preview = []
                if isinstance(results, list):
                    for item in results[:2]:
                        if not isinstance(item, dict):
                            continue
                        result_preview.append(
                            {
                                "title": truncate_text(item.get("title"), max_chars=140),
                                "snippet": truncate_text(item.get("snippet"), max_chars=180),
                            }
                        )
                previous_failure_type = None
                previous_bad_matches = []
                previous_missing_concepts = []
                if previous_validation is not None:
                    previous_failure_type = previous_validation.get("failure_type")
                    previous_bad_matches = previous_validation.get("bad_matches") or []
                    previous_missing_concepts = previous_validation.get("missing_concepts") or []
                provider_metadata = result.get("metadata") if isinstance(result, dict) else {}
                provider_internal_metadata = (
                    provider_metadata.get("internalMetadata")
                    if isinstance(provider_metadata, dict)
                    and isinstance(provider_metadata.get("internalMetadata"), dict)
                    else {}
                )
                search_debug.append(
                    {
                        "attempt": search_attempt_count,
                        "query": current_query,
                        "search_elapsed_ms": search_elapsed_ms,
                        "validation_elapsed_ms": validation_elapsed_ms,
                        "timeout_budget": timeout_budget,
                        "result_count": result_count,
                        "provider": result.get("provider") if isinstance(result, dict) else None,
                        "search_summary": summarize_search_results(result),
                        "top_results": result_preview,
                        "validation": {
                            "is_relevant": bool(validation.get("is_relevant")),
                            "is_answerable": bool(validation.get("is_answerable")),
                            "needs_context": bool(validation.get("needs_context")),
                            "needs_clarification": bool(validation.get("needs_clarification")),
                            "failure_type": validation.get("failure_type"),
                            "should_retry": bool(validation.get("should_retry")),
                            "final_fallback_reason": validation.get("final_fallback_reason"),
                            "decisive": bool(validation.get("decisive")),
                            "validation_mode": validation.get("validation_mode"),
                            "reason": validation.get("reason"),
                            "rewrite_query": self._coerce_optional_string(validation.get("rewrite_query")),
                            "missing_concepts": validation.get("missing_concepts", []),
                            "bad_matches": validation.get("bad_matches", []),
                        },
                        "internalMetadata": {
                            **provider_internal_metadata,
                            "retrySource": retry_source,
                            "recoveryApplied": retry_source == "recoverySearchPlan",
                            "previousFailureType": previous_failure_type,
                            "previousBadMatches": previous_bad_matches,
                            "previousMissingConcepts": previous_missing_concepts,
                            "executedQuery": current_query,
                            "country": payload.get("country"),
                            "includeDomainsApplied": payload.get("includeDomainsApplied")
                            or payload.get("includeDomains")
                            or [],
                            "excludeDomainsApplied": payload.get("excludeDomainsApplied")
                            or payload.get("excludeDomains")
                            or [],
                        },
                    }
                )

                if self._info_search_result_is_usable(validation):
                    return {
                        **update,
                        "search_payload": payload,
                        "search_results": result,
                        "search_summary": summarize_search_results(result),
                        "search_attempt_count": search_attempt_count,
                        "rewritten_search_query": rewritten_search_query,
                        "search_queries_tried": search_queries_tried,
                        "search_validation": validation,
                        "search_debug": search_debug,
                        "llm_trace": llm_trace,
                        "llm_call_count": llm_call_count,
                        "tool_results": self._tool_result_update(
                            state,
                            RuntimeTool.WEB_SEARCH.value,
                            result,
                        ),
                    }

                if llm_budget_exhausted:
                    break

                if not bool(validation.get("should_retry")):
                    if self._should_try_planned_backup_before_fallback(
                        validation=validation,
                        search_plan=search_plan,
                        candidate_queries=candidate_queries,
                        result_count=result_count,
                    ):
                        previous_validation = validation
                        continue
                    source_policy_retry = self._build_source_policy_retry_queries(
                        current_query=current_query,
                        payload=payload,
                        validation=validation,
                    )
                    if source_policy_retry:
                        existing_query_keys = {
                            self._search_attempt_key(item[0], item[1])
                            for item in candidate_queries
                        } | attempted_query_keys
                        retry_query_items = [
                            item
                            for item in source_policy_retry
                            if self._search_attempt_key(item[0], item[1])
                            not in existing_query_keys
                        ]
                        if retry_query_items:
                            candidate_queries = retry_query_items + candidate_queries
                            previous_validation = validation
                            continue
                    break

                if self._should_continue_with_planned_search_candidate(
                    validation=validation,
                    candidate_queries=candidate_queries,
                ):
                    previous_validation = validation
                    continue

                retry_queries = self._build_retry_queries(
                    current_query=current_query,
                    search_plan=search_plan,
                    validation=validation,
                )
                source_policy_retry = self._build_source_policy_retry_queries(
                    current_query=current_query,
                    payload=payload,
                    validation=validation,
                )
                if source_policy_retry:
                    retry_queries = source_policy_retry + retry_queries
                existing_query_keys = {
                    self._search_attempt_key(item[0], item[1]) for item in candidate_queries
                } | attempted_query_keys
                retry_query_items: list[tuple[str, str]] = []
                for retry_query, retry_query_source in retry_queries:
                    normalized_retry_key = self._search_attempt_key(
                        retry_query,
                        retry_query_source,
                    )
                    if not normalized_retry_key:
                        continue
                    if normalized_retry_key in existing_query_keys:
                        continue
                    if retry_query_source == "rewriteQuery":
                        rewritten_search_query = retry_query
                    retry_query_items.append((retry_query, retry_query_source))
                    existing_query_keys.add(normalized_retry_key)
                if not retry_query_items:
                    for retry_query, retry_query_source in self._build_source_policy_retry_queries(
                        current_query=current_query,
                        payload=payload,
                        validation=validation,
                    ):
                        normalized_retry_key = self._search_attempt_key(
                            retry_query,
                            retry_query_source,
                        )
                        if normalized_retry_key and normalized_retry_key not in existing_query_keys:
                            retry_query_items.append((retry_query, retry_query_source))
                            existing_query_keys.add(normalized_retry_key)
                candidate_queries = retry_query_items + candidate_queries

                previous_validation = validation

            return self._info_search_fallback_update(
                state,
                update=update,
                search_results=last_result,
                search_payload=last_payload,
                search_attempt_count=search_attempt_count,
                rewritten_search_query=rewritten_search_query,
                search_queries_tried=search_queries_tried,
                validation=last_validation or {},
                search_debug=search_debug,
                llm_trace=llm_trace,
                llm_call_count=llm_call_count,
            )
        except Exception as exc:
            result = {
                "success": False,
                "query": last_payload.get("query", ""),
                "error": str(exc),
            }
            last_validation = self._preserve_info_search_fallback_reason(
                validation=last_validation,
                search_results=result,
                search_attempt_count=search_attempt_count,
                error=exc,
            )
            search_debug = self._search_debug_with_fallback_reason(
                search_debug,
                self._coerce_optional_string(
                    last_validation.get("final_fallback_reason")
                    if isinstance(last_validation, dict)
                    else None
                ),
            )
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
            response_text, info_fallback_reason = self._info_request_fallback_response_text(
                state,
                validation=last_validation,
                search_attempt_count=search_attempt_count,
            )
            if fallback_intent != Intent.INFO_REQUEST.value:
                response_text = build_response_text(
                    {
                        **state,
                        "agent_state": AgentStateStatus.FALLBACK.value,
                        "error_code": "WEB_SEARCH_FAILED",
                    }
                )
                info_fallback_reason = None
            return {
                **update,
                **self._fallback_update(state, "WEB_SEARCH_FAILED", str(exc), validation="ERROR"),
                "task_type": fallback_task_type,
                "intent": fallback_intent,
                "search_results": result,
                "search_payload": last_payload,
                "search_attempt_count": search_attempt_count,
                "rewritten_search_query": rewritten_search_query,
                "search_queries_tried": search_queries_tried,
                "search_validation": last_validation,
                "info_fallback_reason": info_fallback_reason,
                "search_debug": search_debug,
                "llm_trace": llm_trace,
                "llm_call_count": llm_call_count,
                "tool_results": self._tool_result_update(
                    state,
                    RuntimeTool.WEB_SEARCH.value,
                    result,
                ),
                "response_text": response_text,
            }

    def _assess_info_search_result(
        self,
        state: dict[str, Any],
        *,
        query: str,
        search_results: dict[str, Any],
    ) -> tuple[dict[str, Any], dict[str, Any] | None, Exception | None]:
        deterministic = self._deterministic_info_search_assessment(
            state,
            query=query,
            search_results=search_results,
        )
        if deterministic.get("decisive"):
            return deterministic, None, None

        payload = self._info_search_validation_payload(
            state,
            query=query,
            search_results=search_results,
            deterministic=deterministic,
        )
        raw_result, trace_entry, llm_error = self._call_llm_json_with_trace(
            state,
            node_name="info_search_validation",
            schema_name="info_search_validation",
            client=self._reasoning_client(),
            messages=build_json_messages(
                INFO_SEARCH_VALIDATION_PROMPT,
                payload,
                node_name="info_search_validation",
            ),
            timeout_seconds=self.dependencies.settings.validation_timeout_seconds,
        )
        normalized = self._normalize_info_search_validation(
            raw_result or {},
            deterministic=deterministic,
            query=query,
            state=state,
        )
        return normalized, trace_entry, llm_error

    def _info_search_validation_payload(
        self,
        state: dict[str, Any],
        *,
        query: str,
        search_results: dict[str, Any],
        deterministic: dict[str, Any],
    ) -> dict[str, Any]:
        results = search_results.get("results") if isinstance(search_results, dict) else []
        compact_results: list[dict[str, Any]] = []
        if isinstance(results, list):
            for item in results[:3]:
                if not isinstance(item, dict):
                    continue
                compact_results.append(
                    {
                        "title": truncate_text(item.get("title"), max_chars=120),
                        "snippet": truncate_text(item.get("snippet"), max_chars=220),
                    }
                )
        return {
            "utterance": state.get("utterance"),
            "searchQuery": query,
            "infoKind": (
                state.get("entities", {}).get("info_kind")
                if isinstance(state.get("entities"), dict)
                else None
            ),
            "searchPlan": state.get("search_plan"),
            "expectedAnswerType": (
                state.get("search_plan", {}).get("expectedAnswerType")
                if isinstance(state.get("search_plan"), dict)
                else None
            ),
            "domainCategory": (
                state.get("search_plan", {}).get("domainCategory")
                if isinstance(state.get("search_plan"), dict)
                else None
            ),
            "recentContextSummary": state.get("context_summary"),
            "recentContextAvailable": bool(state.get("recent_context")),
            "searchSummary": summarize_search_results(search_results),
            "searchResults": compact_results,
            "deterministicCheck": {
                "anchorTerms": deterministic.get("anchor_terms", []),
                "matchedAnchorTerms": deterministic.get("matched_anchor_terms", []),
                "requestedDates": deterministic.get("requested_dates", []),
                "resultDates": deterministic.get("result_dates", []),
                "dateMatched": deterministic.get("date_matched"),
                "weatherLikeQuery": deterministic.get("weather_like_query", False),
                "financeQuoteQuery": deterministic.get("finance_quote_query", False),
                "preliminaryReason": deterministic.get("reason"),
            },
        }

    def _search_results_with_validation_answer_fields(
        self,
        search_results: dict[str, Any],
        validation: dict[str, Any],
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        enriched = dict(search_results)
        for source_key, target_key in (
            ("grounded_summary", "groundedSummary"),
            ("groundedSummary", "groundedSummary"),
            ("direct_answer", "directAnswer"),
            ("directAnswer", "directAnswer"),
            ("expected_answer_type", "expectedAnswerType"),
            ("expectedAnswerType", "expectedAnswerType"),
        ):
            value = validation.get(source_key)
            if isinstance(value, str) and value.strip():
                enriched[target_key] = value.strip()
        if payload.get("expectedAnswerType") and not enriched.get("expectedAnswerType"):
            enriched["expectedAnswerType"] = payload.get("expectedAnswerType")
        if payload.get("domainCategory") and not enriched.get("domainCategory"):
            enriched["domainCategory"] = payload.get("domainCategory")
        return enriched

    def _deterministic_info_search_assessment(
        self,
        state: dict[str, Any],
        *,
        query: str,
        search_results: dict[str, Any],
    ) -> dict[str, Any]:
        if self._info_request_needs_context_clarification(state):
            clarification = self._info_request_clarification_text(state, None)
            return {
                "is_relevant": False,
                "is_answerable": False,
                "needs_clarification": True,
                "needs_context": True,
                "clarification_question": clarification,
                "rewrite_query": None,
                "reason": "recent context missing for follow-up information question",
                "decisive": True,
            }

        content = self._search_result_corpus(search_results)
        weather_like_query = self._looks_like_weather_query_text(query)
        finance_quote_query = self._looks_like_finance_quote_query(state, query)
        requested_dates = self._requested_info_dates(state, query=query)
        requested_at = self._requested_datetime(state)
        result_dates = self._search_result_dates(
            content,
            reference_year=requested_at.year,
            reference_month=requested_at.month,
        )
        date_matched = bool(requested_dates and result_dates and requested_dates & result_dates)
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        anchor_terms = self._info_request_anchor_terms(query)
        exact_anchor_terms = self._info_request_anchor_terms(
            " ".join(self._normalize_string_list(entities.get("exact_terms") or entities.get("exactTerms")))
        )
        alias_anchor_terms = self._info_request_anchor_terms(
            " ".join(self._normalize_string_list(entities.get("alias_terms") or entities.get("aliasTerms")))
        )
        anchor_terms = self._dedupe_strings(anchor_terms + exact_anchor_terms + alias_anchor_terms)
        matched_anchor_terms = [term for term in anchor_terms if term in content]

        if not content:
            error_code = self._coerce_optional_string(search_results.get("error"))
            failure_type = (
                "SEARCH_RESULT_UNTRUSTED"
                if error_code == "SEARCH_RESULT_UNTRUSTED"
                else "SEARCH_NO_RESULTS"
            )
            return {
                "is_relevant": False,
                "is_answerable": False,
                "needs_clarification": False,
                "needs_context": False,
                "clarification_question": None,
                "rewrite_query": None,
                "reason": "search results do not contain usable text",
                "failure_type": failure_type,
                "should_retry": True,
                "decisive": False,
                "anchor_terms": anchor_terms,
                "matched_anchor_terms": matched_anchor_terms,
                "requested_dates": sorted(requested_dates),
                "result_dates": sorted(result_dates),
                "date_matched": date_matched if requested_dates and result_dates else None,
                "weather_like_query": weather_like_query,
                "finance_quote_query": finance_quote_query,
            }

        if (
            requested_dates
            and result_dates
            and not date_matched
            and finance_quote_query
            and self._finance_quote_target_matches(
                query,
                content,
                anchor_terms=anchor_terms,
            )
            and self._looks_like_finance_quote_answerable_text(content, anchor_terms=[])
        ):
            return {
                "is_relevant": True,
                "is_answerable": True,
                "needs_clarification": False,
                "needs_context": False,
                "clarification_question": None,
                "rewrite_query": None,
                "reason": "finance quote result contains the requested entity and a numeric price candidate; page dates can be unrelated",
                "decisive": False,
                "anchor_terms": anchor_terms,
                "matched_anchor_terms": matched_anchor_terms,
                "requested_dates": sorted(requested_dates),
                "result_dates": sorted(result_dates),
                "date_matched": False,
                "weather_like_query": weather_like_query,
                "finance_quote_query": finance_quote_query,
            }

        if requested_dates and result_dates and not date_matched:
            return {
                "is_relevant": False,
                "is_answerable": False,
                "needs_clarification": False,
                "needs_context": False,
                "clarification_question": None,
                "rewrite_query": None,
                "reason": "search result date does not match the requested date",
                "failure_type": "DATE_MISMATCH",
                "should_retry": True,
                "decisive": True,
                "anchor_terms": anchor_terms,
                "matched_anchor_terms": matched_anchor_terms,
                "requested_dates": sorted(requested_dates),
                "result_dates": sorted(result_dates),
                "date_matched": False,
                "weather_like_query": weather_like_query,
                "finance_quote_query": finance_quote_query,
            }

        if anchor_terms and not matched_anchor_terms:
            if finance_quote_query and self._finance_quote_target_matches(
                query,
                content,
                anchor_terms=anchor_terms,
            ):
                if self._looks_like_finance_quote_answerable_text(content, anchor_terms=[]):
                    return {
                        "is_relevant": True,
                        "is_answerable": True,
                        "needs_clarification": False,
                        "needs_context": False,
                        "clarification_question": None,
                        "rewrite_query": None,
                        "reason": "finance quote result contains the requested entity and a numeric price candidate",
                        "decisive": False,
                        "anchor_terms": anchor_terms,
                        "matched_anchor_terms": matched_anchor_terms,
                        "weather_like_query": weather_like_query,
                        "finance_quote_query": finance_quote_query,
                    }
                code_retry_query = self._finance_code_retry_query(query, content)
                if code_retry_query:
                    return {
                        "is_relevant": True,
                        "is_answerable": False,
                        "needs_clarification": False,
                        "needs_context": False,
                        "clarification_question": None,
                        "rewrite_query": code_retry_query,
                        "reason": "finance quote result identifies a market code but lacks a reliable current price",
                        "failure_type": "ANSWER_EXTRACTION_FAILED",
                        "should_retry": True,
                        "decisive": False,
                        "anchor_terms": anchor_terms,
                        "matched_anchor_terms": matched_anchor_terms,
                        "weather_like_query": weather_like_query,
                        "finance_quote_query": finance_quote_query,
                    }
                return {
                    "is_relevant": True,
                    "is_answerable": False,
                    "needs_clarification": False,
                    "needs_context": False,
                    "clarification_question": None,
                    "rewrite_query": None,
                    "reason": "finance quote result matches the target but lacks a reliable current price",
                    "failure_type": "ANSWER_EXTRACTION_FAILED",
                    "should_retry": True,
                    "raw_content_retry": "needed",
                    "decisive": False,
                    "anchor_terms": anchor_terms,
                    "matched_anchor_terms": matched_anchor_terms,
                    "weather_like_query": weather_like_query,
                    "finance_quote_query": finance_quote_query,
                }
            if self._looks_like_sports_query_text(query) and (
                any(hint in content for hint in ("경기", "결과", "점수", "스코어", "승", "패", "무", "시즌"))
                or re.search(r"\b\d+\s*[:\-]\s*\d+\b", content)
            ):
                return {
                    "is_relevant": True,
                    "is_answerable": True,
                    "needs_clarification": False,
                    "needs_context": False,
                    "clarification_question": None,
                    "rewrite_query": None,
                    "reason": "sports result query has game/score signals in search content",
                    "decisive": False,
                    "anchor_terms": anchor_terms,
                    "matched_anchor_terms": matched_anchor_terms,
                    "weather_like_query": weather_like_query,
                    "finance_quote_query": finance_quote_query,
                }
            return {
                "is_relevant": False,
                "is_answerable": False,
                "needs_clarification": True,
                "needs_context": False,
                "clarification_question": self._info_request_clarification_text(state, None),
                "rewrite_query": None,
                "reason": "search results do not match the main target in the query",
                "decisive": False,
                "anchor_terms": anchor_terms,
                "matched_anchor_terms": matched_anchor_terms,
                "weather_like_query": weather_like_query,
                "finance_quote_query": finance_quote_query,
            }

        if weather_like_query and not self._looks_like_weather_answerable_text(content):
            return {
                "is_relevant": True,
                "is_answerable": False,
                "needs_clarification": False,
                "needs_context": False,
                "clarification_question": None,
                "rewrite_query": None,
                "reason": "weather results do not contain answerable conditions",
                "failure_type": "ANSWER_EXTRACTION_FAILED",
                "should_retry": True,
                "decisive": False,
                "anchor_terms": anchor_terms,
                "matched_anchor_terms": matched_anchor_terms,
                "weather_like_query": weather_like_query,
                "finance_quote_query": finance_quote_query,
            }

        if finance_quote_query and not self._looks_like_finance_quote_answerable_text(
            content,
            anchor_terms=anchor_terms,
        ):
            code_retry_query = self._finance_code_retry_query(query, content)
            return {
                "is_relevant": True,
                "is_answerable": False,
                "needs_clarification": False,
                "needs_context": False,
                "clarification_question": None,
                "rewrite_query": code_retry_query,
                "reason": (
                    "finance quote result identifies a market code but lacks a reliable current price"
                    if code_retry_query
                    else "finance quote results do not contain a reliable current price"
                ),
                "failure_type": "ANSWER_EXTRACTION_FAILED",
                "should_retry": True,
                "raw_content_retry": "needed",
                "decisive": False,
                "anchor_terms": anchor_terms,
                "matched_anchor_terms": matched_anchor_terms,
                "weather_like_query": weather_like_query,
                "finance_quote_query": finance_quote_query,
            }

        if len(content) < 24 and not re.search(r"\d", content):
            return {
                "is_relevant": True,
                "is_answerable": False,
                "needs_clarification": False,
                "needs_context": False,
                "clarification_question": None,
                "rewrite_query": None,
                "reason": "search results are too short to answer confidently",
                "decisive": False,
                "anchor_terms": anchor_terms,
                "matched_anchor_terms": matched_anchor_terms,
                "weather_like_query": weather_like_query,
                "finance_quote_query": finance_quote_query,
            }

        rule_fast_path = self._rule_based_search_validation_accepts(
            state,
            query=query,
            search_results=search_results,
            content=content,
            anchor_terms=anchor_terms,
            matched_anchor_terms=matched_anchor_terms,
            weather_like_query=weather_like_query,
            finance_quote_query=finance_quote_query,
        )
        return {
            "is_relevant": True,
            "is_answerable": True,
            "needs_clarification": False,
            "needs_context": False,
            "clarification_question": None,
            "rewrite_query": None,
            "reason": (
                "rule-based validation accepted search result"
                if rule_fast_path
                else "deterministic checks did not find an obvious mismatch"
            ),
            "decisive": rule_fast_path,
            "validation_mode": "rule_fast_path" if rule_fast_path else "deterministic_precheck",
            "anchor_terms": anchor_terms,
            "matched_anchor_terms": matched_anchor_terms,
            "weather_like_query": weather_like_query,
            "finance_quote_query": finance_quote_query,
        }

    def _rule_based_search_validation_accepts(
        self,
        state: dict[str, Any],
        *,
        query: str,
        search_results: dict[str, Any],
        content: str,
        anchor_terms: list[str],
        matched_anchor_terms: list[str],
        weather_like_query: bool,
        finance_quote_query: bool,
    ) -> bool:
        if not isinstance(search_results, dict) or not search_results.get("success"):
            return False
        results = search_results.get("results")
        if not isinstance(results, list) or not results:
            return False
        if not state.get("rule_based_slot_fill"):
            return False
        if not content or len(content) < 24:
            return False
        if anchor_terms and not matched_anchor_terms:
            return False
        search_plan = state.get("search_plan") if isinstance(state.get("search_plan"), dict) else {}
        domain_category = self._coerce_optional_string(
            search_plan.get("domainCategory") or search_plan.get("domain_category")
        ) or self._infer_domain_category(
            query,
            entities=state.get("entities") if isinstance(state.get("entities"), dict) else {},
            base_payload={},
            info_kind="",
        )
        expected_answer_type = normalize_expected_answer_type(
            self._coerce_optional_string(
                search_plan.get("expectedAnswerType")
                or search_plan.get("expected_answer_type")
            )
        )
        if weather_like_query or domain_category == "weather":
            return self._looks_like_weather_answerable_text(content)
        if finance_quote_query or (
            domain_category == "finance" and expected_answer_type == "numeric_value"
        ):
            return self._looks_like_finance_quote_answerable_text(
                content,
                anchor_terms=anchor_terms,
            )
        if domain_category in {
            "sports",
            "esports",
            "finance",
            "politics",
            "social_issue",
            "international_affairs",
            "entertainment",
            "general",
        }:
            return True
        metadata = search_results.get("metadata") if isinstance(search_results.get("metadata"), dict) else {}
        internal_metadata = (
            metadata.get("internalMetadata") if isinstance(metadata.get("internalMetadata"), dict) else {}
        )
        return bool(internal_metadata.get("selectedSourcePolicy"))

    def _normalize_info_search_validation(
        self,
        raw_result: dict[str, Any],
        *,
        deterministic: dict[str, Any],
        query: str,
        state: dict[str, Any],
    ) -> dict[str, Any]:
        raw_result = raw_result or {}
        is_relevant = self._coerce_bool(
            raw_result.get("isRelevant") if "isRelevant" in raw_result else raw_result.get("is_relevant"),
            deterministic.get("is_relevant", True),
        )
        is_answerable = self._coerce_bool(
            raw_result.get("isAnswerable")
            if "isAnswerable" in raw_result
            else raw_result.get("is_answerable"),
            deterministic.get("is_answerable", True),
        )
        needs_context = self._coerce_bool(
            raw_result.get("needsContext") if "needsContext" in raw_result else raw_result.get("needs_context"),
            deterministic.get("needs_context", False),
        )
        needs_clarification = self._coerce_bool(
            raw_result.get("needsClarification")
            if "needsClarification" in raw_result
            else raw_result.get("needs_clarification"),
            deterministic.get("needs_clarification", False),
        )
        clarification_question = self._coerce_optional_string(
            raw_result.get("clarificationQuestion")
            or raw_result.get("clarification_question")
            or deterministic.get("clarification_question")
        )
        rewrite_query = self._coerce_optional_string(
            raw_result.get("rewriteQuery")
            or raw_result.get("rewrite_query")
            or deterministic.get("rewrite_query")
            or deterministic.get("rewriteQuery")
        )
        rewrite_invalid = False
        if rewrite_query:
            rewrite_query = self._normalize_info_request_query(
                rewrite_query,
                info_kind=str(
                    state.get("entities", {}).get("info_kind")
                    if isinstance(state.get("entities"), dict)
                    else ""
                ),
            )
            if rewrite_query == query:
                rewrite_query = None
            elif not self._validation_rewrite_preserves_request(
                original_query=query,
                rewrite_query=rewrite_query,
                state=state,
            ):
                rewrite_query = None
                rewrite_invalid = True

        should_retry = self._coerce_bool(
            raw_result.get("shouldRetry")
            if "shouldRetry" in raw_result
            else raw_result.get("should_retry"),
            bool(deterministic.get("should_retry", False)),
        )
        if not should_retry and rewrite_query:
            should_retry = True
        if deterministic.get("raw_content_retry") and not deterministic.get("is_answerable", True):
            should_retry = True

        missing_concepts = self._normalize_string_list(
            raw_result.get("missingConcepts")
            if "missingConcepts" in raw_result
            else raw_result.get("missing_concepts")
        )
        bad_matches = self._normalize_string_list(
            raw_result.get("badMatches")
            if "badMatches" in raw_result
            else raw_result.get("bad_matches")
        )
        recovery_plan_raw = raw_result.get("recoverySearchPlan") if isinstance(
            raw_result.get("recoverySearchPlan"), dict
        ) else raw_result.get("recovery_search_plan")
        failure_type = self._coerce_optional_string(
            raw_result.get("failureType") if "failureType" in raw_result else raw_result.get("failure_type")
        )
        if rewrite_invalid and not failure_type:
            failure_type = "VALIDATION_REWRITE_INVALID"
        final_fallback_reason = self._coerce_optional_string(
            raw_result.get("finalFallbackReason")
            if "finalFallbackReason" in raw_result
            else raw_result.get("final_fallback_reason")
        )
        expected_answer_type = normalize_expected_answer_type(
            self._coerce_optional_string(
                raw_result.get("expectedAnswerType")
                if "expectedAnswerType" in raw_result
                else raw_result.get("expected_answer_type")
            )
        )
        if expected_answer_type is None:
            plan = state.get("search_plan") if isinstance(state.get("search_plan"), dict) else {}
            expected_answer_type = normalize_expected_answer_type(
                self._coerce_optional_string(
                    plan.get("expectedAnswerType") or plan.get("expected_answer_type")
                )
            )
        direct_answer = self._coerce_optional_string(
            raw_result.get("directAnswer")
            if "directAnswer" in raw_result
            else raw_result.get("direct_answer")
        )
        grounded_summary = self._coerce_optional_string(
            raw_result.get("groundedSummary")
            if "groundedSummary" in raw_result
            else raw_result.get("grounded_summary")
        )
        model_marked_unusable = not is_relevant or not is_answerable
        has_explicit_failure_detail = bool(
            failure_type
            or missing_concepts
            or bad_matches
            or rewrite_invalid
        )
        has_supported_answer = bool(
            (direct_answer or grounded_summary)
            and not needs_context
            and not needs_clarification
            and not should_retry
            and not has_explicit_failure_detail
        )

        is_relevant = bool(deterministic.get("is_relevant", True) and is_relevant)
        is_answerable = bool(deterministic.get("is_answerable", True) and is_answerable)
        if has_supported_answer:
            is_relevant = True
            is_answerable = True
            should_retry = False
            failure_type = None
            final_fallback_reason = None

        if needs_context:
            is_relevant = False
            is_answerable = False

        if needs_context and not clarification_question:
            clarification_question = self._info_request_clarification_text(state, None)

        recovery_search_plan = self._build_recovery_search_plan(
            state=state,
            should_retry=should_retry,
            query=query,
            rewrite_query=rewrite_query,
            raw_recovery_plan=recovery_plan_raw,
            missing_concepts=missing_concepts,
            bad_matches=bad_matches,
        )
        reason = self._coerce_optional_string(raw_result.get("reason")) or deterministic.get("reason")
        if has_supported_answer and model_marked_unusable:
            reason = "validation returned a supported answer but marked the result unusable"
        normalized = SearchValidation.model_validate(
            {
                "decisive": bool(deterministic.get("decisive", False)),
                "is_answerable": bool(is_answerable),
                "is_relevant": bool(is_relevant),
                "needs_clarification": bool(needs_clarification),
                "needs_context": bool(needs_context),
                "reason": reason,
                "rewrite_query": rewrite_query,
                "clarification_question": clarification_question,
                "failure_type": failure_type,
                "missing_concepts": missing_concepts,
                "bad_matches": bad_matches,
                "should_retry": should_retry,
                "recovery_search_plan": recovery_search_plan,
                "final_fallback_reason": final_fallback_reason,
                "expected_answer_type": expected_answer_type,
                "direct_answer": direct_answer,
                "grounded_summary": grounded_summary,
            }
        ).model_dump()
        if deterministic.get("raw_content_retry"):
            normalized["raw_content_retry"] = deterministic.get("raw_content_retry")

        return normalized

    def _infer_info_search_fallback_reason(
        self,
        *,
        validation: dict[str, Any] | None,
        search_results: dict[str, Any] | None,
        search_attempt_count: int,
        error: Exception | None = None,
    ) -> str | None:
        validation = validation if isinstance(validation, dict) else {}
        explicit_reason = self._coerce_optional_string(
            validation.get("final_fallback_reason") or validation.get("finalFallbackReason")
        )
        if explicit_reason:
            return explicit_reason

        failure_type = self._coerce_optional_string(
            validation.get("failure_type") or validation.get("failureType")
        )
        if failure_type == "PROVIDER_ERROR":
            return SearchFallbackReason.SEARCH_PROVIDER_ERROR.value
        if failure_type == "TIMEOUT":
            return SearchFallbackReason.SEARCH_TIMEOUT.value

        if self._is_search_timeout_error(error):
            return SearchFallbackReason.SEARCH_TIMEOUT.value
        if error is not None:
            return SearchFallbackReason.SEARCH_PROVIDER_ERROR.value

        search_error = self._coerce_optional_string(
            search_results.get("error") if isinstance(search_results, dict) else None
        )
        if self._is_search_timeout_error(search_error):
            return SearchFallbackReason.SEARCH_TIMEOUT.value
        if search_error and search_error not in {"EMPTY_QUERY", "NO_QUERY_ATTEMPTED"}:
            return SearchFallbackReason.SEARCH_PROVIDER_ERROR.value

        needs_context = self._coerce_bool(
            validation.get("needs_context")
            if "needs_context" in validation
            else validation.get("needsContext"),
            False,
        )
        needs_clarification = self._coerce_bool(
            validation.get("needs_clarification")
            if "needs_clarification" in validation
            else validation.get("needsClarification"),
            False,
        )
        should_retry = self._coerce_bool(
            validation.get("should_retry")
            if "should_retry" in validation
            else validation.get("shouldRetry"),
            False,
        )
        if needs_context or needs_clarification:
            if should_retry:
                return SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value
            return SearchFallbackReason.USER_QUERY_UNCLEAR.value

        if failure_type in {
            "NO_RESULTS",
            "TOO_BROAD_QUERY",
            "WRONG_DOMAIN",
            "SEARCH_NO_RESULTS",
            "SEARCH_RESULT_UNTRUSTED",
        }:
            return SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value
        if failure_type in {"ANSWER_EXTRACTION_FAILED", "VALIDATION_REWRITE_INVALID"}:
            return SearchFallbackReason.ANSWER_UNSUPPORTED_BY_RESULTS.value

        is_answerable = self._coerce_bool(
            validation.get("is_answerable")
            if "is_answerable" in validation
            else validation.get("isAnswerable"),
            True,
        )
        if search_attempt_count > 0 and not is_answerable:
            return SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value

        is_relevant = self._coerce_bool(
            validation.get("is_relevant")
            if "is_relevant" in validation
            else validation.get("isRelevant"),
            True,
        )
        if search_attempt_count > 0 and not is_relevant:
            return SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value
        return None

    @staticmethod
    def _is_search_timeout_error(value: Any) -> bool:
        if value is None:
            return False
        if isinstance(value, TimeoutError):
            return True
        text = f"{type(value).__name__} {value}".lower()
        return "timeout" in text or "timed out" in text

    def _preserve_info_search_fallback_reason(
        self,
        *,
        validation: dict[str, Any] | None,
        search_results: dict[str, Any] | None,
        search_attempt_count: int,
        error: Exception | None = None,
    ) -> dict[str, Any] | None:
        updated = dict(validation) if isinstance(validation, dict) else {}
        fallback_reason = self._infer_info_search_fallback_reason(
            validation=updated,
            search_results=search_results,
            search_attempt_count=search_attempt_count,
            error=error,
        )
        if fallback_reason:
            updated["final_fallback_reason"] = fallback_reason
        return updated or None

    @staticmethod
    def _search_debug_with_fallback_reason(
        search_debug: list[dict[str, Any]],
        fallback_reason: str | None,
    ) -> list[dict[str, Any]]:
        if not fallback_reason or not search_debug:
            return search_debug
        updated_debug = [*search_debug]
        last_item = dict(updated_debug[-1])
        validation = (
            dict(last_item.get("validation"))
            if isinstance(last_item.get("validation"), dict)
            else {}
        )
        validation["final_fallback_reason"] = fallback_reason
        last_item["validation"] = validation
        updated_debug[-1] = last_item
        return updated_debug

    def _select_info_request_fallback_reason(
        self,
        state: dict[str, Any],
        *,
        validation: dict[str, Any] | None,
        search_attempt_count: int,
    ) -> str | None:
        validation = validation if isinstance(validation, dict) else {}

        reason = self._coerce_optional_string(
            validation.get("final_fallback_reason") or validation.get("finalFallbackReason")
        )
        if reason:
            return reason

        state_validation = (
            state.get("search_validation") if isinstance(state.get("search_validation"), dict) else {}
        )
        reason = self._coerce_optional_string(
            state_validation.get("final_fallback_reason")
            or state_validation.get("finalFallbackReason")
            or state.get("info_fallback_reason")
        )
        if reason:
            return reason

        is_answerable = self._coerce_bool(
            validation.get("is_answerable")
            if "is_answerable" in validation
            else validation.get("isAnswerable"),
            True,
        )
        if search_attempt_count > 0 and not is_answerable:
            return SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value

        return None

    def _info_request_fallback_response_text(
        self,
        state: dict[str, Any],
        *,
        validation: dict[str, Any] | None,
        search_attempt_count: int,
    ) -> tuple[str, str | None]:
        if search_attempt_count <= 0:
            return self._info_request_clarification_text(state, validation), None

        reason = self._select_info_request_fallback_reason(
            state,
            validation=validation,
            search_attempt_count=search_attempt_count,
        )
        if not reason:
            return self._info_request_clarification_text(state, validation), None

        return build_info_request_fallback_text(reason), reason

    def _build_recovery_search_plan(
        self,
        *,
        state: dict[str, Any],
        should_retry: bool,
        query: str,
        rewrite_query: str | None,
        raw_recovery_plan: Any,
        missing_concepts: list[str],
        bad_matches: list[str],
    ) -> dict[str, Any] | None:
        if not should_retry:
            return None
        if not isinstance(raw_recovery_plan, dict):
            return None
        if not raw_recovery_plan:
            return None

        base_plan_raw = state.get("search_plan")
        base_plan = None
        if isinstance(base_plan_raw, dict):
            try:
                base_plan = SearchPlan.model_validate(base_plan_raw)
            except Exception:
                base_plan = None

        recovery_plan = None
        if isinstance(raw_recovery_plan, dict):
            try:
                recovery_plan = SearchPlan.model_validate(raw_recovery_plan)
            except Exception:
                recovery_plan = None

        if recovery_plan is None:
            if base_plan is not None:
                recovery_plan = base_plan.model_copy(deep=True)
            else:
                recovery_plan = SearchPlan()

        if base_plan is not None:
            if not recovery_plan.country:
                recovery_plan.country = base_plan.country
            if not recovery_plan.topic:
                recovery_plan.topic = base_plan.topic
            if not recovery_plan.time_range:
                recovery_plan.time_range = base_plan.time_range
            if not recovery_plan.search_depth:
                recovery_plan.search_depth = base_plan.search_depth
            if not recovery_plan.max_results:
                recovery_plan.max_results = base_plan.max_results
            if not recovery_plan.include_domains:
                recovery_plan.include_domains = base_plan.include_domains
            if not recovery_plan.exclude_domains:
                recovery_plan.exclude_domains = base_plan.exclude_domains

        effective_rewrite_query = rewrite_query or query
        if effective_rewrite_query and effective_rewrite_query not in recovery_plan.queries:
            recovery_plan.queries = self._dedupe_strings([effective_rewrite_query] + recovery_plan.queries)
        if rewrite_query and rewrite_query not in recovery_plan.backup_queries:
            recovery_plan.backup_queries = self._dedupe_strings([rewrite_query] + recovery_plan.backup_queries)
        del missing_concepts, bad_matches

        if rewrite_query:
            recovery_plan.primary_query = rewrite_query
            recovery_plan.query = rewrite_query

        return recovery_plan.model_dump()

    @staticmethod
    def _extend_concept_groups(
        groups: list[list[str]],
        additions: list[str],
    ) -> list[list[str]]:
        normalized = [_graph_nodes_type()._normalize_string_list(group) for group in groups]
        normalized = [group for group in normalized if group]
        existing = {tuple(term.lower() for term in group) for group in normalized}
        for item in additions:
            text = item.strip()
            if not text:
                continue
            key = (text.lower(),)
            if key in existing:
                continue
            existing.add(key)
            normalized.append([text])
        return normalized

    @staticmethod
    def _info_search_result_is_usable(validation: dict[str, Any]) -> bool:
        return bool(
            validation.get("is_relevant")
            and validation.get("is_answerable")
            and not validation.get("needs_context")
        )

    @staticmethod
    def _normalize_query_for_retry_key(value: str | None) -> str:
        return str(value or "").strip().lower()

    @staticmethod
    def _search_attempt_key(query: str | None, retry_source: str | None) -> str:
        key = _graph_nodes_type()._normalize_query_for_retry_key(query)
        if not key:
            return ""
        if retry_source in {"sourcePolicyTier2", "sourcePolicyTier3"}:
            return f"{key}|{retry_source}"
        if retry_source == "rawContentRetry":
            return f"{key}|raw"
        if retry_source == "financeTopicRetry":
            return f"{key}|finance"
        return key

    def _rebuild_search_payload(
        self,
        *,
        base_payload: dict[str, Any],
        query: str,
        search_plan: dict[str, Any],
        recovery_plan: Any,
        retry_source: str,
    ) -> dict[str, Any]:
        query = self._query_with_absolute_date_context(
            {
                "metadata": base_payload.get("metadata") if isinstance(base_payload.get("metadata"), dict) else {},
                "utterance": base_payload.get("query"),
            },
            query,
            reference_text=" ".join(
                str(value or "") for value in (base_payload.get("query"), query)
            ),
        )
        payload = {**base_payload, "query": query}
        primary_plan = self._coerce_plan_metadata(source_plan=search_plan)
        if retry_source == "recoverySearchPlan" and isinstance(recovery_plan, dict):
            recovery_metadata = self._coerce_plan_metadata(source_plan=recovery_plan)
        else:
            recovery_metadata = None

        metadata = recovery_metadata or primary_plan
        if not metadata:
            if retry_source == "rawContentRetry":
                payload["searchDepth"] = "advanced"
                payload["includeRawContent"] = True
                payload["chunksPerSource"] = 3
            if retry_source == "financeTopicRetry":
                payload["topic"] = "finance"
            return payload

        if metadata.get("country"):
            payload["country"] = metadata.get("country")
        if metadata.get("topic"):
            payload["topic"] = metadata.get("topic")
        if metadata.get("timeRange"):
            payload["timeRange"] = metadata.get("timeRange")
        elif metadata.get("time_range"):
            payload["timeRange"] = metadata.get("time_range")
        if metadata.get("searchDepth"):
            payload["searchDepth"] = metadata.get("searchDepth")
        elif metadata.get("search_depth"):
            payload["searchDepth"] = metadata.get("search_depth")
        if metadata.get("maxResults"):
            payload["maxResults"] = metadata.get("maxResults")
        elif metadata.get("max_results"):
            payload["maxResults"] = metadata.get("max_results")
        if metadata.get("includeImages") is not None:
            payload["includeImages"] = metadata.get("includeImages")
        elif metadata.get("include_images") is not None:
            payload["includeImages"] = metadata.get("include_images")
        if metadata.get("includeImageDescriptions") is not None:
            payload["includeImageDescriptions"] = metadata.get("includeImageDescriptions")
        elif metadata.get("include_image_descriptions") is not None:
            payload["includeImageDescriptions"] = metadata.get("include_image_descriptions")
        if metadata.get("chunksPerSource"):
            payload["chunksPerSource"] = metadata.get("chunksPerSource")
        elif metadata.get("chunks_per_source"):
            payload["chunksPerSource"] = metadata.get("chunks_per_source")
        include_domains = metadata.get("includeDomains") or metadata.get("include_domains")
        if include_domains:
            payload["includeDomains"] = include_domains
        exclude_domains = metadata.get("excludeDomains") or metadata.get("exclude_domains")
        if exclude_domains:
            payload["excludeDomains"] = exclude_domains
        if retry_source in {"sourcePolicyTier2", "sourcePolicyTier3"}:
            self._apply_source_policy_retry_to_payload(
                payload,
                metadata=metadata,
                retry_source=retry_source,
            )
        if retry_source == "rawContentRetry":
            payload["searchDepth"] = "advanced"
            payload["includeRawContent"] = True
            payload["chunksPerSource"] = 3
        if retry_source == "financeTopicRetry":
            payload["topic"] = "finance"
        return payload

    def _apply_source_policy_retry_to_payload(
        self,
        payload: dict[str, Any],
        *,
        metadata: dict[str, Any],
        retry_source: str,
    ) -> None:
        source_category = self._coerce_optional_string(
            metadata.get("sourcePolicyCategory")
            or metadata.get("source_policy_category")
            or payload.get("sourcePolicyCategory")
            or payload.get("source_policy_category")
            or payload.get("domainCategory")
            or payload.get("domain_category")
        )
        if not source_category:
            source_category = self._infer_source_policy_category_from_domains(
                metadata.get("includeDomains")
                or metadata.get("include_domains")
                or payload.get("includeDomains")
                or payload.get("include_domains")
            )
        if not source_category:
            return

        expected_answer_type = self._coerce_optional_string(
            payload.get("expectedAnswerType") or payload.get("expected_answer_type")
        )
        policy = select_source_policy(
            domain_category=source_category,
            expected_answer_type=expected_answer_type,
            language=self._coerce_optional_string(payload.get("language")),
            country=self._coerce_optional_string(payload.get("country")),
            topic=self._coerce_optional_string(payload.get("topic")),
        )
        policy_request = source_policy_payload(
            policy,
            tier=self._source_policy_tier_for_retry(
                retry_source=retry_source,
                base_tier=metadata.get("sourcePolicyTier") or payload.get("sourcePolicyTier"),
            ),
            expected_answer_type=expected_answer_type,
        )
        include_domains = policy_request["includeDomains"]
        if include_domains:
            payload["includeDomains"] = include_domains
        else:
            payload.pop("includeDomains", None)
        payload["excludeDomains"] = policy_request["excludeDomains"]
        payload["selectedSourcePolicy"] = policy_request["selectedSourcePolicy"]
        payload["sourcePolicyCategory"] = policy_request["sourcePolicyCategory"]
        payload["sourcePolicyTier"] = policy_request["sourcePolicyTier"]
        payload["searchDomain"] = policy_request["searchDomain"]
        payload["includeDomainsApplied"] = policy_request["includeDomainsApplied"]
        payload["excludeDomainsApplied"] = policy_request["excludeDomainsApplied"]

    @staticmethod
    def _infer_source_policy_category_from_domains(domains: Any) -> str | None:
        normalized_domains = {
            str(domain or "").strip().lower().lstrip("www.")
            for domain in domains or []
            if str(domain or "").strip()
        }
        if not normalized_domains:
            return None
        best_category: str | None = None
        best_score = 0
        for category, policy in SOURCE_POLICIES.items():
            policy_domains = {
                str(domain or "").strip().lower().lstrip("www.")
                for domain in (*policy.official_domains, *policy.trusted_domains)
            }
            score = len(normalized_domains & policy_domains)
            if score > best_score:
                best_category = category
                best_score = score
        return best_category

    def _apply_source_policy_to_payload(
        self,
        payload: dict[str, Any],
        *,
        retry_source: str,
        base_tier: Any,
    ) -> None:
        expected_answer_type = self._coerce_optional_string(
            payload.get("expectedAnswerType") or payload.get("expected_answer_type")
        )
        policy = select_source_policy(
            domain_category=self._coerce_optional_string(
                payload.get("domainCategory") or payload.get("domain_category")
            ),
            expected_answer_type=expected_answer_type,
            language=self._coerce_optional_string(payload.get("language")),
            country=self._coerce_optional_string(payload.get("country")),
            topic=self._coerce_optional_string(payload.get("topic")),
        )
        tier = self._source_policy_tier_for_retry(
            retry_source=retry_source,
            base_tier=base_tier,
        )
        policy_request = source_policy_payload(
            policy,
            tier=tier,
            expected_answer_type=expected_answer_type,
        )
        include_domains = policy_request["includeDomains"]
        if include_domains:
            payload["includeDomains"] = include_domains
        else:
            payload.pop("includeDomains", None)
        payload["excludeDomains"] = policy_request["excludeDomains"]
        payload["selectedSourcePolicy"] = policy_request["selectedSourcePolicy"]
        payload["sourcePolicyCategory"] = policy_request["sourcePolicyCategory"]
        payload["sourcePolicyTier"] = policy_request["sourcePolicyTier"]
        payload["searchDomain"] = policy_request["searchDomain"]
        payload["includeDomainsApplied"] = policy_request["includeDomainsApplied"]
        payload["excludeDomainsApplied"] = policy_request["excludeDomainsApplied"]
        payload["includeAnswer"] = False
        payload["includeRawContent"] = False
        payload["deterministicExtractionPreferred"] = policy_request[
            "deterministicExtractionPreferred"
        ]

    @staticmethod
    def _source_policy_tier_for_retry(*, retry_source: str, base_tier: Any) -> int:
        if retry_source == "sourcePolicyTier2":
            return 2
        if retry_source == "sourcePolicyTier3":
            return 3
        return normalize_policy_tier(base_tier)

    def _filter_search_result_by_source_policy(
        self,
        result: dict[str, Any],
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        exclude_domains = payload.get("excludeDomains") or payload.get("exclude_domains") or []
        results = result.get("results")
        kept_results, removed_results = filter_excluded_results(
            results,
            exclude_domains=exclude_domains,
        )
        if not removed_results:
            return result

        filtered = dict(result)
        filtered["results"] = kept_results
        metadata = dict(filtered.get("metadata")) if isinstance(filtered.get("metadata"), dict) else {}
        internal_metadata = (
            dict(metadata.get("internalMetadata"))
            if isinstance(metadata.get("internalMetadata"), dict)
            else {}
        )
        internal_metadata["excludedResultCount"] = len(removed_results)
        internal_metadata["excludedDomainsApplied"] = list(exclude_domains)
        internal_metadata["searchResultPolicyFiltered"] = True
        metadata["internalMetadata"] = internal_metadata
        filtered["metadata"] = metadata
        if not kept_results:
            filtered["success"] = False
            filtered["answer"] = None
            filtered["error"] = "SEARCH_RESULT_UNTRUSTED"
        return filtered

    def _coerce_plan_metadata(self, *, source_plan: dict[str, Any]) -> dict[str, Any]:
        metadata: dict[str, Any] = {}
        if not isinstance(source_plan, dict):
            return metadata
        country = source_plan.get("country")
        if country:
            metadata["country"] = country
        topic = source_plan.get("topic")
        if topic:
            metadata["topic"] = topic
        time_range = source_plan.get("timeRange") or source_plan.get("time_range")
        if time_range:
            metadata["timeRange"] = time_range
        search_depth = source_plan.get("searchDepth") or source_plan.get("search_depth")
        if search_depth:
            metadata["searchDepth"] = search_depth
        max_results = source_plan.get("maxResults") or source_plan.get("max_results")
        if max_results:
            metadata["maxResults"] = max_results
        include_images = (
            source_plan.get("includeImages")
            if "includeImages" in source_plan
            else source_plan.get("include_images")
        )
        if include_images is not None:
            metadata["includeImages"] = include_images
        include_image_descriptions = (
            source_plan.get("includeImageDescriptions")
            if "includeImageDescriptions" in source_plan
            else source_plan.get("include_image_descriptions")
        )
        if include_image_descriptions is not None:
            metadata["includeImageDescriptions"] = include_image_descriptions
        chunks_per_source = source_plan.get("chunksPerSource") or source_plan.get("chunks_per_source")
        if chunks_per_source:
            metadata["chunksPerSource"] = chunks_per_source
        include_domains = source_plan.get("includeDomains") or source_plan.get("include_domains")
        if include_domains:
            metadata["includeDomains"] = include_domains
        exclude_domains = source_plan.get("excludeDomains") or source_plan.get("exclude_domains")
        if exclude_domains:
            metadata["excludeDomains"] = exclude_domains
        return metadata

    def _should_try_planned_backup_before_fallback(
        self,
        *,
        validation: dict[str, Any],
        search_plan: dict[str, Any],
        candidate_queries: list[tuple[str, str]],
        result_count: int = 0,
    ) -> bool:
        if not candidate_queries:
            return False
        needs_clarification = self._coerce_bool(
            validation.get("needs_clarification")
            if "needs_clarification" in validation
            else validation.get("needsClarification"),
            False,
        )
        final_fallback_reason = self._coerce_optional_string(
            validation.get("final_fallback_reason")
            or validation.get("finalFallbackReason")
        )
        is_news_search = self._normalize_search_topic(search_plan.get("topic")) == "news"
        if is_news_search:
            if (
                not needs_clarification
                and final_fallback_reason != SearchFallbackReason.USER_QUERY_UNCLEAR.value
            ):
                return False
            return any(source in {"backupQuery", "originalSearchPlan"} for _, source in candidate_queries)

        if needs_clarification or final_fallback_reason == SearchFallbackReason.USER_QUERY_UNCLEAR.value:
            return False
        failure_type = self._coerce_optional_string(
            validation.get("failure_type") or validation.get("failureType")
        )
        retryable_failure = failure_type in {
            "NO_RESULTS",
            "SEARCH_NO_RESULTS",
            "SEARCH_RESULT_UNTRUSTED",
            "ANSWER_EXTRACTION_FAILED",
            "WRONG_DOMAIN",
            "TOO_BROAD_QUERY",
            "INSUFFICIENT_RESULTS",
            "DATE_MISMATCH",
        }
        retryable_fallback = final_fallback_reason in {
            SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value,
            SearchFallbackReason.ANSWER_UNSUPPORTED_BY_RESULTS.value,
        }
        if result_count > 0 or (not retryable_failure and not retryable_fallback):
            return False
        return any(source in {"backupQuery", "originalSearchPlan"} for _, source in candidate_queries)

    def _should_continue_with_planned_search_candidate(
        self,
        *,
        validation: dict[str, Any],
        candidate_queries: list[tuple[str, str]],
    ) -> bool:
        if not candidate_queries:
            return False
        if validation.get("needs_context") or validation.get("needs_clarification"):
            return False
        if validation.get("rewrite_query") or validation.get("recovery_search_plan"):
            return False
        if self._coerce_optional_string(validation.get("raw_content_retry")) == "needed":
            return False
        failure_type = self._coerce_optional_string(
            validation.get("failure_type") or validation.get("failureType")
        )
        if failure_type not in {
            "NO_RESULTS",
            "SEARCH_NO_RESULTS",
            "DATE_MISMATCH",
            "SEARCH_RESULT_UNTRUSTED",
            "INSUFFICIENT_RESULTS",
        }:
            return False
        return any(source in {"backupQuery", "originalSearchPlan"} for _, source in candidate_queries)

    def _build_retry_queries(
        self,
        *,
        current_query: str,
        search_plan: dict[str, Any],
        validation: dict[str, Any],
    ) -> list[tuple[str, str]]:
        if not bool(validation.get("should_retry")):
            return []

        candidates: list[tuple[str, str]] = []

        if self._should_retry_with_finance_topic(
            search_plan=search_plan,
            validation=validation,
        ):
            candidates.append((current_query, "financeTopicRetry"))

        recovery_plan = validation.get("recovery_search_plan")
        if isinstance(recovery_plan, dict):
            primary_query = self._coerce_optional_string(recovery_plan.get("primary_query"))
            if primary_query:
                candidates.append((primary_query, "recoverySearchPlan"))
            for backup_query in recovery_plan.get("backup_queries") or []:
                backup_query_text = self._coerce_optional_string(backup_query)
                if backup_query_text:
                    candidates.append((backup_query_text, "recoverySearchPlan"))

        rewrite_query = self._coerce_optional_string(validation.get("rewrite_query"))
        if rewrite_query:
            candidates.append((rewrite_query, "rewriteQuery"))

        if self._should_retry_with_raw_content(
            current_query=current_query,
            search_plan=search_plan,
            validation=validation,
        ):
            candidates.append((current_query, "rawContentRetry"))

        for query in search_plan.get("backupQueries") or search_plan.get("backup_queries") or []:
            backup = self._coerce_optional_string(query)
            if backup:
                candidates.append((backup, "backupQuery"))

        normalized_candidates = []
        seen: set[str] = set()
        for candidate_query, candidate_source in candidates:
            candidate_query = self._trim_finance_numeric_retry_query(
                candidate_query,
                search_plan=search_plan,
            )
            key = self._normalize_query_for_retry_key(candidate_query)
            if not key or key == self._normalize_query_for_retry_key(current_query):
                if candidate_source not in {"rawContentRetry", "financeTopicRetry"}:
                    continue
            if key in seen:
                continue
            normalized_candidates.append((candidate_query, candidate_source))
            seen.add(key)
        return normalized_candidates

    def _trim_finance_numeric_retry_query(
        self,
        query: str,
        *,
        search_plan: dict[str, Any],
    ) -> str:
        domain_category = self._coerce_optional_string(
            search_plan.get("domainCategory") or search_plan.get("domain_category")
        )
        expected_answer_type = self._coerce_optional_string(
            search_plan.get("expectedAnswerType") or search_plan.get("expected_answer_type")
        )
        if domain_category != "finance" or expected_answer_type != "numeric_value":
            return query
        normalized = " ".join(str(query or "").split())
        for noisy_term in ("실시간", "가격"):
            normalized = re.sub(re.escape(noisy_term), " ", normalized, flags=re.IGNORECASE)
        return re.sub(r"\s+", " ", normalized).strip()

    def _should_retry_with_finance_topic(
        self,
        *,
        search_plan: dict[str, Any],
        validation: dict[str, Any],
    ) -> bool:
        if self._coerce_bool(validation.get("is_answerable"), False):
            return False
        domain_category = self._coerce_optional_string(
            search_plan.get("domainCategory") or search_plan.get("domain_category")
        )
        if domain_category != "finance":
            return False
        if self._coerce_optional_string(search_plan.get("topic")) == "finance":
            return False
        failure_type = self._coerce_optional_string(
            validation.get("failure_type") or validation.get("failureType")
        )
        fallback_reason = self._coerce_optional_string(
            validation.get("final_fallback_reason") or validation.get("finalFallbackReason")
        )
        return failure_type in {
            "NO_RESULTS",
            "SEARCH_NO_RESULTS",
            "SEARCH_RESULT_UNTRUSTED",
            "ANSWER_EXTRACTION_FAILED",
            "WRONG_DOMAIN",
            "TOO_BROAD_QUERY",
            "INSUFFICIENT_RESULTS",
        } or fallback_reason in {
            SearchFallbackReason.SEARCH_NO_RELEVANT_RESULTS.value,
            SearchFallbackReason.ANSWER_UNSUPPORTED_BY_RESULTS.value,
        }

    def _should_retry_with_raw_content(
        self,
        *,
        current_query: str,
        search_plan: dict[str, Any],
        validation: dict[str, Any],
    ) -> bool:
        if self._coerce_bool(validation.get("is_answerable"), False):
            return False
        if not self._coerce_bool(validation.get("is_relevant"), False):
            return False
        if self._coerce_optional_string(validation.get("raw_content_retry")) != "needed":
            return False
        if search_plan.get("includeRawContent") or search_plan.get("include_raw_content"):
            return False
        if not current_query.strip():
            return False
        return True

    def _build_source_policy_retry_queries(
        self,
        *,
        current_query: str,
        payload: dict[str, Any],
        validation: dict[str, Any],
    ) -> list[tuple[str, str]]:
        if not current_query.strip():
            return []
        if validation.get("needs_context") or validation.get("needs_clarification"):
            return []
        if not bool(validation.get("should_retry")):
            return []
        current_tier = normalize_policy_tier(payload.get("sourcePolicyTier"))
        if current_tier >= 3:
            return []
        has_source_policy = bool(
            payload.get("selectedSourcePolicy")
            or payload.get("sourcePolicyCategory")
            or payload.get("source_policy_category")
            or payload.get("includeDomains")
            or payload.get("includeDomainsApplied")
        )
        if not has_source_policy:
            return []
        source_category = self._coerce_optional_string(
            payload.get("sourcePolicyCategory") or payload.get("source_policy_category")
        ) or self._infer_source_policy_category_from_domains(
            payload.get("includeDomains") or payload.get("includeDomainsApplied")
        )
        if source_category not in {"sports", "esports", "finance"}:
            return []
        failure_type = self._coerce_optional_string(
            validation.get("failure_type") or validation.get("failureType")
        )
        if source_category == "finance" and failure_type not in {
            "DATE_MISMATCH",
            "ANSWER_EXTRACTION_FAILED",
            "SEARCH_RESULT_UNTRUSTED",
        }:
            return []
        if failure_type not in {
            "SEARCH_NO_RESULTS",
            "NO_RESULTS",
            "SEARCH_RESULT_UNTRUSTED",
            "DATE_MISMATCH",
            "ANSWER_EXTRACTION_FAILED",
        }:
            return []
        next_tier = current_tier + 1
        return [(current_query, f"sourcePolicyTier{next_tier}")]

    def _validation_rewrite_preserves_request(
        self,
        *,
        original_query: str,
        rewrite_query: str,
        state: dict[str, Any],
    ) -> bool:
        original = str(original_query or "")
        rewrite = str(rewrite_query or "")
        if not rewrite.strip():
            return False

        original_numbers = self._rewrite_guard_numbers(original)
        rewrite_numbers = self._rewrite_guard_numbers(rewrite)
        if not original_numbers.issubset(rewrite_numbers):
            return False

        original_dates = self._extract_explicit_dates(
            original,
            reference_year=self._requested_datetime(state).year,
            reference_month=self._requested_datetime(state).month,
        )
        rewrite_dates = self._extract_explicit_dates(
            rewrite,
            reference_year=self._requested_datetime(state).year,
            reference_month=self._requested_datetime(state).month,
        )
        if not original_dates.issubset(rewrite_dates):
            return False

        original_terms = self._rewrite_guard_terms(original, state)
        rewrite_compact = re.sub(r"\s+", "", rewrite).lower()
        for term in original_terms:
            if re.sub(r"\s+", "", term).lower() not in rewrite_compact:
                return False
        return True

    @staticmethod
    def _rewrite_guard_numbers(text: str) -> set[str]:
        return {
            match.group(0).replace(",", "")
            for match in re.finditer(r"(?<![\d.])\d+(?:,\d{3})*(?:\.\d+)?(?![\d.])", text)
        }

    def _rewrite_guard_terms(self, text: str, state: dict[str, Any]) -> set[str]:
        terms = {
            match.group(0)
            for match in re.finditer(r"\b[A-Z][A-Z0-9.&-]{1,}\b", str(text or ""))
        }
        search_plan = state.get("search_plan") if isinstance(state.get("search_plan"), dict) else {}
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        for source in (search_plan, entities):
            for key in (
                "exactTerms",
                "exact_terms",
                "aliasTerms",
                "alias_terms",
            ):
                for term in self._normalize_string_list(source.get(key)):
                    if term and term in text:
                        terms.add(term)
            concept_groups = source.get("mustIncludeConcepts") or source.get("must_include_concepts")
            for group in self._normalize_concept_groups(concept_groups):
                for term in group:
                    if term and term in text:
                        terms.add(term)
        return {term for term in terms if term.strip()}

    @staticmethod
    def _next_retry_query(
        *,
        original_query: str,
        current_query: str,
        validation: dict[str, Any],
        attempt: int,
    ) -> str | None:
        if attempt >= SEARCH_PLAN_MAX_CANDIDATES:
            return None
        if validation.get("needs_context"):
            return None
        rewrite_query = validation.get("rewrite_query")
        if not isinstance(rewrite_query, str):
            return None
        rewrite_query = rewrite_query.strip()
        if not rewrite_query or rewrite_query == current_query or rewrite_query == original_query:
            return None
        return rewrite_query

    def _info_search_fallback_update(
        self,
        state: dict[str, Any],
        *,
        update: dict[str, Any],
        search_results: dict[str, Any],
        search_payload: dict[str, Any],
        search_attempt_count: int,
        rewritten_search_query: str | None,
        search_queries_tried: list[str],
        validation: dict[str, Any],
        search_debug: list[dict[str, Any]],
        llm_trace: list[dict[str, Any]],
        llm_call_count: int,
    ) -> dict[str, Any]:
        validation = self._preserve_info_search_fallback_reason(
            validation=validation,
            search_results=search_results,
            search_attempt_count=search_attempt_count,
        ) or {}
        response_text, info_fallback_reason = self._info_request_fallback_response_text(
            state,
            validation=validation,
            search_attempt_count=search_attempt_count,
        )
        search_debug = self._search_debug_with_fallback_reason(
            search_debug,
            self._coerce_optional_string(validation.get("final_fallback_reason")),
        )
        error_code = (
            "INFO_REQUEST_CLARIFICATION_REQUIRED"
            if validation.get("needs_clarification") or validation.get("needs_context")
            else "WEB_SEARCH_ANSWER_INSUFFICIENT"
        )
        return {
            **update,
            **self._fallback_update(
                state,
                error_code,
                validation.get("reason") or "Search results were not sufficient to answer the request.",
                validation="ERROR",
            ),
            "task_type": TaskType.INFO_REQUEST.value,
            "intent": Intent.INFO_REQUEST.value,
            "search_payload": search_payload,
            "search_results": search_results,
            "search_summary": summarize_search_results(search_results),
            "search_attempt_count": search_attempt_count,
            "rewritten_search_query": rewritten_search_query,
            "search_queries_tried": search_queries_tried,
            "search_debug": search_debug,
            "search_validation": validation,
            "info_fallback_reason": info_fallback_reason,
            "llm_trace": llm_trace,
            "llm_call_count": llm_call_count,
            "tool_results": self._tool_result_update(
                state,
                RuntimeTool.WEB_SEARCH.value,
                search_results,
            ),
            "response_text": response_text,
        }

    def _info_request_clarification_text(
        self,
        state: dict[str, Any],
        validation: dict[str, Any] | None,
    ) -> str:
        if validation:
            clarification = validation.get("clarification_question")
            if isinstance(clarification, str) and clarification.strip():
                return clarification.strip()
        query = self._coerce_optional_string(
            state.get("entities", {}).get("query")
            if isinstance(state.get("entities"), dict)
            else None
        ) or str(state.get("utterance") or "")
        if needs_recent_context(query):
            return "어떤 내용을 이어서 묻는 건지 조금 더 구체적으로 말씀해주시겠어요?"
        return "원하시는 정보를 바로 답하기엔 내용이 조금 부족해요. 무엇을 알고 싶은지 조금만 더 구체적으로 말씀해주시겠어요?"

    def _info_request_needs_context_clarification(self, state: dict[str, Any]) -> bool:
        if state.get("intent") != Intent.INFO_REQUEST.value:
            return False
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        query = self._coerce_optional_string(entities.get("query")) or str(state.get("utterance") or "")
        if not needs_recent_context(query):
            return False
        recent_context = state.get("recent_context")
        return not isinstance(recent_context, list) or not any(
            isinstance(item, dict) and str(item.get("text") or "").strip()
            for item in recent_context
        )

    def _info_request_query_text(self, state: dict[str, Any]) -> str:
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        return self._coerce_optional_string(entities.get("query")) or str(
            state.get("utterance") or ""
        )

    def _looks_like_news_info_request(self, state: dict[str, Any], query: str) -> bool:
        haystack = " ".join(
            str(value or "")
            for value in (
                query,
                state.get("utterance"),
                state.get("problem_definition"),
            )
        ).lower()
        return any(hint in haystack for hint in SEARCH_QUERY_NEWS_HINTS)

    def _normalize_info_request_entities(self, entities: dict[str, Any]) -> dict[str, Any]:
        normalized = dict(entities)
        info_kind = str(normalized.get("info_kind") or normalized.get("infoKind") or "")
        query = self._normalize_info_request_query(
            str(normalized.get("query") or ""),
            info_kind=info_kind,
        )
        if query:
            normalized["query"] = query

        normalized["backup_queries"] = self._normalize_query_candidates(
            normalized.get("backup_queries") or normalized.get("backupQueries"),
            info_kind=info_kind,
        )
        normalized["exact_terms"] = self._normalize_string_list(
            normalized.get("exact_terms") or normalized.get("exactTerms")
        )
        normalized["alias_terms"] = self._normalize_string_list(
            normalized.get("alias_terms") or normalized.get("aliasTerms")
        )
        normalized["search_intent"] = self._coerce_optional_string(
            normalized.get("search_intent") or normalized.get("searchIntent")
        )
        normalized["domain_category"] = self._coerce_optional_string(
            normalized.get("domain_category") or normalized.get("domainCategory")
        )
        normalized["country"] = self._coerce_optional_string(
            normalized.get("country")
        )
        normalized["language"] = self._coerce_optional_string(
            normalized.get("language")
        )
        normalized["expected_answer_type"] = self._coerce_optional_string(
            normalized.get("expected_answer_type") or normalized.get("expectedAnswerType")
        )
        normalized["must_include_concepts"] = self._normalize_concept_groups(
            normalized.get("must_include_concepts")
            or normalized.get("mustIncludeConcepts")
        )
        normalized["avoid_concepts"] = self._normalize_concept_groups(
            normalized.get("avoid_concepts") or normalized.get("avoidConcepts")
        )
        normalized["preferred_domains"] = self._normalize_string_list(
            normalized.get("preferred_domains") or normalized.get("preferredDomains")
        )
        normalized["max_results"] = self._coerce_int(
            normalized.get("max_results") or normalized.get("maxResults")
        )
        normalized["search_depth"] = self._coerce_optional_string(
            normalized.get("search_depth") or normalized.get("searchDepth")
        )
        normalized["include_images"] = self._coerce_bool(
            normalized.get("include_images") or normalized.get("includeImages"),
            False,
        )
        normalized["absolute_date_hint"] = self._coerce_optional_string(
            normalized.get("absolute_date_hint")
            or normalized.get("absoluteDateHint")
        )
        normalized["timezone"] = self._coerce_optional_string(
            normalized.get("timezone")
            or normalized.get("timeZone")
            or normalized.get("time_zone")
        )
        search_topic = self._normalize_search_topic(
            normalized.get("search_topic") or normalized.get("searchTopic")
        )
        search_time_range = self._normalize_search_time_range(
            normalized.get("search_time_range") or normalized.get("searchTimeRange")
        )
        if not search_topic and (
            info_kind == "NEWS" or any(hint in query.lower() for hint in SEARCH_QUERY_NEWS_HINTS)
        ):
            search_topic = "news"
        if search_topic == "news" and not search_time_range:
            search_time_range = "day"
        if search_topic:
            normalized["search_topic"] = search_topic
        if search_time_range:
            normalized["search_time_range"] = search_time_range
        return normalized

    @staticmethod
    def _normalize_info_request_query(query: str, *, info_kind: str = "") -> str:
        original_text = re.sub(r"\s+", " ", str(query or "")).strip()
        text = original_text
        if not text:
            return ""
        text = text.strip(" \"'")
        text = _graph_nodes_type()._normalize_korean_attached_particles(text)
        for pattern in SEARCH_QUERY_PREFIX_PATTERNS:
            text = re.sub(pattern, "", text, flags=re.IGNORECASE).strip()
        for pattern in SEARCH_QUERY_SUFFIX_PATTERNS:
            text = re.sub(pattern, "", text, flags=re.IGNORECASE).strip()
        text = _graph_nodes_type()._trim_korean_request_fillers(text)
        text = re.sub(r"\s+", " ", text).strip(" ,.")
        if info_kind in {"CURRENT_TIME", "CURRENT_DATE"}:
            return _graph_nodes_type()._restore_protected_search_keywords(original_text, text)
        text = re.sub(r"[!?]+$", "", text).strip()
        if len(text) > SEARCH_QUERY_MAX_CHARS:
            shortened = text[:SEARCH_QUERY_MAX_CHARS].rstrip()
            last_space = shortened.rfind(" ")
            if last_space >= int(SEARCH_QUERY_MAX_CHARS * 0.6):
                shortened = shortened[:last_space]
            text = shortened.strip()
        return _graph_nodes_type()._restore_protected_search_keywords(original_text, text)

    def _normalize_query_candidates(self, value: Any, *, info_kind: str) -> list[str]:
        if not isinstance(value, list):
            return []
        candidates: list[str] = []
        for item in value:
            normalized = self._normalize_info_request_query(str(item or ""), info_kind=info_kind)
            if normalized:
                candidates.append(normalized)
        return self._dedupe_strings(candidates)

    def _query_with_absolute_date_context(
        self,
        state: dict[str, Any],
        query: str,
        *,
        reference_text: str | None = None,
    ) -> str:
        normalized_query = str(query or "").strip()
        if not normalized_query:
            return ""
        absolute_hint = self._absolute_calendar_date_query_hint(
            state,
            text=" ".join(
                part for part in (reference_text, normalized_query) if part
            ),
        )
        hint = self._relative_date_query_hint(
            state,
            text=" ".join(
                part for part in (reference_text, normalized_query) if part
            ),
        )
        hint = absolute_hint or hint
        if not hint or hint.lower() in normalized_query.lower():
            return normalized_query
        if not absolute_hint and self._extract_explicit_dates(
            normalized_query,
            reference_year=self._requested_datetime(state).year,
            reference_month=self._requested_datetime(state).month,
        ):
            return normalized_query
        with_hint = f"{normalized_query} {hint}".strip()
        if len(with_hint) <= SEARCH_QUERY_MAX_CHARS:
            return with_hint
        keep_chars = max(20, SEARCH_QUERY_MAX_CHARS - len(hint) - 1)
        shortened = normalized_query[:keep_chars].rstrip()
        last_space = shortened.rfind(" ")
        if last_space >= int(keep_chars * 0.6):
            shortened = shortened[:last_space].rstrip()
        return f"{shortened} {hint}".strip()

    @staticmethod
    def _relative_date_query_hint(state: dict[str, Any], *, text: str) -> str | None:
        normalized = str(text or "").lower()
        if not normalized:
            return None
        reference = _graph_nodes_type()._requested_datetime(state).date()
        if _graph_nodes_type()._extract_explicit_dates(
            normalized,
            reference_year=reference.year,
            reference_month=reference.month,
        ):
            return None
        compact = re.sub(r"\s+", "", normalized)
        if any(token in normalized for token in ("today", "오늘")):
            return reference.isoformat()
        if any(token in normalized for token in ("yesterday", "어제")):
            return (reference - timedelta(days=1)).isoformat()
        if any(token in normalized for token in ("tomorrow", "내일")):
            return (reference + timedelta(days=1)).isoformat()
        if "this week" in normalized or "이번주" in compact or "이번 주" in normalized:
            week_start = reference - timedelta(days=reference.weekday())
            week_end = week_start + timedelta(days=6)
            return f"{week_start.isoformat()} to {week_end.isoformat()}"
        if any(token in normalized for token in ("recent", "latest", "최근", "최신")):
            return f"as of {reference.isoformat()}"
        return None

    @staticmethod
    def _absolute_calendar_date_query_hint(state: dict[str, Any], *, text: str) -> str | None:
        normalized = str(text or "").lower()
        if not normalized:
            return None
        if re.search(r"\b20\d{2}[-./년]\s*\d{1,2}[-./월]\s*\d{1,2}", normalized):
            return None
        match = re.search(r"(?<!\d)(\d{1,2})\s*월\s*(\d{1,2})\s*일", normalized)
        if not match:
            return None
        reference = _graph_nodes_type()._requested_datetime(state).date()
        try:
            month = int(match.group(1))
            day = int(match.group(2))
            candidates = [
                datetime(reference.year + offset, month, day).date()
                for offset in (-1, 0, 1)
            ]
        except ValueError:
            return None

        past_markers = (
            "있었",
            "했어",
            "했던",
            "결과",
            "기준",
            "어제",
            "지난",
            "끝난",
            "누가 잘",
            "제일 잘",
        )
        future_markers = (
            "있어?",
            "있나",
            "예정",
            "일정",
            "언제",
            "다음",
            "앞으로",
        )
        if any(marker in normalized for marker in past_markers):
            past_candidates = [candidate for candidate in candidates if candidate <= reference]
            if past_candidates:
                return max(past_candidates).isoformat()
        if any(marker in normalized for marker in future_markers):
            future_candidates = [candidate for candidate in candidates if candidate >= reference]
            if future_candidates:
                return min(future_candidates).isoformat()
        return min(candidates, key=lambda candidate: abs((candidate - reference).days)).isoformat()

    @staticmethod
    def _normalize_korean_attached_particles(text: str) -> str:
        def replace_particle(match: re.Match[str]) -> str:
            stem = match.group(1)
            particle = match.group(2)
            full = f"{stem}{particle}"
            if full in INFO_SEARCH_INTERROGATIVE_PARTICLE_TERMS:
                return full
            if any(full.endswith(keyword) for keyword in INFO_SEARCH_PROTECTED_KEYWORDS):
                return full
            return f"{stem} "

        text = re.sub(
            r"([0-9A-Za-z가-힣]+?)(이랑|랑|과|와|에서|에|으로|로|에게|한테)\b",
            replace_particle,
            text,
        )
        text = re.sub(r"\s+", " ", text).strip()
        return text

    @staticmethod
    def _restore_protected_search_keywords(original_text: str, normalized_text: str) -> str:
        restored = normalized_text
        for keyword in INFO_SEARCH_PROTECTED_KEYWORDS:
            if keyword not in original_text or keyword in restored:
                continue
            stem = keyword[:-1]
            if len(stem) < 1:
                continue
            restored = re.sub(
                rf"(?<![0-9A-Za-z가-힣]){re.escape(stem)}(?![0-9A-Za-z가-힣])",
                keyword,
                restored,
            )
            if keyword not in restored:
                restored = f"{restored} {keyword}".strip()
        return re.sub(r"\s+", " ", restored).strip()

    @staticmethod
    def _trim_korean_request_fillers(text: str) -> str:
        text = re.sub(
            r"\b(?:좀\s+)?(?:알려\s*주\s*세요|알려\s*주\s*십시요|알려\s*주\s*면|알려\s*주|알려\s*줘|"
            r"말해\s*주\s*세요|말해\s*주\s*거나|말해\s*줘)\b",
            "",
            text,
        ).strip()
        text = re.sub(r"\s+", " ", text).strip()
        return text

    @staticmethod
    def _normalize_string_list(value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        normalized: list[str] = []
        for item in value:
            text = re.sub(r"\s+", " ", str(item or "")).strip(" \"'")
            if text:
                normalized.append(text)
        return _graph_nodes_type()._dedupe_strings(normalized)

    @staticmethod
    def _normalize_concept_groups(value: Any) -> list[list[str]]:
        if not isinstance(value, list):
            return []
        normalized: list[list[str]] = []
        for item in value:
            if isinstance(item, (list, tuple)):
                terms = _graph_nodes_type()._normalize_string_list(item)
                if terms:
                    normalized.append(terms)
                continue
            if isinstance(item, str):
                text = item.strip()
                if text:
                    normalized.append([text])
        return normalized

    @staticmethod
    def _normalize_search_topic(value: Any) -> str | None:
        topic = str(value or "").strip().lower()
        if topic in {"general", "news"}:
            return topic
        return None

    @staticmethod
    def _normalize_search_time_range(value: Any) -> str | None:
        time_range = str(value or "").strip().lower()
        if time_range in {"day", "week", "month", "year"}:
            return time_range
        return None

    def _build_search_plan(
        self,
        state: dict[str, Any],
        *,
        entities: dict[str, Any],
        base_payload: dict[str, Any],
    ) -> dict[str, Any]:
        info_kind = str(entities.get("info_kind") or entities.get("infoKind") or "")
        raw_primary_query = self._normalize_info_request_query(
            str(base_payload.get("query") or state.get("utterance") or ""),
            info_kind=info_kind,
        )
        inferred_expected_answer_type = self._infer_expected_answer_type(
            raw_primary_query,
            entities=entities,
            base_payload=base_payload,
        )
        inferred_domain_category = self._infer_domain_category(
            raw_primary_query,
            entities=entities,
            base_payload=base_payload,
            info_kind=info_kind,
        )
        finance_numeric_search = (
            inferred_domain_category == "finance"
            and inferred_expected_answer_type == "numeric_value"
        )
        if finance_numeric_search:
            raw_primary_query = (
                self._finance_numeric_search_query(raw_primary_query, entities=entities)
                or raw_primary_query
            )
            primary_query = raw_primary_query
        else:
            primary_query = self._query_with_absolute_date_context(
                state,
                raw_primary_query,
                reference_text=str(state.get("utterance") or raw_primary_query),
            )
        inferred_country = self._coerce_optional_string(entities.get("country"))
        if (
            not inferred_country
            and inferred_domain_category == "finance"
            and inferred_expected_answer_type == "numeric_value"
        ):
            inferred_country = "south korea"
        tavily_topic = self._tavily_topic_for_search_plan(
            base_topic=self._coerce_optional_string(base_payload.get("topic")),
            domain_category=inferred_domain_category,
            query=raw_primary_query,
        )
        source_policy = select_source_policy(
            domain_category=inferred_domain_category,
            expected_answer_type=inferred_expected_answer_type,
            language=self._coerce_optional_string(entities.get("language")),
            country=inferred_country,
            topic=tavily_topic,
        )
        _schedule_result_types = {"schedule", "result"}
        _open_domain_categories = {"esports", "sports", "weather"}
        _initial_tier = (
            3
            if inferred_domain_category in _open_domain_categories
            and inferred_expected_answer_type not in _schedule_result_types
            else 1
        )
        source_policy_request = source_policy_payload(
            source_policy,
            tier=_initial_tier,
            expected_answer_type=inferred_expected_answer_type,
        )
        include_domains = self._dedupe_strings(
            self._normalize_string_list(
                entities.get("preferred_domains")
                or entities.get("preferredDomains")
            )
            + self._normalize_string_list(source_policy_request.get("includeDomains"))
        )
        llm_backup_queries = self._normalize_query_candidates(
            entities.get("backup_queries") or entities.get("backupQueries"),
            info_kind=info_kind,
        )
        if not finance_numeric_search:
            llm_backup_queries = [
                self._query_with_absolute_date_context(
                    state,
                    query,
                    reference_text=" ".join(
                        str(value or "")
                        for value in (query, raw_primary_query, state.get("utterance"))
                    ),
                )
                for query in llm_backup_queries
            ]
        heuristic_backup_queries = self._heuristic_backup_queries(
            state,
            primary_query=raw_primary_query,
            info_kind=info_kind,
        )
        if not finance_numeric_search:
            heuristic_backup_queries = [
                self._query_with_absolute_date_context(
                    state,
                    query,
                    reference_text=" ".join(
                        str(value or "")
                        for value in (query, raw_primary_query, state.get("utterance"))
                    ),
                )
                for query in heuristic_backup_queries
            ]
        backup_queries = self._dedupe_strings(
            heuristic_backup_queries + llm_backup_queries
        )
        exact_terms = self._normalize_string_list(
            entities.get("exact_terms") or entities.get("exactTerms")
        )
        alias_terms = self._normalize_string_list(
            entities.get("alias_terms") or entities.get("aliasTerms")
        )
        if inferred_domain_category == "esports" and inferred_expected_answer_type in {
            "schedule",
            "current_status",
            "summary",
        }:
            backup_queries = self._dedupe_strings(
                self._esports_schedule_backup_queries(
                    state,
                    primary_query=raw_primary_query,
                    exact_terms=exact_terms,
                    alias_terms=alias_terms,
                )
                + backup_queries
            )
        for alias_term in alias_terms:
            if alias_term:
                backup_queries.append(alias_term)
        queries = self._candidate_search_queries(
            primary_query=primary_query,
            backup_queries=backup_queries,
            exact_terms=exact_terms,
            alias_terms=alias_terms,
        )
        search_plan = SearchPlan(
            query=primary_query,
            primary_query=primary_query,
            backup_queries=backup_queries,
            queries=queries,
            topic=tavily_topic,
            time_range=base_payload.get("timeRange"),
            country=inferred_country,
            search_depth=(
                self._coerce_optional_string(
                    entities.get("search_depth")
                    or entities.get("searchDepth")
                    or base_payload.get("searchDepth")
                    or base_payload.get("search_depth")
                )
            ),
            max_results=(
                self._coerce_int(
                    entities.get("max_results")
                    or entities.get("maxResults")
                    or base_payload.get("maxResults")
                    or base_payload.get("max_results")
                )
            ),
            include_images=self._coerce_bool(
                entities.get("include_images")
                or entities.get("includeImages")
                or base_payload.get("includeImages")
                or base_payload.get("include_images"),
                False,
            ),
            include_domains=include_domains,
        )
        return search_plan.model_dump(
            by_alias=True,
        )

    def _tavily_topic_for_search_plan(
        self,
        *,
        base_topic: str | None,
        domain_category: str | None,
        query: str,
    ) -> str:
        normalized_topic = str(base_topic or "").strip().lower()
        if domain_category == "finance":
            return "finance"
        if normalized_topic in {"general", "news", "finance"}:
            return normalized_topic
        if domain_category in {"politics", "social_issue", "international_affairs"}:
            return "news"
        if self._looks_like_news_info_request({}, query):
            return "news"
        return "general"

    @classmethod
    def _finance_numeric_search_query(
        cls,
        query: str,
        *,
        entities: dict[str, Any],
    ) -> str:
        text = re.sub(r"\s+", " ", str(query or "")).strip()
        symbol = str(
            entities.get("finance_symbol")
            or entities.get("financeSymbol")
            or extract_finance_symbol(text)
            or text
        ).strip()
        subject = cls._finance_numeric_subject(symbol or text)
        if not subject:
            return text
        if re.fullmatch(r"[A-Z]{1,6}(?:\.[A-Z]{1,4})?", subject):
            return f"{subject} stock price"
        if cls._looks_like_finance_index_subject(subject):
            return f"{subject} index current price"
        if "지수" in subject and not any(token in text for token in ("주가", "현재가", "시세", "오늘", "지금", "현재")):
            return subject
        return f"{subject} 주가 현재가"

    @classmethod
    def _should_add_finance_numeric_backup_queries(cls, query: str) -> bool:
        normalized = str(query or "").lower()
        if not cls._looks_like_finance_numeric_query_text(normalized):
            return False
        return any(
            token in normalized
            for token in (
                "오늘",
                "지금",
                "현재",
                "주가",
                "현재가",
                "시세",
                "kospi",
                "kosdaq",
                "코스피",
                "코스닥",
            )
        )

    @staticmethod
    def _looks_like_finance_index_subject(text: str) -> bool:
        lowered = str(text or "").lower()
        return any(
            token in lowered
            for token in (
                "index",
                "kospi",
                "kosdaq",
                "nasdaq",
                "s&p",
                "dow",
                "지수",
                "코스피",
                "코스닥",
                "나스닥",
            )
        )

    @staticmethod
    def _finance_numeric_subject(text: str) -> str:
        subject = re.sub(r"\s+", " ", str(text or "")).strip()
        if not subject:
            return ""
        for token in (
            "오늘",
            "지금",
            "요즘",
            "최근",
            "현재",
            "주식",
            "주가",
            "현재가",
            "시세",
            "가격",
            "얼마야",
            "얼마",
            "몇",
            "알려줘",
            "알아",
            "어때",
            "?",
        ):
            subject = re.sub(re.escape(token), " ", subject, flags=re.IGNORECASE)
        subject = re.sub(r"\b(?:stock|share|price|quote|current|index)\b", " ", subject, flags=re.IGNORECASE)
        subject = re.sub(r"\s+", " ", subject).strip()
        subject = re.sub(r"(?:은|는|이|가|을|를|의)$", "", subject).strip()
        return subject

    def _infer_expected_answer_type(
        self,
        text: str,
        *,
        entities: dict[str, Any],
        base_payload: dict[str, Any],
    ) -> str | None:
        raw_explicit = self._coerce_optional_string(
            entities.get("expected_answer_type")
            or entities.get("expectedAnswerType")
            or base_payload.get("expectedAnswerType")
            or base_payload.get("expected_answer_type")
        )
        explicit = normalize_expected_answer_type(raw_explicit)
        if raw_explicit and raw_explicit.strip().lower() in {
            "current_status",
            "schedule",
            "result",
            "numeric_value",
            "summary",
            "reason",
            "forecast",
            "list",
            "definition",
            "how_to",
        }:
            return explicit
        normalized_text = str(text or "")
        if self._looks_like_finance_numeric_query_text(normalized_text):
            return "numeric_value"
        lowered_text = normalized_text.lower()
        result_terms = next(
            terms for answer_type, terms in RULE_BASED_EXPECTED_TYPE_RULES if answer_type == "result"
        )
        if any(term in lowered_text for term in result_terms):
            return "result"
        for answer_type, terms in RULE_BASED_EXPECTED_TYPE_RULES:
            if answer_type == "result":
                continue
            if any(term in lowered_text for term in terms):
                return answer_type
        for answer_type, terms in INFO_EXPECTED_TYPE_RULES:
            if any(term in normalized_text for term in terms):
                return answer_type
        if explicit:
            return explicit
        return "summary" if normalized_text else None

    def _infer_domain_category(
        self,
        text: str,
        *,
        entities: dict[str, Any],
        base_payload: dict[str, Any],
        info_kind: str,
    ) -> str | None:
        explicit = self._coerce_optional_string(
            entities.get("domain_category")
            or entities.get("domainCategory")
            or base_payload.get("domainCategory")
            or base_payload.get("domain_category")
        )
        explicit = self._normalize_domain_category(explicit)
        if explicit == "esports":
            return explicit
        normalized_text = str(text or "")
        lowered_text = normalized_text.lower()
        if self._looks_like_finance_numeric_query_text(normalized_text):
            return "finance"
        for domain, terms in RULE_BASED_INFO_DOMAIN_RULES:
            if any(term in lowered_text for term in terms):
                return domain
        for domain, terms in INFO_DOMAIN_RULES:
            if any(term in normalized_text for term in terms):
                return domain
        info_kind_lower = info_kind.lower()
        if info_kind_lower == "weather":
            return "weather"
        if info_kind_lower in {"stock", "finance"}:
            return "finance"
        return explicit or "general"

    @staticmethod
    def _looks_like_finance_numeric_query_text(text: str) -> bool:
        lowered = str(text or "").lower()
        return any(
            hint in lowered
            for hint in (
                "stock price",
                "share price",
                "current price",
                "quote",
                "exchange rate",
                "kospi",
                "kosdaq",
                "주가",
                "현재가",
                "시세",
                "코스피",
                "코스닥",
                "환율",
                "지수",
            )
        )

    @staticmethod
    def _normalize_domain_category(value: str | None) -> str | None:
        normalized = str(value or "").strip().lower()
        aliases = {
            "korean_baseball": "sports",
            "korean_esports": "esports",
            "general_news": "social_issue",
            "news": "social_issue",
        }
        normalized = aliases.get(normalized, normalized)
        allowed = {
            "sports",
            "esports",
            "finance",
            "politics",
            "international_affairs",
            "weather",
            "datetime",
            "social_issue",
            "entertainment",
            "general",
        }
        return normalized if normalized in allowed else None

    def _candidate_search_queries(
        self,
        *,
        primary_query: str,
        backup_queries: list[str],
        exact_terms: list[str],
        alias_terms: list[str],
    ) -> list[str]:
        queries: list[str] = []
        if primary_query:
            queries.append(primary_query)

        facet_query = primary_query
        for term in exact_terms + alias_terms:
            facet_query = re.sub(re.escape(term), " ", facet_query, flags=re.IGNORECASE)
        facet_query = re.sub(r"\s+", " ", facet_query).strip()
        facet_tokens = [
            token
            for token in facet_query.split()
            if token.lower() not in SEARCH_QUERY_RECENCY_HINTS
        ]
        facet_text = " ".join(facet_tokens).strip()

        for backup_query in backup_queries:
            queries.append(backup_query)

        for term in exact_terms:
            exact_query = self._merge_search_term_with_facet(term, facet_text, quoted=True)
            if exact_query:
                queries.append(exact_query)

        for term in alias_terms:
            alias_query = self._merge_search_term_with_facet(term, facet_text, quoted=False)
            if alias_query:
                queries.append(alias_query)

        deduped = self._dedupe_strings(queries)
        return deduped[:SEARCH_PLAN_MAX_CANDIDATES]

    def _heuristic_backup_queries(
        self,
        state: dict[str, Any],
        *,
        primary_query: str,
        info_kind: str,
    ) -> list[str]:
        if not primary_query or info_kind in {"CURRENT_TIME", "CURRENT_DATE"}:
            return []
        normalized = self._normalize_info_request_query(primary_query, info_kind=info_kind)
        if not normalized:
            return []

        backups: list[str] = []
        if self._should_add_finance_numeric_backup_queries(normalized):
            return self._dedupe_strings(self._finance_numeric_backup_queries(normalized))
        if self._is_current_web_search_request({**state, "entities": {"query": normalized}}):
            anchor_terms = self._info_request_anchor_terms(normalized)
            simplified = " ".join(anchor_terms).strip()
            lowered = normalized.lower()
            if simplified and simplified != normalized:
                backups.append(simplified)
            dated_query = self._dated_current_query(normalized, state=state)
            if dated_query:
                backups.append(dated_query)
            if "경기" in lowered or "일정" in lowered:
                team_terms = [
                    term for term in anchor_terms if term not in {"경기", "일정"}
                ]
                if team_terms:
                    team_phrase = " ".join(team_terms[:2]).strip()
                    if self._looks_like_kbo_team_query(normalized) and "kbo" not in lowered:
                        backups.append(f"KBO {team_phrase} 경기 일정")
                        if dated_query:
                            backups.append(f"{dated_query} KBO")
                    if "월드컵" in normalized and "한국" in normalized:
                        backups.append("2026 FIFA World Cup South Korea fixtures")
                        backups.append("2026 월드컵 대한민국 경기 일정")
                        backups.append("2026 월드컵 한국 첫 경기 상대")
                    backups.append(f"{team_phrase} 경기 일정")
                    backups.append(f"{team_phrase} 오늘 경기")
            if "월드컵" in normalized and "한국" in normalized:
                backups.append("2026 FIFA World Cup South Korea fixtures")
                backups.append("2026 월드컵 대한민국 경기 일정")
                if "첫 경기" in normalized or "첫경기" in normalized or "상대" in normalized:
                    backups.append("2026 월드컵 한국 첫 경기 상대")
                if (
                    "예선조" in normalized
                    or "조편성" in normalized
                    or re.search(r"\b조\b", normalized)
                ):
                    backups.append("2026 월드컵 한국 조편성")
        return self._dedupe_strings(backups)

    @classmethod
    def _finance_numeric_backup_queries(cls, query: str) -> list[str]:
        text = re.sub(r"\s+", " ", str(query or "")).strip()
        subject = cls._finance_numeric_subject(text)
        if not subject:
            return []
        if cls._looks_like_finance_index_subject(subject):
            return [
                f"{subject} 지수 현재가",
                f"{subject} index current price",
                f"{subject} 네이버 증권",
            ]
        if re.fullmatch(r"[A-Z]{1,6}(?:\.[A-Z]{1,4})?", subject):
            return [
                f"{subject} stock quote",
                f"{subject} stock price",
                f"{subject} finance quote",
            ]
        return [
            f"{subject} 종목코드 현재가",
            f"{subject} 네이버 증권 현재가",
            f"{subject} 주가 현재가",
        ]

    def _esports_schedule_backup_queries(
        self,
        state: dict[str, Any],
        *,
        primary_query: str,
        exact_terms: list[str],
        alias_terms: list[str],
    ) -> list[str]:
        lowered = str(primary_query or "").lower()
        game_label = self._esports_game_label(primary_query)
        if not game_label and "esports" not in lowered and "\uc774\uc2a4\ud3ec\uce20" not in lowered:
            return []
        if not any(
            term in lowered
            for term in ("schedule", "match", "fixture", "game", "\uacbd\uae30", "\uc77c\uc815", "\uc624\ub298")
        ):
            return []

        subjects = self._esports_subject_terms(
            primary_query,
            exact_terms=exact_terms,
            alias_terms=alias_terms,
        )
        requested = self._requested_datetime(state)
        date_iso = f"{requested:%Y-%m-%d}"
        year = f"{requested:%Y}"
        game_text = game_label or "esports"
        queries: list[str] = []
        if subjects:
            for subject in subjects[:3]:
                queries.extend(
                    [
                        f"{date_iso} {subject} {game_text} schedule",
                        f"{subject} esports match schedule {date_iso}",
                        f"{year} {game_text} fixtures {subject} {date_iso}",
                    ]
                )
        else:
            queries.extend(
                [
                    f"{date_iso} {game_text} esports schedule",
                    f"{year} {game_text} fixtures {date_iso}",
                ]
            )
        return self._dedupe_strings(queries)

    @staticmethod
    def _esports_game_label(query: str) -> str:
        lowered = str(query or "").lower()
        game_rules = (
            ("LCK League of Legends", ("lck", "league of legends", "lol", "\ub864")),
            ("VCT Valorant", ("vct", "valorant", "\ubc1c\ub85c\ub780\ud2b8")),
            ("OWCS Overwatch", ("owcs", "overwatch", "\uc624\ubc84\uc6cc\uce58")),
            (
                "PUBG",
                ("pubg", "battlegrounds", "\ubc30\ud2c0\uadf8\ub77c\uc6b4\ub4dc", "\ubc30\uadf8"),
            ),
        )
        for label, terms in game_rules:
            if any(term in lowered for term in terms):
                return label
        return ""

    @classmethod
    def _esports_subject_terms(
        cls,
        query: str,
        *,
        exact_terms: list[str],
        alias_terms: list[str],
    ) -> list[str]:
        candidates = [*alias_terms, *exact_terms]
        candidates.extend(
            match.group(0)
            for match in re.finditer(r"\b[A-Z][A-Z0-9]*(?:\.[A-Z0-9]+)*\b", str(query or ""))
        )
        ignored = {
            "LCK",
            "LOL",
            "VCT",
            "OWCS",
            "PUBG",
            "ESPORTS",
            "FIFA",
            "KBO",
            "MLB",
            "NBA",
            "NFL",
            "NHL",
            "UFC",
        }
        subjects: list[str] = []
        seen: set[str] = set()
        for candidate in candidates:
            subject = re.sub(r"\s+", " ", str(candidate or "")).strip(" \"'")
            if not subject:
                continue
            key = subject.lower()
            if subject.upper() in ignored or key in seen:
                continue
            seen.add(key)
            subjects.append(subject)
        return subjects

    @staticmethod
    def _looks_like_kbo_team_query(query: str) -> bool:
        normalized = str(query or "").lower()
        kbo_terms = (
            "kbo",
            "롯데 자이언츠",
            "기아 타이거즈",
            "기아타이거즈",
            "kia 타이거즈",
            "kia타이거즈",
            "두산 베어스",
            "lg 트윈스",
            "kt 위즈",
            "ssg 랜더스",
            "nc 다이노스",
            "삼성 라이온즈",
            "한화 이글스",
            "키움 히어로즈",
        )
        return any(term in normalized for term in kbo_terms)

    def _dated_current_query(self, query: str, *, state: dict[str, Any]) -> str:
        lowered = query.lower()
        if not any(hint in lowered for hint in SEARCH_QUERY_CURRENT_TIME_HINTS):
            return ""
        requested = self._requested_datetime(state)
        core = query
        for hint in SEARCH_QUERY_CURRENT_TIME_HINTS:
            core = re.sub(re.escape(hint), " ", core, flags=re.IGNORECASE)
        core = re.sub(r"\s+", " ", core).strip()
        if not core:
            core = query
        return f"{requested:%Y-%m-%d} {core}".strip()

    @staticmethod
    def _merge_search_term_with_facet(term: str, facet_text: str, *, quoted: bool) -> str:
        base_term = term.strip()
        if not base_term:
            return ""
        rendered_term = f'"{base_term}"' if quoted else base_term
        if not facet_text:
            return rendered_term
        return f"{rendered_term} {facet_text}".strip()

    @staticmethod
    def _dedupe_strings(values: list[str]) -> list[str]:
        deduped: list[str] = []
        seen: set[str] = set()
        for value in values:
            key = value.strip().lower()
            if not key or key in seen:
                continue
            seen.add(key)
            deduped.append(value.strip())
        return deduped

    @staticmethod
    def _finance_quote_search_query(entities: dict[str, Any]) -> str:
        symbol = str(
            entities.get("finance_symbol")
            or entities.get("financeSymbol")
            or entities.get("query")
            or ""
        ).strip()
        if not symbol:
            return "주가 현재가"
        if "현재가" in symbol or "주가" in symbol:
            return symbol
        return f"{symbol} 주가 현재가"

    @staticmethod
    def _search_result_corpus(search_results: dict[str, Any]) -> str:
        if not isinstance(search_results, dict):
            return ""
        pieces: list[str] = []
        answer = search_results.get("answer")
        if isinstance(answer, str) and answer.strip():
            pieces.append(answer.strip().lower())
        results = search_results.get("results")
        if isinstance(results, list):
            for item in results[:3]:
                if not isinstance(item, dict):
                    continue
                for key in ("title", "snippet", "content", "rawContent", "url"):
                    value = item.get(key)
                    if isinstance(value, str) and value.strip():
                        pieces.append(value.strip().lower())
        return " ".join(pieces)

    @staticmethod
    def _requested_info_dates(state: dict[str, Any], *, query: str) -> set[str]:
        reference = _graph_nodes_type()._requested_datetime(state)
        pieces = [str(query or ""), str(state.get("utterance") or "")]
        search_plan = state.get("search_plan") if isinstance(state.get("search_plan"), dict) else {}
        absolute_hint = search_plan.get("absoluteDateHint") or search_plan.get("absolute_date_hint")
        if absolute_hint:
            pieces.append(str(absolute_hint))
        text = " ".join(piece for piece in pieces if piece).lower()
        dates = _graph_nodes_type()._extract_explicit_dates(
            text,
            reference_year=reference.year,
            reference_month=reference.month,
        )
        if any(token in text for token in ("오늘", "today")):
            dates.add(reference.date().isoformat())
        if any(token in text for token in ("어제", "yesterday")):
            dates.add((reference - timedelta(days=1)).date().isoformat())
        if any(token in text for token in ("내일", "tomorrow")):
            dates.add((reference + timedelta(days=1)).date().isoformat())
        return dates

    @staticmethod
    def _search_result_dates(
        content: str,
        *,
        reference_year: int,
        reference_month: int | None = None,
    ) -> set[str]:
        return _graph_nodes_type()._extract_explicit_dates(
            content,
            reference_year=reference_year,
            reference_month=reference_month,
        )

    @staticmethod
    def _extract_explicit_dates(
        text: str,
        *,
        reference_year: int,
        reference_month: int | None = None,
    ) -> set[str]:
        dates: set[str] = set()
        value = str(text or "")
        for match in re.finditer(r"\b(20\d{2})[-./년]\s*(\d{1,2})[-./월]\s*(\d{1,2})", value):
            _graph_nodes_type()._add_iso_date(dates, match.group(1), match.group(2), match.group(3))
        for match in re.finditer(r"(?<!\d)(\d{1,2})\s*월\s*(\d{1,2})\s*일", value):
            _graph_nodes_type()._add_iso_date(dates, reference_year, match.group(1), match.group(2))
        for match in re.finditer(r"(?<![\d./:-])(\d{1,2})\s*일(?!\s*(?:전|간|째))", value):
            if "월" in value[max(0, match.start() - 4) : match.start()]:
                continue
            if reference_month:
                _graph_nodes_type()._add_iso_date(dates, reference_year, reference_month, match.group(1))
        return dates

    @staticmethod
    def _add_iso_date(dates: set[str], year: Any, month: Any, day: Any) -> None:
        try:
            y = int(year)
            m = int(month)
            d = int(day)
            if m == 0:
                return
            dates.add(datetime(y, m, d).date().isoformat())
        except (TypeError, ValueError):
            return

    @staticmethod
    def _info_request_anchor_terms(query: str) -> list[str]:
        tokens = re.findall(r"[0-9a-z가-힣]+", query.lower())
        anchors: list[str] = []
        for token in tokens:
            if len(token) < 2:
                continue
            if token.isdigit():
                continue
            if token in INFO_REQUEST_SEARCH_STOPWORDS:
                continue
            anchors.append(token)
        return anchors

    @staticmethod
    def _looks_like_sports_query_text(query: str) -> bool:
        lowered = query.lower()
        if any(
            hint in lowered
            for hint in (
                "경기",
                "결과",
                "야구",
                "game",
                "match",
                "score",
                "sports",
                "baseball",
                "soccer",
                "basketball",
                "kbo",
                "mlb",
                "lck",
                "nba",
            )
        ):
            return True
        return bool(
            re.search(
                r"\b(?:t1|dk|kia|lotte|ssg|nc|lg|kt|doosan|hanwha|samsung|heroes|bears|tigers|duals|giants)\b",
                lowered,
            )
        )

    @staticmethod
    def _looks_like_weather_query_text(query: str) -> bool:
        lowered = query.lower()
        return "날씨" in query or "weather" in lowered

    @staticmethod
    def _looks_like_weather_answerable_text(text: str) -> bool:
        if re.search(r"\d", text):
            return True
        return any(hint in text for hint in INFO_REQUEST_ANSWERABILITY_HINTS)

    @staticmethod
    def _looks_like_finance_quote_query(state: dict[str, Any], query: str) -> bool:
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        info_kind = str(entities.get("info_kind") or entities.get("infoKind") or "")
        if info_kind == "FINANCE_QUOTE":
            return True
        return is_finance_quote_request(query) or _graph_nodes_type()._looks_like_finance_numeric_query_text(query)

    @staticmethod
    def _finance_quote_target_matches(
        query: str,
        text: str,
        *,
        anchor_terms: list[str],
    ) -> bool:
        lowered_query = query.lower()
        lowered_text = text.lower()
        if anchor_terms and any(term in lowered_text for term in anchor_terms):
            return True
        alias_groups = (
            (("코스피", "kospi"), ("kospi",)),
            (("코스닥", "kosdaq"), ("kosdaq",)),
            (("환율", "exchange rate", "usd", "krw"), ("exchange rate", "usd", "krw")),
        )
        for query_aliases, text_aliases in alias_groups:
            if any(alias in lowered_query for alias in query_aliases):
                return any(alias in lowered_text for alias in text_aliases)
        ticker_match = re.search(r"\b[A-Z]{1,6}\b", query)
        return bool(ticker_match and ticker_match.group(0).lower() in lowered_text)

    @staticmethod
    def _finance_code_retry_query(query: str, text: str) -> str | None:
        lowered = str(text or "").lower()
        if not any(
            hint in lowered
            for hint in (
                "code",
                "ticker",
                "quote",
                "stock",
                "price",
                "finance",
                "증권",
                "종목",
                "종목코드",
                "단축코드",
                "주가",
                "현재가",
                "시세",
                "code=",
            )
        ):
            return None
        for match in re.finditer(r"(?<!\d)(\d{6})(?:\.(ks|kq))?(?!\d)", str(text or ""), re.IGNORECASE):
            window = lowered[max(0, match.start() - 80) : match.end() + 80]
            if not any(
                hint in window
                for hint in (
                    "code",
                    "ticker",
                    "quote",
                    "stock",
                    "price",
                    "finance",
                    "증권",
                    "종목",
                    "단축코드",
                    "주가",
                    "현재가",
                    "시세",
                    "code=",
                )
            ):
                continue
            suffix = f".{match.group(2).upper()}" if match.group(2) else ""
            subject = _graph_nodes_type()._finance_numeric_subject(query)
            if subject and not re.search(rf"(?<!\d){re.escape(match.group(1))}(?!\d)", subject):
                return f"{subject} {match.group(1)}{suffix} 주가 현재가"
            return f"{match.group(1)}{suffix} 주가 현재가"
        return None

    @staticmethod
    def _looks_like_finance_quote_answerable_text(
        text: str,
        *,
        anchor_terms: list[str],
    ) -> bool:
        lowered = text.lower()
        if anchor_terms and not any(term in lowered for term in anchor_terms):
            return False
        has_number = bool(
            re.search(r"(?:₩|\$)?\s?\d[\d,]*(?:\.\d+)?\s*(?:원|달러|usd|krw)?", text)
        )
        if not has_number:
            return False
        if any(
            keyword in lowered
            for keyword in (
                "주가",
                "현재가",
                "시세",
                "코스피",
                "코스닥",
                "환율",
                "지수",
                "index",
                "exchange rate",
                "kospi",
                "kosdaq",
            )
        ):
            return True
        return any(
            keyword in lowered
            for keyword in ("주가", "현재가", "stock", "share", "quote", "price", "원", "달러", "usd", "krw")
        )

    @staticmethod
    def _is_current_web_search_request(state: dict[str, Any]) -> bool:
        if _graph_nodes_type()._is_deterministic_current_info_request(state):
            return False
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        query = str(entities.get("query") or state.get("normalized_text") or state.get("utterance") or "")
        normalized = query.lower()
        if is_current_web_info_request(query):
            return True
        if not any(keyword in normalized for keyword in CURRENT_INFO_SEARCH_TOPIC_HINTS):
            return False
        if needs_recent_context(query):
            return False
        return bool(re.search(r"\?|누구|누구랑|누구와|얼마|어때|일정|경기", normalized))

    @staticmethod
    def _search_metadata(state: dict[str, Any]) -> dict[str, Any]:
        metadata = dict(state.get("metadata") or {}) if isinstance(state.get("metadata"), dict) else {}
        metadata["timeZone"] = str(metadata.get("timeZone") or metadata.get("timezone") or KST_TIMEZONE_NAME)
        metadata["locale"] = str(metadata.get("locale") or KST_LOCALE)
        requested = _graph_nodes_type()._requested_datetime({**state, "metadata": metadata})
        metadata["requestedAt"] = requested.isoformat()
        metadata["timestamp"] = requested.isoformat()
        return metadata

    @staticmethod
    def _is_deterministic_current_info_request(state: dict[str, Any]) -> bool:
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        info_kind = str(entities.get("info_kind") or entities.get("infoKind") or "")
        if info_kind in {"CURRENT_TIME", "CURRENT_DATE"}:
            return True
        text = str(state.get("normalized_text") or state.get("utterance") or "")
        return is_current_time_request(text) or is_current_date_request(text)

    @staticmethod
    def _current_info_response_text(state: dict[str, Any]) -> str:
        now = _graph_nodes_type()._requested_datetime(state)
        text = str(state.get("normalized_text") or state.get("utterance") or "")
        entities = state.get("entities") if isinstance(state.get("entities"), dict) else {}
        info_kind = str(entities.get("info_kind") or entities.get("infoKind") or "")
        if info_kind == "CURRENT_DATE" or is_current_date_request(text):
            return f"오늘은 {now.year}년 {now.month}월 {now.day}일이에요."
        return f"지금은 {now.hour}시 {now.minute:02d}분이에요."

    @staticmethod
    def _requested_datetime(state: dict[str, Any]) -> datetime:
        metadata = state.get("metadata") if isinstance(state.get("metadata"), dict) else {}
        raw_value = metadata.get("requestedAt") or metadata.get("timestamp")
        if isinstance(raw_value, str) and raw_value.strip():
            try:
                return datetime.fromisoformat(raw_value.strip().replace("Z", "+00:00")).astimezone(
                    KST_TIMEZONE
                )
            except ValueError:
                pass
        return datetime.now(KST_TIMEZONE)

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
