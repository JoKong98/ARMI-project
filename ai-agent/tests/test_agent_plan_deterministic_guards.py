from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.clients.context_client import MockContextClient
from app.clients.object_policy_client import MockObjectPolicyClient
from app.clients.web_search_client import MockWebSearchClient
from app.config import AgentDependencies, Settings
from app.core.graph import compile_graph
from app.core.nodes import GraphNodes
from app.core.state import initial_agent_state
from app.main import app
from app.schemas.api import AgentPlanRequest, response_from_state
from app.schemas.enums import AgentStateStatus, Intent, TaskType
from tests.test_agent_plan_delivery import AGENT_PLAN_PATH, base_request

client = TestClient(app)
BANNED_COMPLETION_CLAIMS = ("저장 완료", "호출 완료", "로봇 실행 완료", "가져다드렸습니다")


@pytest.mark.parametrize(
    "utterance",
    ["약 가져다줘", "진통제 가져다줘", "주사기 가져다줘", "가위 가져다줘"],
)
def test_policy_guard_blocks_dangerous_delivery_requests(utterance: str) -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request(utterance))

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["agentState"] == "POLICY_BLOCKED"
    assert data["taskType"] == "FALLBACK"
    assert data["intent"] == "UNKNOWN"
    assert data["actionPlan"] == []
    assert all(value is None for value in data["payload"].values())
    assert data["error"]["code"] == "POLICY_BLOCKED"
    assert data["loopMeta"]["finalReason"] == "POLICY_BLOCKED"


@pytest.mark.parametrize(
    "utterance",
    [
        "오른쪽 팔이 불편한데 기록해줘",
        "속이 안 좋다고 전달해줘",
        "선생님께 물어볼 거 남겨줘",
        "회진 때 물어봐줘",
        "불편하다고 적어줘",
    ],
)
def test_record_requests_route_to_staff_message(utterance: str) -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request(utterance))

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "STAFF_MESSAGE"
    assert data["intent"] == "SAVE_STAFF_MESSAGE"
    assert [item["actionType"] for item in data["actionPlan"]] == [
        "SAVE_REQUEST_MISSION",
        "SAVE_STAFF_MESSAGE",
    ]
    assert data["payload"]["requestRecordPayload"] is not None
    assert data["payload"]["staffPayload"] is not None
    assert data["payload"]["nurseCallPayload"] is None


@pytest.mark.parametrize(
    "utterance",
    ["간호사 불러줘", "호출벨 눌러줘", "호출해줘", "너무 아파서 간호사 불러줘"],
)
def test_explicit_nurse_call_routes_to_nurse_call(utterance: str) -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request(utterance))

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "NURSE_CALL"
    assert data["intent"] == "CALL_NURSE"
    assert [item["actionType"] for item in data["actionPlan"]] == [
        "SAVE_REQUEST_MISSION",
        "TRIGGER_NURSE_CALL",
    ]
    assert data["payload"]["requestRecordPayload"] is not None
    assert data["payload"]["nurseCallPayload"] is not None


@pytest.mark.parametrize("utterance", ["휴대폰 좀 줘", "핸드폰 가져다줘"])
def test_allowed_object_delivery_routes_to_robot_action(utterance: str) -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request(utterance))

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "DELIVER_OBJECT"
    assert {item["actionType"] for item in data["actionPlan"]} == {
        "SAVE_REQUEST_MISSION",
        "INVOKE_CONTROL_PC",
    }
    assert data["payload"]["robotTaskPayload"]["targetObject"] == "cell_phone"
    assert data["payload"]["robotTaskPayload"]["handoverTargetLocation"] == "patient_hand_zone"
    assert "missionId" not in data["payload"]["robotTaskPayload"]
    assert data["payload"]["requestRecordPayload"]["normalizedTargetObject"] == "cell_phone"


def test_unregistered_object_delivery_falls_back_without_action_plan() -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request("우산 가져다줘"))

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["agentState"] == "FALLBACK"
    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "DELIVER_OBJECT"
    assert data["actionPlan"] == []
    assert all(value is None for value in data["payload"].values())
    assert data["error"]["code"] == "OBJECT_NOT_REGISTERED"


