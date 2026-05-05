# API Design

## Purpose

이 문서는 REST API, Internal API, WebSocket, gRPC 설계 기준을 정리한다.

Codex는 Controller, DTO, API path, 응답 구조, 외부 연동 contract를 작성하기 전에 이 문서를 확인한다.

## Read When

- Controller, Request DTO, Response DTO를 작성하거나 수정할 때
- REST API path, method, response shape를 추가하거나 변경할 때
- Internal API를 작성하거나 수정할 때
- WebSocket topic/event payload를 작성하거나 수정할 때
- gRPC client/server contract를 다룰 때

## Related Documents

중복 관리를 피하기 위해 아래 기준은 이 문서에 상세 반복하지 않는다.

- PK/DB/Redis 명칭 기준: `docs/codex/05-db-redis-design.md`
- enum/status/type 기준: `docs/codex/06-data-enum.md`
- Spring Boot 중심 오케스트레이션과 책임 경계: `docs/codex/07-backend-architecture.md`

## MVP Scope Summary

| 구분 | 개수 | 설명 |
| --- | --- | --- |
| Backend 제공 REST/Internal API | 14개 | 현재 Backend Controller에 구현된 API 기준 |
| Backend 미구현 REST API | 2개 | 문서상 MVP 대상이나 아직 Controller가 없는 API |
| Backend가 호출하는 Agent API | 2개 | Spring Boot -> FastAPI Agent outbound contract |
| gRPC Interface | 3개 | Spring Boot <-> Control PC 내부 통신. 현재 dependency/구현 미추가 |
| WebSocket 채널 | 4개 | 실시간 상태/채팅/알림 전달. 현재 publisher 구현 미추가 |
| WebSocket 이벤트 | 14개 | 화면 실시간 갱신용 이벤트 타입. 현재 DTO/Enum 구현 미추가 |

API 표기 기준:

- External REST API path는 `/api/v1/**`를 사용한다.
- Internal API path는 `/internal/api/v1/**`를 사용한다.
- API PathVariable과 Response field는 camelCase를 사용한다.
- DB column은 snake_case를 사용한다.
- Entity를 API response로 직접 반환하지 않는다.
- 상세 Request/Response, 공통 응답 규칙, Error Code는 개별 API 명세 또는 별도 문서를 따른다.

## Backend Provided REST / Internal API List

이 목록은 현재 Spring Boot Controller가 제공하거나 제공해야 하는 API 기준이다.

### Patient Tablet API

| No | API | Method | Endpoint | Priority |
| --- | --- | --- | --- | --- |
| 1 | 환자 홈 조회 | GET | `/api/v1/tablets/{tabletId}/home` | P0 |
| 2 | 환자 음성 등록 완료 | PATCH | `/api/v1/tablets/{tabletId}/voice-registration` | P1 |
| 3 | 환자 요청 생성 | POST | `/api/v1/tablets/{tabletId}/requests` | P0 |
| 4 | 간호사 호출 생성 | POST | `/api/v1/tablets/{tabletId}/nurse-calls` | P0 |
| 5 | 로봇 긴급 정지 | POST | `/api/v1/tablets/{tabletId}/emergency-stop` | P0 |
| 5-1 | 태블릿 setup 인증 | POST | `/api/v1/tablets/auth/setup` | 구현됨 |

### Request / Chat API

| No | API | Method | Endpoint | Priority |
| --- | --- | --- | --- | --- |
| 6 | 세션 대화 내역 조회 | GET | `/api/v1/sessions/{sessionId}/messages` | P1 |
| 7 | 요청 상태 조회 | GET | `/api/v1/requests/{requestId}` | P1 |

### Mission / Robot Task API

| No | API | Method | Endpoint | Priority |
| --- | --- | --- | --- | --- |
| 8 | 미션 실시간 상태 조회 | GET | `/api/v1/missions/{missionId}/state` | P0 |

### Robot Emergency Stop API

Endpoint: `POST /api/v1/tablets/{tabletId}/emergency-stop`

정책:

- 새 Mission 생성 API가 아니다.
- 태블릿 기준 현재 연결 로봇과 active mission을 찾는다.
- Spring은 active missionId를 조회해 Control PC에 `EmergencyStopCommand`를 전송한다.
- 긴급정지 접수 성공 시 기존 Mission을 `CANCELED`로 변경한다.
- 긴급정지 사유는 `failReason=EMERGENCY_STOP_REQUESTED`로 저장한다.
- Robot runtime은 `robotStatus=STOPPED`로 변경한다.
- 이후 `RETURN_HOME`이 완료되어 `IDLE`이 되기 전까지 다음 로봇 미션은 허용하지 않는다.

처리 결과 기준:

