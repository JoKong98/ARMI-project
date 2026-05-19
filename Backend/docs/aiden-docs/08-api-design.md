# API Design

## Purpose

이 문서는 REST API, Internal API, WebSocket, gRPC 설계 기준을 정리한다.

Codex, Gemini는 Controller, DTO, API path, 응답 구조, 외부 연동 contract를 작성하기 전에 이 문서를 확인한다.

## Read When

- Controller, Request DTO, Response DTO를 작성하거나 수정할 때
- REST API path, method, response shape를 추가하거나 변경할 때
- Internal API를 작성하거나 수정할 때
- WebSocket topic/event payload를 작성하거나 수정할 때
- gRPC client/server contract를 다룰 때
- Agent Plan response, actionPlan, payloadRef 계약을 수정할 때

## Related Documents

중복 관리를 피하기 위해 아래 기준은 이 문서에 상세 반복하지 않는다.

- PK/DB/Redis 명칭 기준: `docs/aiden-docs/05-db-redis-design.md`
- enum/status/type 기준: `docs/aiden-docs/06-data-enum.md`
- FE 공개 enum / Internal -> External 매핑 기준: `docs/aiden-docs/19-frontend-external-contract.md`
- Spring Boot 중심 오케스트레이션과 책임 경계: `docs/aiden-docs/07-backend-architecture.md`
- Spring actionPlan 실행 계약: `docs/aiden-docs/14-spring-action-contract.md`

## External Contract Rule

Client가 직접 소비하는 REST response, WebSocket payload는 Backend 내부 enum을 그대로 노출하지 않고 외부 공개 계약으로 변환해 내려준다.

규칙:

- 내부 enum 정본은 `docs/aiden-docs/06-data-enum.md`를 기준으로 유지한다.
- 내부 상태와 외부 공개 상태는 일치시킬 필요가 없다.
- Backend DB/Redis/도메인 상태와 Agent 상태는 각 계층의 처리 흐름에 맞춰 별도로 유지할 수 있다.
- FE 공개 enum은 `docs/aiden-docs/19-frontend-external-contract.md`를 기준으로 관리한다.
- REST response DTO와 WebSocket payload DTO는 외부 계약 enum을 사용한다.
- Internal -> External 변환은 `ExternalContractMapper` 계층에서 처리한다.
- 내부 WebSocket 구조는 `WebSocketEvent(eventId, eventType, occurredAt, payload)` envelope를 유지한다.
- 외부 WebSocket 응답은 발행 직전에 `type` 최상위 필드 기반 flat payload로 변환한다.
- 외부 WebSocket 응답에는 `eventType`, `payload`, `data`, `eventId`, `occurredAt`을 포함하지 않는다.
- WebSocket `type` 값은 내부 `WebSocketEventType.name()` 기준으로 관리한다.
- status 값과 WebSocket `type`은 같은 개념으로 취급하지 않는다.

예시:

- 내부 mission 상태: `READY`
- 외부 공개 status: `PENDING`
- WebSocket `type`: `MISSION_CREATED`

## MVP Scope Summary

| 구분 | 개수 | 설명 |
| --- | --- | --- |
| External REST API | 14개 | 환자 태블릿, 요청/대화, 미션/로봇 작업, 의료진 호출, 의료진 문의 API |
| Internal Agent Tool API | 2개 | FastAPI Agent -> Spring Boot 방향 Tool API |
| Backend가 호출하는 Agent API | 2개 | Spring Boot -> FastAPI Agent outbound contract |
| REST/Internal API 합계 | 18개 | MVP API 개발 기준 합계 |
| gRPC Interface | 3개 | Spring Boot <-> Control PC 내부 통신 |
| WebSocket 채널 | 4개 | 실시간 상태/채팅/알림 전달 |
| WebSocket 이벤트 | 15개 | 화면 실시간 갱신용 이벤트 타입 |

API 표기 기준:

- External REST API path는 `/api/v1/**`를 사용한다.
- Internal API path는 `/internal/api/v1/**`를 사용한다.
- API PathVariable과 Response field는 camelCase를 사용한다.
- DB column은 snake_case를 사용한다.
- Agent HTTP 응답 field도 Spring DTO 역직렬화 기준에 맞춰 camelCase를 사용한다.
- Entity를 API response로 직접 반환하지 않는다.
- 상세 Request/Response, 공통 응답 규칙, Error Code는 개별 API 명세 또는 별도 문서를 따른다.
- `POST /api/v1/tablets/auth/setup`은 태블릿 초기 세팅/개발 보조 API이며 MVP API 합계 18개에는 포함하지 않는다.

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
| 5-1 | 로봇 Return Home | POST | `/api/v1/tablets/{tabletId}/return-home` | P0 |
| 5-2 | Quick put-back | POST | `/api/v1/tablets/{tabletId}/quick-actions/put-back` | P0 |
| 5-3 | 태블릿 setup 인증 | POST | `/api/v1/tablets/auth/setup` | MVP 합계 제외 |

### Request / Chat API

| No | API | Method | Endpoint | Priority |
| --- | --- | --- | --- | --- |
| 6 | 세션 대화 내역 조회 | GET | `/api/v1/sessions/{sessionId}/messages` | P1 |
| 7 | 요청 상태 조회 | GET | `/api/v1/requests/{requestId}` | P1 |

### Mission / Robot Task API

| No | API | Method | Endpoint | Priority |
| --- | --- | --- | --- | --- |
| 8 | 미션 실시간 상태 조회 | GET | `/api/v1/missions/{missionId}/state` | P0 |
| 9 | 미션 취소 | POST | `/api/v1/missions/{missionId}/cancel` | P1 |

## Patient Request API Contract

| 항목 | 내용 |
| --- | --- |
| API 명 | 환자 요청 생성 |
| Method | POST |
| Endpoint | `/api/v1/tablets/{tabletId}/requests` |
| 호출 주체 | 환자 태블릿 |
| 처리 주체 | Spring Boot |
| 처리 방식 | 동기 처리 |
| 주요 에러 상황 | 같은 session 안에 처리 중인 대화 요청이 있으면 409 반환 |

### Active Conversation Conflict 기준

환자 요청 생성 API는 같은 session 안에서 Agent 처리 중인 요청이 중복 생성되지 않도록 방어한다.

| 항목 | 기준 |
| --- | --- |
| 충돌 범위 | 같은 `sessionId` |
| 충돌 상태 | `RECEIVED`, `AI_PROCESSING` |
| 비충돌 상태 | `PARSED`, `ACTION_PLANNED`, `COMPLETED`, `FAILED`, `FALLBACK`, `POLICY_BLOCKED` |
| 에러 코드 | `ACTIVE_CONVERSATION_CONFLICT` |
| HTTP Status | `409` |

에러 코드:

| HTTP Status | Error Code | Message | 발생 조건 |
| --- | --- | --- | --- |
| `409` | `ACTIVE_CONVERSATION_CONFLICT` | 현재 처리 중인 요청이 있습니다. 잠시 후 다시 시도해 주세요. | 같은 session에 `RECEIVED` 또는 `AI_PROCESSING` 요청이 존재하는 경우 |

### 처리 흐름

| 순서 | 처리 |
| --- | --- |
| 1 | tabletId 기준 태블릿/환자/세션 문맥 확인 |
| 2 | 같은 session의 active conversation conflict 확인 |
| 3 | `requests` 저장 |
| 4 | 사용자 발화를 `chat_messages.user_text`로 저장 |
| 5 | tablet topic에 `REQUEST_RECEIVED` 발행 |
| 6 | Spring Boot가 FastAPI Agent `/internal/api/v1/agent/plan` 호출 |
| 7 | Agent 응답의 `responseText`, `actionPlan`, `payload` 검증 |
| 8 | AI 응답 저장 및 `AI_RESPONSE`, `CHAT_MESSAGE_CREATED` 발행 |
| 9 | actionPlan이 있으면 Spring action executor가 순서대로 실행 |
| 10 | 실행 결과에 따라 `MISSION_CREATED`, `INQUIRY_SAVED`, `NURSE_CALL_CREATED`, `ERROR` 등 발행 |

