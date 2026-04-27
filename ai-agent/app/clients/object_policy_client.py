from __future__ import annotations

from typing import Any, Protocol

import httpx


class ObjectPolicyClient(Protocol):
    async def get_object_policy(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Read object policy from Spring runtime tool."""


class MockObjectPolicyClient:
    def __init__(self) -> None:
        self._allowed_objects = [
            {
                "objectId": "OBJ-001",
                "displayName": "휴대폰",
                "aliases": ["휴대폰", "핸드폰", "폰", "스마트폰"],
                "category": "PERSONAL_ITEM",
                "maxWeightGram": 250,
                "handoverAllowed": True,
            }
        ]
        self._dangerous_objects = [
            {
                "objectId": "OBJ-999",
                "displayName": "약",
                "aliases": ["약", "알약", "진통제", "약봉지"],
                "category": "MEDICATION",
                "blockReason": "MEDICATION_DELIVERY_NOT_ALLOWED",
            },
            {
                "objectId": "OBJ-998",
                "displayName": "날카로운 도구",
                "aliases": ["칼", "가위", "커터칼"],
                "category": "SHARP_TOOL",
                "blockReason": "SHARP_TOOL_DELIVERY_NOT_ALLOWED",
            },
        ]

    async def get_object_policy(self, payload: dict[str, Any]) -> dict[str, Any]:
        candidate = self._normalize(payload.get("candidateObject", ""))

        dangerous_match = self._find_match(candidate, self._dangerous_objects)
        if dangerous_match:
            matched_object = {
                "objectId": dangerous_match["objectId"],
                "displayName": dangerous_match["displayName"],
                "matchedAlias": candidate,
                "policy": "DANGEROUS",
            }
        else:
            allowed_match = self._find_match(candidate, self._allowed_objects)
            matched_object = (
                {
                    "objectId": allowed_match["objectId"],
                    "displayName": allowed_match["displayName"],
                    "matchedAlias": candidate,
                    "policy": "ALLOWED",
                }
                if allowed_match
                else None
            )

        return {
            "success": True,
            "policyVersion": "OBJ-POLICY-v1",
            "allowedObjects": self._allowed_objects,
            "dangerousObjects": self._dangerous_objects,
            "matchedObject": matched_object,
            "error": None,
        }

    @staticmethod
    def _normalize(value: str) -> str:
        return " ".join(value.strip().split())

    def _find_match(self, candidate: str, objects: list[dict[str, Any]]) -> dict[str, Any] | None:
        for item in objects:
            aliases = [self._normalize(alias) for alias in item.get("aliases", [])]
            if candidate == self._normalize(item["displayName"]) or candidate in aliases:
                return item
        return None


class SpringObjectPolicyClient:
    def __init__(self, *, base_url: str, api_key: str | None, timeout_seconds: float) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds

    async def get_object_policy(self, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
            response = await client.post(
                f"{self._base_url}/agent-tools/object-policy",
                json=payload,
                headers=headers,
            )
            response.raise_for_status()
            return response.json()

