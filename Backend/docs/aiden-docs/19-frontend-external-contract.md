# Frontend External Contract

## Purpose

이 문서는 Flutter/Frontend가 직접 소비하는 외부 공개 enum, WebSocket `type`, payload 의미를 정리한다.

Backend 내부 상태머신, DB enum, Redis runtime 상태는 `docs/aiden-docs/06-data-enum.md`를 기준으로 유지한다.
Frontend에 응답하거나 WebSocket 이벤트를 발행할 때만 이 문서의 외부 계약으로 변환한다.

## Read When

- Flutter/Frontend DTO, enum, 상태 매핑 로직을 작성할 때
- REST response, WebSocket payload에 노출할 값을 설계하거나 수정할 때
- 내부 status/event를 외부 공개 계약으로 변환하는 mapper를 작성할 때
- 내부 enum 변경이 FE 계약에 영향을 주는지 검토할 때

## Core Rule

FE enum 문서는 외부 공개 계약으로 관리한다.

내부 상태와 외부 공개 상태는 일치시킬 필요가 없다.

Backend DB/Redis/도메인 상태는 Backend 비즈니스 로직과 실행 제어에 필요한 수준으로 세분화하거나 통합해서 관리한다.
Agent 상태 역시 Agent 처리 흐름에 맞춰 별도로 유지할 수 있다.
FE에는 화면 표시와 사용자 인터랙션에 필요한 외부 공개 enum만 제공한다.

Backend 내부 enum은 DB, Redis, 도메인 상태머신 기준으로 유지한다.
프론트에 응답하거나 WebSocket 이벤트를 발행할 때는 내부 enum을 그대로 노출하지 않고,
`ExternalContractMapper`를 통해 FE 공개 enum으로 변환해 내려준다.

이를 위해 Internal Status -> External Status/Event 매핑표를 문서화한다.
내부 상태가 추가/변경되더라도 FE 계약은 가능하면 유지하고,
필요한 경우 mapper만 수정한다.

FE 공개 enum은 REST 응답과 WebSocket payload에서 동일한 의미로 사용한다.
단, 외부 WebSocket 응답은 `type` 최상위 필드 기반 flat payload를 사용하며,
`type` 값은 FE가 직접 구독/분기하는 공개 계약이므로 처음부터 외부 계약 기준 이름으로 정의한다.

내부 WebSocket 구조는 `WebSocketEvent(eventId, eventType, occurredAt, payload)` envelope를 유지한다.
하지만 실제 FE로 발행되는 최종 WebSocket JSON은 flat payload다.
외부 응답에는 `eventType`, `payload`, `data`, `eventId`, `occurredAt`을 포함하지 않는다.

## Scope

외부 계약으로 관리하는 값:

- REST response DTO에 포함되는 공개 status
- WebSocket payload에 포함되는 공개 status
- WebSocket `type`
- FE가 화면 전환, 문구 분기, animation state 분기에 직접 사용하는 값

외부 계약으로 관리하지 않는 값:

- DB enum 원본
- Redis runtime 상태 원본
- 도메인 service/facade/entity 내부 분기용 상태
- Control PC 내부 상태를 그대로 반영한 세밀한 중간 단계

## Contract Layers

| 구분 | 역할 | 기준 문서 |
| --- | --- | --- |
| 내부 enum | 백엔드 상태머신, DB, Redis, 도메인 로직 기준 | `docs/aiden-docs/06-data-enum.md` |
| 외부 공개 enum | REST/WebSocket 응답에서 FE가 소비하는 값 | 이 문서 |
| API/WS 계약 | 어떤 API/Topic에서 어떤 외부 enum을 내려주는지 | `docs/aiden-docs/08-api-design.md` |

## Mapping Rule

구조 원칙:

```text
Domain Status
-> Application / Facade
-> ExternalContractMapper
-> Response DTO / WebSocket Payload
```

규칙:

- 내부 enum을 Entity, Repository, Redis key/value, runtime store에서 외부 enum으로 치환하지 않는다.
- 외부 enum은 Response DTO, WebSocket payload DTO, mapper 계층에서만 사용한다.
- 내부 상태가 여러 개여도 FE 계약에서는 하나의 공개 상태로 수렴할 수 있다.
- 내부 단계가 늘어나더라도 공개 계약 의미가 같으면 기존 외부 enum을 유지한다.
- 내부 상태명과 외부 공개 상태명을 맞추기 위해 Backend 상태머신을 변경하지 않는다.
- Agent 처리 상태는 Agent 흐름 기준으로 별도 유지할 수 있으며, FE에는 필요한 공개 상태만 매핑한다.