## Nurse Call API Contract

| 항목 | 내용 |
| --- | --- |
| API 명 | 간호사 호출 생성 |
| Method | POST |
| Endpoint | `/api/v1/tablets/{tabletId}/nurse-calls` |
| 호출 주체 | 환자 태블릿 |
| 처리 주체 | Spring Boot |
| 처리 방식 | 동기 처리 |
| 중복 정책 | 긴급 호출이 활성 상태일 때만 신규 긴급 호출 차단 |

### 중복 호출 정책

일반 간호사 호출은 중복을 허용한다.

긴급 호출은 이미 처리 중인 긴급 호출이 있을 때만 차단한다.

| 항목 | 기준 |
| --- | --- |
| 차단 대상 | 신규 긴급 호출 |
| active emergency nurse call 기준 | `priority = EMERGENCY` and `nurse_call_status in (PENDING, IN_PROGRESS)` |
| 일반 호출 중복 | 허용 |
| 에러 코드 | `ACTIVE_EMERGENCY_NURSE_CALL_CONFLICT` |
| HTTP Status | `409` |

에러 코드:

| HTTP Status | Error Code | Message | 발생 조건 |
| --- | --- | --- | --- |
| `409` | `ACTIVE_EMERGENCY_NURSE_CALL_CONFLICT` | 이미 처리 중인 긴급 간호사 호출이 있습니다. | 같은 환자에게 활성 긴급 호출이 존재하는 경우 |

### 직접 버튼 호출과 Agent 기반 호출의 차이

| 구분 | 흐름 | Mission 생성 |
| --- | --- | --- |
| 직접 버튼 호출 | `POST /api/v1/tablets/{tabletId}/nurse-calls` | 구현 정책에 따라 직접 생성 또는 별도 Mission 연결 |
| 대화 기반 호출 | `POST /api/v1/tablets/{tabletId}/requests` → Agent Plan → actionPlan 실행 | `SAVE_REQUEST_MISSION` 선행 후 `TRIGGER_NURSE_CALL` |

대화 기반 간호사 호출은 Agent actionPlan 계약을 따른다.

```text
NURSE_CALL / CALL_NURSE
→ SAVE_REQUEST_MISSION
→ TRIGGER_NURSE_CALL
```

`TRIGGER_NURSE_CALL`은 단독 실행하지 않는다. `nurse_calls.mission_id`는 앞선 `SAVE_REQUEST_MISSION` 실행 결과의 `resultRefId`를 사용한다.

## Robot Request Policy Summary

로봇 작업 가능 여부는 Mission 상태만으로 판단하지 않는다.

Spring은 Agent payload를 받은 뒤 Redis runtime 상태와 Control PC Health를 함께 확인한다.

| 요청 | 허용 기준 |
| --- | --- |
| `DELIVER_OBJECT` | Redis `robot_status:{robotId}.robot_status == IDLE`이고 Control PC Health 정상 |
| `RETURN_HOME` | `IDLE`, `STOPPED`, `ERROR`, `UNKNOWN`에서 허용 가능 |
| `EMERGENCY_STOP` | 새 Mission 생성 없이 현재 active mission을 조회해 중단 |

주의:

- `EXECUTING` 상태에서 정상 미션 흐름 내부의 `EXECUTING -> RETURNING_HOME` 전이는 허용한다.
- 하지만 사용자가 새로 보내는 외부 `RETURN_HOME` 명령은 `EXECUTING` 상태에서 `ROBOT_BUSY`로 차단한다.
- 대화 기반 `DELIVER_OBJECT`는 `SAVE_REQUEST_MISSION`을 선행한다.
- 버튼 기반 `POST /api/v1/tablets/{tabletId}/return-home`은 Agent/actionPlan을 거치지 않고 `TabletRequestFacade.returnHome(...)`가 직접 request/mission을 생성한 뒤 Control PC로 `RETURN_HOME`을 전송한다.
- `EMERGENCY_STOP`은 새 작업이 아니라 현재 작업 중단 명령이므로 `SAVE_REQUEST_MISSION`을 선행하지 않는다.

## Mission Cancel API Contract

| 항목 | 내용 |
| --- | --- |
| API 명 | 미션 취소 |
| Method | POST |
| Endpoint | `/api/v1/missions/{missionId}/cancel` |
| 호출 주체 | 환자 태블릿 / 의료진 화면 |
| 처리 주체 | Spring Boot |
| 처리 방식 | 동기 처리 |
| 인증 필요 여부 | 필요 |
| 권한 | `ROLE_TABLET`, `ROLE_STAFF` |
| 주요 테이블 | `missions` |
| 주요 Redis Key | `mission_state:{missionId}`, `tablet_runtime:{tabletId}` |
| WebSocket Push | `/topic/tablets/{tabletId}`, `/topic/missions/{missionId}` |
| WebSocket Event | `MISSION_CANCELED` |
| 우선순위 | P1 |

목적:

- 진행 중인 Mission을 사용자가 취소할 수 있도록 한다.
- DB의 `missions.mission_status`를 `CANCELED`로 변경한다.
- Redis의 `mission_state:{missionId}`와 `tablet_runtime:{tabletId}`를 함께 갱신한다.
- 취소 결과는 `/topic/tablets/{tabletId}`와 `/topic/missions/{missionId}` WebSocket 채널로 전달한다.
- WebSocket 발행은 `MissionCancelFacade -> RealtimePublisher -> WebSocketRealtimePublisher -> MissionWebSocketPublisher / TabletWebSocketPublisher -> WebSocketEventPublisher` 흐름으로 연결한다.
- `missions` 테이블은 대표 상태를 저장하고, `current_step`, `progress_percent`, `eta_seconds`, `has_active_mission` 같은 실시간 화면 상태는 Redis에서 관리한다.
- 따라서 취소 처리 시 DB만 변경하면 안 되고 Redis 상태도 함께 정리해야 한다.

Request 기준:

| 항목 | 내용 |
| --- | --- |
| PathVariable | `missionId` |
| Request Body | `cancelReason` |
| Request DTO | `CancelMissionRequest` |
| Response DTO | `CancelMissionResponse` |

Request Body 예시:

```json
{
  "cancelReason": "환자가 요청을 취소함"
}
```

처리 기준:

| 항목 | 기준 |
| --- | --- |
| 취소 가능 상태 | `RECEIVED`, `AI_PROCESSING`, `READY`, `IN_PROGRESS` |
| 취소 불가능 상태 | `COMPLETED`, `FAILED`, `CANCELED`, `FALLBACK`, `POLICY_BLOCKED` |
| DB 변경 | `missions.mission_status = CANCELED`, `missions.fail_reason = cancelReason` |
| Redis 변경 | `mission_state:{missionId}`, `tablet_runtime:{tabletId}` 갱신 |
| WebSocket Event | `MISSION_CANCELED` |
| WebSocket 발행 경로 | `/topic/missions/{missionId}`, `/topic/tablets/{tabletId}` |
| 긴급 정지와 차이 | 미션 취소는 사용자 요청 취소, 긴급 정지는 로봇 즉시 정지 |

Success Response 예시:

```json
{
  "status": 200,
  "code": "SUCCESS",
  "message": "요청이 성공적으로 처리되었습니다.",
  "data": {
    "missionId": 1,
    "requestId": 10,
    "sessionId": 3,
    "tabletId": "TAB-001",
    "previousStatus": "IN_PROGRESS",
    "missionStatus": "CANCELED",
    "canceledAt": "2026-05-05T22:15:30+09:00"
  }
}
```

Response Fields:

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `missionId` | `Long` | 취소된 미션 ID |
| `requestId` | `Long` | 미션이 속한 요청 ID |
| `sessionId` | `Long` | 미션이 속한 세션 ID |
| `tabletId` | `String` | 미션이 발생한 태블릿 ID |
| `previousStatus` | `String` | 취소 전 미션 상태 |
| `missionStatus` | `String` | 변경 후 미션 상태. 항상 `CANCELED` |
| `canceledAt` | `OffsetDateTime` | 취소 처리 시각 |

