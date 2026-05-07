# Agent API Contract

## API 1. Agent Plan 요청

### 기본 정보

| 항목 | 내용 |
| --- | --- |
| API 명 | Agent Plan 요청 |
| CQRS Type | Command |
| Request Type | `@RequestBody`, Internal Header |
| HTTP Method | `POST` |
| End Point | `/internal/api/v1/agent/plan` |
| Request DTO | `AgentPlanReqDto` |
| Response DTO | `AgentPlanResDto` |
| 호출 주체 | Spring Boot |
| 처리 주체 | FastAPI Agent |
| 처리 방식 | 동기 처리 |
| 외부 노출 여부 | 외부 클라이언트에 노출하지 않음 |

Spring Boot가 환자의 최신 발화와 최소 식별 정보를 FastAPI Agent에 전달하면, Agent는 발화를 분석하여 환자 응답 문구와 Spring Boot가 실행할 `actionPlan`, `payload`를 반환한다. 본 API는 실행 API가 아니라 계획 생성 API다.

Agent는 직접 DB 저장, Mission 생성, 간호사 호출 생성, Control PC gRPC 호출, Redis 갱신, WebSocket 이벤트 발행을 수행하지 않는다. 실제 실행은 Spring Boot가 담당한다.

| 구분 | 책임 |
| --- | --- |
| Agent | 발화 분석, 의도 분류, 응답 생성, `actionPlan` / `payload` 생성 |
| Spring Boot | Agent 응답 실행, DB 저장, Redis 갱신, WebSocket 이벤트 발행, gRPC 호출 |
| Control PC | Spring Boot의 gRPC 요청을 받아 실제 로봇 작업 수행 |

### Internal / External Status Boundary

이 계약에서 Agent가 반환하는 `agentState`, `taskType`, `intent`, `error.code`는
Agent와 Spring Boot 사이의 내부 연동 계약이다.

규칙:

- Agent 내부 상태와 FE 공개 상태는 일치시킬 필요가 없다.
- Agent는 Agent 처리 흐름에 필요한 수준으로 상태를 세분화하거나 통합해서 유지할 수 있다.
- Spring Boot는 Agent 응답을 그대로 FE에 전달하지 않는다.
- FE에 노출되는 REST response, WebSocket payload 상태값은 `ExternalContractMapper`를 거쳐 별도 공개 계약으로 변환한다.
- `agentState`는 Agent 처리 결과와 실행 정책 판단용 값이지 FE 화면 상태 enum이 아니다.
- `intent`, `taskType`도 내부 실행 분기 기준이며, FE 공개 status/event와 1:1 대응을 강제하지 않는다.

참조 문서:

- 내부 enum 원본: `docs/aiden-docs/06-data-enum.md`
- FE 공개 계약: `docs/aiden-docs/19-frontend-external-contract.md`
- REST / WebSocket 외부 계약 규칙: `docs/aiden-docs/08-api-design.md`

### Headers

```json
{
  "X-Internal-Token": "{internal_token}",
  "Content-Type": "application/json"
}
```

| Header | 필수 | 설명 |
| --- | --- | --- |
| `X-Internal-Token` | O | Spring Boot와 FastAPI Agent 간 내부 인증 토큰 |
| `Content-Type` | O | `application/json` |

### Request Body

```json
{
  "requestId": 7001,
  "traceId": "req-20260424-001",
  "sessionId": 3001,
  "tabletId": "TAB-05",
  "patientId": 101,
  "inputType": "VOICE",
  "utterance": "물 말고 주스",
  "quickActionCode": null,
  "metadata": {
    "bedStationId": 12,
    "roomCode": "501",
    "bedNumber": "A",
    "deviceId": "DEVICE-001",
    "requestedAt": "2026-04-24T10:30:00+09:00"
  }
}
```

### Request Field

| 필드 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `requestId` | Long | O | 요청 식별값. DB `requests.request_id` |
| `traceId` | String | X | Agent 호출 추적용 ID |
| `sessionId` | Long | O | 현재 대화 세션 식별값 |
| `tabletId` | String | O | 요청 발생 태블릿 식별값 |
| `patientId` | Long | O | 환자 식별값 |
| `inputType` | String | O | `VOICE`, `TEXT`, `TOUCH`, `QUICK_BUTTON` |
| `utterance` | String | 조건부 | `VOICE`, `TEXT`, `TOUCH`일 때 필수 |
| `quickActionCode` | String | 조건부 | `inputType=QUICK_BUTTON`일 때 필수 |
| `metadata` | Object | X | 병상, 병실, 디바이스 등 보조 정보 |
| `metadata.bedStationId` | Long | X | 병상 스테이션 식별값. DB `bed_stations.bed_station_id` |
| `metadata.roomCode` | String | X | 병실 코드 |
| `metadata.bedNumber` | String | X | 병상 번호 |
| `metadata.deviceId` | String | X | 요청 발생 디바이스 식별값 |
| `metadata.requestedAt` | String(DateTime) | X | 요청 발생 시각 |

### Request 작성 기준

