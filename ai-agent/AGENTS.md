# AGENTS.md

## Project
병원 입원실 환자를 위한 로봇팔 기반 케어 서비스의 AI Agent 서버를 구현한다.

## Core Rule
Spring Boot는 SSoT이자 executor다.
Agent는 planner, responder, payload builder 역할만 수행한다.

## Responsibility Boundary
Agent가 직접 하면 안 되는 것:
- DB 저장
- Redis 직접 조회
- Control PC 직접 호출
- 간호사 호출 직접 실행
- STT/TTS/호출어 처리
- YOLO/로봇 제어 실행
- 의료 진단/처치/치료 판단

Agent가 해야 하는 것:
- Spring request 수신
- AgentState 초기화
- LangGraph 기반 내부 orchestration
- 문제 정의
- intent/taskType 분류
- entity 추출
- 계획 수립
- Spring Runtime Tool 조회
- GET_RECENT_CONTEXT 호출
- GET_OBJECT_POLICY 호출
- WEB_SEARCH 인터페이스 호출
- payload 생성
- actionPlan 생성
- responseText 생성
- loopMeta/error 생성

## Runtime Tools
Runtime Tool은 Agent 판단을 위한 read-only 조회 도구다.
Runtime Tool은 actionPlan에 포함하지 않는다.

Runtime Tools:
- GET_RECENT_CONTEXT
- GET_OBJECT_POLICY
- WEB_SEARCH

## Spring Actions
Spring Action만 actionPlan에 포함한다.

Allowed actionType:
- SAVE_REQUEST_MISSION
- INVOKE_CONTROL_PC
- SAVE_STAFF_MESSAGE
- TRIGGER_NURSE_CALL

## Important Rule
GET_OBJECT_POLICY는 actionType이 아니다.
GET_RECENT_CONTEXT는 actionType이 아니다.
WEB_SEARCH는 actionType이 아니다.
긴급 정지도 TRIGGER_EMERGENCY_STOP을 만들지 말고 INVOKE_CONTROL_PC + systemControlPayload로 처리한다.

## Coding Style
- Python 3.11+
- FastAPI
- Pydantic v2
- LangGraph StateGraph
- httpx
- pytest
- 내부 state는 snake_case
- API request/response는 camelCase
- 가능한 deterministic builder를 우선 사용한다.
- LLM, WebSearch, Spring Tool은 client interface + mock implementation으로 분리한다.

## Test Rule
모든 구현 후 pytest를 실행하고 실패 테스트를 수정한다.
테스트 없이 구현 완료라고 말하지 않는다.