## WebSocket Payload Rule

- 내부 WebSocket 구조는 `WebSocketEvent(eventId, eventType, occurredAt, payload)` envelope를 유지한다.
- 외부 WebSocket 응답은 `type` 최상위 필드 기반 flat payload를 사용한다.
- `type` 값은 내부 `WebSocketEventType.name()` 기준으로 관리한다.
- 외부 응답에는 `eventType`, `payload`, `data`, `eventId`, `occurredAt`을 포함하지 않는다.
- 내부 도메인 이벤트 이름이나 구현 클래스 이름은 외부 `type` 값과 달라도 된다.

예시:

```json
{
  "type": "MISSION_CANCELED",
  "missionId": 5001,
  "missionStatus": "CANCELED",
  "message": "작업이 취소되었습니다."
}
```

### Current Tablet Channel Payloads

현재 구현된 `/topic/tablets/{tabletId}` 주요 flat payload 기준:

| Event Type | 주요 필드 |
| --- | --- |
| `REQUEST_RECEIVED` | `type`, `requestId`, `sessionId`, `requestStatus` |
| `CHAT_MESSAGE_CREATED` | `type`, `sessionId`, `chatMessageId`, `speaker`, `text` |
| `AI_RESPONSE` | `type`, `requestId`, `sessionId`, `message` |
| `CONFIRMATION_REQUIRED` | `type`, `sessionId`, `requestId`, `chatMessageId`, `message`, `intent`, `confirmationRequired=true` |
| `MISSION_CREATED` | `type`, `missionId`, `requestId`, `sessionId`, `taskType`, `intent`, `missionStatus` |
| `MISSION_CANCELED` | `type`, `missionId`, `requestId`, `sessionId`, `tabletId`, `missionStatus`, `cancelReason`, `message` |
| `NURSE_CALL_CREATED` | `type`, `nurseCallId`, `missionId`, `requestId`, `sessionId`, `patientId`, `nurseCallStatus`, `priority`, `createdAt`, `cancelEnabled`, `message` |
| `NURSE_CALL_STATUS_CHANGED` | `type`, `nurseCallId`, `missionId`, `requestId`, `sessionId`, `patientId`, `nurseCallStatus`, `priority`, `createdAt`, `resolvedAt`, `cancelEnabled`, `message` |

### Medical Staff Channel Payloads

의료진 공통 채널(`/topic/staff/nurse-calls`) 주요 flat payload 기준:

| Event Type | 주요 필드 | 비고 |
| --- | --- | --- |
| `NURSE_CALL_CREATED` | `type`, `nurseCallId`, `patientId`, `bedStationId`, `roomCode`, `priority` | 의료진 전체에 새 호출 알림 |
| `NURSE_CALL_STATUS_CHANGED` | `type`, `nurseCallId`, `nurseCallStatus`, `resolvedBy`, `resolvedAt` | 호출 처리 상태(진행/완료/취소) 전파 |

### Session Channel Payloads

새로 추가된 세션 채널(`/topic/tablets/{tabletId}/sessions/{sessionId}`) 주요 flat payload 기준:

| Event Type | 주요 필드 | 비고 |
| --- | --- | --- |
| `CHAT_MESSAGE_CREATED` | `type`, `sessionId`, `chatMessageId`, `speaker`, `text`, `intent`, `missionId`, `createdAt` | 특정 세션에 대한 채팅 메시지 append용 |
| `CONFIRMATION_REQUIRED` | `type`, `sessionId`, `message` (객체), `intent`, `missionStatus`, `requiresConfirmation`, `createdAt` | 대화 중 재질문/확인 필요 시 발행 |

현재 구현된 의미 분리:

- `CHAT_MESSAGE_CREATED`: 채팅 목록 append용. USER/AI 메시지를 `speaker`, `text`로 전달한다.
- `AI_RESPONSE`: Agent 응답 생성 완료 상태 이벤트. 메시지 본문은 `message`로 전달한다. Agent를 거치지 않는 quick put-back은 deterministic ack를 같은 event type으로 발행한다.
- `CONFIRMATION_REQUIRED`: 재질문 필요 상태. `missionStatus=WAITING_CONFIRMATION`은 사용하지 않는다.
- `NURSE_CALL_STATUS_CHANGED`: terminal 상태(`RESOLVED`, `CANCELED`)에서는 Backend runtime에서 활성 간호사 호출을 해제한다.