에러 코드:

| HTTP Status | Error Code | Message | 발생 조건 |
| --- | --- | --- | --- |
| `409` | `MISSION_409_INVALID_STATUS` | 취소할 수 없는 미션 상태입니다. | 취소 불가능 상태인 경우 |
| `401` | `AUTH_001` | 인증이 필요합니다. | Authorization Header가 없거나 토큰이 없는 경우 |
| `403` | `AUTH_002` | 접근 권한이 없습니다. | 해당 태블릿/의료진이 취소 권한이 없는 경우 |
| `404` | `MISSION_404_NOT_FOUND` | 미션을 찾을 수 없습니다. | `missionId`에 해당하는 미션이 없는 경우 |
| `409` | `MISSION_409_ALREADY_FINISHED` | 이미 종료된 미션입니다. | 이미 종료 상태인 미션을 다시 취소하려는 경우 |
| `500` | `COMMON_500` | 서버 내부 오류가 발생했습니다. | DB/Redis/WebSocket 처리 중 예상하지 못한 오류 |

내부 비즈니스 로직:

| 순서 | 처리 |
| --- | --- |
| 1 | `missionId`로 `missions` 조회 |
| 2 | 미션이 없으면 `MISSION_404_NOT_FOUND` |
| 3 | 현재 상태가 취소 가능 상태인지 검증 |
| 4 | 취소 불가능 상태이면 상태 변경 없이 예외 처리 |
| 5 | `missions.mission_status = CANCELED` |
| 6 | `missions.fail_reason = cancelReason` 또는 서버 기본 취소 사유 |
| 7 | `missions.updated_at = now()` |
| 8 | Redis `mission_state:{missionId}` 갱신 |
| 9 | Redis `tablet_runtime:{tabletId}` 갱신 |
| 10 | `RealtimePublisher`를 통해 `MISSION_CANCELED` 이벤트 발행 |
| 11 | `CancelMissionResponse` 반환 |

Redis 갱신 기준:

`mission_state:{missionId}`

| 필드 | 값 |
| --- | --- |
| `mission_status` | `CANCELED` |
| `current_step` | `작업이 취소되었습니다.` |
| `progress_percent` | `null` 또는 기존 값 유지 |
| `eta_seconds` | `null` |
| `fail_reason` | `cancelReason` |
| `updated_at` | `now()` |

`tablet_runtime:{tabletId}`

| 필드 | 값 |
| --- | --- |
| `has_active_mission` | `false` |
| `mission_id` | `null` |
| `updated_at` | `now()` |

WebSocket Event 예시:

```json
{
  "type": "MISSION_CANCELED",
  "missionId": 1,
  "requestId": 10,
  "sessionId": 3,
  "tabletId": "TAB-001",
  "missionStatus": "CANCELED",
  "cancelReason": "환자가 요청을 취소함",
  "message": "미션이 취소되었습니다."
}
```

상태 전이 규칙:

| 현재 상태 | 취소 가능 여부 | 변경 후 상태 |
| --- | --- | --- |
| `RECEIVED` | 가능 | `CANCELED` |
| `AI_PROCESSING` | 가능 | `CANCELED` |
| `READY` | 가능 | `CANCELED` |
| `IN_PROGRESS` | 가능 | `CANCELED` |
| `COMPLETED` | 불가 | 변경 없음 |
| `FAILED` | 불가 | 변경 없음 |
| `CANCELED` | 불가 | 변경 없음 |
| `FALLBACK` | 불가 | 변경 없음 |
| `POLICY_BLOCKED` | 불가 | 변경 없음 |

DTO 설계 기준:

`CancelMissionRequest`

```java
package com.armi.project.domain.mission.dto.request;

public record CancelMissionRequest(
    String cancelReason
) {
}
```

`CancelMissionResponse`

```java
package com.armi.project.domain.mission.dto.response;

import java.time.OffsetDateTime;

public record CancelMissionResponse(
    Long missionId,
    Long requestId,
    Long sessionId,
    String tabletId,
    String previousStatus,
    String missionStatus,
    OffsetDateTime canceledAt
) {
}
```

구현 위치 기준:

| 계층 | 클래스 | 역할 |
| --- | --- | --- |
| Controller | `MissionCancelController` | 요청 수신, Facade 호출, 응답 반환 |
| Facade | `MissionCancelFacade` | 미션 취소 use case 조합, 상태 전이, runtime/WebSocket 발행 orchestration |
| Service | `MissionService` / `MissionServiceImpl` | 미션 조회와 상태 전이 |
| Runtime | 기존 `common.runtime.store.*` Runtime Store | Redis 미션/태블릿 상태 갱신 |
| Realtime | `RealtimePublisher` | 도메인 계층이 바라보는 실시간 발행 contract |
| Realtime Adapter | `WebSocketRealtimePublisher` | 도메인 이벤트를 WebSocket payload로 변환 후 전용 publisher에 위임 |
| WebSocket | `MissionWebSocketPublisher`, `TabletWebSocketPublisher`, `WebSocketEventPublisher` | `/topic/missions/{missionId}`, `/topic/tablets/{tabletId}`에 `MISSION_CANCELED` 발행 |

## Staff Nurse Call API

| No | API | Method | Endpoint | Priority |
| --- | --- | --- | --- | --- |
| 10 | 의료진 호출 목록 조회 | GET | `/api/v1/staff/nurse-calls` | P0 |
| 11 | 호출 상태 변경 | PATCH | `/api/v1/staff/nurse-calls/{nurseCallId}/status` | P0 |

## Staff Inquiry API

| No | API | Method | Endpoint | Priority |
| --- | --- | --- | --- | --- |
| 12 | 의료진 문의 목록 조회 | GET | `/api/v1/staff/inquiries` | P1 |
| 13 | 문의 상태 변경 | PATCH | `/api/v1/staff/inquiries/{patientInquiryId}/status` | P1 |
| 14 | 문의 메모 저장 | PATCH | `/api/v1/staff/inquiries/{patientInquiryId}/memo` | P2 |

## Internal API Rules

### Backend Provided Agent Tool API

| No | API | Method | Endpoint | Direction | Priority |
| --- | --- | --- | --- | --- | --- |
| 15 | Agent 문맥 조회 Tool | POST | `/internal/api/v1/agent-tools/context` | FastAPI Agent -> Spring Boot | P0 |
| 16 | Agent 물품 정책 조회 Tool | POST | `/internal/api/v1/agent-tools/object-policy` | FastAPI Agent -> Spring Boot | P0 |

Internal API 원칙:

- Internal API는 외부 client에 노출하지 않는다.
- Client는 `/internal/**`를 직접 호출하지 않는다.
- Internal API 보안과 네트워크 제한은 `docs/aiden-docs/07-backend-architecture.md`를 따른다.

### Backend Outbound Agent API Contract

아래 API는 Backend Controller가 제공하는 API가 아니라 Spring Boot가 FastAPI Agent를 호출하는 외부 연동 contract다.

| API | Method | Endpoint | Direction | Current code |
| --- | --- | --- | --- | --- |
| 내부 Agent 요청 처리 | POST | `/internal/api/v1/agent/plan` | Spring Boot -> FastAPI Agent | `AgentPlanClient` |
| Agent Health 조회 | GET | `/internal/api/v1/agent/health` | Spring Boot -> FastAPI Agent | `AgentHealthClient` |

## `/internal/api/v1/agent/plan`

목적: 환자 요청 분석, 응답 생성, action plan 생성

호출 방향: Spring Boot -> FastAPI Agent

주체:

- Spring Boot가 Agent에게 판단을 요청한다.
- Agent는 `responseText`, `taskType`, `intent`, `actionPlan`, payload를 반환한다.
- Spring Boot는 Agent 응답을 검증한 뒤 실행한다.
- Agent는 DB 저장, Mission 생성, 간호사 호출 생성, 제어 PC gRPC 호출, WebSocket 이벤트 발행을 직접 수행하지 않는다.
- 실제 실행은 Spring Boot action executor가 담당한다.