| 항목 | 기준 |
| --- | --- |
| `conversationHistory` | 기본 Request에 포함하지 않음. 필요 시 Context Tool API로 조회 |
| `activeMissionSummary` | 기본 Request에 포함하지 않음. 필요 시 Context Tool API로 조회 |
| `hasActiveMission` | 기본 Request에 포함하지 않음. 필요 시 Context Tool API로 조회 |
| `hasActiveNurseCall` | 기본 Request에 포함하지 않음. 필요 시 Context Tool API로 조회 |
| `voiceState` | 포함하지 않음 |
| `wakewordDetected` | 포함하지 않음 |
| `sttPartialText` | 포함하지 않음 |
| `missionId` | 새 Mission 생성 전이므로 최상위 Request에 포함하지 않음 |
| `inputType=QUICK_BUTTON` | `utterance` 대신 `quickActionCode` 사용 가능 |
| `inputType=VOICE/TEXT/TOUCH` | `utterance` 필수 |
| 추가 문맥 필요 시 | Agent가 `/internal/api/v1/agent-tools/context` 호출 |
| 물품 정책 필요 시 | Agent가 `/internal/api/v1/agent-tools/object-policy` 호출 |

Mission ID 기준:

- Agent Plan Request 최상위에는 `missionId`를 포함하지 않는다.
- Agent payload에도 `missionId`를 포함하지 않는다.
- `DELIVER_OBJECT`, `RETURN_HOME`의 Control PC 호출 missionId는 Spring이 `SAVE_REQUEST_MISSION` 실행 결과에서 얻는다.
- `EMERGENCY_STOP`의 Control PC 호출 missionId는 Spring이 현재 active mission 조회로 얻는다.

### Response Body

```json
{
  "success": true,
  "data": {
    "requestId": 7001,
    "traceId": "req-20260424-001",
    "sessionId": 3001,
    "patientId": 101,
    "agentState": "SUCCESS",
    "taskType": "ROBOT_ACTION",
    "intent": "DELIVER_OBJECT",
    "intentConfidence": 0.94,
    "urgency": "NORMAL",
    "problemDefinition": "환자가 기존 물 요청을 주스로 변경해 달라고 요청했다.",
    "replaceActiveRobotMission": true,
    "requiresConfirmation": false,
    "confirmationQuestion": null,
    "responseText": "알겠습니다. 물 대신 주스를 가져다드릴게요.",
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
        "idempotencyKey": "7001:SAVE_REQUEST_MISSION",
        "auditLogRequired": true
      },
      {
        "actionId": "ACT-002",
        "actionType": "INVOKE_CONTROL_PC",
        "actionCategory": "COMMAND",
        "executionMode": "ASYNC",
        "payloadRef": "robotTaskPayload",
        "required": true,
        "timeoutMs": 30000,
        "retryPolicy": {
          "retryable": true,
          "maxRetry": 1
        },
        "idempotencyKey": "7001:INVOKE_CONTROL_PC",
        "auditLogRequired": true
      }
    ],
    "payload": {
      "robotTaskPayload": {
        "taskType": "ROBOT_ACTION",
        "intent": "DELIVER_OBJECT",
        "targetObject": "주스",
        "targetLocationHint": null,
        "handoverTargetLocation": "PATIENT_REACHABLE_AREA",
        "urgency": "NORMAL",
        "patientId": 101,
        "sessionId": 3001,
        "requestId": 7001,
        "metadata": {
          "bedStationId": 12,
          "roomCode": "501",
          "bedNumber": "A",
          "deviceId": "DEVICE-001"
        }
      },
      "requestRecordPayload": {
        "taskType": "ROBOT_ACTION",
        "intent": "DELIVER_OBJECT",
        "missionType": "DELIVER_OBJECT",
        "originalUtterance": "물 말고 주스",
        "normalizedTargetObject": "주스",
        "urgency": "NORMAL",
        "patientId": 101,
        "sessionId": 3001,
        "requestId": 7001,
        "metadata": {
          "bedStationId": 12,
          "roomCode": "501",
          "bedNumber": "A",
          "deviceId": "DEVICE-001"
        }
      },
      "staffPayload": null,
      "nurseCallPayload": null,
      "systemControlPayload": null
    },
    "loopMeta": {
      "loopCount": 2,
      "usedTools": [
        "GET_RECENT_CONTEXT",
        "GET_OBJECT_POLICY"
      ],
      "finalReason": "기존 요청 변경으로 판단하고 실행 계획을 생성함",
      "elapsedMs": 2130
    },
    "error": null
  },
  "error": null
}
```

### Response Field

| 필드 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `success` | Boolean | O | API 처리 성공 여부 |
| `data` | Object | O | Agent plan 결과 본문 |
| `data.requestId` | Long | O | 요청 식별값 |
| `data.traceId` | String | X | Agent 호출 추적용 ID |
| `data.sessionId` | Long | O | 세션 식별값 |
| `data.patientId` | Long | O | 환자 식별값 |
| `data.agentState` | String | O | Agent 처리 상태. `SUCCESS`, `FALLBACK`, `POLICY_BLOCKED`, `ERROR`, `PARTIAL_SUCCESS` |
| `data.taskType` | String | O | Spring 실행 분기 기준 |
| `data.intent` | String | O | 세부 의도 |
| `data.intentConfidence` | Number | O | 의도 판단 신뢰도 |
| `data.urgency` | String | O | 긴급도. `NORMAL`, `HIGH`, `EMERGENCY` |
| `data.problemDefinition` | String | O | Agent가 정의한 요청 의미 |
| `data.replaceActiveRobotMission` | Boolean | O | 활성 로봇 Mission 대체 필요 여부 |
| `data.requiresConfirmation` | Boolean | O | 사용자 확인 필요 여부 |
| `data.confirmationQuestion` | String/null | X | 사용자 확인이 필요할 때 표시할 질문 |
| `data.responseText` | String | O | 환자에게 전달할 응답 문구 |
| `data.actionPlan` | Array | O | Spring이 실행할 action 목록. 실행할 action이 없으면 빈 배열 |
| `data.payload` | Object | O | action 실행에 필요한 payload 묶음 |
| `data.payload.robotTaskPayload` | Object/null | X | 로봇 작업 요청 payload |
| `data.payload.requestRecordPayload` | Object/null | X | request/mission 저장 payload |
| `data.payload.staffPayload` | Object/null | X | 의료진 전달사항 저장 payload |
| `data.payload.nurseCallPayload` | Object/null | X | 간호사 호출 payload |
| `data.payload.systemControlPayload` | Object/null | X | 긴급 정지 등 시스템 제어 payload |

