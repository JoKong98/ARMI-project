from __future__ import annotations

from typing import Any, Protocol

from app.schemas.enums import Intent, TaskType


class LLMClient(Protocol):
    async def analyze(self, state: dict[str, Any]) -> dict[str, Any]:
        """Classify utterance and extract entities without executing actions."""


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
    def _extract_target_object(text: str) -> str:
        candidate = text
        for token in ("가져다줘", "가져다 줘", "갖다줘", "갖다 줘", "주세요", "줘", "좀"):
            candidate = candidate.replace(token, " ")
        for particle in ("을", "를", "이", "가", "은", "는"):
            candidate = candidate.replace(particle, " ")
        return " ".join(candidate.split()).strip()