## Initial Mapping Examples

아래 표는 외부 계약 설계 방향을 설명하기 위한 예시다.
최종 고정값은 API/WebSocket 구현과 함께 검증한다.

### Request Status Mapping Example

| Internal | External FE |
| --- | --- |
| `RECEIVED` | `PENDING` |
| `AI_PROCESSING` | `PROCESSING` |
| `PARSED` | `PROCESSING` |
| `ACTION_PLANNED` | `PROCESSING` |
| `COMPLETED` | `COMPLETED` |
| `FAILED` | `FAILED` |
| `FALLBACK` | `FAILED` |
| `POLICY_BLOCKED` | `BLOCKED` |

### Mission Status Mapping Example

| Internal | External FE |
| --- | --- |
| `RECEIVED` | `PENDING` |
| `AI_PROCESSING` | `PENDING` |
| `READY` | `PENDING` |
| `IN_PROGRESS` | `IN_PROGRESS` |
| `COMPLETED` | `COMPLETED` |
| `FAILED` | `FAILED` |
| `CANCELED` | `CANCELED` |
| `FALLBACK` | `FAILED` |
| `POLICY_BLOCKED` | `BLOCKED` |

### Robot Runtime Mapping Example

| Internal | External FE |
| --- | --- |
| `IDLE` | `AVAILABLE` |
| `EXECUTING` | `BUSY` |
| `RETURNING_HOME` | `BUSY` |
| `STOPPED` | `EMERGENCY_STOPPED` |
| `ERROR` | `ERROR` |
| `OFFLINE` | `OFFLINE` |
| `UNKNOWN` | `UNKNOWN` |

## FE Public Enum Draft

아래 값은 FE가 REST/WebSocket에서 직접 소비하는 공개 계약 초안이다.
내부 enum 원본과 1:1 대응하지 않을 수 있다.

### WebSocket EventType

| EventType | 의미 | 주 사용 화면/분기 |
| --- | --- | --- |
| `REQUEST_RECEIVED` | 요청이 접수됨 | 요청 접수 안내 |
| `REQUEST_PROCESSING` | 요청 분석/처리 중 | thinking 상태 |
| `AI_RESPONSE` | Agent 응답 생성 완료 | 즉시 응답 UI 표시 |
| `CHAT_MESSAGE_CREATED` | 저장된 채팅 메시지 생성/갱신 | 대화 내역 동기화 |
| `MISSION_CREATED` | 미션 생성 완료 | 미션 준비 상태 |
| `MISSION_PROGRESS` | 미션 진행 중 | 로봇 진행 상태 |
| `MISSION_COMPLETED` | 미션 완료 | 완료 화면 |
| `MISSION_FAILED` | 미션 실패 | 실패 화면 |
| `MISSION_CANCELED` | 미션 취소 | 취소 화면 |
| `NURSE_CALL_CREATED` | 간호사 호출 생성 | 호출 접수 안내 |
| `NURSE_CALL_STATUS_CHANGED` | 간호사 호출 상태 변경 | 호출 진행/종료 |
| `ROBOT_STATUS_CHANGED` | 로봇 가용 상태 변화 | 홈 상태 갱신 |
| `ROBOT_EMERGENCY_STOPPED` | 긴급 정지 발생 | alert 상태 |
| `INQUIRY_SAVED` | 환자 문의 접수 완료 | 접수 안내 |
| `INQUIRY_CREATED` | 의료진 문의 생성 | staff 화면 갱신 |
| `INQUIRY_STATUS_CHANGED` | 의료진 문의 상태 변경 | staff 화면 갱신 |

버튼 기반 Return Home은 별도 FE event type을 추가하지 않는다. `MISSION_CREATED`에서 `intent=RETURN_HOME`으로 생성 사실을 구분하고, 이후 진행/완료/실패는 기존 `MISSION_PROGRESS`/`MISSION_COMPLETED`/`MISSION_FAILED` payload 계약을 그대로 사용한다.
| `ERROR` | 처리 중 오류 알림 | 오류 표시 |

추가 규칙:

- `AI_RESPONSE`는 Agent가 생성한 즉시 응답을 보여주기 위한 이벤트다.
- `CHAT_MESSAGE_CREATED`는 저장된 USER/AI 메시지 동기화 이벤트다.
- FE가 `AI_RESPONSE`와 AI `CHAT_MESSAGE_CREATED`를 동일한 말풍선으로 둘 다 렌더링하면 중복 표시될 수 있다.

