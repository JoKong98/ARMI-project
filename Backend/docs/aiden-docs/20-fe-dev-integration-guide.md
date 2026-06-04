# FE Dev Integration Guide

이 문서는 Flutter 태블릿 앱이 dev 서버에서 환자 사용자 기준 WebSocket E2E 흐름을 검증하기 위한 Backend 연동 가이드다.

## Dev Base URL

- HTTPS base URL: `https://k14a208.p.ssafy.io`
- WebSocket endpoint: `/ws`

## Tablet setup

- Method: `POST`
- Path: `/api/v1/tablets/auth/setup`
- Purpose: dev 테스트용 태블릿 accessToken 발급

Request:

```json
{
  "tabletId": "TAB-001",
  "setupPassword": "<TABLET_SETUP_PASSWORD>"
}
```

Response data fields:

```json
{
  "tabletId": "TAB-001",
  "patientId": 1,
  "bedStationId": 1,
  "robotId": "ROB-001",
  "accessToken": "<tabletAccessToken>",
  "tokenType": "Bearer",
  "expiresIn": 86400
}
```

주의:

- 실제 setup password를 코드, 문서, commit, 이슈에 남기지 않는다.
- `robotId`는 setup response field이며 JWT claim이 아니다.
- WebSocket CONNECT에는 `accessToken`을 사용한다.

## WebSocket CONNECT

- Endpoint: `/ws`
- Protocol: STOMP over WebSocket
- STOMP CONNECT header:

```text
Authorization: Bearer {accessToken}
```

인증 기준:

- `TABLET` 및 `STAFF` token을 WebSocket CONNECT 대상으로 사용한다.
- `/ws` HTTP handshake는 열려 있어도 STOMP CONNECT에서 `Authorization` header 검증이 수행된다.
- token 없음, invalid token, expired token은 CONNECT 실패가 정상이다.

## WebSocket heartbeat and reconnect

- Spring sends and expects STOMP heartbeats on `/ws`.
- Backend heartbeat configuration:
  - server outgoing heartbeat: 10000 ms
  - server incoming heartbeat: 10000 ms
- FE recommended STOMP client configuration:
  - `heartbeatIncoming = 10000`
  - `heartbeatOutgoing = 10000`
  - `reconnectDelay = 3000`
- Heartbeat frames are STOMP protocol frames, not application events on `/topic/**`.
- After reconnect, FE must resubscribe to the required topics.
- After reconnect and resubscribe, FE should refetch REST fallback state when it needs current data:
  - `GET /api/v1/requests/{requestId}`
  - `GET /api/v1/missions/{missionId}/state`
- If STOMP CONNECT fails because the token is missing, invalid, or expired, FE must not retry forever with the same token. Refresh or reissue auth first.
- Control PC `IDLE` heartbeat is robot liveness data and is not the FE-Spring WebSocket healthcheck.
- Nginx `/ws` proxy timeout must stay longer than the STOMP heartbeat interval. Current dev infra uses 3600s read/send timeout for `/ws`.

## Subscribe topic

- Tablet topic: `/topic/tablets/TAB-001`
- Mission topic: `/topic/missions/{missionId}`

이번 범위에서 topic별 SUBSCRIBE 권한 검증은 하지 않는다. token의 `tabletId`와 subscribe path의 `{tabletId}` 일치 검증은 후속 보안 작업이다.

## Patient request create

- Method: `POST`
- Path: `/api/v1/tablets/{tabletId}/requests`
- Contract: `POST /api/v1/tablets/{tabletId}/requests`
- Authorization header:

```text
Authorization: Bearer {tabletAccessToken}
```

Example path:

```text
POST /api/v1/tablets/TAB-001/requests
```

FE 권장 호출 순서:

1. `POST /api/v1/tablets/auth/setup`
2. `/ws` STOMP CONNECT with tablet token
3. `/topic/tablets/TAB-001` subscribe
4. `POST /api/v1/tablets/TAB-001/requests`
5. tablet topic event 수신
6. 필요 시 `GET /api/v1/requests/{requestId}` fallback 조회
7. missionId가 있으면 필요 시 `GET /api/v1/missions/{missionId}/state` fallback 조회

## Tablet topic events

Tablet topic `/topic/tablets/{tabletId}`에서 이번 dev 테스트 흐름의 최소 eventType은 다음이다.

- `REQUEST_RECEIVED`
- `AI_RESPONSE`
- `CHAT_MESSAGE_CREATED`
- `MISSION_CREATED`
- `ERROR`

Event rendering rule:

