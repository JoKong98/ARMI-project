from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any, Protocol

import httpx

from app.prompts.problem_definition import PROBLEM_DEFINITION_PROMPT
from app.prompts.system import COMMON_SYSTEM_INSTRUCTION, JSON_ONLY_SYSTEM_INSTRUCTION
from app.schemas.enums import ActionType, Intent, NextAction, RuntimeTool, TaskType
from app.validators.route_guard import has_context_reference, route_override_for_text

OLLAMA_CHAT_PATH = "/api/chat"


class LLMJsonParseError(ValueError):
    def __init__(
        self,
        message: str,
        *,
        raw_text: str,
        schema_name: str | None = None,
    ) -> None:
        super().__init__(message)
        self.raw_text = raw_text
        self.schema_name = schema_name


class BaseLLMClient(Protocol):
    async def analyze(self, state: dict[str, Any]) -> dict[str, Any]:
        """Classify utterance and extract entities without executing actions."""

    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        """Return a JSON object parsed from an LLM response."""

    async def complete_text(self, messages: list[dict[str, str]]) -> str:
        """Return text from an LLM response."""


LLMClient = BaseLLMClient


class MockLLMClient:
    async def analyze(self, state: dict[str, Any]) -> dict[str, Any]:
        text = state["normalized_text"]

        if text == "멈춰" or "멈춰" in text:
            return self._analysis(
                task_type=TaskType.SYSTEM_CONTROL,
                intent=Intent.EMERGENCY_STOP,
                confidence=0.96,
                problem_definition="환자가 현재 동작의 중지를 요청했다.",
                entities={"system_command": "EMERGENCY_STOP"},
                required_outcome="Spring이 Control PC 중지 명령을 실행할 수 있는 payload 생성",
            )

        if any(keyword in text for keyword in ("돌아가", "제자리", "홈으로", "원위치")):
            return self._analysis(
                task_type=TaskType.ROBOT_ACTION,
                intent=Intent.RETURN_HOME,
                confidence=0.9,
                problem_definition="환자가 로봇팔을 제자리로 돌려보내달라고 요청했다.",
                entities={"robot_command": "RETURN_HOME"},
                required_outcome="Spring이 Control PC 복귀 명령을 실행할 수 있는 payload 생성",
            )

        if "간호사" in text and any(keyword in text for keyword in ("불러", "호출", "불러줘")):
            return self._analysis(
                task_type=TaskType.NURSE_CALL,
                intent=Intent.CALL_NURSE,
                confidence=0.96,
                problem_definition="환자가 간호사 호출을 요청했다.",
                entities={"call_reason": state["utterance"]},
                required_outcome="Spring이 간호사 호출을 실행할 수 있는 payload 생성",
            )

        if any(keyword in text for keyword in ("기록", "기록해줘", "전달해", "메모")):
            return self._analysis(
                task_type=TaskType.STAFF_MESSAGE,
                intent=Intent.SAVE_STAFF_MESSAGE,
                confidence=0.91,
                problem_definition="환자가 의료진에게 전달할 내용을 기록해달라고 요청했다.",
                entities={"message": state["utterance"]},
                required_outcome="Spring이 staff message를 저장할 수 있는 payload 생성",
            )

        if any(keyword in text for keyword in ("날씨", "검색", "알려줘", "궁금")):
            return self._analysis(
                task_type=TaskType.INFO_REQUEST,
                intent=Intent.INFO_REQUEST,
                confidence=0.9,
                problem_definition="환자가 정보성 답변을 요청했다.",
                entities={"query": state["utterance"]},
                required_outcome="정보 검색 결과를 바탕으로 응답 생성",
            )

        if any(keyword in text for keyword in ("가져다", "갖다", "줘", "주세요")):
            target_object = self._extract_target_object(text)
            return self._analysis(
                task_type=TaskType.ROBOT_ACTION,
                intent=Intent.DELIVER_OBJECT,
                confidence=0.93 if target_object else 0.55,
                problem_definition="환자가 특정 물품 전달을 요청했다.",
                entities={"target_object": target_object},
                required_outcome="Spring이 로봇 물품 전달 mission을 실행할 수 있는 payload 생성",
            )

        if any(keyword in text for keyword in ("안녕", "고마워")):
            return self._analysis(
                task_type=TaskType.SMALL_TALK,
                intent=Intent.SMALL_TALK,
                confidence=0.86,
                problem_definition="환자가 간단한 대화를 시도했다.",
                entities={},
                required_outcome="대화 응답 생성",
            )

        return self._analysis(
            task_type=TaskType.FALLBACK,
            intent=Intent.UNKNOWN,
            confidence=0.3,
            problem_definition="환자 요청의 의도를 확정하기 어렵다.",
            entities={},
            required_outcome="추가 확인 요청",
        )

    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        if schema_name == "router":
            return self._mock_router(messages)
        if schema_name in {
            "delivery_slots",
            "info_slots",
            "staff_message_slots",
            "nurse_call_slots",
            "system_control_slots",
            "return_home_slots",
        }:
            return self._mock_slots(messages, schema_name)
        if schema_name == "reference_resolution":
            return self._mock_reference_resolution(messages)
        if schema_name == "reflection":
            return self._mock_reflection(messages)
        if schema_name in {"planning", "action_selection", "payload_builder"}:
            return {}
        del schema_name
        return {
            "problem_type": TaskType.FALLBACK.value,
            "problem_definition": "MockLLMClient complete_json 기본 응답",
            "task_type": TaskType.FALLBACK.value,
            "intent": Intent.UNKNOWN.value,
            "intent_confidence": 0.3,
            "entities": {},
            "required_outcome": "추가 확인 요청",
            "constraints": ["Agent는 직접 실행하지 않는다."],
        }

    @staticmethod
    def _mock_slots(messages: list[dict[str, str]], schema_name: str) -> dict[str, Any]:
        payload = MockLLMClient._message_payload(messages)
        text = str(payload.get("normalizedText") or payload.get("normalized_text") or "")
        utterance = str(payload.get("utterance") or text)
        existing = payload.get("existingEntities") or payload.get("existing_entities") or {}
        entities = dict(existing) if isinstance(existing, dict) else {}

        if schema_name == "delivery_slots":
            target = entities.get("target_object") or entities.get("targetObject")
            target = target or MockLLMClient._extract_korean_target(text)
            return {
                "targetObject": target,
                "targetLocationHint": None,
                "handoverTargetLocation": None,
                "replaceActiveRobotMission": False,
                "missingFields": [] if target else ["targetObject"],
            }
        if schema_name == "info_slots":
            info_kind = entities.get("info_kind") or entities.get("infoKind") or "GENERAL"
            return {
                "query": entities.get("query") or utterance,
                "infoKind": info_kind,
                "financeSymbol": entities.get("finance_symbol") or entities.get("financeSymbol"),
                "financeMetric": entities.get("finance_metric") or entities.get("financeMetric"),
                "searchTopic": entities.get("search_topic") or entities.get("searchTopic"),
                "searchTimeRange": entities.get("search_time_range")
                or entities.get("searchTimeRange"),
                "backupQueries": entities.get("backup_queries") or entities.get("backupQueries") or [],
                "exactTerms": entities.get("exact_terms") or entities.get("exactTerms") or [],
                "aliasTerms": entities.get("alias_terms") or entities.get("aliasTerms") or [],
                "requiresWebSearch": info_kind not in {"CURRENT_TIME", "CURRENT_DATE"},
                "missingFields": [],
            }
        if schema_name == "staff_message_slots":
            return {
                "message": entities.get("message") or entities.get("staffMessage") or utterance,
                "messageType": entities.get("message_type") or "OTHER",
                "bodyPart": entities.get("body_part"),
                "targetRole": entities.get("target_role") or entities.get("targetRole") or "NURSE",
                "urgency": entities.get("urgency") or "NORMAL",
                "missingFields": [],
            }
        if schema_name == "nurse_call_slots":
            return {
                "callReason": entities.get("call_reason") or utterance,
                "urgency": entities.get("urgency") or "HIGH",
                "missingFields": [],
            }
        if schema_name == "system_control_slots":
            return {
                "systemCommand": entities.get("system_command") or "EMERGENCY_STOP",
                "urgency": "EMERGENCY",
                "missingFields": [],
            }
        if schema_name == "return_home_slots":
            return {
                "systemCommand": entities.get("system_command") or "RETURN_HOME",
                "urgency": entities.get("urgency") or "NORMAL",
                "missingFields": [],
            }
        return {}

    async def complete_text(self, messages: list[dict[str, str]]) -> str:
        system_prompt = messages[0].get("content", "") if messages else ""
        if "hospital care robot conversation" in system_prompt:
            return "네, 잠깐 이야기 나눠요. 어떤 이야기를 해볼까요?"
        if "structured facts" in system_prompt:
            payload = self._message_payload(messages)
            generated = self._mock_final_answer_text(payload)
            if generated:
                return generated
        fallback = self._extract_fallback_response_text(messages)
        if fallback:
            return fallback
        return "요청을 정확히 이해하지 못했어요. 다시 한 번 말씀해주시겠어요?"

    @staticmethod
    def _analysis(
        *,
        task_type: TaskType,
        intent: Intent,
        confidence: float,
        problem_definition: str,
        entities: dict[str, Any],
        required_outcome: str,
    ) -> dict[str, Any]:
        return {
            "problem_type": task_type.value,
            "problem_definition": problem_definition,
            "task_type": task_type.value,
            "intent": intent.value,
            "intent_confidence": confidence,
            "entities": entities,
            "required_outcome": required_outcome,
            "constraints": [
                "Agent는 직접 실행하지 않고 Spring actionPlan과 payload만 생성한다.",
            ],
        }

    @staticmethod
    def _mock_router(messages: list[dict[str, str]]) -> dict[str, Any]:
        payload = MockLLMClient._message_payload(messages)
        text = str(payload.get("normalizedText") or payload.get("normalized_text") or "")
        utterance = str(payload.get("utterance") or text)
        normalized = " ".join((text or utterance).split())

        decision = route_override_for_text(normalized, {})
        if has_context_reference(normalized) or any(
            keyword in normalized for keyword in ("그거", "아까", "방금", "그 물건")
        ):
            if decision is None or decision.intent not in {
                Intent.SAVE_STAFF_MESSAGE.value,
                Intent.CALL_NURSE.value,
                Intent.EMERGENCY_STOP.value,
            }:
                return MockLLMClient._router_result(
                    task_type=TaskType.ROBOT_ACTION,
                    intent=Intent.DELIVER_OBJECT,
                    confidence=0.82,
                    problem_definition="Patient is referring to a previous object delivery request.",
                    entities={},
                    required_tools=[RuntimeTool.GET_RECENT_CONTEXT],
                    required_actions=[ActionType.SAVE_REQUEST_MISSION, ActionType.INVOKE_CONTROL_PC],
                    reason="context reference requires resolution",
                )

        korean = MockLLMClient._korean_router(normalized, utterance)
        if korean is not None:
            return korean

        if decision is not None:
            return MockLLMClient._router_result(
                task_type=TaskType(decision.task_type),
                intent=Intent(decision.intent),
                confidence=MockLLMClient._route_confidence(decision.intent),
                problem_definition=decision.problem_definition,
                entities=decision.entities,
                required_tools=MockLLMClient._required_tools(decision.intent, decision.task_type),
                required_actions=MockLLMClient._required_actions(decision.intent),
                reason=decision.reason,
            )

        return MockLLMClient._router_result(
            task_type=TaskType.FALLBACK,
            intent=Intent.UNKNOWN,
            confidence=0.3,
            problem_definition="Patient request is unclear.",
            entities={},
            required_tools=[],
            required_actions=[],
            reason="no bounded route matched",
        )

    @staticmethod
    def _mock_reflection(messages: list[dict[str, str]]) -> dict[str, Any]:
        payload = MockLLMClient._message_payload(messages)
        response_draft = str(payload.get("responseDraft") or "").strip()
        action_summary = payload.get("actionPlanSummary")
        action_count = 0
        if isinstance(action_summary, dict):
            action_count = int(action_summary.get("count") or 0)
        tool_summary = payload.get("toolResultsSummary")
        has_search = (
            isinstance(tool_summary, dict)
            and isinstance(tool_summary.get("webSearch"), dict)
            and tool_summary["webSearch"].get("hasResults")
        )
        missing = payload.get("missingInformation")
        if not isinstance(missing, list):
            missing = []
        payload_validation = payload.get("payloadValidationSummary")
        if isinstance(payload_validation, dict) and payload_validation.get("errorCode"):
            return {
                "isProblemSolved": True,
                "policyRiskFound": payload_validation.get("errorCode") == "POLICY_BLOCKED",
                "contractValid": True,
                "missingInformation": [],
                "shouldRetry": False,
                "nextAction": NextAction.FINAL.value,
                "reason": "terminal policy or fallback result is ready",
            }

        if response_draft:
            return {
                "isProblemSolved": True,
                "policyRiskFound": False,
                "contractValid": True,
                "missingInformation": [],
                "shouldRetry": False,
                "nextAction": NextAction.FINAL.value,
                "reason": "response draft is ready",
            }
        if action_count > 0:
            return {
                "isProblemSolved": False,
                "policyRiskFound": False,
                "contractValid": True,
                "missingInformation": ["responseDraft"],
                "shouldRetry": True,
                "nextAction": NextAction.GENERATE_ANSWER.value,
                "reason": "action plan exists but response draft is missing",
            }
        if has_search:
            return {
                "isProblemSolved": False,
                "policyRiskFound": False,
                "contractValid": True,
                "missingInformation": ["responseDraft"],
                "shouldRetry": True,
                "nextAction": NextAction.GENERATE_ANSWER.value,
                "reason": "search result exists but answer is missing",
            }
        return {
            "isProblemSolved": False,
            "policyRiskFound": False,
            "contractValid": False,
            "missingInformation": missing or ["responseDraft"],
            "shouldRetry": False,
            "nextAction": NextAction.FALLBACK.value,
            "reason": "missing executable plan or response",
        }

    @staticmethod
    def _router_result(
        *,
        task_type: TaskType,
        intent: Intent,
        confidence: float,
        problem_definition: str,
        entities: dict[str, Any],
        required_tools: list[RuntimeTool],
        required_actions: list[ActionType],
        reason: str,
    ) -> dict[str, Any]:
        urgency = "NORMAL"
        if intent == Intent.EMERGENCY_STOP:
            urgency = "EMERGENCY"
        elif intent == Intent.CALL_NURSE:
            urgency = "HIGH"
        return {
            "problemDefinition": problem_definition,
            "taskType": task_type.value,
            "intent": intent.value,
            "intentConfidence": confidence,
            "urgency": urgency,
            "entities": MockLLMClient._router_entities(intent, entities, urgency),
            "requiredTools": [tool.value for tool in required_tools],
            "requiredActions": [action.value for action in required_actions],
            "requiresSpringAction": bool(required_actions),
            "requiresConfirmation": False,
            "confirmationQuestion": None,
            "replaceActiveRobotMission": False,
            "reason": reason,
        }

    @staticmethod
    def _router_entities(intent: Intent, entities: dict[str, Any], urgency: str) -> dict[str, Any]:
        target_object = entities.get("target_object") or entities.get("targetObject")
        staff_message = entities.get("staff_message") or entities.get("message")
        return {
            "targetObject": target_object,
            "targetLocationHint": entities.get("target_location_hint"),
            "handoverTargetLocation": entities.get("handover_target_location"),
            "staffMessage": staff_message,
            "bodyPart": entities.get("body_part"),
            "messageType": entities.get("message_type"),
            "targetRole": entities.get("target_role") or ("NURSE" if staff_message else None),
            "query": entities.get("query"),
            "infoKind": entities.get("info_kind") or entities.get("infoKind"),
            "callReason": entities.get("call_reason"),
            "systemCommand": (
                entities.get("system_command") if intent == Intent.EMERGENCY_STOP else None
            ),
            "urgency": urgency,
        }

    @staticmethod
    def _required_tools(intent: str, task_type: str) -> list[RuntimeTool]:
        if intent == Intent.DELIVER_OBJECT.value:
            return [RuntimeTool.GET_OBJECT_POLICY]
        if task_type == TaskType.INFO_REQUEST.value or intent == Intent.INFO_REQUEST.value:
            return [RuntimeTool.WEB_SEARCH]
        return []

    @staticmethod
    def _required_actions(intent: str) -> list[ActionType]:
        if intent == Intent.DELIVER_OBJECT.value:
            return [ActionType.SAVE_REQUEST_MISSION, ActionType.INVOKE_CONTROL_PC]
        if intent == Intent.RETURN_HOME.value:
            return [ActionType.SAVE_REQUEST_MISSION, ActionType.INVOKE_CONTROL_PC]
        if intent == Intent.EMERGENCY_STOP.value:
            return [ActionType.INVOKE_CONTROL_PC]
        if intent == Intent.SAVE_STAFF_MESSAGE.value:
            return [ActionType.SAVE_STAFF_MESSAGE]
        if intent == Intent.CALL_NURSE.value:
            return [ActionType.TRIGGER_NURSE_CALL]
        return []

    @staticmethod
    def _route_confidence(intent: str) -> float:
        if intent == Intent.EMERGENCY_STOP.value:
            return 0.98
        if intent == Intent.CALL_NURSE.value:
            return 0.95
        if intent == Intent.DELIVER_OBJECT.value:
            return 0.94
        if intent in {Intent.SAVE_STAFF_MESSAGE.value, Intent.INFO_REQUEST.value}:
            return 0.9
        return 0.85

    @staticmethod
    def _korean_router(text: str, utterance: str) -> dict[str, Any] | None:
        compact = text.replace(" ", "")
        if compact in {"멈춰", "정지", "중지", "스톱", "stop"}:
            return MockLLMClient._router_result(
                task_type=TaskType.SYSTEM_CONTROL,
                intent=Intent.EMERGENCY_STOP,
                confidence=0.98,
                problem_definition="환자가 로봇 동작 중지를 요청했다.",
                entities={"system_command": "EMERGENCY_STOP"},
                required_tools=[],
                required_actions=[ActionType.INVOKE_CONTROL_PC],
                reason="explicit emergency stop command",
            )
        if any(keyword in text for keyword in ("제자리", "돌아가", "복귀")):
            return MockLLMClient._router_result(
                task_type=TaskType.ROBOT_ACTION,
                intent=Intent.RETURN_HOME,
                confidence=0.9,
                problem_definition="환자가 로봇 복귀를 요청했다.",
                entities={"system_command": "RETURN_HOME"},
                required_tools=[],
                required_actions=[ActionType.SAVE_REQUEST_MISSION, ActionType.INVOKE_CONTROL_PC],
                reason="return-home command",
            )
        if "간호사" in text or "호출벨" in text:
            return MockLLMClient._router_result(
                task_type=TaskType.NURSE_CALL,
                intent=Intent.CALL_NURSE,
                confidence=0.95,
                problem_definition="환자가 간호사 호출을 요청했다.",
                entities={"call_reason": utterance},
                required_tools=[],
                required_actions=[ActionType.TRIGGER_NURSE_CALL],
                reason="explicit nurse call",
            )
        if any(keyword in text for keyword in ("지금 몇 시", "지금 몇시", "몇 시야", "몇시야")):
            return MockLLMClient._router_result(
                task_type=TaskType.INFO_REQUEST,
                intent=Intent.INFO_REQUEST,
                confidence=0.95,
                problem_definition="환자가 현재 시간을 물었다.",
                entities={"query": utterance, "info_kind": "CURRENT_TIME"},
                required_tools=[RuntimeTool.SYSTEM_TIME],
                required_actions=[],
                reason="deterministic current time request",
            )
        if any(keyword in text for keyword in ("오늘 날짜", "오늘 며칠", "며칠이야")):
            return MockLLMClient._router_result(
                task_type=TaskType.INFO_REQUEST,
                intent=Intent.INFO_REQUEST,
                confidence=0.95,
                problem_definition="환자가 오늘 날짜를 물었다.",
                entities={"query": utterance, "info_kind": "CURRENT_DATE"},
                required_tools=[RuntimeTool.SYSTEM_TIME],
                required_actions=[],
                reason="deterministic current date request",
            )
        if any(keyword in text for keyword in ("알려줘", "뉴스", "날씨")):
            return MockLLMClient._router_result(
                task_type=TaskType.INFO_REQUEST,
                intent=Intent.INFO_REQUEST,
                confidence=0.9,
                problem_definition="환자가 정보를 요청했다.",
                entities={"query": utterance},
                required_tools=[RuntimeTool.WEB_SEARCH],
                required_actions=[],
                reason="information request",
            )
        if any(keyword in text for keyword in ("기록", "전달", "남겨")):
            return MockLLMClient._router_result(
                task_type=TaskType.STAFF_MESSAGE,
                intent=Intent.SAVE_STAFF_MESSAGE,
                confidence=0.9,
                problem_definition="환자가 의료진에게 남길 메시지 기록을 요청했다.",
                entities={"message": utterance},
                required_tools=[],
                required_actions=[ActionType.SAVE_STAFF_MESSAGE],
                reason="staff message request",
            )
        if any(keyword in text for keyword in ("심심", "이야기", "안녕", "고마워")):
            return MockLLMClient._router_result(
                task_type=TaskType.SMALL_TALK,
                intent=Intent.SMALL_TALK,
                confidence=0.86,
                problem_definition="환자가 짧은 대화를 요청했다.",
                entities={},
                required_tools=[],
                required_actions=[],
                reason="small talk",
            )
        if any(keyword in text for keyword in ("가져다줘", "가져와", "휴대폰", "핸드폰")):
            target = MockLLMClient._extract_korean_target(text)
            if not target:
                return None
            return MockLLMClient._router_result(
                task_type=TaskType.ROBOT_ACTION,
                intent=Intent.DELIVER_OBJECT,
                confidence=0.94,
                problem_definition="환자가 물품 전달을 요청했다.",
                entities={"target_object": target},
                required_tools=[RuntimeTool.GET_OBJECT_POLICY],
                required_actions=[ActionType.SAVE_REQUEST_MISSION, ActionType.INVOKE_CONTROL_PC],
                reason="object delivery request",
            )
        return None

    @staticmethod
    def _extract_korean_target(text: str) -> str | None:
        candidate = text
        for token in ("가져다줘", "가져와", "좀", "주세요", "줘"):
            candidate = candidate.replace(token, " ")
        candidate = " ".join(candidate.split()).strip()
        if candidate in {"그거", "이거", "저거", ""}:
            return None
        if candidate == "핸드폰":
            return "휴대폰"
        return candidate

    @staticmethod
    def _message_payload(messages: list[dict[str, str]]) -> dict[str, Any]:
        try:
            payload = json.loads(messages[-1].get("content", "{}"))
        except (json.JSONDecodeError, IndexError):
            return {}
        return payload if isinstance(payload, dict) else {}

    @staticmethod
    def _extract_target_object(text: str) -> str:
        candidate = text
        for token in ("가져다줘", "가져다 줘", "갖다줘", "갖다 줘", "주세요", "줘", "좀"):
            candidate = candidate.replace(token, " ")
        for particle in ("을", "를", "이", "가", "은", "는"):
            candidate = candidate.replace(particle, " ")
        return " ".join(candidate.split()).strip()

    @staticmethod
    def _mock_reference_resolution(messages: list[dict[str, str]]) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        try:
            payload = json.loads(messages[-1].get("content", "{}"))
        except (json.JSONDecodeError, IndexError):
            payload = {}
        recent_context = payload.get("recent_context") or payload.get("recentContext") or []
        context_text = " ".join(
            str(item.get("text", ""))
            for item in recent_context
            if isinstance(item, dict)
        )
        if "리모컨" in context_text:
            return {
                "resolvedTargetObject": "리모컨",
                "confidence": 0.92,
                "reason": "recentContext에서 리모컨이 언급되었다.",
            }
        if "휴대폰" in context_text or "핸드폰" in context_text or "폰" in context_text:
            return {
                "resolvedTargetObject": "휴대폰",
                "confidence": 0.92,
                "reason": "recentContext에서 휴대폰이 언급되었다.",
            }
        return {
            "resolvedTargetObject": None,
            "confidence": 0.0,
            "reason": "recentContext에서 참조 대상을 찾지 못했다.",
        }

    @staticmethod
    def _extract_fallback_response_text(messages: list[dict[str, str]]) -> str | None:
        try:
            payload = json.loads(messages[-1].get("content", "{}"))
        except (json.JSONDecodeError, IndexError):
            return None
        fallback = payload.get("fallback_response_text") or payload.get("fallbackResponseText")
        return fallback if isinstance(fallback, str) and fallback.strip() else None

    @staticmethod
    def _mock_final_answer_text(payload: dict[str, Any]) -> str | None:
        intent = payload.get("intent")
        if intent == Intent.DELIVER_OBJECT.value:
            target_object = str(payload.get("targetObject") or "요청하신 물품").strip()
            return f"{target_object} 요청 확인했어요. 가져올 수 있도록 준비할게요."
        if intent == Intent.SAVE_STAFF_MESSAGE.value:
            return "말씀하신 내용을 의료진이 확인할 수 있게 정리할게요."
        if intent == Intent.CALL_NURSE.value:
            return "간호사 호출 요청을 전달할게요. 잠시만 기다려주세요."
        if intent == Intent.EMERGENCY_STOP.value:
            return "멈춤 요청을 바로 전달할게요."
        if intent == Intent.RETURN_HOME.value:
            return "로봇팔 복귀 요청을 전달할게요."
        return None