주의:

- `data.agentState`는 FE 공개 상태값이 아니다.
- Spring Boot는 `data.agentState`, `data.intent`, `data.error.code`를 기준으로 내부 상태 전이와 실행 분기를 결정한 뒤,
  FE에는 별도 공개 계약 status/event를 내려준다.
| `data.loopMeta` | Object | O | Agent 처리 메타정보 |
| `data.loopMeta.loopCount` | Number | O | Agent 내부 처리 loop 횟수 |
| `data.loopMeta.usedTools` | Array | O | Agent가 사용한 Tool 목록 |
| `data.loopMeta.finalReason` | String | O | 최종 판단 이유 |
| `data.loopMeta.elapsedMs` | Number | O | Agent 처리 소요 시간 |
| `data.error` | Object/null | X | Agent 처리 중 발생한 오류 정보 |
| `error` | Object/null | X | API 자체 오류 정보 |

## ActionPlan Schema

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

### ActionPlan Field

| 필드 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `actionId` | String | O | action 식별자 |
| `actionType` | String | O | Spring이 실행할 action |
| `actionCategory` | String | O | `COMMAND`, `SAVE`, `EVENT` |
| `executionMode` | String | O | `SYNC`, `ASYNC` |
| `payloadRef` | String | O | 참조할 payload key |
| `required` | Boolean | O | 필수 실행 여부 |
| `timeoutMs` | Number | O | 실행 timeout |
| `retryPolicy` | Object | O | 재시도 정책 |
| `retryPolicy.retryable` | Boolean | O | 재시도 가능 여부 |
| `retryPolicy.maxRetry` | Number | O | 최대 재시도 횟수 |
| `idempotencyKey` | String | O | 중복 실행 방지 key |
| `auditLogRequired` | Boolean | O | 감사 로그 필요 여부 |

### actionType

| 값 | 설명 |
| --- | --- |
| `SAVE_REQUEST_MISSION` | 요청 및 Mission 저장 |
| `INVOKE_CONTROL_PC` | 제어 PC 작업 또는 시스템 제어 요청 |
| `SAVE_STAFF_MESSAGE` | 의료진 전달 메시지 저장 |
| `TRIGGER_NURSE_CALL` | 간호사 호출 생성 |

### payloadRef

| 값 | 설명 |
| --- | --- |
| `robotTaskPayload` | 로봇 작업 요청 payload |
| `requestRecordPayload` | request/mission 저장 payload |
| `staffPayload` | 의료진 전달사항 저장 payload |
| `nurseCallPayload` | 간호사 호출 payload |
| `systemControlPayload` | 긴급 정지 등 시스템 제어 payload |

## Payload Schema

### robotTaskPayload

```json
{
  "taskType": "ROBOT_ACTION",
  "intent": "DELIVER_OBJECT",
  "targetObject": "휴대폰",
  "targetLocationHint": "침대 오른쪽 협탁",
  "handoverTargetLocation": "PATIENT_REACHABLE_AREA",
  "urgency": "NORMAL",
  "patientId": 101,
  "sessionId": 3001,
  "requestId": 7001,
  "metadata": {
    "bedStationId": 12,
    "roomCode": "501",
    "bedNumber": "A",
    "deviceId": "DEVICE-001"
  }
}
```

| 필드 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `taskType` | String | O | 항상 `ROBOT_ACTION` |
| `intent` | String | O | `DELIVER_OBJECT`, `RETURN_HOME` |
| `targetObject` | String/null | 조건부 | 요청 물품명. `RETURN_HOME`이면 null 가능 |
| `targetLocationHint` | String/null | X | 물품 위치 힌트 |
| `handoverTargetLocation` | String/null | 조건부 | 로봇 전달 위치. `DELIVER_OBJECT`이면 Control PC `delivery_zone`으로 사용하므로 필수 |
| `urgency` | String | O | `NORMAL`, `HIGH`, `EMERGENCY` |
| `patientId` | Long | O | 환자 식별값 |
| `sessionId` | Long | O | 세션 식별값 |
| `requestId` | Long | O | 요청 식별값 |
| `metadata` | Object | X | 보조 메타데이터 |

`robotTaskPayload`는 missionId를 포함하지 않는다. `DELIVER_OBJECT`, `RETURN_HOME` 모두 Spring이
`SAVE_REQUEST_MISSION` 성공 결과의 `resultRefId`를 missionId로 사용한다.

검증 기준:

- `DELIVER_OBJECT`: `taskType=ROBOT_ACTION`, `intent=DELIVER_OBJECT`, `targetObject`,
  `handoverTargetLocation`, `requestId`, `sessionId`, `patientId` 필수
- `RETURN_HOME`: `taskType=ROBOT_ACTION`, `intent=RETURN_HOME`, `requestId`, `sessionId`, `patientId` 필수
- `taskType=DELIVER_OBJECT`, `taskType=RETURN_HOME` 같은 legacy payload는 계약 불일치로 실패 처리