- `AI_RESPONSE`: Agent 응답을 즉시 말풍선 또는 응답 UI에 표시하는 용도다.
- `CHAT_MESSAGE_CREATED`: 저장된 채팅 메시지 동기화 용도다.
- FE가 `AI_RESPONSE`와 AI `CHAT_MESSAGE_CREATED`를 같은 말풍선으로 모두 렌더링하면 중복 표시될 수 있다.
- `ERROR`: Agent 호출 실패 등 요청 처리 실패 알림이다. ERROR payload 전용 DTO 필요 여부는 FE 계약 확정 후 판단한다.

## Request fallback

- Method: `GET`
- Path: `/api/v1/requests/{requestId}`
- Contract: `GET /api/v1/requests/{requestId}`
- Authorization header:

```text
Authorization: Bearer {tabletAccessToken}
```

Response data shape:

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

주의:

- tablet token 인증이 필요하다.
- `mission`이 없으면 `mission`은 `null`이다.
- `latestMessage`가 없으면 `latestMessage`는 `null`이다.
- mission progress, currentStep, etaSeconds는 포함하지 않는다.
- mission 상세 진행 상태는 mission state fallback API 책임이다.

## Mission state fallback

- Method: `GET`
- Path: `/api/v1/missions/{missionId}/state`
- Contract: `GET /api/v1/missions/{missionId}/state`
- Authorization header:

```text
Authorization: Bearer {tabletAccessToken}
```

## Dev seed

현재 dev seed 기준 테스트 ID:

- `tabletId`: `TAB-001`
- `hardwareId`: `HW-TAB-001`
- `robotId`: `ROB-001`
- `roomCode`: `301`
- `bedNumber`: `1`

`patientId`, `bedStationId`는 setup response 값을 사용한다. DB auto increment 값은 환경 재시드 방식에 따라 바뀔 수 있으므로 FE 코드에 고정하지 않는다.

## Redis runtime 준비

- `robot_status:ROB-001` runtime이 `IDLE` 또는 요청 가능 상태여야 로봇 delivery 요청 테스트가 가능할 수 있다.
- Redis runtime이 없거나 만료되면 로봇 요청이 `ROBOT_NOT_READY` 계열 또는 409 계열 실패로 이어질 수 있다.
- 새 Redis key는 만들지 않는다. 기존 `robot_status:{robotId}` runtime 기준으로 확인한다.

## 409 확인 기준

환자 요청 생성이 409로 실패하면 다음을 확인한다.

- active request가 같은 session에 남아 있는지
- active mission이 같은 session에 남아 있는지
- `robot_status:ROB-001` runtime이 요청 가능 상태인지

## Manual checklist

| 순서 | 확인 항목 | 기대 결과 |
| --- | --- | --- |
| 1 | dev health 확인 | 서버 정상 응답 |
| 2 | tablet setup | `accessToken`, `tokenType=Bearer`, `tabletId=TAB-001` 반환 |
| 3 | `/ws` CONNECT | tablet token으로 CONNECT 성공 |
| 4 | `/topic/tablets/TAB-001` subscribe | 구독 성공 |
| 5 | 환자 요청 생성 | `requestId`, `sessionId`, `chatMessageId` 반환 |
| 6 | `REQUEST_RECEIVED` 수신 | 요청 접수 이벤트 수신 |
| 7 | `AI_RESPONSE` 수신 | Agent 응답 이벤트 수신 |
| 8 | `CHAT_MESSAGE_CREATED` 수신 | USER/AI 채팅 메시지 이벤트 수신 |
| 9 | `MISSION_CREATED` 수신 | 로봇 미션 생성 시 이벤트 수신 |
| 10 | `ERROR` 수신 | Agent 실패 시 오류 이벤트 수신 |
| 11 | request fallback 조회 | `GET /api/v1/requests/{requestId}` 성공 |
| 12 | mission state fallback 조회 | `GET /api/v1/missions/{missionId}/state` 성공 또는 상태 만료/조회 불가 에러 확인 |
| 13 | 409 active 상태 확인 | active request/mission/robot runtime 상태 확인 |

## TODO / excluded scope

- STAFF WebSocket CONNECT는 이번 범위 제외.
- staff topic 테스트는 이번 범위 제외.
- topic별 SUBSCRIBE 권한 검증은 후속 보안 작업.
- tabletId와 token tabletId 일치 검증은 후속 보안 작업.
- Control PC stream 기반 `MISSION_PROGRESS`는 후속 작업.
- ActionPlan 내 `SAVE_REQUEST_MISSION`이 여러 번 발생할 경우 missionId(resultRefId) 매핑 혼선 가능성 점검 필요.
- ERROR payload 전용 DTO 필요 여부는 FE 계약 확정 후 판단.
��요.
- ERROR payload 전용 DTO 필요 여부는 FE 계약 확정 후 판단.
