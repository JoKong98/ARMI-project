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