class BaseOllamaLLMClient:
    provider_name = "ollama"

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout: float,
        temperature: float,
        top_p: float,
        think: bool,
        num_ctx: int = 2048,
        num_predict: int = 256,
        keep_alive: str = "30m",
        transport: httpx.AsyncBaseTransport | httpx.BaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout
        self._temperature = temperature
        self._top_p = top_p
        self._think = think
        self._num_ctx = num_ctx
        self._num_predict = num_predict
        self._keep_alive = keep_alive
        self._transport = transport

    @property
    def model(self) -> str:
        return self._model

    @property
    def provider(self) -> str:
        return self.provider_name

    async def analyze(self, state: dict[str, Any]) -> dict[str, Any]:
        messages = [
            {
                "role": "system",
                "content": PROBLEM_DEFINITION_PROMPT,
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "utterance": state["utterance"],
                        "normalized_text": state["normalized_text"],
                        "recent_context": state.get("recent_context", []),
                    },
                    ensure_ascii=False,
                ),
            },
        ]
        analysis = await self.complete_json(messages, schema_name="problem_definition")
        return normalize_analysis_result(analysis)

    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        content = await self._chat(messages, json_mode=True)
        return extract_json_from_text(content, schema_name=schema_name)

    async def complete_text(self, messages: list[dict[str, str]]) -> str:
        return await self._chat(messages, json_mode=False)

    async def _chat(self, messages: list[dict[str, str]], *, json_mode: bool) -> str:
        request_body = {
            "model": self._model,
            "messages": self._with_system_instruction(messages, json_mode=json_mode),
            "stream": False,
            "think": self._think,
            "keep_alive": self._keep_alive,
            "options": {
                "temperature": self._temperature,
                "top_p": self._top_p,
                "num_ctx": self._num_ctx,
                "num_predict": self._num_predict,
            },
        }
        client_kwargs: dict[str, Any] = {"timeout": self._timeout}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        async with httpx.AsyncClient(**client_kwargs) as client:
            response = await client.post(f"{self._base_url}{OLLAMA_CHAT_PATH}", json=request_body)
            response.raise_for_status()
            payload = response.json()

        content = payload.get("message", {}).get("content")
        if not isinstance(content, str):
            raise ValueError("Ollama response did not include message.content")
        return content

    @staticmethod
    def _with_system_instruction(
        messages: list[dict[str, str]],
        *,
        json_mode: bool,
    ) -> list[dict[str, str]]:
        system_content = COMMON_SYSTEM_INSTRUCTION
        if json_mode:
            system_content = f"{system_content}\n{JSON_ONLY_SYSTEM_INSTRUCTION}"
        return [{"role": "system", "content": system_content}, *messages]


