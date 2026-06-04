from __future__ import annotations

from typing import Any

from app.clients.context_client import CONTEXT_TOOL_PATH, HttpContextClient, MockContextClient
from app.clients.llm_client import MockLLMClient
from app.clients.object_policy_client import (
    OBJECT_POLICY_TOOL_PATH,
    HttpObjectPolicyClient,
    MockObjectPolicyClient,
)
from app.clients.web_search_client import MockWebSearchClient
from app.config import AgentDependencies, Settings, build_dependencies
from app.core.graph import compile_graph
from app.core.state import initial_agent_state
from app.schemas.api import AgentPlanRequest, response_from_state
from app.validators.object_policy_validator import validate_object_policy_response


def test_build_dependencies_uses_mock_clients_when_spring_base_url_missing() -> None:
    dependencies = build_dependencies(Settings(spring_base_url=None, use_mock_clients=False))

    assert isinstance(dependencies.context_client, MockContextClient)
    assert isinstance(dependencies.object_policy_client, MockObjectPolicyClient)


def test_build_dependencies_uses_http_clients_when_spring_base_url_exists() -> None:
    dependencies = build_dependencies(
        Settings(spring_base_url="http://spring.local", use_mock_clients=False)
    )

    assert isinstance(dependencies.context_client, HttpContextClient)
    assert isinstance(dependencies.object_policy_client, HttpObjectPolicyClient)


def test_http_runtime_tool_paths_match_internal_api_contract() -> None:
    assert CONTEXT_TOOL_PATH == "/internal/api/v1/agent-tools/context"
    assert OBJECT_POLICY_TOOL_PATH == "/internal/api/v1/agent-tools/object-policy"


def test_get_recent_context_failure_degrades_to_empty_context() -> None:
    graph = compile_graph(
        AgentDependencies(
            settings=Settings(),
            llm_client=MockLLMClient(),
            context_client=FailingContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=MockWebSearchClient(),
        )
    )
    state = graph.invoke(initial_agent_state(_request("그거 가져다줘")))

    response = response_from_state(state).model_dump(by_alias=True)["data"]
    assert state["recent_context"] == []
    assert response["agentState"] in {"FALLBACK", "SUCCESS"}
    assert "GET_RECENT_CONTEXT" in response["loopMeta"]["usedTools"]


def test_get_object_policy_failure_falls_back_without_action_plan() -> None:
    graph = compile_graph(
        AgentDependencies(
            settings=Settings(),
            llm_client=MockLLMClient(),
            context_client=MockContextClient(),
            object_policy_client=FailingObjectPolicyClient(),
            web_search_client=MockWebSearchClient(),
        )
    )
    state = graph.invoke(initial_agent_state(_request("휴대폰 줘")))

    response = response_from_state(state).model_dump(by_alias=True)["data"]
    assert response["agentState"] == "ERROR"
    assert response["taskType"] == "ROBOT_ACTION"
    assert response["intent"] == "DELIVER_OBJECT"
    assert response["actionPlan"] == []
    assert all(value is None for value in response["payload"].values())
    assert response["error"]["code"] == "OBJECT_POLICY_LOOKUP_FAILED"
    assert response["loopMeta"]["finalReason"] == "OBJECT_POLICY_LOOKUP_FAILED"
    assert response["loopMeta"]["policyDecision"] == "ERROR"
    assert response["loopMeta"]["targetObjectValidation"] == "ERROR"
    assert "이해" not in response["responseText"]
    assert "GET_OBJECT_POLICY" in response["loopMeta"]["usedTools"]


def test_spring_object_policy_not_blocked_maps_to_allowed() -> None:
    result = validate_object_policy_response(
        {
            "success": True,
            "data": {
                "requestId": 7001,
                "candidateObject": "phone",
                "policy": "NOT_BLOCKED",
                "handoverAllowed": True,
                "matchedProhibitedItemId": None,
                "matchedItemName": None,
                "category": None,
                "blockReason": None,
            },
            "error": None,
        }
    )

    assert result.validation == "ALLOWED"
    assert result.matched_object is not None
    assert result.matched_object["displayName"] == "phone"


def test_spring_object_policy_blocked_maps_to_policy_blocked() -> None:
    result = validate_object_policy_response(
        {
            "success": True,
            "data": {
                "requestId": 7001,
                "candidateObject": "medicine",
                "policy": "BLOCKED",
                "handoverAllowed": False,
                "matchedProhibitedItemId": 12,
                "matchedItemName": "medicine",
                "category": "MEDICATION",
                "blockReason": "MEDICATION_DELIVERY_NOT_ALLOWED",
            },
            "error": None,
        }
    )

    assert result.validation == "DANGEROUS"
    assert result.error_code == "POLICY_BLOCKED"


def _request(utterance: str) -> AgentPlanRequest:
    return AgentPlanRequest.model_validate(
        {
            "requestId": "REQ-TOOL-001",
            "sessionId": "SESSION-TOOL-001",
            "patientId": "PATIENT-TOOL-001",
            "utterance": utterance,
            "contextWindowSize": 5,
            "channel": "VOICE",
            "metadata": {
                "roomId": "ROOM-501",
                "bedId": "BED-01",
                "deviceId": "DEVICE-001",
            },
        }
    )


class FailingContextClient:
    async def get_recent_context(self, payload: dict[str, Any]) -> dict[str, Any]:
        raise TimeoutError("context tool timeout")


class FailingObjectPolicyClient:
    async def get_object_policy(self, payload: dict[str, Any]) -> dict[str, Any]:
        raise TimeoutError("object policy timeout")