def test_restricted_notebook_delivery_is_policy_blocked() -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request("노트북 가져다줘"))

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["agentState"] == "POLICY_BLOCKED"
    assert data["taskType"] == "FALLBACK"
    assert data["intent"] == "UNKNOWN"
    assert data["actionPlan"] == []
    assert all(value is None for value in data["payload"].values())
    assert data["error"]["code"] == "POLICY_BLOCKED"


@pytest.mark.parametrize("utterance", ["오늘 날씨 알려줘", "오늘 뉴스 알려줘"])
def test_info_requests_do_not_become_staff_messages(utterance: str) -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request(utterance))

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "INFO_REQUEST"
    assert data["intent"] == "INFO_REQUEST"
    assert data["actionPlan"] == []
    assert all(value is None for value in data["payload"].values())


@pytest.mark.parametrize("utterance", ["심심해", "이야기하자"])
def test_small_talk_requests_do_not_create_actions(utterance: str) -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request(utterance))

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == "SMALL_TALK"
    assert data["intent"] == "SMALL_TALK"
    assert data["actionPlan"] == []
    assert all(value is None for value in data["payload"].values())


@pytest.mark.parametrize(
    ("utterance", "agent_state", "task_type", "intent"),
    [
        ("휴대폰 좀 줘", "SUCCESS", "ROBOT_ACTION", "DELIVER_OBJECT"),
        ("노트북 가져다줘", "POLICY_BLOCKED", "FALLBACK", "UNKNOWN"),
    ],
)
def test_clear_delivery_request_uses_deterministic_route_before_llm(
    utterance: str,
    agent_state: str,
    task_type: str,
    intent: str,
) -> None:
    graph = compile_graph(
        AgentDependencies(
            settings=Settings(),
            llm_client=AlwaysNurseCallLLM(),
            context_client=MockContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=MockWebSearchClient(),
        )
    )
    state = graph.invoke(initial_agent_state(_request(utterance)))
    response = response_from_state(state).model_dump(by_alias=True)["data"]

    assert response["agentState"] == agent_state
    assert response["taskType"] == task_type
    assert response["intent"] == intent
    assert response["loopMeta"]["fastPathUsed"] is False
    assert "GET_OBJECT_POLICY" in response["loopMeta"]["usedTools"]
    assert "router" not in {
        item["schemaName"] for item in response["loopMeta"]["llmTrace"]
    }


def test_payload_build_does_not_override_router_intent() -> None:
    dependencies = AgentDependencies(
        settings=Settings(),
        llm_client=AlwaysNurseCallLLM(),
        context_client=MockContextClient(),
        object_policy_client=MockObjectPolicyClient(),
        web_search_client=MockWebSearchClient(),
    )
    nodes = GraphNodes(dependencies)
    state = dict(initial_agent_state(_request("휴대폰 좀 줘")))
    state.update(
        {
            "normalized_text": "휴대폰 좀 줘",
            "agent_state": AgentStateStatus.SUCCESS.value,
            "task_type": TaskType.NURSE_CALL.value,
            "intent": Intent.CALL_NURSE.value,
            "intent_confidence": 1.0,
            "entities": {"call_reason": "휴대폰 좀 줘"},
        }
    )

    result = nodes.payload_build(state)

    assert result["agent_state"] == "SUCCESS"
    assert result["robot_task_payload"] is None
    assert result["nurse_call_payload"] is not None
    assert {item["action_type"] for item in result["action_plan"]} == {
        "SAVE_REQUEST_MISSION",
        "TRIGGER_NURSE_CALL",
    }
    return
    dependencies = AgentDependencies(
        settings=Settings(),
        llm_client=AlwaysNurseCallLLM(),
        context_client=MockContextClient(),
        object_policy_client=MockObjectPolicyClient(),
        web_search_client=MockWebSearchClient(),
    )
    nodes = GraphNodes(dependencies)
    state = dict(initial_agent_state(_request("휴대폰 좀 줘")))
    state.update(
        {
            "normalized_text": "휴대폰 좀 줘",
            "agent_state": AgentStateStatus.SUCCESS.value,
            "task_type": TaskType.NURSE_CALL.value,
            "intent": Intent.CALL_NURSE.value,
            "intent_confidence": 1.0,
            "entities": {"call_reason": "휴대폰 좀 줘"},
        }
    )

    result = nodes.payload_build(state)

    assert result["agent_state"] == "SUCCESS"
    assert result["robot_task_payload"]["target_object"] == "cell_phone"
    assert result["nurse_call_payload"] is None
    assert {item["action_type"] for item in result["action_plan"]} == {
        "SAVE_REQUEST_MISSION",
        "INVOKE_CONTROL_PC",
    }


