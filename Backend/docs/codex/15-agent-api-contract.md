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

| 구분 | 책임 |
| --- | --- |
| Agent | 발화 분석, 의도 분류, 응답 생성, `actionPlan` / `payload` 생성 |
| Spring Boot | Agent 응답 실행, DB 저장, Redis 갱신, WebSocket 이벤트 발행, gRPC 호출 |
| Control PC | Spring Boot의 gRPC 요청을 받아 실제 로봇 작업 수행 |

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

## API 2. Agent Context Tool 조회

| 항목 | 내용 |
| --- | --- |
| HTTP Method | `POST` |
| End Point | `/internal/api/v1/agent-tools/context` |
| 호출 주체 | FastAPI Agent |
| 처리 주체 | Spring Boot |
| 처리 방식 | 동기 처리 |
| 외부 노출 여부 | 외부 클라이언트에 노출하지 않음 |

Agent가 발화 분석 중 이전 대화 이력, 활성 Mission, 활성 간호사 호출, 태블릿 런타임 상태가 필요하다고 판단한 경우 Spring Boot에 문맥 정보를 조회하는 read-only Tool API다. Runtime Tool은 `actionPlan`에 포함하지 않는다.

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

## API 3. Agent Object Policy Tool 조회

| 항목 | 내용 |
| --- | --- |
| HTTP Method | `POST` |
| End Point | `/internal/api/v1/agent-tools/object-policy` |
| 호출 주체 | FastAPI Agent |
| 처리 주체 | Spring Boot |
| 처리 방식 | 동기 처리 |
| 외부 노출 여부 | 외부 클라이언트에 노출하지 않음 |

Agent가 물품 전달 요청을 분석하는 과정에서 후보 물품이 로봇 전달 가능 대상인지 확인하기 위해 Spring Boot에 물품 정책을 조회하는 read-only Tool API다.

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

### policy

| 값 | 설명 |
| --- | --- |
| `ALLOWED` | 로봇 전달 허용 |
| `BLOCKED` | 정책상 로봇 전달 불가 |
| `RESTRICTED` | 조건부 제한 |
| `UNKNOWN` | 판단 불가 또는 미등록 |

## 에러 코드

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