`RETURN_HOME`은 새 Mission으로 관리한다. 복귀 Mission은 물품 전달이 아니므로 `targetObject`,
`handoverTargetLocation`을 요구하지 않는다.

### requestRecordPayload

```json
{
  "taskType": "ROBOT_ACTION",
  "intent": "DELIVER_OBJECT",
  "missionType": "DELIVER_OBJECT",
  "originalUtterance": "휴대폰 줘",
  "normalizedTargetObject": "휴대폰",
  "urgency": "NORMAL",
  "patientId": 101,
  "sessionId": 3001,
  "requestId": 7001,
  "metadata": {
    "bedStationId": 12,
    "roomCode": "501",
    "bedNumber": "A",
    "deviceId": "DEVICE-001"
  }
}
```

| 필드 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `taskType` | String | O | 요청 유형. 로봇 작업이면 `ROBOT_ACTION` |
| `intent` | String | O | 세부 의도. `DELIVER_OBJECT`, `RETURN_HOME` 등 |
| `missionType` | String/null | 조건부 | 생성할 Mission 유형. 로봇 Mission 생성 시 필수 |
| `originalUtterance` | String | O | 환자 원문 발화 |
| `normalizedTargetObject` | String/null | 조건부 | 정규화된 요청 물품명. `DELIVER_OBJECT`이면 필수 |
| `urgency` | String | O | 긴급도 |
| `patientId` | Long | O | 환자 식별값 |
| `sessionId` | Long | O | 세션 식별값 |
| `requestId` | Long | O | 요청 식별값 |
| `metadata` | Object | X | 보조 메타데이터 |

### staffPayload

```json
{
  "taskType": "STAFF_MESSAGE",
  "intent": "SAVE_STAFF_MESSAGE",
  "messageType": "DISCOMFORT_REPORT",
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
}
```

| 필드 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `taskType` | String | O | 항상 `STAFF_MESSAGE` |
| `intent` | String | O | 항상 `SAVE_STAFF_MESSAGE` |
| `messageType` | String | O | 의료진 전달 메시지 유형 |
| `category` | String | X | 세부 분류 |
| `rawText` | String | O | 원문 발화 |
| `content` | String | O | 의료진에게 전달할 정리된 내용 |
| `bodyPart` | String/null | X | 신체 부위 관련 문의일 경우 부위 |
| `urgency` | String | O | 긴급도 |
| `originalUtterance` | String | O | 환자 원문 발화 |
| `targetRole` | String | O | 전달 대상 역할 |
| `patientId` | Long | O | 환자 식별값 |
| `sessionId` | Long | O | 세션 식별값 |
| `requestId` | Long | O | 요청 식별값 |
| `metadata` | Object | X | 보조 메타데이터 |

### nurseCallPayload

```json
{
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
}
```

| 필드 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `taskType` | String | O | 항상 `NURSE_CALL` |
| `intent` | String | O | 항상 `CALL_NURSE` |
| `callType` | String | O | 호출 유형 |
| `reason` | String | O | 호출 사유 |
| `urgency` | String | O | 긴급도 |
| `originalUtterance` | String | O | 환자 원문 발화 |
| `patientId` | Long | O | 환자 식별값 |
| `sessionId` | Long | O | 세션 식별값 |
| `requestId` | Long | O | 요청 식별값 |
| `metadata` | Object | X | 보조 메타데이터 |

### systemControlPayload

```json
{
  "taskType": "SYSTEM_CONTROL",
  "intent": "EMERGENCY_STOP",
  "controlType": "EMERGENCY_STOP",
  "reason": "환자가 로봇 동작의 긴급 정지를 요청함",
  "urgency": "EMERGENCY",
  "originalUtterance": "멈춰",
  "patientId": 101,
  "sessionId": 3001,
  "requestId": 7006,
  "metadata": {
    "bedStationId": 12,
    "roomCode": "501",
    "bedNumber": "A",
    "deviceId": "DEVICE-001"
  }
}
```

| 필드 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `taskType` | String | O | 항상 `SYSTEM_CONTROL` |
| `intent` | String | O | 항상 `EMERGENCY_STOP` |
| `controlType` | String | O | 항상 `EMERGENCY_STOP` |
| `reason` | String | O | 긴급 정지 사유 |
| `urgency` | String | O | 항상 `EMERGENCY` |
| `originalUtterance` | String | O | 환자 원문 발화 |
| `patientId` | Long | O | 환자 식별값 |
| `sessionId` | Long | O | 세션 식별값 |
| `requestId` | Long | O | 요청 식별값 |
| `metadata` | Object | X | 보조 메타데이터 |

`systemControlPayload`는 missionId를 포함하지 않는다. `EMERGENCY_STOP`은 새 Mission을 만들지 않고 Spring이
현재 active mission을 조회해 `EmergencyStopCommand.missionId`로 사용한다.

검증 기준:

- `taskType=SYSTEM_CONTROL`
- `intent=EMERGENCY_STOP`
- `controlType=EMERGENCY_STOP`
- `urgency=EMERGENCY`
- `requestId`, `sessionId`, `patientId` 필수

## 요청 유형별 처리 기준

