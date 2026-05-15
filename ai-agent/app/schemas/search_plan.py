from __future__ import annotations

from pydantic import ConfigDict, Field, field_validator

from app.schemas.base import CamelModel, to_camel


class SearchPlan(CamelModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        use_enum_values=True,
        extra="ignore",
    )

    query: str | None = None
    primary_query: str | None = None
    backup_queries: list[str] = Field(default_factory=list)
    queries: list[str] = Field(default_factory=list)
    topic: str | None = None
    time_range: str | None = Field(default=None, alias="timeRange")
    country: str | None = None
    search_depth: str | None = None
    max_results: int | None = None
    include_answer: bool | str | None = None
    include_raw_content: bool | None = None
    include_images: bool | None = None
    include_image_descriptions: bool | None = None
    chunks_per_source: int | None = None
    include_domains: list[str] = Field(default_factory=list)
    exclude_domains: list[str] = Field(default_factory=list)

    @field_validator("include_domains", "exclude_domains", mode="before")
    @classmethod
    def _normalize_domain_list(
        cls,
        value: object,
    ) -> list[str]:
        if value is None:
            return []
        if not isinstance(value, list):
            return []
        normalized: list[str] = []
        seen: set[str] = set()
        for item in value:
            text = str(item or "").strip()
            if text and text not in seen:
                seen.add(text)
                normalized.append(text)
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
