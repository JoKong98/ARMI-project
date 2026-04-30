from typing import Any, Optional

from fastapi import APIRouter
from pydantic import BaseModel


router = APIRouter()


class AgentPlanRequest(BaseModel):
    requestId: Optional[str] = None
    sessionId: Optional[str] = None
    patientId: Optional[str] = None
    text: Optional[str] = None
    context: Optional[dict[str, Any]] = None


@router.get("/health")
def health():
    return {
        "status": "UP",
        "service": "agent",
        "message": "Agent server is running"
    }


@router.post("/agent/plan")
def plan(request: AgentPlanRequest):
    return {
        "requestId": request.requestId or "REQ-MOCK-001",
        "sessionId": request.sessionId or "SESSION-MOCK-001",
        "patientId": request.patientId or "PATIENT-MOCK-001",
        "agentState": "SUCCESS",
        "taskType": "SMALL_TALK",
        "intent": "SMALL_TALK",
        "intentConfidence": 1.0,
        "problemDefinition": "dev 환경 Agent 연결 테스트 요청",
        "responseText": "Agent dev stub 응답입니다.",
        "actionPlan": [],
        "payload": {
            "robotTaskPayload": None,
            "requestRecordPayload": None,
            "staffPayload": None,
            "nurseCallPayload": None,
            "systemControlPayload": None
        },
        "loopMeta": {
            "loopCount": 0,
            "usedTools": [],
            "finalReason": "dev stub response"
        },
        "error": None
    }