| 항목 | 값 |
| --- | --- |
| DB `missions.mission_status` | `CANCELED` |
| DB/API `failReason` | `EMERGENCY_STOP_REQUESTED` |
| Redis/Control PC `taskStatus` | `SAFETY_STOP` |
| Redis/Control PC `errorCode` | `ESTOP_TRIGGERED` |
| Robot runtime `robotStatus` | `STOPPED` |

### Mission Realtime State

긴급정지된 Mission의 상태 조회 응답은 아래 기준을 따른다.

| 필드 | 값 |
| --- | --- |
| `missionStatus` | `CANCELED` |
| `taskStatus` | `SAFETY_STOP` |
| `errorCode` | `ESTOP_TRIGGERED` |
| `failReason` | `EMERGENCY_STOP_REQUESTED` |

### Staff Nurse Call API

| No | API | Method | Endpoint | Priority |
| --- | --- | --- | --- | --- |
| 9 | 의료진 호출 목록 조회 | GET | `/api/v1/staff/nurse-calls` | P0 |
| 10 | 호출 상태 변경 | PATCH | `/api/v1/staff/nurse-calls/{nurseCallId}/status` | P0 |

### Staff Inquiry API

| No | API | Method | Endpoint | Priority |
| --- | --- | --- | --- | --- |
| 11 | 의료진 문의 목록 조회 | GET | `/api/v1/staff/inquiries` | P1 |
| 12 | 문의 상태 변경 | PATCH | `/api/v1/staff/inquiries/{patientInquiryId}/status` | P1 |
| 13 | 문의 메모 저장 | PATCH | `/api/v1/staff/inquiries/{patientInquiryId}/memo` | P2 |

## Internal API Rules

### Backend Provided Agent Tool API

| No | API | Method | Endpoint | Direction | Priority |
| --- | --- | --- | --- | --- | --- |
| 14 | Agent 문맥 조회 Tool | POST | `/internal/api/v1/agent-tools/context` | FastAPI Agent -> Spring Boot | P0 |
| 15 | Agent 물품 정책 조회 Tool | POST | `/internal/api/v1/agent-tools/object-policy` | FastAPI Agent -> Spring Boot | P0 |

Internal API 원칙:

- Internal API는 외부 client에 노출하지 않는다.
- Client는 `/internal/**`를 직접 호출하지 않는다.
- Internal API 보안과 네트워크 제한은 `docs/codex/07-backend-architecture.md`를 따른다.

### Backend Outbound Agent API Contract

아래 API는 Backend Controller가 제공하는 API가 아니라 Spring Boot가 FastAPI Agent를 호출하는 외부 연동 contract다.

| API | Method | Endpoint | Direction | Current code |
| --- | --- | --- | --- | --- |
| 내부 Agent 요청 처리 | POST | `/internal/api/v1/agent/plan` | Spring Boot -> FastAPI Agent | `AgentPlanClient` |
| Agent Health 조회 | GET | `/internal/api/v1/agent/health` | Spring Boot -> FastAPI Agent | `AgentHealthClient` |

### `/internal/api/v1/agent/plan`

목적: 환자 요청 분석, 응답 생성, action plan 생성

호출 방향: Spring Boot -> FastAPI Agent

주체:

- Spring Boot가 Agent에게 판단을 요청한다.
- Agent는 `responseText`, `taskType`, `intent`, `actionPlan`, payload를 반환한다.
- Spring Boot는 Agent 응답을 검증한 뒤 실행한다.

### `/internal/api/v1/agent-tools/context`

목적: Agent가 필요한 문맥을 Spring Boot에 조회

호출 방향: FastAPI Agent -> Spring Boot

조회 가능 데이터:

- 최근 대화 이력: `sessionId`, `contextWindowSize`
- 활성 Mission: `sessionId`, `patientId`, Redis/DB
- 활성 간호사 호출: `patientId`, Redis/DB
- 태블릿 런타임: `tabletId`, Redis `tablet_runtime:{tabletId}`

핵심 기준:

- Tool 사용 여부는 Agent가 판단한다.
- Spring Boot는 요청받은 문맥 데이터만 조회해 반환한다.
- Agent가 조회 결과를 해석하고 최종 응답/계획을 생성한다.
- 최신 발화는 `/internal/api/v1/agent/plan` request로 전달되므로 context tool에서는 반환하지 않는다.
- 기본 `contextWindowSize`는 5다.
- 권장 최대 `contextWindowSize`는 10이다.

### `/internal/api/v1/agent-tools/object-policy`

목적: 후보 물품의 전달 가능 정책 조회

호출 방향: FastAPI Agent -> Spring Boot

정책 결과:

- `BLOCKED`: 정책상 로봇 전달 불가
- `NOT_BLOCKED`: 금지 품목에 해당하지 않음
- `UNKNOWN`: 판단 불가 또는 미등록