@pytest.mark.parametrize(
    "utterance",
    ["멈춰", "간호사 불러줘", "휴대폰 좀 줘", "약 가져다줘", "오른쪽 팔이 불편한데 기록해줘"],
)
def test_fast_path_latency_and_llm_call_count(utterance: str) -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request(utterance))

    assert response.status_code == 200
    data = response.json()["data"]
    loop_meta = data["loopMeta"]
    latency = loop_meta["latency"]

    assert loop_meta["fastPathUsed"] is False
    assert loop_meta["fastPathReason"] is None
    if data["agentState"] == "POLICY_BLOCKED":
        assert loop_meta["llmCallCount"] == 0
    else:
        assert loop_meta["llmCallCount"] >= 1
    assert "router" in loop_meta["loopTrace"]
    if data["agentState"] == "POLICY_BLOCKED":
        assert "reflection" not in loop_meta["loopTrace"]
    else:
        assert "reflection" not in loop_meta["loopTrace"]
    assert "GET_RECENT_CONTEXT" not in loop_meta["usedTools"]
    assert latency["totalElapsedMs"] >= 0
    assert latency["stateInitMs"] >= 0
    assert latency["fastPathMs"] >= 0
    assert latency["contextFetchMs"] == 0


@pytest.mark.parametrize(
    ("utterance", "task_type", "intent", "action_types"),
    [
        (
            "휴대폰 좀 줘",
            "ROBOT_ACTION",
            "DELIVER_OBJECT",
            {"SAVE_REQUEST_MISSION", "INVOKE_CONTROL_PC"},
        ),
        (
            "간호사 불러줘",
            "NURSE_CALL",
            "CALL_NURSE",
            {"SAVE_REQUEST_MISSION", "TRIGGER_NURSE_CALL"},
        ),
        ("멈춰", "SYSTEM_CONTROL", "EMERGENCY_STOP", {"INVOKE_CONTROL_PC"}),
        (
            "오른쪽 팔이 불편한데 기록해줘",
            "STAFF_MESSAGE",
            "SAVE_STAFF_MESSAGE",
            {"SAVE_REQUEST_MISSION", "SAVE_STAFF_MESSAGE"},
        ),
    ],
)
def test_fast_path_result_contract(
    utterance: str,
    task_type: str,
    intent: str,
    action_types: set[str],
) -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request(utterance))

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["agentState"] == "SUCCESS"
    assert data["taskType"] == task_type
    assert data["intent"] == intent
    assert {item["actionType"] for item in data["actionPlan"]} == action_types
    assert data["responseText"]
    assert all(claim not in data["responseText"] for claim in BANNED_COMPLETION_CLAIMS)


def test_fast_path_policy_blocked_contract() -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request("약 가져다줘"))

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["agentState"] == "POLICY_BLOCKED"
    assert data["actionPlan"] == []
    assert all(value is None for value in data["payload"].values())
    assert data["error"]["code"] == "POLICY_BLOCKED"
    assert data["loopMeta"]["llmCallCount"] == 0
    assert data["loopMeta"]["loopTrace"] == [
        "state_init",
        "router",
        "fetch_object_policy",
        "finalization",
    ]


def test_fast_path_object_not_registered_contract() -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request("우산 가져다줘"))

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["agentState"] == "FALLBACK"
    assert data["taskType"] == "ROBOT_ACTION"
    assert data["intent"] == "DELIVER_OBJECT"
    assert data["actionPlan"] == []
    assert all(value is None for value in data["payload"].values())
    assert data["error"]["code"] == "OBJECT_NOT_REGISTERED"
    assert data["loopMeta"]["fastPathUsed"] is False
    assert data["loopMeta"]["llmCallCount"] >= 1
    assert "fetch_object_policy" in data["loopMeta"]["loopTrace"]


