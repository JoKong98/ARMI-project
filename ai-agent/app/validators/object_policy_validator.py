from __future__ import annotations

from typing import Any


def get_matched_object(policy_response: dict[str, Any]) -> dict[str, Any] | None:
    return policy_response.get("matchedObject") or policy_response.get("matched_object")


def is_allowed(policy_response: dict[str, Any]) -> bool:
    matched_object = get_matched_object(policy_response)
    return bool(matched_object and matched_object.get("policy") == "ALLOWED")


def is_dangerous(policy_response: dict[str, Any]) -> bool:
    matched_object = get_matched_object(policy_response)
    return bool(matched_object and matched_object.get("policy") == "DANGEROUS")