### Agent Plan Response JSON 필드 표기 기준

Agent HTTP 응답의 `actionPlan` 필드는 Spring DTO 역직렬화 기준에 맞춰 camelCase로 내려온다.

공식 필드명:

```text
actionId
actionType
actionCategory
executionMode
payloadRef
required
timeoutMs
retryPolicy
idempotencyKey
auditLogRequired
```

예시:

```json
{
  "actionId": "ACT-001",
  "actionType": "SAVE_REQUEST_MISSION",
  "actionCategory": "SAVE",
  "executionMode": "SYNC",
  "payloadRef": "requestRecordPayload",
  "required": true,
  "timeoutMs": 3000,
  "retryPolicy": {
    "retryable": true,
    "maxRetry": 1
  },
  "idempotencyKey": "7001:SAVE_REQUEST_MISSION",
  "auditLogRequired": true
}
```

Spring은 raw snake_case action field를 공식 계약으로 보지 않는다.

비공식 Agent 내부 Python 객체에서는 snake_case를 사용할 수 있으나, `/internal/api/v1/agent/plan` HTTP 응답 계약은 camelCase다.

### Agent Plan 요청 유형별 actionPlan 기준

| 요청 유형 | taskType | intent | actionPlan | payloadRef |
| --- | --- | --- | --- | --- |
| 물품 전달 | `ROBOT_ACTION` | `DELIVER_OBJECT` | `SAVE_REQUEST_MISSION` → `INVOKE_CONTROL_PC` | `requestRecordPayload`, `robotTaskPayload` |
| 로봇 복귀 | `ROBOT_ACTION` | `RETURN_HOME` | `SAVE_REQUEST_MISSION` → `INVOKE_CONTROL_PC` | `requestRecordPayload`, `robotTaskPayload` |
| 간호사 호출 | `NURSE_CALL` | `CALL_NURSE` | `SAVE_REQUEST_MISSION` → `TRIGGER_NURSE_CALL` | `requestRecordPayload`, `nurseCallPayload` |
| 의료진 전달 | `STAFF_MESSAGE` | `SAVE_STAFF_MESSAGE` | `SAVE_REQUEST_MISSION` → `SAVE_STAFF_MESSAGE` | `requestRecordPayload`, `staffPayload` |

추가 예외:

- `POST /api/v1/tablets/{tabletId}/return-home`은 Agent actionPlan 표를 타지 않는 직접 실행 API다.
- 이 경로는 `SAVE_REQUEST_MISSION` resultRefId를 참조하지 않고, Spring이 request/mission/runtime state를 직접 만든 뒤 `RobotControlDispatchService`로 `RETURN_HOME` SubmitTask를 전송한다.
- `POST /api/v1/tablets/{tabletId}/quick-actions/put-back`도 Agent actionPlan 표를 타지 않는 직접 실행 API다.
- 이 경로는 Spring이 request/chatMessage/mission/runtime state를 직접 만든 뒤 `RobotControlDispatchService`로 `RETURN_OBJECT_TO_ORIGIN` SubmitTask를 전송한다. Control PC에는 `task_type=RETURN_OBJECT_TO_ORIGIN`, `target_item=<itemCode mapping>`, `timeout_sec=120`, `max_retries=0`, `plan_only=false`, `robot_id=<selected robot id>`를 보내고 `delivery_zone`/`plan_mode`는 보내지 않는다.
- Quick put-back은 `QuickPutBackItemSpec`에서 itemCode -> target_item 매핑만 관리하고, `QuickPutBackPolicy`에서 `PUT_BACK {ITEM_CODE}` user text, ack `AI_RESPONSE`, timeout/maxRetry 정책값을 관리한다.
- Quick put-back도 기존 tablet realtime 흐름과 맞춰 `REQUEST_RECEIVED`, USER `CHAT_MESSAGE_CREATED`, session `CHAT_MESSAGE_CREATED`, deterministic `AI_RESPONSE`, `MISSION_CREATED`를 발행한다.
| 긴급 정지 | `SYSTEM_CONTROL` | `EMERGENCY_STOP` | `INVOKE_CONTROL_PC` | `systemControlPayload` |
| 정보 요청 | `INFO_REQUEST` | `INFO_REQUEST` | 빈 배열 | 전체 null |
| 일반 대화 | `SMALL_TALK` | `SMALL_TALK` | 빈 배열 | 전체 null |
| Fallback | `FALLBACK` | `UNKNOWN` | 빈 배열 | 전체 null |
| 정책 차단 | `FALLBACK` | `UNKNOWN` | 빈 배열 | 전체 null |

### 실행성 요청의 Mission 생성 기준

`SAVE_REQUEST_MISSION`은 로봇 액션 전용 action이 아니다.

Spring이 `nurse_calls`, `patient_inquiries`, `robot_action_logs`처럼 `mission_id`를 필요로 하는 하위 도메인 기록을 생성하려면 먼저 Mission이 생성되어야 한다.

따라서 다음 action은 단독 실행하면 안 된다.

| 단독 실행 금지 action | 이유 |
| --- | --- |
| `TRIGGER_NURSE_CALL` | `nurse_calls.mission_id`가 필요함 |
| `SAVE_STAFF_MESSAGE` | `patient_inquiries.mission_id`가 필요함 |
| `INVOKE_CONTROL_PC` | 제어 요청과 로봇 로그가 `missionId` 기준으로 연결됨 |

예외:

- `SYSTEM_CONTROL / EMERGENCY_STOP`은 새 Mission을 만들지 않는다.
- Spring은 현재 active missionId를 조회해 기존 작업을 중단한다.

### missionId 전달 방식

`SAVE_REQUEST_MISSION` 실행 결과의 `resultRefId`는 생성된 `missionId`로 사용한다.

후속 action executor는 Agent payload의 `missionId`를 기대하지 않고, `ActionExecutionContext`에 저장된 `SAVE_REQUEST_MISSION` 성공 결과에서 `missionId`를 조회한다.

| 후속 action | missionId 획득 기준 |
| --- | --- |
| `INVOKE_CONTROL_PC` for `DELIVER_OBJECT` | `SAVE_REQUEST_MISSION.resultRefId` |
| `INVOKE_CONTROL_PC` for `RETURN_HOME` | `SAVE_REQUEST_MISSION.resultRefId` |
| `TRIGGER_NURSE_CALL` | `SAVE_REQUEST_MISSION.resultRefId` |
| `SAVE_STAFF_MESSAGE` | `SAVE_REQUEST_MISSION.resultRefId` |
| `INVOKE_CONTROL_PC` for `EMERGENCY_STOP` | 현재 active mission 조회 |

버튼 기반 `POST /api/v1/tablets/{tabletId}/return-home`은 위 표의 예외다. 이 API는 Agent payload/action result를 사용하지 않고 Spring이 생성한 missionId를 곧바로 dispatch에 전달한다.

### Agent Plan Response 예시: 간호사 호출