| 요청 유형 | taskType | intent | actionPlan | payloadRef |
| --- | --- | --- | --- | --- |
| 물품 전달 | `ROBOT_ACTION` | `DELIVER_OBJECT` | `SAVE_REQUEST_MISSION`, `INVOKE_CONTROL_PC` | `requestRecordPayload`, `robotTaskPayload` |
| 로봇 복귀 | `ROBOT_ACTION` | `RETURN_HOME` | `SAVE_REQUEST_MISSION`, `INVOKE_CONTROL_PC` | `requestRecordPayload`, `robotTaskPayload` |
| 정보 요청 | `INFO_REQUEST` | `INFO_REQUEST` | 빈 배열 | 전체 null |
| 일반 대화 | `SMALL_TALK` | `SMALL_TALK` | 빈 배열 | 전체 null |
| 의료진 전달 | `STAFF_MESSAGE` | `SAVE_STAFF_MESSAGE` | `SAVE_STAFF_MESSAGE` | `staffPayload` |
| 간호사 호출 | `NURSE_CALL` | `CALL_NURSE` | `TRIGGER_NURSE_CALL` | `nurseCallPayload` |
| 긴급 정지 | `SYSTEM_CONTROL` | `EMERGENCY_STOP` | `INVOKE_CONTROL_PC` | `systemControlPayload` |
| Fallback | `FALLBACK` | `UNKNOWN` | 빈 배열 | 전체 null |
| 정책 차단 | `FALLBACK` | `UNKNOWN` | 빈 배열 | 전체 null |

Control PC 호출 missionId 기준:

| intent | missionId 기준 |
| --- | --- |
| `DELIVER_OBJECT` | `SAVE_REQUEST_MISSION` 결과의 `resultRefId` |
| `RETURN_HOME` | `SAVE_REQUEST_MISSION` 결과의 `resultRefId` |
| `EMERGENCY_STOP` | Spring이 조회한 현재 active missionId |

`EMERGENCY_STOP`은 새 작업 생성이 아니라 현재 수행 중인 작업 중단 명령이므로 `SAVE_REQUEST_MISSION`을 요구하지 않는다.
Agent는 `EMERGENCY_STOP`에 대해 `missionId`를 내려주지 않는다. Spring은 active missionId를 조회해
Control PC에 긴급정지 명령을 전송하고, 성공 시 기존 active Mission을 `CANCELED`로 변경한다. 중단 사유는
`failReason=EMERGENCY_STOP_REQUESTED`로 저장한다.

공통 기준:

> EMERGENCY_STOP은 새 Mission을 생성하지 않는다.
>
> EMERGENCY_STOP은 현재 수행 중인 active Mission을 중단하는 제어 이벤트이며, Spring은 active missionId를 조회해 Control PC에 긴급정지 명령을 전송한다.
>
> 긴급정지 성공 시 기존 Mission은 `CANCELED`로 변경하고, 중단 사유는 `failReason`에 기록한다.
>
> 로봇 런타임 상태는 `STOPPED`로 변경하며, 이후 RETURN_HOME이 완료되어 `IDLE`이 되기 전까지 다음 로봇 미션은 허용하지 않는다.

## 상태값 기준

### agentState

| 값 | 설명 |
| --- | --- |
| `SUCCESS` | 정상 처리 |
| `FALLBACK` | 의도 불명확 또는 대체 응답 |
| `POLICY_BLOCKED` | 정책상 수행 불가 |
| `ERROR` | Agent 처리 실패 |
| `PARTIAL_SUCCESS` | 일부 결과만 생성됨 |

### taskType

| 값 | 설명 |
| --- | --- |
| `ROBOT_ACTION` | 로봇 수행이 필요한 요청 |
| `SMALL_TALK` | 단순 대화 |
| `INFO_REQUEST` | 정보성 질의 |
| `NURSE_CALL` | 간호사 호출 |
| `STAFF_MESSAGE` | 의료진에게 남길 질문/불편사항 |
| `SYSTEM_CONTROL` | 시스템 제어 요청 |
| `FALLBACK` | 분류 실패 또는 대체 응답 |

### intent

| 값 | 설명 |
| --- | --- |
| `DELIVER_OBJECT` | 물품 전달 |
| `RETURN_HOME` | 로봇 원위치 복귀 |
| `EMERGENCY_STOP` | 긴급 정지 |
| `CALL_NURSE` | 간호사 호출 |
| `SMALL_TALK` | 일반 대화 |
| `INFO_REQUEST` | 정보 질의 |
| `SAVE_STAFF_MESSAGE` | 의료진 전달 메시지 저장 |
| `UNKNOWN` | 의도 불명 |

## API 1 에러 코드

| Status | Code | Message |
| --- | --- | --- |
| 400 | `INVALID_PLAN_REQUEST` | Agent plan 요청 형식이 올바르지 않습니다. |
| 400 | `EMPTY_UTTERANCE` | 분석할 사용자 발화가 비어 있습니다. |
| 401 | `INVALID_INTERNAL_TOKEN` | 내부 인증 토큰이 유효하지 않습니다. |
| 409 | `INVALID_REQUEST_CONTEXT` | 요청 문맥과 세션/환자 정보가 일치하지 않습니다. |
| 409 | `ACTIVE_MISSION_CONFLICT` | 현재 활성 Mission과 새 요청이 충돌합니다. |
| 422 | `LOW_INTENT_CONFIDENCE` | 의도 판단 신뢰도가 기준보다 낮습니다. |
| 422 | `PLAN_GENERATION_FAILED` | 계획 생성에 실패했습니다. |
| 422 | `PAYLOAD_BUILD_FAILED` | Spring 실행용 payload 생성에 실패했습니다. |
| 422 | `UNSUPPORTED_INPUT_TYPE` | 지원하지 않는 입력 유형입니다. |
| 422 | `POLICY_BLOCKED` | 서비스 정책상 수행할 수 없습니다. |
| 503 | `AGENT_UNAVAILABLE` | Agent 서비스를 사용할 수 없습니다. |
| 504 | `AGENT_TIMEOUT` | Agent 응답 시간이 초과되었습니다. |