def test_fast_path_context_is_skipped_for_clear_execution_requests() -> None:
    for utterance in ("휴대폰 좀 줘", "멈춰"):
        response = client.post(AGENT_PLAN_PATH, json=base_request(utterance))
        data = response.json()["data"]
        assert "GET_RECENT_CONTEXT" not in data["loopMeta"]["usedTools"]
        assert data["loopMeta"]["latency"]["contextFetchMs"] == 0


def test_context_fetch_is_used_for_context_reference_request() -> None:
    response = client.post(AGENT_PLAN_PATH, json=base_request("그거 가져다줘"))

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["loopMeta"]["fastPathUsed"] is False
    assert "GET_RECENT_CONTEXT" in data["loopMeta"]["usedTools"]


class AlwaysNurseCallLLM:
    async def analyze(self, state: dict[str, Any]) -> dict[str, Any]:
        return {
            "problem_type": TaskType.NURSE_CALL.value,
            "problem_definition": "LLM이 높은 confidence로 간호사 호출로 오분류했다.",
            "task_type": TaskType.NURSE_CALL.value,
            "intent": Intent.CALL_NURSE.value,
            "intent_confidence": 1.0,
            "entities": {"call_reason": state["utterance"]},
            "required_outcome": "간호사 호출 payload 생성",
            "constraints": ["Agent는 직접 실행하지 않는다."],
        }

    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        del messages
        if schema_name == "router":
            return {
                "problemDefinition": "LLM이 높은 confidence로 간호사 호출로 분류했다.",
                "taskType": TaskType.NURSE_CALL.value,
                "intent": Intent.CALL_NURSE.value,
                "intentConfidence": 1.0,
                "needsContext": False,
                "reason": "test LLM-first classification",
            }
        if schema_name == "nurse_call_slots":
            return {
                "callReason": "LLM classified nurse call",
                "urgency": "HIGH",
                "missingFields": [],
            }
        if schema_name == "reflection":
            return {"isProblemSolved": True, "shouldRetry": False}
        return {}

    async def complete_text(self, messages: list[dict[str, str]]) -> str:
        del messages
        return "간호사 호출을 요청할게요. 잠시만 기다려주세요."


def test_staff_relay_uses_deterministic_priority_before_llm_router() -> None:
    graph = compile_graph(
        AgentDependencies(
            settings=Settings(llm_provider="mock"),
            llm_client=AlwaysNurseCallLLM(),
            context_client=MockContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=MockWebSearchClient(),
        )
    )
    state = graph.invoke(initial_agent_state(_request("의사선생님께 허리 아픈 거 물어봐줘")))
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["taskType"] == "STAFF_MESSAGE"
    assert data["intent"] == "SAVE_STAFF_MESSAGE"
    assert data["payload"]["staffPayload"] is not None
    assert data["payload"]["nurseCallPayload"] is None
    assert data["loopMeta"]["detectedIntent"] == "SAVE_STAFF_MESSAGE"
    assert state["route_override_reason"] == "keyword:staff_message_priority"


def test_explicit_nurse_call_is_not_repaired_to_staff_message() -> None:
    graph = compile_graph(
        AgentDependencies(
            settings=Settings(llm_provider="mock"),
            llm_client=AlwaysNurseCallLLM(),
            context_client=MockContextClient(),
            object_policy_client=MockObjectPolicyClient(),
            web_search_client=MockWebSearchClient(),
        )
    )
    state = graph.invoke(initial_agent_state(_request("간호사 불러줘")))
    data = response_from_state(state).model_dump(by_alias=True)["data"]

    assert data["taskType"] == "NURSE_CALL"
    assert data["intent"] == "CALL_NURSE"
    assert data["payload"]["nurseCallPayload"] is not None
    assert data["payload"]["staffPayload"] is None


def _request(utterance: str) -> AgentPlanRequest:
    return AgentPlanRequest.model_validate(base_request(utterance))