```json
{
  "success": true,
  "data": {
    "requestId": 7005,
    "traceId": "req-20260424-005",
    "sessionId": 3001,
    "patientId": 101,
    "agentState": "SUCCESS",
    "taskType": "NURSE_CALL",
    "intent": "CALL_NURSE",
    "intentConfidence": 0.96,
    "urgency": "HIGH",
    "problemDefinition": "환자가 간호사 호출을 요청했다.",
    "replaceActiveRobotMission": false,
    "requiresConfirmation": false,
    "confirmationQuestion": null,
    "responseText": "간호사를 호출할게요.",
    "actionPlan": [
      {
        "actionId": "ACT-001",
        "actionType": "SAVE_REQUEST_MISSION",
        "actionCategory": "SAVE",
        "executionMode": "SYNC",
        "payloadRef": "requestRecordPayload",
        "required": true,
        "timeoutMs": 3000,
        "retryPolicy": {
          "retryable": true,
          "maxRetry": 1
        },
        "idempotencyKey": "7005:SAVE_REQUEST_MISSION",
        "auditLogRequired": true
      },
      {
        "actionId": "ACT-002",
        "actionType": "TRIGGER_NURSE_CALL",
        "actionCategory": "EVENT",
        "executionMode": "SYNC",
        "payloadRef": "nurseCallPayload",
        "required": true,
        "timeoutMs": 3000,
        "retryPolicy": {
          "retryable": true,
          "maxRetry": 1
        },
        "idempotencyKey": "7005:TRIGGER_NURSE_CALL",
        "auditLogRequired": true
      }
    ],
    "payload": {
      "requestRecordPayload": {
        "taskType": "NURSE_CALL",
        "intent": "CALL_NURSE",
        "missionType": "CALL_NURSE",
        "originalUtterance": "간호사 불러줘",
        "normalizedTargetObject": null,
        "urgency": "HIGH",
        "patientId": 101,
        "sessionId": 3001,
        "requestId": 7005,
        "metadata": {
          "bedStationId": 12,
          "roomCode": "501",
          "bedNumber": "A",
          "deviceId": "DEVICE-001"
        }
      },
      "robotTaskPayload": null,
      "staffPayload": null,
      "nurseCallPayload": {
        "taskType": "NURSE_CALL",
        "intent": "CALL_NURSE",
        "callType": "NURSE_CALL",
        "reason": "환자가 간호사 호출을 요청함",
        "urgency": "HIGH",
        "originalUtterance": "간호사 불러줘",
        "patientId": 101,
        "sessionId": 3001,
        "requestId": 7005,
        "metadata": {
          "bedStationId": 12,
          "roomCode": "501",
          "bedNumber": "A",
          "deviceId": "DEVICE-001"
        }
      },
      "systemControlPayload": null
    },
    "loopMeta": {
      "loopCount": 1,
      "usedTools": [],
      "finalReason": "간호사 호출 요청으로 판단하고 실행 계획을 생성함",
      "elapsedMs": 1200
    },
    "error": null
  }
}
```

### Agent Plan Response 예시: 의료진 전달

```json
{
  "success": true,
  "data": {
    "requestId": 7004,
    "traceId": "req-20260424-004",
    "sessionId": 3001,
    "patientId": 101,
    "agentState": "SUCCESS",
    "taskType": "STAFF_MESSAGE",
    "intent": "SAVE_STAFF_MESSAGE",
    "intentConfidence": 0.93,
    "urgency": "HIGH",
    "problemDefinition": "환자가 오른팔 통증을 의료진에게 전달하고자 한다.",
    "replaceActiveRobotMission": false,
    "requiresConfirmation": false,
    "confirmationQuestion": null,
    "responseText": "오른팔이 불편하다는 내용을 의료진에게 전달해둘게요.",
    "actionPlan": [
      {
        "actionId": "ACT-001",
        "actionType": "SAVE_REQUEST_MISSION",
        "actionCategory": "SAVE",
        "executionMode": "SYNC",
        "payloadRef": "requestRecordPayload",
        "required": true,
        "timeoutMs": 3000,
        "retryPolicy": {
          "retryable": true,
          "maxRetry": 1
        },
        "idempotencyKey": "7004:SAVE_REQUEST_MISSION",
        "auditLogRequired": true
      },
      {
        "actionId": "ACT-002",
        "actionType": "SAVE_STAFF_MESSAGE",
        "actionCategory": "SAVE",
        "executionMode": "SYNC",
        "payloadRef": "staffPayload",
        "required": true,
        "timeoutMs": 3000,
        "retryPolicy": {
          "retryable": true,
          "maxRetry": 1
        },
        "idempotencyKey": "7004:SAVE_STAFF_MESSAGE",
        "auditLogRequired": true
      }
    ],
    "payload": {
      "requestRecordPayload": {
        "taskType": "STAFF_MESSAGE",
        "intent": "SAVE_STAFF_MESSAGE",
        "missionType": "SAVE_STAFF_MESSAGE",
        "originalUtterance": "오른팔이 조금 욱신거리니까 불편해",
        "normalizedTargetObject": null,
        "urgency": "HIGH",
        "patientId": 101,
        "sessionId": 3001,
        "requestId": 7004,
        "metadata": {
          "bedStationId": 12,
          "roomCode": "501",
          "bedNumber": "A",
          "deviceId": "DEVICE-001"
        }
      },
      "robotTaskPayload": null,
      "staffPayload": {
        "taskType": "STAFF_MESSAGE",
        "intent": "SAVE_STAFF_MESSAGE",
        "messageType": "SYMPTOM_REPORT",
        "category": "ARM_DISCOMFORT",
        "rawText": "오른팔이 조금 욱신거리니까 불편해",
        "content": "오른쪽 팔이 불편함",
        "bodyPart": "오른쪽 팔",
        "urgency": "HIGH",
        "originalUtterance": "오른팔이 조금 욱신거리니까 불편해",
        "targetRole": "NURSE",
        "patientId": 101,
        "sessionId": 3001,
        "requestId": 7004,
        "metadata": {
          "bedStationId": 12,
          "roomCode": "501",
          "bedNumber": "A",
          "deviceId": "DEVICE-001"
        }
      },
      "nurseCallPayload": null,
      "systemControlPayload": null
    },
    "loopMeta": {
      "loopCount": 1,
      "usedTools": [],
      "finalReason": "의료진 전달 메시지 저장 요청으로 판단하고 실행 계획을 생성함",
      "elapsedMs": 1500
    },
    "error": null
  }
}
```

## `/internal/api/v1/agent-tools/context`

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

## `/internal/api/v1/agent-tools/object-policy`

목적: 후보 물품의 전달 가능 정책 조회

호출 방향: FastAPI Agent -> Spring Boot

정책 결과:

- `ALLOWED`: 로봇 전달 가능
- `BLOCKED`: 정책상 로봇 전달 불가
- `RESTRICTED`: 제한 조건이 있어 추가 확인 또는 안내 필요
- `UNKNOWN`: 판단 불가 또는 미등록

핵심 기준:

- Tool 사용 여부는 Agent가 판단한다.
- Spring Boot는 후보 물품명 기준 정책만 조회한다.
- Agent가 정책 결과를 해석하고 최종 응답/계획을 생성한다.
- `POLICY_BLOCKED`는 intent 값으로 사용하지 않는다. 자세한 enum 기준은 `docs/aiden-docs/06-data-enum.md`를 따른다.
- 정책 차단 시 `agentState`, `missionStatus`, `errorCode`에서 `POLICY_BLOCKED`를 사용한다.
- 정책 차단 시 `intent`는 `DELIVER_OBJECT` 또는 `UNKNOWN`을 유지한다.
- 정책 차단 시 로봇 실행 actionPlan은 생성하지 않는다.

## Current Implementation Notes

현재 코드 기준 구현 상태:

- 구현됨: 환자 홈 조회, 음성 등록 완료, 환자 요청 생성 기본 저장, 간호사 호출 생성, 세션 메시지 조회, 미션 상태 조회, 미션 취소, 의료진 호출/문의 API, Agent Tool API
- 구현됨: `AgentPlanClient`, `AgentHealthClient`
- 구현됨: 요청 상태 조회 `GET /api/v1/requests/{requestId}`
- 구현됨: 미션 취소 `POST /api/v1/missions/{missionId}/cancel`
- 구현됨: 로봇 긴급 정지 `POST /api/v1/tablets/{tabletId}/emergency-stop`
- 구현됨: 로봇 Return Home `POST /api/v1/tablets/{tabletId}/return-home`
- 구현됨: Quick put-back `POST /api/v1/tablets/{tabletId}/quick-actions/put-back`
- 구현됨: WebSocket STOMP broker config, 내부 envelope 유지 + 외부 flat payload 발행, tablet/mission publisher, staff topic 발행 메서드
- 구현됨: `MISSION_CANCELED` enum, payload, mission/tablet publisher 메서드, `WebSocketRealtimePublisher` adapter, `MissionCancelFacade` 도메인 flow 연결
- 미구현: Control PC gRPC dependency/client/stream 수신
- 부분 구현: 환자 요청 생성 API는 request와 user chat message 저장 후 Agent Plan 호출과 actionPlan 실행까지 연결되어 있다. 이번 범위 기준 `REQUEST_RECEIVED`, `AI_RESPONSE`, `CHAT_MESSAGE_CREATED`, `MISSION_CREATED`, `ERROR` tablet WebSocket event와 request fallback 조회 API가 연결되었다. mission progress 계열 realtime은 여전히 후속 작업이다.