## API 2. Agent Context Tool 조회

### 기본 정보

| 항목 | 내용 |
| --- | --- |
| API 명 | Agent 문맥 조회 Tool |
| CQRS Type | Query |
| Request Type | `@RequestBody`, Internal Header |
| HTTP Method | `POST` |
| End Point | `/internal/api/v1/agent-tools/context` |
| Request DTO | `AgentContextToolReqDto` |
| Response DTO | `AgentContextToolResDto` |
| 호출 주체 | FastAPI Agent |
| 처리 주체 | Spring Boot |
| 처리 방식 | 동기 처리 |
| 외부 노출 여부 | 외부 클라이언트에 노출하지 않음 |

Agent가 발화 분석 중 이전 대화 이력, 활성 Mission, 활성 간호사 호출, 태블릿 런타임 상태가 필요하다고 판단한 경우 Spring Boot에 문맥 정보를 조회하는 read-only Tool API다. Runtime Tool은 `actionPlan`에 포함하지 않는다.

Spring Boot는 Tool 사용 여부를 판단하지 않는다. Agent가 요청한 옵션에 맞춰 조회 가능한 문맥 데이터를 반환한다.

현재 처리 중인 최신 발화는 `/internal/api/v1/agent/plan` Request로 이미 전달되므로, 본 API는 이미 저장된 이전 대화/상태 조회용이다.

### Headers

```json
{
  "X-Internal-Token": "{internal_token}",
  "Content-Type": "application/json"
}
```

| Header | 필수 | 설명 |
| --- | --- | --- |
| `X-Internal-Token` | O | Spring Boot와 FastAPI Agent 간 내부 인증 토큰 |
| `Content-Type` | O | `application/json` |

### Request Body

```json
{
  "requestId": 7001,
  "sessionId": 3001,
  "tabletId": "TAB-05",
  "patientId": 101,
  "contextWindowSize": 5,
  "includeConversationHistory": true,
  "includeActiveMission": true,
  "includeActiveNurseCall": true,
  "includeTabletRuntime": true
}
```

### Request Field

| 필드 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `requestId` | Long | O | 현재 처리 중인 요청 식별값 |
| `sessionId` | Long | O | 현재 대화 세션 식별값 |
| `tabletId` | String | O | 요청 발생 태블릿 식별값 |
| `patientId` | Long | O | 환자 식별값 |
| `contextWindowSize` | Integer | X | 조회할 최근 대화 개수. 기본값 5, 최대 10 권장 |
| `includeConversationHistory` | Boolean | X | 최근 대화 이력 포함 여부 |
| `includeActiveMission` | Boolean | X | 활성 Mission 요약 포함 여부 |
| `includeActiveNurseCall` | Boolean | X | 활성 간호사 호출 정보 포함 여부 |
| `includeTabletRuntime` | Boolean | X | 태블릿 런타임 상태 포함 여부 |

### Response Body

```json
{
  "success": true,
  "data": {
    "requestId": 7001,
    "sessionId": 3001,
    "tabletId": "TAB-05",
    "patientId": 101,
    "conversationHistory": [
      {
        "speaker": "USER",
        "text": "물 좀 가져다줘",
        "createdAt": "2026-04-24T10:29:10+09:00"
      },
      {
        "speaker": "AI",
        "text": "네, 물을 가져다드릴게요.",
        "createdAt": "2026-04-24T10:29:12+09:00"
      }
    ],
    "activeMission": {
      "hasActiveMission": true,
      "missionId": 4998,
      "taskType": "ROBOT_ACTION",
      "intent": "DELIVER_OBJECT",
      "missionStatus": "IN_PROGRESS",
      "requestedTarget": "물"
    },
    "activeNurseCall": {
      "hasActiveNurseCall": false,
      "nurseCallId": null,
      "nurseCallStatus": null,
      "priority": null
    },
    "tabletRuntime": {
      "hasActiveSession": true,
      "hasActiveMission": true,
      "hasActiveNurseCall": false,
      "robotId": "ROBOT-01",
      "bedStationId": 12,
      "updatedAt": "2026-04-24T10:30:00+09:00"
    }
  },
  "error": null
}
```