class QwenOllamaLLMClient(BaseOllamaLLMClient):
    provider_name = "ollama_qwen"


class GemmaOllamaLLMClient(BaseOllamaLLMClient):
    provider_name = "ollama_gemma"


class OpenAILLMClient:
    provider_name = "openai"

    def __init__(
        self,
        *,
        api_key: str | None,
        model: str,
        base_url: str,
        timeout: float,
        temperature: float,
        max_tokens: int,
        transport: httpx.AsyncBaseTransport | httpx.BaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._temperature = temperature
        self._max_tokens = max_tokens
        self._transport = transport

    @property
    def model(self) -> str:
        return self._model

    @property
    def provider(self) -> str:
        return self.provider_name

    async def analyze(self, state: dict[str, Any]) -> dict[str, Any]:
        messages = [
            {
                "role": "system",
                "content": PROBLEM_DEFINITION_PROMPT,
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "utterance": state["utterance"],
                        "normalized_text": state["normalized_text"],
                        "recent_context": state.get("recent_context", []),
                    },
                    ensure_ascii=False,
                ),
            },
        ]
        analysis = await self.complete_json(messages, schema_name="problem_definition")
        return normalize_analysis_result(analysis)

    async def complete_json(
        self,
        messages: list[dict[str, str]],
        schema_name: str | None = None,
    ) -> dict[str, Any]:
        content = await self._chat(messages, json_mode=True)
        return extract_json_from_text(content, schema_name=schema_name)

    async def complete_text(self, messages: list[dict[str, str]]) -> str:
        return await self._chat(messages, json_mode=False)

    async def _chat(self, messages: list[dict[str, str]], *, json_mode: bool) -> str:
        headers = {}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        request_body = {
            "model": self._model,
            "messages": self._with_system_instruction(messages, json_mode=json_mode),
            "temperature": self._temperature,
            "max_completion_tokens": self._max_tokens,
        }
        if json_mode:
            request_body["response_format"] = {"type": "json_object"}

        client_kwargs: dict[str, Any] = {"timeout": self._timeout}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        async with httpx.AsyncClient(**client_kwargs) as client:
            response = await client.post(
                f"{self._base_url}/chat/completions",
                json=request_body,
                headers=headers,
            )
            if response.is_error:
                status_code = response.status_code
                request_id = response.headers.get("x-request-id", "unknown")
                response_text = response.text
                raise httpx.HTTPStatusError(
                    f"OpenAI API Error: status_code={status_code}, model={self._model}, "
                    f"x-request-id={request_id}, response={response_text}",
                    request=response.request,
                    response=response,
                )
            payload = response.json()

        choices = payload.get("choices")
        if not choices or not isinstance(choices, list):
            raise ValueError("OpenAI response did not include choices")

        content = choices[0].get("message", {}).get("content")
        if not isinstance(content, str):
            raise ValueError("OpenAI response did not include message.content")
        return content

    @staticmethod
    def _with_system_instruction(
        messages: list[dict[str, str]],
        *,
        json_mode: bool,
    ) -> list[dict[str, str]]:
        from datetime import datetime
        from app.core.state import KST_TIMEZONE, KST_TIMEZONE_NAME

        now_kst = datetime.now(KST_TIMEZONE)
        time_context = (
            f"Current KST Time: {now_kst.strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"Timezone: {KST_TIMEZONE_NAME}\n"
        )

        system_content = f"{COMMON_SYSTEM_INSTRUCTION}\n\n{time_context}"
        if json_mode:
            system_content = f"{system_content}\n{JSON_ONLY_SYSTEM_INSTRUCTION}"
        return [{"role": "system", "content": system_content}, *messages]