핵심 기준:

- Tool 사용 여부는 Agent가 판단한다.
- Spring Boot는 후보 물품명 기준 정책만 조회한다.
- Agent가 정책 결과를 해석하고 최종 응답/계획을 생성한다.
- `POLICY_BLOCKED`는 intent 값으로 사용하지 않는다. 자세한 enum 기준은 `docs/codex/06-data-enum.md`를 따른다.
- `ALLOWED`, `RESTRICTED`를 사용하려면 Agent와 Backend mapper를 함께 변경한다.

## Current Implementation Notes

현재 코드 기준 구현 상태:

- 구현됨: 환자 홈 조회, 음성 등록 완료, 환자 요청 생성 기본 저장, 간호사 호출 생성, 세션 메시지 조회, 미션 상태 조회, 의료진 호출/문의 API, Agent Tool API
- 구현됨: `AgentPlanClient`, `AgentHealthClient`
- 미구현: 요청 상태 조회 `GET /api/v1/requests/{requestId}`
- 미구현: 로봇 긴급 정지 `POST /api/v1/tablets/{tabletId}/emergency-stop`
- 미구현: WebSocket broker/publisher/event DTO
- 미구현: Control PC gRPC dependency/client/stream 수신
- 부분 구현: 환자 요청 생성 API는 현재 request와 chat message 저장까지만 수행한다. Agent Plan 호출과 actionPlan 실행은 후속 작업이다.

## WebSocket Channels

| 채널 | 수신 대상 | 목적 | Priority |
| --- | --- | --- | --- |
| `/topic/tablets/{tabletId}` | 환자 태블릿 | 채팅, 요청, 미션, 호출 상태 실시간 전달 | P0 |
| `/topic/missions/{missionId}` | 환자 태블릿 / 작업 화면 | 특정 미션 진행 상태 전달 | P0 |
| `/topic/staff/nurse-calls` | 의료진 화면 | 간호사 호출 생성/상태 변경 전달 | P0 |
| `/topic/staff/inquiries` | 의료진 화면 | 환자 문의 생성/상태 변경 전달 | P1 |

### Tablet Events

Channel: `/topic/tablets/{tabletId}`

| Event Type | 발생 시점 | 주요 payload |
| --- | --- | --- |
| `REQUEST_RECEIVED` | 환자 요청 접수 완료 | `requestId`, `sessionId`, `requestStatus` |
| `AI_RESPONSE` | Agent 응답 생성 완료 | `requestId`, `sessionId`, `responseText` |
| `CHAT_MESSAGE_CREATED` | 채팅 메시지 저장/갱신 | `sessionId`, `chatMessageId`, `speaker`, `text` |
| `MISSION_CREATED` | 미션 생성 완료 | `missionId`, `requestId`, `intent`, `missionStatus` |
| `MISSION_PROGRESS` | 미션 진행 상태 변경 | `missionId`, `currentStep`, `progressPercent`, `statusMessage` |
| `MISSION_COMPLETED` | 미션 완료 | `missionId`, `missionStatus`, `statusMessage` |
| `MISSION_FAILED` | 미션 실패 | `missionId`, `errorCode`, `failReason`, `statusMessage` |
| `SAFETY_STOP` | 긴급 정지 발생 | `robotId`, `missionId`, `taskStatus`, `errorCode`, `failReason`, `statusMessage` |
| `NURSE_CALL_CREATED` | 간호사 호출 생성 | `nurseCallId`, `patientId`, `nurseCallStatus` |
| `NURSE_CALL_STATUS_CHANGED` | 호출 상태 변경 | `nurseCallId`, `nurseCallStatus`, `statusMessage` |
| `INQUIRY_SAVED` | 의료진 문의 저장 완료 | `patientInquiryId`, `inquiryStatus`, `statusMessage` |
| `ERROR` | 요청 처리 중 오류 발생 | `code`, `message` |

### Mission Events

Channel: `/topic/missions/{missionId}`

| Event Type | 발생 시점 | 주요 payload |
| --- | --- | --- |
| `MISSION_PROGRESS` | Control PC 상태 이벤트 수신 | `missionId`, `taskStatus`, `currentStep`, `progressPercent`, `statusMessage` |
| `MISSION_COMPLETED` | Control PC 작업 완료 | `missionId`, `taskStatus`, `result`, `statusMessage` |
| `MISSION_FAILED` | Control PC 작업 실패 | `missionId`, `taskStatus`, `errorCode`, `failReason` |
| `SAFETY_STOP` | 긴급 정지 발생 | `missionId`, `robotId`, `taskStatus`, `errorCode`, `failReason`, `statusMessage` |

### Staff Nurse Call Events

Channel: `/topic/staff/nurse-calls`