## Request Fallback Response Contract

`GET /api/v1/requests/{requestId}` 응답은 WebSocket 재접속 또는 이벤트 누락 시 request 중심 fallback 용도로 사용한다.

```json
{
  "requestId": 7001,
  "sessionId": 3001,
  "requestStatus": "COMPLETED",
  "mission": {
    "missionId": 5001,
    "missionStatus": "IN_PROGRESS",
    "taskType": "ROBOT_ACTION",
    "intent": "DELIVER_OBJECT"
  },
  "latestMessage": {
    "chatMessageId": 11001,
    "userText": "물 가져다줘",
    "aiResponseText": "물을 가져다드릴게요."
  },
  "failReason": null
}
```

규칙:

- `mission`이 없으면 `mission`은 `null`이다.
- `latestMessage`가 없으면 `latestMessage`는 `null`이다.
- `mission progress`, `currentStep`, `etaSeconds`는 이 응답에 포함하지 않는다.
- mission 상세 진행 상태는 `GET /api/v1/missions/{missionId}/state`에서 조회한다.

### Public Request Status

| Public Status | 의미 | 최종 상태 여부 |
| --- | --- | --- |
| `PENDING` | 요청 접수 직후 | N |
| `PROCESSING` | 분석/계획/연결 처리 중 | N |
| `COMPLETED` | 요청 처리 완료 | Y |
| `FAILED` | 요청 처리 실패 | Y |
| `CANCELED` | 요청 취소 | Y |
| `BLOCKED` | 정책상 차단 | Y |

### Public Mission Status

| Public Status | 의미 | Active 여부 | 최종 상태 여부 |
| --- | --- | --- | --- |
| `PENDING` | 미션 생성/준비 중 | Y | N |
| `IN_PROGRESS` | 미션 실행 중 | Y | N |
| `COMPLETED` | 미션 완료 | N | Y |
| `FAILED` | 미션 실패 | N | Y |
| `CANCELED` | 미션 취소 | N | Y |
| `BLOCKED` | 미션 차단 | N | Y |

### Public Nurse Call Status

| Public Status | 의미 | Active 여부 | 최종 상태 여부 |
| --- | --- | --- | --- |
| `PENDING` | 호출 접수 | Y | N |
| `IN_PROGRESS` | 의료진 처리 중 | Y | N |
| `RESOLVED` | 처리 완료 | N | Y |
| `CANCELED` | 호출 취소 | N | Y |

Transition note: staff completion can change a nurse call directly from `PENDING` to `RESOLVED`; `IN_PROGRESS` is not required before completion.

### Public Inquiry Status

| Public Status | 의미 | 최종 상태 여부 |
| --- | --- | --- |
| `PENDING` | 문의 생성 후 확인 전 | N |
| `CHECKED` | 의료진 확인 완료 | N |
| `RESOLVED` | 처리 완료 | Y |

### Public Robot Status

| Public Status | 의미 | robotAvailable 후보 |
| --- | --- | --- |
| `AVAILABLE` | 새 작업 가능 | Y |
| `BUSY` | 현재 작업 중 | N |
| `EMERGENCY_STOPPED` | 긴급 정지 상태 | N |
| `ERROR` | 오류 상태 | N |
| `OFFLINE` | 연결 불가 | N |
| `UNKNOWN` | 상태 미확정 | N |

### Public Task / Progress Status

| Public Status | 의미 | FE 표현 방향 |
| --- | --- | --- |
| `RECEIVED` | 제어 요청 접수 | waiting |
| `PROCESSING` | 분석/계획/검증 중 | thinking |
| `SEARCHING_OBJECT` | 대상 탐색 중 | searching |
| `MOVING` | 위치 이동 중 | moving |
| `GRABBING` | 물체 파지 중 | grabbing |
| `DELIVERING` | 환자 전달 중 | handoff |
| `WAITING_CONFIRMATION` | 사용자 확인 대기 | waiting |
| `COMPLETED` | 완료 | confirm |
| `FAILED` | 실패 | apologetic |
| `SAFETY_STOP` | 긴급 정지 | alert |

## FE Mapping Draft

### Request Internal -> Public

| Internal | Public |
| --- | --- |
| `RECEIVED` | `PENDING` |
| `AI_PROCESSING` | `PROCESSING` |
| `PARSED` | `PROCESSING` |
| `ACTION_PLANNED` | `PROCESSING` |
| `COMPLETED` | `COMPLETED` |
| `FAILED` | `FAILED` |
| `FALLBACK` | `FAILED` |
| `POLICY_BLOCKED` | `BLOCKED` |