def get_llm_client(settings: Any, *, model_override: str | None = None) -> BaseLLMClient:
    provider = settings.llm_provider.lower()
    if provider == "mock":
        return MockLLMClient()
    if provider == "openai":
        return OpenAILLMClient(
            api_key=settings.openai_api_key,
            model=model_override or settings.openai_model,
            base_url=settings.openai_base_url,
            timeout=settings.openai_timeout_seconds,
            temperature=settings.openai_temperature,
            max_tokens=settings.openai_max_tokens,
        )
    if provider == "ollama_qwen":
        model = _ollama_model(settings, model_override=model_override)
        client_cls = _ollama_client_cls(provider)
        return client_cls(
            base_url=settings.ollama_base_url,
            model=model,
            timeout=settings.ollama_timeout_seconds,
            temperature=settings.ollama_temperature,
            top_p=settings.ollama_top_p,
            think=settings.ollama_think,
            num_ctx=settings.ollama_num_ctx,
            num_predict=settings.ollama_num_predict,
            keep_alive=settings.ollama_keep_alive,
        )
    if provider == "ollama_gemma":
        model = _ollama_model(settings, model_override=model_override)
        client_cls = _ollama_client_cls(provider)
        return client_cls(
            base_url=settings.ollama_base_url,
            model=model,
            timeout=settings.ollama_timeout_seconds,
            temperature=settings.ollama_temperature,
            top_p=settings.ollama_top_p,
            think=settings.ollama_think,
            num_ctx=settings.ollama_num_ctx,
            num_predict=settings.ollama_num_predict,
            keep_alive=settings.ollama_keep_alive,
        )
    raise ValueError(f"Unsupported LLM_PROVIDER: {settings.llm_provider}")