| Event Type | 발생 시점 | 주요 payload |
| --- | --- | --- |
| `NURSE_CALL_CREATED` | 간호사 호출 생성 | `nurseCallId`, `patientId`, `bedStationId`, `roomCode`, `bedNumber`, `priority`, `createdAt` |
| `NURSE_CALL_STATUS_CHANGED` | 호출 상태 변경 | `nurseCallId`, `nurseCallStatus`, `resolvedBy`, `resolvedAt` |

### Staff Inquiry Events

Channel: `/topic/staff/inquiries`

| Event Type | 발생 시점 | 주요 payload |
| --- | --- | --- |
| `INQUIRY_CREATED` | 환자 문의 저장 | `patientInquiryId`, `patientId`, `bedStationId`, `roomCode`, `content`, `category`, `createdAt` |
| `INQUIRY_STATUS_CHANGED` | 문의 상태 변경 | `patientInquiryId`, `inquiryStatus`, `resolvedBy`, `resolvedAt` |

## gRPC Interfaces

| No | gRPC Method | Direction | Purpose | Priority |
| --- | --- | --- | --- | --- |
| G1 | `SubmitTask` | Spring Boot -> Control PC | 로봇 작업 요청 전송. 물품 전달, 기본 위치 복귀, 긴급 정지 요청에 사용 | P0 |
| G2 | `StreamTaskEvents` | Control PC -> Spring Boot | 로봇 작업 진행 상태 이벤트 스트리밍. 진행률, 현재 단계, 실패 사유 수신 | P0 |
| G3 | `Health` | Spring Boot -> Control PC | Control PC 준비 상태 확인. 작업 요청 전 사전 점검에 사용 | P1 |

gRPC 세부 책임과 resilience 기준은 `docs/codex/07-backend-architecture.md`를 따른다.

## Development Priority

### P0: MVP 핵심 플로우 필수

- `GET /api/v1/tablets/{tabletId}/home`
- `POST /internal/api/v1/agent/plan` (outbound Agent contract)
- `POST /internal/api/v1/agent-tools/context`
- `POST /internal/api/v1/agent-tools/object-policy`
- `POST /api/v1/tablets/{tabletId}/requests`
- `GET /api/v1/missions/{missionId}/state`
- `POST /api/v1/tablets/{tabletId}/emergency-stop`
- `SubmitTask`
- `StreamTaskEvents`
- `Health`
- `POST /api/v1/tablets/{tabletId}/nurse-calls`
- `GET /api/v1/staff/nurse-calls`
- `PATCH /api/v1/staff/nurse-calls/{nurseCallId}/status`
- `/topic/tablets/{tabletId}`
- `/topic/missions/{missionId}`
- `/topic/staff/nurse-calls`

### P1: 화면 완성도 및 복구용

- `PATCH /api/v1/tablets/{tabletId}/voice-registration`
- `GET /api/v1/sessions/{sessionId}/messages`
- `GET /api/v1/requests/{requestId}`
- `GET /api/v1/staff/inquiries`
- `PATCH /api/v1/staff/inquiries/{patientInquiryId}/status`
- `/topic/staff/inquiries`

### P2: 보조 API

- `PATCH /api/v1/staff/inquiries/{patientInquiryId}/memo`
- `GET /internal/api/v1/agent/health` (outbound Agent contract)

## Excluded From MVP

아래 API는 이번 개발 분배 목록에서 제외한다.

| 제외 항목 | 이유 |
| --- | --- |
| 미션 상세 조회 API | DB 기준 미션 대표 정보만 확인하는 보조 API이므로 MVP 제외 |
| 미션 취소 API | 사용자가 `missionId`를 직접 인지하지 않으며, MVP에서는 긴급 정지만 제공 |
| 병상/태블릿/환자/로봇 매핑 변경 API | 운영 관리 기능으로 후순위 |
| 의료진 환자별 전체 요청 이력 조회 | 상세 백오피스 기능으로 후순위 |
| 빠른 요청 버튼 조회 API | FE 상수로 관리 |
| 관리자 로봇 전체 모니터링 API | 고도화 범위 |
| 로봇 로그 상세 조회 API | 고도화 범위 |
| 금지 물품 관리 API | 관리자용 CRUD는 고도화 범위 |
| 공통 응답 규칙 / Error Code | 별도 문서에서 관리 |
| API별 상세 Request / Response | 개별 API 명세서에서 관리 |

## Do Not

- 기존 API path를 임의 변경하지 않는다.
- Entity를 API response로 직접 반환하지 않는다.
- Internal API를 외부 공개 API처럼 열지 않는다.
- MVP 제외 API를 확인 없이 추가하지 않는다.
- `POLICY_BLOCKED`를 intent로 사용하지 않는다.
- Agent Tool API 호출 방향을 `/agent/plan`과 혼동하지 않는다.