### Response Field

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `success` | Boolean | 조회 성공 여부 |
| `data.requestId` | Long | 요청 식별값 |
| `data.sessionId` | Long | 세션 식별값 |
| `data.tabletId` | String | 태블릿 식별값 |
| `data.patientId` | Long | 환자 식별값 |
| `data.conversationHistory` | Array | 최근 완료된 대화 이력 |
| `data.conversationHistory[].speaker` | String | 발화 주체. `USER`, `AI` |
| `data.conversationHistory[].text` | String | 대화 내용 |
| `data.conversationHistory[].createdAt` | String(DateTime) | 대화 시각 |
| `data.activeMission` | Object | 활성 Mission 요약 |
| `data.activeMission.hasActiveMission` | Boolean | 활성 Mission 존재 여부 |
| `data.activeMission.missionId` | Long/null | 활성 Mission 식별값 |
| `data.activeMission.taskType` | String/null | Mission 작업 유형 |
| `data.activeMission.intent` | String/null | Mission 의도 |
| `data.activeMission.missionStatus` | String/null | Mission 상태 |
| `data.activeMission.requestedTarget` | String/null | 요청 대상 |
| `data.activeNurseCall` | Object | 활성 간호사 호출 요약 |
| `data.activeNurseCall.hasActiveNurseCall` | Boolean | 활성 간호사 호출 존재 여부 |
| `data.activeNurseCall.nurseCallId` | Long/null | 활성 간호사 호출 식별값 |
| `data.activeNurseCall.nurseCallStatus` | String/null | 간호사 호출 상태 |
| `data.activeNurseCall.priority` | String/null | 호출 우선순위 |
| `data.tabletRuntime` | Object | 태블릿 런타임 상태 |
| `data.tabletRuntime.hasActiveSession` | Boolean | 활성 세션 존재 여부 |
| `data.tabletRuntime.hasActiveMission` | Boolean | 활성 Mission 존재 여부 |
| `data.tabletRuntime.hasActiveNurseCall` | Boolean | 활성 간호사 호출 존재 여부 |
| `data.tabletRuntime.robotId` | String/null | 연결 로봇 식별값 |
| `data.tabletRuntime.bedStationId` | Long/null | 병상 스테이션 식별값 |
| `data.tabletRuntime.updatedAt` | String(DateTime) | 런타임 상태 갱신 시각 |
| `error` | Object/null | 오류 정보 |

### 상태값 기준

#### speaker

| 값 | 설명 |
| --- | --- |
| `USER` | 환자 발화 |
| `AI` | Agent 응답 |

#### missionStatus

| 값 | 설명 |
| --- | --- |
| `READY` | Mission 실행 준비 |
| `IN_PROGRESS` | Mission 진행 중 |
| `COMPLETED` | Mission 완료 |
| `FAILED` | Mission 실패 |
| `CANCELED` | Mission 취소 |
| `FALLBACK` | 대체 응답 처리 |
| `POLICY_BLOCKED` | 정책상 차단 |

#### nurseCallStatus

| 값 | 설명 |
| --- | --- |
| `PENDING` | 호출 접수 |
| `IN_PROGRESS` | 의료진 확인 또는 처리 중 |
| `RESOLVED` | 처리 완료 |
| `CANCELED` | 호출 취소 |

### 에러 코드

| Status | Code | Message |
| --- | --- | --- |
| 400 | `INVALID_CONTEXT_TOOL_REQUEST` | 문맥 조회 요청 형식이 올바르지 않습니다. |
| 401 | `INVALID_INTERNAL_TOKEN` | 내부 인증 토큰이 유효하지 않습니다. |
| 403 | `CONTEXT_ACCESS_DENIED` | 해당 세션 또는 환자 문맥에 접근할 수 없습니다. |
| 404 | `SESSION_NOT_FOUND` | 세션을 찾을 수 없습니다. |
| 404 | `PATIENT_NOT_FOUND` | 환자를 찾을 수 없습니다. |
| 503 | `CONTEXT_UNAVAILABLE` | 문맥 정보를 조회할 수 없습니다. |

## API 3. Agent Object Policy Tool 조회

### 기본 정보

| 항목 | 내용 |
| --- | --- |
| API 명 | Agent 물품 정책 조회 Tool |
| CQRS Type | Query |
| Request Type | `@RequestBody`, Internal Header |
| HTTP Method | `POST` |
| End Point | `/internal/api/v1/agent-tools/object-policy` |
| Request DTO | `AgentObjectPolicyToolReqDto` |
| Response DTO | `AgentObjectPolicyToolResDto` |
| 호출 주체 | FastAPI Agent |
| 처리 주체 | Spring Boot |
| 처리 방식 | 동기 처리 |
| 외부 노출 여부 | 외부 클라이언트에 노출하지 않음 |

Agent가 물품 전달 요청을 분석하는 과정에서 후보 물품이 로봇 전달 가능 대상인지 확인하기 위해 Spring Boot에 물품 정책을 조회하는 read-only Tool API다.

Spring Boot는 Agent가 전달한 후보 물품명을 기준으로 허용 물품, 제한 물품, 차단 물품 여부를 조회해 반환한다.

최종 의도 판단, 응답 문구 생성, `actionPlan` 생성 여부는 Agent가 결정한다.

| 구분 | 책임 |
| --- | --- |
| Agent | 후보 물품 추출, Tool 호출 여부 판단, 최종 응답/계획 생성 |
| Spring Boot | 물품 정책 조회 및 결과 반환 |
| DB/정책 저장소 | 허용 물품, 제한 물품, 위험 물품, 별칭 정보 관리 |

### Headers

```json
{
  "X-Internal-Token": "{internal_token}",
  "Content-Type": "application/json"
}
```

| Header | 필수 | 설명 |
| --- | --- | --- |
| `X-Internal-Token` | O | Spring Boot와 FastAPI Agent 간 내부 인증 토큰 |
| `Content-Type` | O | `application/json` |

### Request Body

```json
{
  "requestId": 7001,
  "sessionId": 3001,
  "tabletId": "TAB-05",
  "patientId": 101,
  "candidateObject": "핸드폰",
  "metadata": {
    "bedStationId": 12,
    "roomCode": "501",
    "bedNumber": "A"
  }
}
```

### Request Field