def _ollama_model(settings: Any, *, model_override: str | None = None) -> str:
    model = model_override or getattr(settings, "ollama_model", None)
    if not isinstance(model, str) or not model.strip():
        raise ValueError(
            "OLLAMA_MODEL must be set when LLM_PROVIDER is ollama_qwen or ollama_gemma"
        )
    return model.strip()


def _ollama_client_cls(provider: str) -> type[QwenOllamaLLMClient] | type[GemmaOllamaLLMClient]:
    if provider == "ollama_gemma":
        return GemmaOllamaLLMClient
    return QwenOllamaLLMClient


def extract_json_from_text(text: str, schema_name: str | None = None) -> dict[str, Any]:
    candidate = _strip_code_fence(text.strip())
    candidate = _extract_object_substring(candidate)

    try:
        parsed = json.loads(candidate)
        return _ensure_json_object(parsed, raw_text=text, schema_name=schema_name)
    except json.JSONDecodeError as parse_error:
        repaired = _try_repair_json(candidate)
        if repaired is not None:
            return _ensure_json_object(repaired, raw_text=text, schema_name=schema_name)
        raise LLMJsonParseError(
            "LLM response could not be parsed as a JSON object.",
            raw_text=text,
            schema_name=schema_name,
        ) from parse_error


def normalize_analysis_result(data: Mapping[str, Any]) -> dict[str, Any]:
    task_type = _enum_value(
        TaskType,
        data.get("task_type") or data.get("taskType") or data.get("problem_type"),
        TaskType.FALLBACK.value,
    )
    intent = _enum_value(
        Intent,
        data.get("intent"),
        Intent.UNKNOWN.value,
    )
    confidence = _float_value(
        data.get("intent_confidence") or data.get("intentConfidence") or data.get("confidence"),
        default=0.3,
    )
    entities = data.get("entities")
    if not isinstance(entities, dict):
        entities = {}

    return {
        "problem_type": task_type,
        "problem_definition": str(
            data.get("problem_definition")
            or data.get("problemDefinition")
            or "환자 요청의 의도를 확정하기 어렵다."
        ),
        "task_type": task_type,
        "intent": intent,
        "intent_confidence": confidence,
        "entities": entities,
        "required_outcome": str(
            data.get("required_outcome") or data.get("requiredOutcome") or "추가 확인 요청"
        ),
        "constraints": _list_of_strings(data.get("constraints")),
    }


