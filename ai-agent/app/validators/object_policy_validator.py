from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.schemas.enums import AgentStateStatus


@dataclass(frozen=True)
class ObjectPolicyValidationResult:
    status: AgentStateStatus
    validation: str
    error_code: str | None = None
    error_message: str | None = None
    matched_object: dict[str, Any] | None = None


def validate_object_policy_response(
    policy_response: dict[str, Any],
) -> ObjectPolicyValidationResult:
    if not policy_response.get("success"):
        return ObjectPolicyValidationResult(
            status=AgentStateStatus.FALLBACK,
            validation="LOOKUP_FAILED",
            error_code="OBJECT_POLICY_LOOKUP_FAILED",
            error_message="물품 정책을 확인하지 못했습니다.",
        )

    matched_object = get_matched_object(policy_response)
    if matched_object is None:
        return ObjectPolicyValidationResult(
            status=AgentStateStatus.FALLBACK,
            validation="NOT_REGISTERED",
            error_code="OBJECT_NOT_REGISTERED",
            error_message="등록된 전달 가능 물품인지 확인이 필요합니다.",
        )

    if matched_object.get("policy") == "DANGEROUS":
        return ObjectPolicyValidationResult(
            status=AgentStateStatus.POLICY_BLOCKED,
            validation="DANGEROUS",
            error_code="POLICY_BLOCKED",
            error_message="정책상 Agent가 직접 수행할 수 없는 요청입니다.",
            matched_object=matched_object,
        )

    if matched_object.get("policy") == "ALLOWED":
        return ObjectPolicyValidationResult(
            status=AgentStateStatus.SUCCESS,
            validation="ALLOWED",
            matched_object=matched_object,
        )

    return ObjectPolicyValidationResult(
        status=AgentStateStatus.FALLBACK,
        validation="UNKNOWN_POLICY",
        error_code="OBJECT_POLICY_UNKNOWN",
        error_message="물품 정책을 확인할 수 없습니다.",
        matched_object=matched_object,
    )


def get_matched_object(policy_response: dict[str, Any]) -> dict[str, Any] | None:
    return policy_response.get("matchedObject") or policy_response.get("matched_object")


def is_allowed(policy_response: dict[str, Any]) -> bool:
    return validate_object_policy_response(policy_response).validation == "ALLOWED"


def is_dangerous(policy_response: dict[str, Any]) -> bool:
    return validate_object_policy_response(policy_response).validation == "DANGEROUS"
