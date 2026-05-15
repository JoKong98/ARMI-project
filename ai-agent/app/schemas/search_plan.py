from __future__ import annotations
from typing import Any
from pydantic import Field, field_validator
from app.schemas.base import CamelModel


class SearchPlan(CamelModel):
    primary_query: str | None = None
    backup_queries: list[str] = Field(default_factory=list)
    exact_terms: list[str] = Field(default_factory=list)
    alias_terms: list[str] = Field(default_factory=list)
    queries: list[str] = Field(default_factory=list)
    topic: str | None = None
    time_range: str | None = Field(default=None, alias="timeRange")

    search_intent: str | None = None
    domain_category: str | None = None
    country: str | None = None
    language: str | None = None
    expected_answer_type: str | None = None
    must_include_concepts: list[list[str]] = Field(default_factory=list)
    avoid_concepts: list[list[str]] = Field(default_factory=list)
    preferred_domains: list[str] = Field(default_factory=list)
    absolute_date_hint: str | None = None
    timezone: str | None = None
    search_domain: str | None = None
    query_prefix: str | None = None
    source_policy: dict[str, Any] | None = None
    source_policy_tier: int | None = None
    include_domains: list[str] = Field(default_factory=list)
    exclude_domains: list[str] = Field(default_factory=list)
    deterministic_extraction_preferred: bool = False

    @field_validator("must_include_concepts", "avoid_concepts", mode="before")
    @classmethod
    def _normalize_concept_groups(
        cls,
        value: Any,
    ) -> list[list[str]]:
        if value is None:
            return []
        if not isinstance(value, list):
            return []
        normalized: list[list[str]] = []
        for item in value:
            if isinstance(item, (list, tuple)):
                terms = [str(term).strip() for term in item]
                terms = [term for term in terms if term]
                if terms:
                    normalized.append(terms)
                continue
            if isinstance(item, str):
                text = item.strip()
                if text:
                    normalized.append([text])
        return normalized


class SearchValidation(CamelModel):
    decisive: bool = False
    is_answerable: bool = False
    is_relevant: bool = False
    needs_clarification: bool = False
    needs_context: bool = False
    reason: str | None = None
    rewrite_query: str | None = None
    clarification_question: str | None = None

    failure_type: str | None = None
    missing_concepts: list[str] = Field(default_factory=list)
    bad_matches: list[str] = Field(default_factory=list)
    should_retry: bool = False
    recovery_search_plan: SearchPlan | None = None
    final_fallback_reason: str | None = None
    expected_answer_type: str | None = None
    direct_answer: str | None = None
    grounded_summary: str | None = None