### Mission Internal -> Public

| Internal | Public |
| --- | --- |
| `RECEIVED` | `PENDING` |
| `AI_PROCESSING` | `PENDING` |
| `READY` | `PENDING` |
| `IN_PROGRESS` | `IN_PROGRESS` |
| `COMPLETED` | `COMPLETED` |
| `FAILED` | `FAILED` |
| `CANCELED` | `CANCELED` |
| `FALLBACK` | `FAILED` |
| `POLICY_BLOCKED` | `BLOCKED` |

### Robot Runtime Internal -> Public

| Internal | Public |
| --- | --- |
| `IDLE` | `AVAILABLE` |
| `EXECUTING` | `BUSY` |
| `RETURNING_HOME` | `BUSY` |
| `STOPPED` | `EMERGENCY_STOPPED` |
| `ERROR` | `ERROR` |
| `OFFLINE` | `OFFLINE` |
| `UNKNOWN` | `UNKNOWN` |

### Control PC TaskStatus Internal -> Public

| Internal | Public |
| --- | --- |
| `READY` | `PROCESSING` |
| `RECEIVED` | `RECEIVED` |
| `VALIDATED` | `PROCESSING` |
| `DETECTING` | `SEARCHING_OBJECT` |
| `PENDING` | `PROCESSING` |
| `TARGET_SELECTED` | `SEARCHING_OBJECT` |
| `PLANNING` | `PROCESSING` |
| `EXECUTING` | `MOVING` |
| `PICKED` | `GRABBING` |
| `DELIVERING` | `DELIVERING` |
| `COMPLETED` | `COMPLETED` |
| `FAILED` | `FAILED` |
| `CANCELED` | `CANCELED` |
| `HW_ERROR` | `FAILED` |
| `SAFETY_STOP` | `SAFETY_STOP` |
| `WAITING_CONFIRMATION` | `WAITING_CONFIRMATION` |

## REST / WebSocket Consistency Rule

- FE가 같은 의미로 처리해야 하는 상태는 REST와 WebSocket에서 동일한 외부 enum을 사용한다.
- REST와 WebSocket에서 이름은 같지만 의미가 다르게 설계하지 않는다.
- WebSocket `type`은 상태 자체가 아니라 화면에서 처리해야 할 사건 이름으로 유지한다.
- 상태값과 이벤트 타입을 혼용하지 않는다.

예시:

- `missionStatus = IN_PROGRESS`
- `type = MISSION_PROGRESS`

## Quick Put-Back

- API: `POST /api/v1/tablets/{tabletId}/quick-actions/put-back`
- Request: `{ "itemCode": "CELL_PHONE", "reason": "quick button" }`
- Supported itemCode values: `CELL_PHONE`, `REMOTE_CONTROL`, `CUP`, `TISSUE`, `COMB`, `DRINKS`, `BOTTLES`, `ORANGES`
- This is a direct Spring -> Control PC flow and does not call Agent/actionPlan.
- Realtime events: `REQUEST_RECEIVED`, USER `CHAT_MESSAGE_CREATED` on tablet/session topics, deterministic `AI_RESPONSE`, then `MISSION_CREATED`.
- FE should distinguish the created mission by `MISSION_CREATED.intent=RETURN_OBJECT_TO_ORIGIN`.
- Later mission progress/completed/failed events reuse the existing mission event payloads.

## Change Rule

- 내부 enum이 추가되면 먼저 이 문서의 공개 계약에 영향이 있는지 검토한다.
- 영향이 없으면 mapper만 보완하고 FE 계약은 유지한다.
- 영향이 있으면 `08-api-design.md`와 이 문서를 함께 갱신한다.
- FE 공개 enum을 변경할 때는 REST 응답, WebSocket payload, FE 분기 로직 영향을 같이 검토한다.

## Do Not

- FE 공개 enum을 DB enum으로 직접 저장하지 않는다.
- Redis runtime 상태를 FE enum 체계로 바꾸지 않는다.
- 내부 상태 하나가 생겼다고 외부 계약 enum을 즉시 추가하지 않는다.
- WebSocket `type`과 status 값을 같은 개념처럼 섞어 쓰지 않는다.
- 내부 구현 세부 단계를 그대로 FE에 노출하지 않는다.