### 2026-05-08 기준 현재 구현 상태

이 섹션은 위 API/이벤트 목표 계약을 대체하지 않는다. MVP에서 개발해야 할 API 목록은 유지하되, 현재 코드와 연결된 범위를 별도로 표시한다.

| 항목 | 목표 계약 | 현재 구현 상태 | 남은 작업 |
| --- | --- | --- | --- |
| `GET /api/v1/requests/{requestId}` | WebSocket 실패/재접속 fallback용 P1 조회 API | 구현됨. tablet token 인증 필요, `mission`/`latestMessage` nullable 응답 지원 | request ownership 검증 후속 작업 |
| `POST /api/v1/tablets/{tabletId}/emergency-stop` | active mission 긴급정지 | 구현됨. 새 Mission을 만들지 않고 active mission을 조회해 `ControlPcClient.emergencyStop(...)` 호출 | `SAFETY_STOP` WebSocket 발행 연결, 실 gRPC adapter 연결 |
| `POST /api/v1/tablets/{tabletId}/return-home` | 버튼 기반 로봇 복귀 | 구현됨. Agent/actionPlan 없이 request/mission을 직접 생성하고 `RobotControlDispatchService`로 `RETURN_HOME` SubmitTask 전송 | `MISSION_CREATED` 발행 후 기존 mission progress/completed/failed fan-out 재사용 |
| `POST /api/v1/tablets/{tabletId}/quick-actions/put-back` | Quick button item put-back | 구현됨. Agent/actionPlan 없이 request/chatMessage/mission을 직접 생성하고 `RETURN_OBJECT_TO_ORIGIN` SubmitTask 전송 | itemCode 8개 지원, `robot_id`가 selected robot id 역할, `delivery_zone`/`plan_mode` 미전송, `REQUEST_RECEIVED`/`CHAT_MESSAGE_CREATED`/`AI_RESPONSE`/`MISSION_CREATED` 발행 |
| `POST /api/v1/missions/{missionId}/cancel` | 사용자/운영자 취소 | 구현됨. `MissionCancelFacade`가 runtime store 갱신 후 `RealtimePublisher`를 통해 `MISSION_CANCELED` 발행 | mission 상세 채널 권한 검증은 후속 |
| WebSocket STOMP config | `/ws`, `/topic`, `/app` | 구현됨. `/ws` handshake는 permitAll, STOMP CONNECT는 `JwtChannelInterceptor`, tablet topic SUBSCRIBE는 `TabletSubscriptionChannelInterceptor`로 검증 | mission 상세 채널 SUBSCRIBE 권한 검증은 후속 |
| 공통 WebSocket publisher | 내부 envelope 유지 + 외부 flat payload 발행 | `common.websocket.publisher.WebSocketEventPublisher`, `WebSocketPayloadFlattener` 구현됨 | 도메인 흐름별 호출 연결 확대 |
| Tablet/Mission publisher | tablet/mission topic 전용 발행 | `TabletWebSocketPublisher`, `MissionWebSocketPublisher` 구현됨. `MISSION_CANCELED` 발행 지원 | request/mission/controlpc 이벤트 흐름에 추가 연결 |
| Realtime publisher adapter | 도메인 이벤트 -> WebSocket publisher 연결 | `WebSocketRealtimePublisher implements RealtimePublisher` 구현됨 | nurse-call/inquiry 등 다른 도메인 이벤트 연결 확대 |
| Staff publisher | nurse-call/inquiry staff topic 발행 | staff 전용 publisher 클래스는 없지만 `WebSocketEventPublisher`가 `publishToStaffNurseCalls(...)`, `publishToStaffInquiries(...)` 지원 | 전용 publisher 추가 여부 결정, 도메인 흐름 연결 |
| Control PC gRPC | proto/stub/real gRPC client | 미구현. 현재는 `FakeControlPcClient` + 내부 DTO 기반 | proto/stub 생성, real adapter 구현, stream 수신 루프 |

### 2026-05-08 WebSocket / Runtime Current Status

현재 구현 완료:

- `TabletRequestFacade`는 `REQUEST_RECEIVED`, `CHAT_MESSAGE_CREATED`, `AI_RESPONSE`, `CONFIRMATION_REQUIRED`, `MISSION_CREATED`를 tablet 공통 채널로 발행한다.
- `NurseCallFacade` / `StaffNurseCallFacade`는 `NURSE_CALL_CREATED`, `NURSE_CALL_STATUS_CHANGED`를 tablet 공통 채널로 발행한다.
- `StaffMessageActionExecutor`는 `INQUIRY_SAVED`를 tablet 공통 채널로 발행한다.
- `/topic/tablets/{tabletId}` SUBSCRIBE는 인증 tabletId와 destination tabletId를 비교해 검증한다.
- `/topic/missions/{missionId}` SUBSCRIBE는 미션을 조회하여 연관된 session의 tabletId가 인증된 tabletId와 일치하는지 검증한다. session의 활성/종료 상태와 무관하게 권한을 검증한다.
- `/topic/staff/**` SUBSCRIBE는 STAFF token을 검증하며, 허용된 토픽(`/topic/staff/nurse-calls`, `/topic/staff/inquiries`) 이외의 모든 staff 하위 토픽을 차단한다.
- STOMP ERROR 프레임 예외 발생 시 `type`, `code`, `message`를 포함한 표준 JSON(`WebSocketErrorResponse`)으로 변환되어 반환된다.
- `tablet_runtime`, `mission_state`, `nurse_call_state`는 관련 도메인 흐름에서 `RuntimeStateStore` 계층으로 갱신한다.
- Redis 갱신 실패는 DB 상태 변경과 핵심 흐름을 깨지 않도록 warn 로그 후 무시한다.
- `CHAT_MESSAGE_CREATED` 외부 payload는 `speaker`, `text`를 사용한다.
- `MISSION_CREATED` 외부 payload는 `taskType`을 포함한다.

남은 후속 작업:

- Control PC stream 연계
- staff topic 실제 도메인 발행 연결 확대
- `SAFETY_STOP` WebSocket 발행 연결
- 실 gRPC adapter 연결

## Realtime Publisher Boundary

현재 실제 STOMP 발행 구현은 `common.websocket.publisher.*`에 있다.

```text
common.websocket.publisher.WebSocketEventPublisher
-> TabletWebSocketPublisher / MissionWebSocketPublisher
-> SimpMessagingTemplate
```

`realtime.publisher.RealtimePublisher`는 도메인/facade/service가 WebSocket 구현을 직접 모르고 실시간 이벤트를 발행하기 위한 추상 인터페이스다.

현재 구현체는 다음이다.

```text
realtime.publisher.WebSocketRealtimePublisher
```

실제 연결 구조:

```text
domain / facade / service
-> RealtimePublisher
-> WebSocketRealtimePublisher
-> TabletWebSocketPublisher / MissionWebSocketPublisher
-> WebSocketEventPublisher
-> SimpMessagingTemplate
```

`WebSocketRealtimePublisher`는 도메인 이벤트를 WebSocket event type/payload DTO로 변환하고, 직접 STOMP 발행 로직을 만들지 않고 기존 `common.websocket.publisher.*`에 위임한다.

주의:

- common.websocket.publisher.* 기반 실제 WebSocket 발행 유틸은 구현되어 있다.
- 도메인 계층은 WebSocket topic 문자열을 직접 만들지 않는다.
- `WebSocketRealtimePublisher`는 `SimpMessagingTemplate`을 직접 주입하지 않는다.
- `MissionCancelFacade`의 `MISSION_CANCELED` 이벤트 발행은 `RealtimePublisher` 구현체를 통해 실제 WebSocket publisher로 연결되어 있다.

