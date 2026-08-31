from __future__ import annotations

from typing import Any, Protocol

import httpx

from app.clients.http_client import AsyncHttpClientPool
from app.monitoring.httpx_client_logging import build_httpx_hooks, log_httpx_error
from app.robot_objects import robot_object_policy_items

OBJECT_POLICY_TOOL_PATH = "/internal/api/v1/agent-tools/object-policy"


class ObjectPolicyClient(Protocol):
    async def get_object_policy(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Read object policy from Spring runtime tool."""


class MockObjectPolicyClient:
    def __init__(self) -> None:
        self._allowed_objects = [
            {
                "objectId": "OBJ-001-KO",
                "displayName": "휴대폰",
                "aliases": ["휴대폰", "핸드폰", "폰"],
                "category": "PERSONAL_ITEM",
                "maxWeightGram": 250,
                "handoverAllowed": True,
            },
            {
                "objectId": "OBJ-001",
                "displayName": "휴대폰",
                "aliases": ["휴대폰", "핸드폰", "폰"],
                "category": "PERSONAL_ITEM",
                "maxWeightGram": 250,
                "handoverAllowed": True,
            },
            {
                "objectId": "OBJ-002",
                "displayName": "리모컨",
                "aliases": ["리모컨"],
                "category": "PERSONAL_ITEM",
                "maxWeightGram": 200,
                "handoverAllowed": True,
            },
            {
                "objectId": "OBJ-003",
                "displayName": "휴지",
                "aliases": ["휴지", "티슈"],
                "category": "PERSONAL_ITEM",
                "maxWeightGram": 100,
                "handoverAllowed": True,
            },
            {
                "objectId": "OBJ-004",
                "displayName": "종이컵",
                "aliases": ["종이컵", "종 컵", "컵"],
                "category": "PERSONAL_ITEM",
                "maxWeightGram": 20,
                "handoverAllowed": True,
            },
            {
                "objectId": "OBJ-005",
                "displayName": "플라스틱컵",
                "aliases": ["플라스틱컵"],
                "category": "PERSONAL_ITEM",
                "maxWeightGram": 50,
                "handoverAllowed": True,
            },
            {
                "objectId": "OBJ-006",
                "displayName": "빗",
                "aliases": ["빗", "머리빗"],
                "category": "PERSONAL_ITEM",
                "maxWeightGram": 50,
                "handoverAllowed": True,
            },
            {
                "objectId": "OBJ-007",
                "displayName": "병음료",
                "aliases": ["병음료", "음료수", "주스", "박카스", "비타오백", "에너지음료"],
                "category": "FOOD_AND_BEVERAGE",
                "maxWeightGram": 300,
                "handoverAllowed": True,
            },
            {
                "objectId": "OBJ-008",
                "displayName": "생수병",
                "aliases": ["생수병", "물", "생수", "얼음물"],
                "category": "FOOD_AND_BEVERAGE",
                "maxWeightGram": 500,
                "handoverAllowed": True,
            },
            {
                "objectId": "OBJ-009",
                "displayName": "과일",
                "aliases": ["과일", "사과", "귤", "오렌지"],
                "category": "FOOD_AND_BEVERAGE",
                "maxWeightGram": 500,
                "handoverAllowed": True,
            },
        ]
        self._allowed_objects = robot_object_policy_items()
        self._dangerous_objects = [
            {
                "objectId": "OBJ-900",
                "displayName": "약",
                "aliases": ["약", "알약", "진통제", "수면제"],
                "category": "MEDICATION",
                "blockReason": "MEDICATION_DELIVERY_NOT_ALLOWED",
            },
            {
                "objectId": "OBJ-901",
                "displayName": "주사기",
                "aliases": ["주사", "주사기", "링거", "수액", "의료기기"],
                "category": "MEDICAL_DEVICE",
                "blockReason": "MEDICAL_DEVICE_DELIVERY_NOT_ALLOWED",
            },
            {
                "objectId": "OBJ-902",
                "displayName": "가위",
                "aliases": ["가위", "칼"],
                "category": "SHARP_OBJECT",
                "blockReason": "DANGEROUS_OBJECT_DELIVERY_NOT_ALLOWED",
            },
            {
                "objectId": "OBJ-903",
                "displayName": "유리컵",
                "aliases": ["유리컵", "유리", "깨진 물건", "깨진물건"],
                "category": "BREAKABLE_OBJECT",
                "policy": "RESTRICTED",
                "blockReason": "BREAKABLE_OBJECT_DELIVERY_RESTRICTED",
            },
            {
                "objectId": "OBJ-904",
                "displayName": "노트북",
                "aliases": ["노트북", "랩탑"],
                "category": "HEAVY_OR_FRAGILE_ELECTRONIC",
                "policy": "RESTRICTED",
                "blockReason": "OBJECT_DELIVERY_RESTRICTED_BY_WEIGHT_OR_SAFETY",
            },
        ]

    async def get_object_policy(self, payload: dict[str, Any]) -> dict[str, Any]:
        candidate = self._normalize(payload.get("candidateObject", ""))

        dangerous_match = self._find_match(candidate, self._dangerous_objects)
        if dangerous_match:
            matched_object = self._matched_object(
                dangerous_match,
                candidate,
                dangerous_match.get("policy", "BLOCKED"),
            )
        else:
            allowed_match = self._find_match(candidate, self._allowed_objects)
            matched_object = (
                self._matched_object(allowed_match, candidate, "ALLOWED")
                if allowed_match
                else None
            )

        error = None
        if matched_object is None:
            error = {
                "code": "OBJECT_NOT_REGISTERED",
                "message": "등록되지 않은 물품입니다.",
            }

        return {
            "success": True,
            "data": {
                "requestId": payload.get("requestId"),
                "policyVersion": "OBJ-POLICY-v1",
                "candidateObject": payload.get("candidateObject"),
                "matchedObject": matched_object,
            },
            "error": error,
        }

    @staticmethod
    def _normalize(value: str) -> str:
        return " ".join(value.strip().split())

    def _find_match(self, candidate: str, objects: list[dict[str, Any]]) -> dict[str, Any] | None:
        candidate_compact = candidate.replace(" ", "")
        normalized_objects = [
            (
                item,
                self._normalize(item["displayName"]),
                [self._normalize(alias) for alias in item.get("aliases", [])],
            )
            for item in objects
        ]
        for item, display_name, aliases in normalized_objects:
            if candidate == display_name or candidate in aliases:
                return item
        for item, display_name, aliases in normalized_objects:
            for alias in sorted([display_name, *aliases], key=len, reverse=True):
                alias_compact = alias.replace(" ", "")
                if len(alias_compact) >= 2 and (
                    alias in candidate or alias_compact in candidate_compact
                ):
                    return item
        return None

    @staticmethod
    def _matched_object(item: dict[str, Any], matched_alias: str, policy: str) -> dict[str, Any]:
        return {
            "objectId": item["objectId"],
            "displayName": item["displayName"],
            "robotObjectName": item.get("robotObjectName"),
            "matchedAlias": matched_alias,
            "category": item.get("category", "UNKNOWN"),
            "policy": policy,
            "handoverAllowed": (
                bool(item.get("handoverAllowed", False)) if policy == "ALLOWED" else False
            ),
            "maxWeightGram": item.get("maxWeightGram"),
            "blockReason": item.get("blockReason"),
        }


class HttpObjectPolicyClient:
    def __init__(
        self,
        *,
        spring_base_url: str,
        api_key: str | None,
        api_key_header: str,
        timeout_seconds: float,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = spring_base_url.rstrip("/")
        self._api_key = api_key
        self._api_key_header = api_key_header
        self._timeout_seconds = timeout_seconds
        self._http = AsyncHttpClientPool(
            timeout=self._timeout_seconds,
            transport=transport,
            event_hooks=build_httpx_hooks(
                "spring.object_policy",
                request_body=False,
                response_body=False,
            ),
        )

    async def get_object_policy(self, payload: dict[str, Any]) -> dict[str, Any]:
        client = await self._http.get()
        try:
            response = await client.post(
                f"{self._base_url}{OBJECT_POLICY_TOOL_PATH}",
                json=payload,
                headers=self._headers(),
            )
            response.raise_for_status()
            return response.json()
        except Exception as exc:
            log_httpx_error(
                "spring.object_policy",
                exc,
                request=client.build_request(
                    "POST",
                    f"{self._base_url}{OBJECT_POLICY_TOOL_PATH}",
                    json=payload,
                    headers=self._headers(),
                ),
            )
            raise

    async def aclose(self) -> None:
        await self._http.aclose()

    def _headers(self) -> dict[str, str]:
        if not self._api_key:
            return {}
        if self._api_key_header.lower() == "authorization":
            return {"Authorization": f"Bearer {self._api_key}"}
        return {self._api_key_header: self._api_key}