def _strip_code_fence(text: str) -> str:
    fence_match = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.IGNORECASE | re.DOTALL)
    if fence_match:
        return fence_match.group(1).strip()
    return text


def _extract_object_substring(text: str) -> str:
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and start < end:
        return text[start : end + 1].strip()
    return text.strip()


def _try_repair_json(candidate: str) -> dict[str, Any] | str | list[Any] | None:
    try:
        from json_repair import repair_json
    except ImportError:
        return None

    try:
        return repair_json(candidate, return_objects=True)
    except TypeError:
        try:
            repaired = repair_json(candidate)
        except Exception:
            return None
        if isinstance(repaired, str):
            try:
                return json.loads(repaired)
            except json.JSONDecodeError:
                return None
        return repaired
    except Exception:
        return None


def _ensure_json_object(
    parsed: Any,
    *,
    raw_text: str,
    schema_name: str | None,
) -> dict[str, Any]:
    if isinstance(parsed, dict):
        return parsed
    raise LLMJsonParseError(
        "LLM response JSON root must be an object.",
        raw_text=raw_text,
        schema_name=schema_name,
    )


def _enum_value(enum_cls: Any, value: Any, default: str) -> str:
    if not isinstance(value, str):
        return default
    candidates = (value, value.upper())
    for candidate in candidates:
        try:
            return enum_cls(candidate).value
        except ValueError:
            continue
    return default


def _float_value(value: Any, *, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _list_of_strings(value: Any) -> list[str]:
    if not isinstance(value, list):
        return ["Agent는 직접 실행하지 않고 Spring actionPlan과 payload만 생성한다."]
    return [str(item) for item in value]