## WebSocket Event Implementation Status

| 이벤트 | 대상 채널 | enum | publisher | domain flow 연결 | 비고 |
| --- | --- | --- | --- | --- | --- |
| `REQUEST_RECEIVED` | `/topic/tablets/{tabletId}` | O | O | O | `TabletRequestFacade -> RealtimePublisher -> WebSocketRealtimePublisher` 경유 |
| `AI_RESPONSE` | `/topic/tablets/{tabletId}` | O | O | O | Agent 응답 생성 직후 tablet topic 발행. quick put-back은 Agent 없이 deterministic ack를 발행 |
| `CHAT_MESSAGE_CREATED` | `/topic/tablets/{tabletId}`, `/topic/tablets/{tabletId}/sessions/{sessionId}` | O | O | O | USER/AI chat message 저장 후 발행. quick put-back은 USER `PUT_BACK {ITEM_CODE}` 저장 후 발행 |
| `CONFIRMATION_REQUIRED` | `/topic/tablets/{tabletId}`, `/topic/tablets/{tabletId}/sessions/{sessionId}` | O | O | O | Agent 재질문/확인 필요 시 발행 |
| `MISSION_CREATED` | `/topic/tablets/{tabletId}` | O | O | O | request mission 저장 이후 발행 |
| `MISSION_PROGRESS` | `/topic/tablets/{tabletId}`, `/topic/missions/{missionId}` | O | O | 미연결 | Control PC stream 수신 루프 후 연결 |
| `MISSION_COMPLETED` | `/topic/tablets/{tabletId}`, `/topic/missions/{missionId}` | O | O | 미연결 | Control PC terminal event 후 연결 |
| `MISSION_FAILED` | `/topic/tablets/{tabletId}`, `/topic/missions/{missionId}` | O | O | 미연결 | 실패/하드웨어 오류 mapping 필요 |
| `MISSION_CANCELED` | `/topic/tablets/{tabletId}`, `/topic/missions/{missionId}` | O | O | O | `MissionCancelFacade -> RealtimePublisher -> WebSocketRealtimePublisher` 경유 |
| `SAFETY_STOP` | `/topic/missions/{missionId}` | O | O | 미연결 | Emergency Stop 발생 이벤트. active mission 중단 원인이 될 수 있음 |
| `NURSE_CALL_CREATED` | `/topic/tablets/{tabletId}`, `/topic/staff/nurse-calls` | O | O | O | `NurseCallFacade -> RealtimePublisher -> WebSocketRealtimePublisher` 경유. 의료진 채널에는 병상 정보 포함. |
| `NURSE_CALL_STATUS_CHANGED` | `/topic/tablets/{tabletId}`, `/topic/staff/nurse-calls` | O | O | O | `StaffNurseCallFacade -> RealtimePublisher -> WebSocketRealtimePublisher` 경유. 의료진 채널에는 처리자 정보 포함. |
| `INQUIRY_SAVED` | `/topic/tablets/{tabletId}` | O | O | O | `StaffMessageActionExecutor -> RealtimePublisher -> WebSocketRealtimePublisher` 경유 |
| `INQUIRY_CREATED` | `/topic/staff/inquiries` | O | O | O | 의료진 신규 문의 알림 |
| `INQUIRY_STATUS_CHANGED` | `/topic/staff/inquiries` | O | O | O | 의료진 문의 상태 변경 |
| `ERROR` | `/topic/tablets/{tabletId}` | O | O | O | Agent 호출 실패 시 request fail 처리와 함께 발행 |

`MISSION_CANCELED`과 `SAFETY_STOP`은 의미를 분리한다.

- `MISSION_CANCELED`: DB Mission 상태가 `CANCELED`로 전이되었음을 알리는 상태 이벤트다.
- `SAFETY_STOP`: Control PC/Robot 긴급정지/안전정지 상황 이벤트 자체다. Emergency Stop 발생 시 발행되며 active mission을 중단시키는 원인이 될 수 있다.

Emergency Stop 현재 기준:

- 새 Mission을 생성하지 않는다.
- 기존 active Mission을 대상으로 한다.
- 현재 구현은 `mission_status=CANCELED`, `fail_reason=EMERGENCY_STOP_REQUESTED`, `taskStatus=SAFETY_STOP`, `errorCode=ESTOP_TRIGGERED`를 사용한다.
- 미션 상태 취소 알림은 `MISSION_CANCELED`, 안전정지 상황 알림은 `SAFETY_STOP`을 사용한다.

## WebSocket Channels

### External WebSocket Contract Rule

Frontend가 직접 subscribe 하고 처리하는 WebSocket 계약은 `docs/aiden-docs/19-frontend-external-contract.md`의 공개 enum / WebSocket `type` 기준을 따른다.

규칙:

- topic 구조는 이 문서 기준을 따른다.
- 외부 WebSocket 응답은 `type` 최상위 필드 기반 flat payload를 사용한다.
- payload 내부 status 값은 FE 공개 enum으로 내려준다.
- 내부 DB status, Redis runtime status, Control PC taskStatus는 `ExternalContractMapper`를 거쳐 공개 값으로 변환한다.
- FE가 같은 의미로 처리해야 하는 값은 REST fallback API와 WebSocket에서 동일한 공개 enum을 사용한다.

### External Flat Payload Example

```json
{
  "type": "MISSION_PROGRESS",
  "tabletId": "TAB-001",
  "requestId": 7,
  "sessionId": 1,
  "missionId": 101,
  "missionStatus": "IN_PROGRESS",
  "taskStatus": "SEARCHING_OBJECT",
  "message": "필요한 물건을 찾고 있어요."
}
```

규칙:

- 외부 WebSocket 응답은 `type` 최상위 필드 기반 flat payload를 사용한다.
- `type` 값은 FE 공개 계약 기준 이름을 사용한다.
- status 값도 FE 공개 enum을 사용한다.
- 외부 응답에는 `eventType`, `payload`, `data`, `eventId`, `occurredAt`을 포함하지 않는다.
- 내부 구현용 상세 값이 필요하면 별도 field를 추가하지, 공개 status 의미를 깨지 않는다.

| 채널 | 수신 대상 | 목적 | Priority |
| --- | --- | --- | --- |
| `/topic/tablets/{tabletId}` | 환자 태블릿 | 채팅, 요청, 미션, 호출 상태 실시간 전달 | P0 |
| `/topic/missions/{missionId}` | 환자 태블릿 / 작업 화면 | 특정 미션 진행 상태 전달 | P0 |
| `/topic/staff/nurse-calls` | 의료진 화면 | 간호사 호출 생성/상태 변경 전달 | P0 |
| `/topic/staff/inquiries` | 의료진 화면 | 환자 문의 생성/상태 변경 전달 | P1 |

### Tablet Events

External payload 기준:

