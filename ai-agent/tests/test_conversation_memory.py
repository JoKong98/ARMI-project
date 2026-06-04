from __future__ import annotations

from typing import Any

from app.clients.llm_client import MockLLMClient
from app.clients.object_policy_client import MockObjectPolicyClient
from app.clients.web_search_client import MockWebSearchClient
from app.config import AgentDependencies, Settings
from app.core.graph import compile_graph
from app.schemas.api import AgentPlanRequest
from app.services.agent_plan_service import run_agent_plan
from app.services.conversation_memory import InMemoryConversationStore


def test_agent_session_memory_resolves_follow_up_reference_when_context_tool_is_empty() -> None:
    settings = Settings(agent_session_memory_enabled=True, use_mock_clients=False)
    dependencies = AgentDependencies(
        settings=settings,
        llm_client=MockLLMClient(),
        reasoning_client=MockLLMClient(),
        response_client=MockLLMClient(),
        info_answer_client=MockLLMClient(),
        reference_resolution_client=MockLLMClient(),
        context_client=EmptyContextClient(),
        object_policy_client=MockObjectPolicyClient(),
        web_search_client=MockWebSearchClient(),
        conversation_store=InMemoryConversationStore(max_messages_per_session=10),
    )
    graph = compile_graph(dependencies)

    run_agent_plan(_request("휴대폰 줘"), graph, dependencies)
    response = run_agent_plan(_request("그거 가져다줘"), graph, dependencies)
    data = response.model_dump(by_alias=True)["data"]

    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "DELIVER_OBJECT"
    assert data["payload"]["robotTaskPayload"]["targetObject"] == "cell_phone"
    assert "GET_RECENT_CONTEXT" in data["loopMeta"]["usedTools"]


def _request(utterance: str) -> AgentPlanRequest:
    return AgentPlanRequest.model_validate(
        {
            "requestId": f"REQ-{utterance}",
            "sessionId": "SESSION-MEMORY-001",
            "patientId": "PATIENT-MEMORY-001",
            "utterance": utterance,
            "contextWindowSize": 5,
            "channel": "VOICE",
            "metadata": {
                "timestamp": "2026-04-24T10:00:00+09:00",
                "roomId": "ROOM-501",
                "bedId": "BED-01",
                "deviceId": "DEVICE-001",
            },
        }
    )


class EmptyContextClient:
    async def get_recent_context(self, payload: dict[str, Any]) -> dict[str, Any]:
        del payload
        return {"success": True, "data": {"conversationHistory": []}, "error": None}