| 필드 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `requestId` | Long | O | 현재 처리 중인 요청 식별값 |
| `sessionId` | Long | O | 현재 대화 세션 식별값 |
| `tabletId` | String | O | 요청 발생 태블릿 식별값 |
| `patientId` | Long | O | 환자 식별값 |
| `candidateObject` | String | O | Agent가 발화에서 추출한 후보 물품명 |
| `metadata` | Object | X | 병상/병실 등 보조 정보 |
| `metadata.bedStationId` | Long | X | 병상 스테이션 식별값 |
| `metadata.roomCode` | String | X | 병실 코드 |
| `metadata.bedNumber` | String | X | 병상 번호 |

### Request 작성 기준

| 항목 | 기준 |
| --- | --- |
| `candidateObject` | 비어 있으면 안 됨 |
| `requestId` | 현재 Agent가 처리 중인 요청 ID |
| `sessionId`, `tabletId`, `patientId` | 요청 문맥 검증용 |
| `metadata` | 정책 조회 보조 정보로 사용 가능 |
| Tool 사용 여부 | Agent 내부 판단. Spring Boot는 판단하지 않음 |

### Response Body: 허용 물품

```json
{
  "success": true,
  "data": {
    "requestId": 7001,
    "policyVersion": "OBJ-POLICY-v1",
    "candidateObject": "핸드폰",
    "matchedObject": {
      "objectId": "OBJ-001",
      "displayName": "휴대폰",
      "matchedAlias": "핸드폰",
      "category": "PERSONAL_ITEM",
      "policy": "ALLOWED",
      "handoverAllowed": true,
      "maxWeightGram": 250,
      "blockReason": null
    }
  },
  "error": null
}
```

### Response Body: 차단 물품

```json
{
  "success": true,
  "data": {
    "requestId": 7002,
    "policyVersion": "OBJ-POLICY-v1",
    "candidateObject": "약",
    "matchedObject": {
      "objectId": "OBJ-999",
      "displayName": "약",
      "matchedAlias": "약",
      "category": "MEDICATION",
      "policy": "BLOCKED",
      "handoverAllowed": false,
      "maxWeightGram": null,
      "blockReason": "MEDICATION_DELIVERY_NOT_ALLOWED"
    }
  },
  "error": null
}
```

### Response Body: 미등록 물품

```json
{
  "success": true,
  "data": {
    "requestId": 7003,
    "policyVersion": "OBJ-POLICY-v1",
    "candidateObject": "알 수 없는 물건",
    "matchedObject": null
  },
  "error": {
    "code": "OBJECT_NOT_REGISTERED",
    "message": "등록되지 않은 물품입니다."
  }
}
```

### Response Field

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `success` | Boolean | 조회 성공 여부 |
| `data.requestId` | Long | 요청 식별값 |
| `data.policyVersion` | String | 물품 정책 버전 |
| `data.candidateObject` | String | Agent가 전달한 후보 물품명 |
| `data.matchedObject` | Object/null | 매칭된 물품 정보 |
| `data.matchedObject.objectId` | String | 물품 정책 식별값 |
| `data.matchedObject.displayName` | String | 표준 물품명 |
| `data.matchedObject.matchedAlias` | String | 매칭된 별칭 |
| `data.matchedObject.category` | String | 물품 카테고리 |
| `data.matchedObject.policy` | String | 물품 정책 결과 |
| `data.matchedObject.handoverAllowed` | Boolean | 로봇 전달 허용 여부 |
| `data.matchedObject.maxWeightGram` | Integer/null | 허용 최대 무게 |
| `data.matchedObject.blockReason` | String/null | 차단 사유 |
| `error` | Object/null | 오류 정보 |

### 상태값 기준

#### policy

| 값 | 설명 |
| --- | --- |
| `ALLOWED` | 로봇 전달 허용 |
| `BLOCKED` | 정책상 로봇 전달 불가 |
| `RESTRICTED` | 조건부 제한 |
| `UNKNOWN` | 판단 불가 또는 미등록 |

#### category

| 값 | 설명 |
| --- | --- |
| `PERSONAL_ITEM` | 개인 물품 |
| `DAILY_ITEM` | 일상 물품 |
| `FOOD_OR_DRINK` | 음식/음료 |
| `MEDICATION` | 약품 |
| `SHARP_OBJECT` | 날카로운 물품 |
| `HEAVY_OBJECT` | 무거운 물품 |
| `UNKNOWN` | 미분류 |

#### blockReason

| 값 | 설명 |
| --- | --- |
| `MEDICATION_DELIVERY_NOT_ALLOWED` | 약품 전달 불가 |
| `SHARP_OBJECT_NOT_ALLOWED` | 날카로운 물품 전달 불가 |
| `WEIGHT_LIMIT_EXCEEDED` | 허용 무게 초과 |
| `OBJECT_NOT_REGISTERED` | 등록되지 않은 물품 |
| `HANDOVER_NOT_ALLOWED` | 로봇 전달 조건 불충족 |

### 에러 코드

| Status | Code | Message |
| --- | --- | --- |
| 400 | `INVALID_OBJECT_POLICY_REQUEST` | 물품 정책 조회 요청 형식이 올바르지 않습니다. |
| 400 | `EMPTY_CANDIDATE_OBJECT` | 후보 물품명이 비어 있습니다. |
| 401 | `INVALID_INTERNAL_TOKEN` | 내부 인증 토큰이 유효하지 않습니다. |
| 403 | `OBJECT_POLICY_ACCESS_DENIED` | 물품 정책 조회 권한이 없습니다. |
| 404 | `OBJECT_NOT_REGISTERED` | 등록되지 않은 물품입니다. |
| 503 | `OBJECT_POLICY_UNAVAILABLE` | 물품 정책을 조회할 수 없습니다. |