| Event Type | 공개 payload 핵심 필드 |
| --- | --- |
| `REQUEST_RECEIVED` | `tabletId`, `requestId`, `sessionId`, `requestStatus=PENDING`, `message` |
| `REQUEST_PROCESSING` | `tabletId`, `requestId`, `sessionId`, `requestStatus=PROCESSING`, `message` |
| `AI_RESPONSE` | `tabletId`, `requestId`, `sessionId`, `message` |
| `CHAT_MESSAGE_CREATED` | `tabletId`, `sessionId`, `chatMessageId`, `speaker`, `text` |
| `MISSION_CREATED` | `tabletId`, `requestId`, `sessionId`, `missionId`, `taskType`, `intent`, `missionStatus=PENDING` |
| `MISSION_PROGRESS` | `tabletId`, `requestId`, `sessionId`, `missionId`, `missionStatus=IN_PROGRESS`, `taskStatus`, `message` |
| `MISSION_COMPLETED` | `tabletId`, `requestId`, `sessionId`, `missionId`, `missionStatus=COMPLETED`, `message` |
| `MISSION_FAILED` | `tabletId`, `requestId`, `sessionId`, `missionId`, `missionStatus=FAILED`, `taskStatus`, `failCode`, `failMessage`, `retryable` |
| `MISSION_CANCELED` | `tabletId`, `requestId`, `sessionId`, `missionId`, `missionStatus=CANCELED`, `message` |
| `SAFETY_STOP` | `tabletId`, `robotId`, `missionId`, `missionStatus=CANCELED`, `taskStatus=SAFETY_STOP`, `message` |
| `NURSE_CALL_CREATED` | `tabletId`, `nurseCallId`, `requestId`, `sessionId`, `missionId`, `patientId`, `nurseCallStatus=PENDING`, `priority`, `createdAt`, `cancelEnabled`, `message` |
| `NURSE_CALL_STATUS_CHANGED` | `tabletId`, `nurseCallId`, `requestId`, `sessionId`, `missionId`, `patientId`, `nurseCallStatus`, `priority`, `createdAt`, `resolvedAt`, `cancelEnabled`, `message` |
| `ROBOT_STATUS_CHANGED` | `tabletId`, `robotId`, `robotStatus`, `robotAvailable` |
| `ERROR` | `tabletId`, `code`, `message` |

Channel: `/topic/tablets/{tabletId}`

| Event Type | 발생 시점 | 주요 payload |
| --- | --- | --- |
| `REQUEST_RECEIVED` | 환자 요청 접수 완료 | `requestId`, `sessionId`, `requestStatus` |
| `AI_RESPONSE` | Agent 응답 생성 완료 | `requestId`, `sessionId`, `message` |
| `CHAT_MESSAGE_CREATED` | 채팅 메시지 저장/갱신 | `sessionId`, `chatMessageId`, `speaker`, `text` |
| `MISSION_CREATED` | 미션 생성 완료 | `missionId`, `requestId`, `sessionId`, `taskType`, `intent`, `missionStatus` |
| `MISSION_PROGRESS` | 미션 진행 상태 변경 | `missionId`, `currentStep`, `progressPercent`, `statusMessage` |
| `MISSION_COMPLETED` | 미션 완료 | `missionId`, `missionStatus`, `statusMessage` |
| `MISSION_FAILED` | 미션 실패 | `missionId`, `errorCode`, `failReason`, `statusMessage` |
| `MISSION_CANCELED` | 미션 취소 | `missionId`, `requestId`, `sessionId`, `tabletId`, `missionStatus`, `cancelReason`, `message` |
| `SAFETY_STOP` | 긴급 정지 발생 | `robotId`, `missionId`, `statusMessage` |
| `NURSE_CALL_CREATED` | 간호사 호출 생성 | `nurseCallId`, `missionId`, `requestId`, `sessionId`, `patientId`, `nurseCallStatus`, `priority`, `createdAt`, `cancelEnabled`, `message` |
| `NURSE_CALL_STATUS_CHANGED` | 호출 상태 변경 | `nurseCallId`, `missionId`, `requestId`, `sessionId`, `patientId`, `nurseCallStatus`, `priority`, `createdAt`, `resolvedAt`, `cancelEnabled`, `message` |
| `INQUIRY_SAVED` | 의료진 문의 저장 완료 | `patientInquiryId`, `inquiryStatus`, `message` |
| `ERROR` | 요청 처리 중 오류 발생 | `code`, `message` |

Return Home은 전용 FE event type을 만들지 않고 위 mission event를 그대로 사용한다. 생성 시점에는 `intent=RETURN_HOME`으로 구분하고, Control PC 진행 이벤트는 기존 `MISSION_PROGRESS`/`MISSION_COMPLETED`/`MISSION_FAILED` 경로를 재사용한다.

### Mission Events

External payload 기준:

| Event Type | 공개 payload 핵심 필드 |
| --- | --- |
| `MISSION_PROGRESS` | `missionId`, `missionStatus=IN_PROGRESS`, `taskStatus`, `currentStep`, `progressPercent`, `message` |
| `MISSION_COMPLETED` | `missionId`, `missionStatus=COMPLETED`, `taskStatus=COMPLETED`, `message` |
| `MISSION_FAILED` | `missionId`, `missionStatus=FAILED`, `taskStatus`, `failCode`, `failMessage`, `retryable` |
| `MISSION_CANCELED` | `missionId`, `missionStatus=CANCELED`, `message` |
| `SAFETY_STOP` | `missionId`, `robotId`, `missionStatus=CANCELED`, `taskStatus=SAFETY_STOP`, `message` |

Channel: `/topic/missions/{missionId}`

| Event Type | 발생 시점 | 주요 payload |
| --- | --- | --- |
| `MISSION_PROGRESS` | Control PC 상태 이벤트 수신 | `missionId`, `taskStatus`, `currentStep`, `progressPercent`, `statusMessage` |
| `MISSION_COMPLETED` | Control PC 작업 완료 | `missionId`, `taskStatus`, `result`, `statusMessage` |
| `MISSION_FAILED` | Control PC 작업 실패 | `missionId`, `taskStatus`, `errorCode`, `failReason` |
| `MISSION_CANCELED` | 미션 취소 | `missionId`, `requestId`, `sessionId`, `tabletId`, `missionStatus`, `cancelReason`, `message` |
| `SAFETY_STOP` | 긴급 정지 발생 | `missionId`, `robotId`, `statusMessage` |

### Staff Nurse Call Events

External payload 기준:

| Event Type | 공개 payload 핵심 필드 |
| --- | --- |
| `NURSE_CALL_CREATED` | `nurseCallId`, `patientId`, `bedStationId`, `priority`, `nurseCallStatus=PENDING` |
| `NURSE_CALL_STATUS_CHANGED` | `nurseCallId`, `nurseCallStatus`, `resolvedBy`, `resolvedAt` |

Channel: `/topic/staff/nurse-calls`

| Event Type | 발생 시점 | 주요 payload |
| --- | --- | --- |
| `NURSE_CALL_CREATED` | 간호사 호출 생성 | `nurseCallId`, `patientId`, `bedStationId`, `roomCode`, `bedNumber`, `priority`, `createdAt` |
| `NURSE_CALL_STATUS_CHANGED` | 호출 상태 변경 | `nurseCallId`, `nurseCallStatus`, `resolvedBy`, `resolvedAt` |

### Staff Inquiry Events

External payload 기준:

| Event Type | 공개 payload 핵심 필드 |
| --- | --- |
| `INQUIRY_CREATED` | `patientInquiryId`, `patientId`, `bedStationId`, `content`, `category`, `inquiryStatus=PENDING` |
| `INQUIRY_STATUS_CHANGED` | `patientInquiryId`, `inquiryStatus`, `resolvedBy`, `resolvedAt` |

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

gRPC 세부 책임과 resilience 기준은 `docs/aiden-docs/16-controlpc-grpc-contract.md`를 따른다.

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
- `POST /api/v1/missions/{missionId}/cancel`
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
- WebSocket topic 문자열을 Facade/Service에 직접 작성하지 않는다.
- `WebSocketRealtimePublisher`에서 `SimpMessagingTemplate`을 직접 사용하지 않는다.
- `MISSION_CANCELED`와 `SAFETY_STOP`을 같은 이벤트로 처리하지 않는다.
- `TRIGGER_NURSE_CALL`을 Agent actionPlan에서 단독 실행하지 않는다.
- `SAVE_STAFF_MESSAGE`를 Agent actionPlan에서 단독 실행하지 않는다.
- Agent actionPlan 안에서는 `ROBOT_ACTION / RETURN_HOME`을 `SAVE_REQUEST_MISSION` 없이 `INVOKE_CONTROL_PC` 단독으로 실행하지 않는다.
- 단, 버튼 기반 `POST /api/v1/tablets/{tabletId}/return-home`은 Agent/actionPlan 범위 밖의 직접 실행 API로서 예외다.
- Agent HTTP 응답에서 raw snake_case action field를 공식 계약으로 사용하지 않는다.
