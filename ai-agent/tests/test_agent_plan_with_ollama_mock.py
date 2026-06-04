from __future__ import annotations

import json

import httpx

from app.clients.context_client import MockContextClient
from app.clients.llm_client import QwenOllamaLLMClient
from app.clients.object_policy_client import MockObjectPolicyClient
from app.clients.web_search_client import MockWebSearchClient
from app.config import AgentDependencies, Settings
from app.core.graph import compile_graph
from app.core.state import initial_agent_state
from app.schemas.api import AgentPlanRequest, response_from_state
from tests.test_agent_plan_delivery import base_request


def test_agent_plan_can_use_ollama_client_with_mock_transport() -> None:
    analysis = {
        "problem_type": "ROBOT_ACTION",
        "problem_definition": "환자가 휴대폰 전달을 요청했다.",
        "task_type": "ROBOT_ACTION",
        "intent": "DELIVER_OBJECT",
        "intent_confidence": 0.94,
        "entities": {"target_object": "휴대폰"},
        "required_outcome": "Spring이 물품 전달 payload를 실행할 수 있도록 생성",
        "constraints": ["Agent는 직접 실행하지 않는다."],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        del request
        return httpx.Response(
            200,
            json={"message": {"content": json.dumps(analysis, ensure_ascii=False)}},
        )

    settings = Settings(llm_provider="ollama_qwen", ollama_model="qwen-test")
    llm_client = QwenOllamaLLMClient(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        timeout=settings.ollama_timeout_seconds,
        temperature=settings.ollama_temperature,
        top_p=settings.ollama_top_p,
        think=settings.ollama_think,
        transport=httpx.MockTransport(handler),
    )
    dependencies = AgentDependencies(
        settings=settings,
        llm_client=llm_client,
        context_client=MockContextClient(),
        object_policy_client=MockObjectPolicyClient(),
        web_search_client=MockWebSearchClient(),
    )

    graph = compile_graph(dependencies)
    request = AgentPlanRequest.model_validate(base_request("휴대폰 좀 줘"))
    result = graph.invoke(initial_agent_state(request))
    response = response_from_state(result).model_dump(by_alias=True)["data"]

    assert response["agentState"] == "SUCCESS"
    assert response["taskType"] == "ROBOT_ACTION"
    assert response["intent"] == "DELIVER_OBJECT"
    assert response["payload"]["robotTaskPayload"]["targetObject"] == "cell_phone"
    assert all(
        item["actionType"] not in {"GET_RECENT_CONTEXT", "GET_OBJECT_POLICY", "WEB_SEARCH"}
        for item in response["actionPlan"]
    )
