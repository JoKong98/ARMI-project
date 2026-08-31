from __future__ import annotations

from fastapi.testclient import TestClient

from app.clients.context_client import MockContextClient
from app.clients.llm_client import MockLLMClient
from app.clients.object_policy_client import MockObjectPolicyClient
from app.clients.web_search_client import MockWebSearchClient
from app.config import AgentDependencies, Settings
from app.core.graph import compile_graph
from app.core.state import initial_agent_state
from app.main import app
from app.schemas.api import AgentPlanRequest, AgentPlanResponse, response_from_state
from tests.test_agent_plan_delivery import AGENT_PLAN_PATH, base_request

client = TestClient(app)


def test_classification_gate_path_keeps_api_contract_shape() -> None:
    for utterance in [
        "휴대폰 좀 줘",
        "오른쪽 팔이 불편한데 기록해줘",
        "간호사 불러줘",
        "멈춰",
        "약 가져다줘",
    ]:
        body = client.post(AGENT_PLAN_PATH, json=base_request(utterance)).json()
        AgentPlanResponse.model_validate(body)
        data = body["data"]

        assert data["responseText"]
        assert isinstance(data["payload"], dict)
        assert isinstance(data["actionPlan"], list)
        assert data["loopMeta"]["fastPathUsed"] is False
        assert "classification_gate" in data["loopMeta"]["loopTrace"]
        if data["agentState"] == "POLICY_BLOCKED":
            assert "reflection" not in data["loopMeta"]["loopTrace"]
            assert data["loopMeta"]["llmCallCount"] == 0
        else:
            assert "reflection" not in data["loopMeta"]["loopTrace"]
            assert data["loopMeta"]["llmCallCount"] <= 1


def test_router_path_delivery_payload_contract_matches_builder_shape() -> None:
    data = client.post(AGENT_PLAN_PATH, json=base_request("휴대폰 좀 줘")).json()["data"]

    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "DELIVER_OBJECT"
    assert {item["actionType"] for item in data["actionPlan"]} == {
        "SAVE_REQUEST_MISSION",
        "INVOKE_CONTROL_PC",
    }
    assert data["payload"]["robotTaskPayload"] is not None
    assert data["payload"]["requestRecordPayload"] is not None
    assert data["payload"]["robotTaskPayload"]["handoverTargetLocation"] == "patient_hand_zone"
    assert "missionId" not in data["payload"]["robotTaskPayload"]
    assert data["payload"]["staffPayload"] is None
    assert data["payload"]["nurseCallPayload"] is None
    assert data["payload"]["systemControlPayload"] is None
    _assert_payload_refs_exist(data)


def test_policy_blocked_short_circuits_to_finalization() -> None:
    data = client.post(AGENT_PLAN_PATH, json=base_request("약 가져다줘")).json()["data"]

    assert data["agentState"] == "POLICY_BLOCKED"
    assert data["actionPlan"] == []
    assert all(value is None for value in data["payload"].values())
    assert data["error"]["code"] == "POLICY_BLOCKED"
    assert "GET_OBJECT_POLICY" in data["loopMeta"]["usedTools"]
    assert data["loopMeta"]["loopTrace"] == [
        "state_init",
        "classification_gate",
        "fetch_object_policy",
        "finalization",
    ]


def test_classification_gate_path_still_passes_existing_finalization_node() -> None:
    graph = compile_graph(
        AgentDependencies(
            settings=Settings(),
            llm_client=MockLLMClient(),
            context_client=MockContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=MockWebSearchClient(),
        )
    )
    request = AgentPlanRequest.model_validate(base_request("휴대폰 좀 줘"))
    state = graph.invoke(initial_agent_state(request))
    response = response_from_state(state).model_dump(by_alias=True)["data"]

    assert state["fast_path_used"] is False
    assert "classification_gate" in state["loop_trace"]
    assert "reflection" not in state["loop_trace"]
    assert "finalization" in state["loop_trace"]
    assert response["agentState"] == "SUCCESS"


def _assert_payload_refs_exist(data: dict) -> None:
    for action in data["actionPlan"]:
        payload_ref = action["payloadRef"]
        assert payload_ref in data["payload"]
        assert data["payload"][payload_ref] is not None
