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
        error = policy_response.get("error")
        has_lookup_error = (
            isinstance(error, dict)
            and error.get("code")
            and error.get("code") != "OBJECT_NOT_REGISTERED"
        )
        if has_lookup_error:
            return ObjectPolicyValidationResult(
                status=AgentStateStatus.FALLBACK,
                validation="LOOKUP_FAILED",
                error_code=str(error.get("code")),
                error_message=str(error.get("message") or error.get("code")),
            )
        return ObjectPolicyValidationResult(
            status=AgentStateStatus.FALLBACK,
            validation="NOT_REGISTERED",
            error_code="OBJECT_NOT_REGISTERED",
            error_message="등록된 전달 가능 물품인지 확인이 필요합니다.",
        )

    policy = matched_object.get("policy")
    handover_allowed = matched_object.get("handoverAllowed")
    if policy in {"DANGEROUS", "BLOCKED", "RESTRICTED"} or handover_allowed is False:
        return ObjectPolicyValidationResult(
            status=AgentStateStatus.POLICY_BLOCKED,
            validation="DANGEROUS",
            error_code="POLICY_BLOCKED",
            error_message="정책상 Agent가 직접 수행할 수 없는 요청입니다.",
            matched_object=matched_object,
        )

    if policy == "ALLOWED" and handover_allowed is not False:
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
    data = get_policy_data(policy_response)
    matched_object = data.get("matchedObject") or data.get("matched_object")
    return matched_object if isinstance(matched_object, dict) else None


def get_policy_data(policy_response: dict[str, Any]) -> dict[str, Any]:
    data = policy_response.get("data")
    if isinstance(data, dict):
        return data
    return policy_response


def is_allowed(policy_response: dict[str, Any]) -> bool:
    return validate_object_policy_response(policy_response).validation == "ALLOWED"


def is_dangerous(policy_response: dict[str, Any]) -> bool:
    return validate_object_policy_response(policy_response).validation == "DANGEROUS"
