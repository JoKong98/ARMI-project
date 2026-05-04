# Spring Action Contract

## 1. Action 공통 원칙

| 항목 | 기준 |
| --- | --- |
| executor | 항상 Spring |
| planner | 항상 Agent |
| action_plan 생성 주체 | Agent |
| action 실행 주체 | Spring |
| 실행 결과 저장 | Spring |
| retry 최종 판단 | Spring |
| audit log | Spring |
| Control PC 내부 workflow | Action Contract 범위 아님 |
| YOLO/비전 추론 결과 | Control Workflow 문서에서 정의 |

Agent는 Spring이 실행할 계획만 생성한다. DB 저장, Redis 갱신, 간호사 호출, Control PC 호출, WebSocket 이벤트 발행은 Spring 책임이다.

## 2. Action Plan 공통 Schema

```json
{
  "actionId": "ACT-001",
  "actionType": "enum",
  "actionCategory": "COMMAND | SAVE | EVENT",
  "executionMode": "SYNC | ASYNC",
  "payloadRef": "requestRecordPayload",
  "required": true,
  "timeoutMs": 30000,
  "retryPolicy": {
    "retryable": true,
    "maxRetry": 1
  },
  "idempotencyKey": "REQ-20260424-001:INVOKE_CONTROL_PC",
  "auditLogRequired": true
}
```

| 필드 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `actionId` | string | Y | Agent가 생성한 action 식별자 |
| `actionType` | enum | Y | Spring이 실행할 action |
| `actionCategory` | enum | Y | `COMMAND`, `SAVE`, `EVENT` |
| `executionMode` | enum | Y | `SYNC`, `ASYNC` |
| `payloadRef` | enum | Y | payload 내부 참조 key |
| `required` | boolean | Y | 필수 실행 여부 |
| `timeoutMs` | number | Y | Spring 실행 timeout |
| `retryPolicy.retryable` | boolean | Y | 재시도 가능 여부 |
| `retryPolicy.maxRetry` | number | Y | 최대 재시도 횟수 |
| `idempotencyKey` | string | Y | 중복 실행 방지 key |
| `auditLogRequired` | boolean | Y | 감사 로그 필요 여부 |

### enum

`actionType`

- `SAVE_REQUEST_MISSION`
- `INVOKE_CONTROL_PC`
- `SAVE_STAFF_MESSAGE`
- `TRIGGER_NURSE_CALL`

`actionCategory`

- `COMMAND`
- `SAVE`
- `EVENT`

`executionMode`

- `SYNC`
- `ASYNC`

`payloadRef`

- `robotTaskPayload`
- `requestRecordPayload`
- `staffPayload`
- `nurseCallPayload`
- `systemControlPayload`

## 3. Action 목록

| action name | action category | purpose | planner | executor | side effect | idempotency | audit |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `SAVE_REQUEST_MISSION` | SAVE | 환자 요청을 mission으로 저장 | Agent | Spring | O | O | O |
| `INVOKE_CONTROL_PC` | COMMAND | 제어 PC에 로봇 작업 또는 시스템 제어 요청 | Agent | Spring | O | O | O |
| `SAVE_STAFF_MESSAGE` | SAVE | 의료진 전달사항 저장 | Agent | Spring | O | O | O |
| `TRIGGER_NURSE_CALL` | EVENT | 간호사 호출 이벤트 실행 | Agent | Spring | O | O | O |

## 3-1. SAVE_REQUEST_MISSION

| 항목 | 내용 |
| --- | --- |
| action name | `SAVE_REQUEST_MISSION` |
| category | `SAVE` |
| purpose | 환자 발화를 mission 형태로 정규화하여 DB에 저장 |
| executor | Spring |
| planner | Agent |
| input payload ref | `requestRecordPayload` |
| executionMode | `SYNC` 권장 |
| timeout | 3초 |
| retry policy | DB 일시 실패 시 1회 |
| idempotency | 필요 |
| audit log | 필요 |
| failure handling | 저장 실패 시 robot 실행을 중단하거나 Spring 정책에 따라 degraded 처리 |

### input json schema

```json
{
  "taskType": "ROBOT_ACTION",
  "intent": "DELIVER_OBJECT",
  "missionType": "DELIVER_OBJECT",
  "originalUtterance": "string",
  "normalizedTargetObject": "string|null",
  "urgency": "NORMAL | HIGH | EMERGENCY",
  "patientId": "number",
  "sessionId": "number",
  "requestId": "number",
  "metadata": {
    "bedStationId": "number|null",
    "roomCode": "string|null",
    "bedNumber": "string|null",
    "deviceId": "string|null"
  }
}
```

### output json schema

```json
{
  "success": true,
  "missionId": "string",
  "savedAt": "datetime",
  "error": null
}
```

## 3-2. INVOKE_CONTROL_PC

| 항목 | 내용 |
| --- | --- |
| action name | `INVOKE_CONTROL_PC` |
| category | `COMMAND` |
| purpose | Control PC에 로봇 작업 또는 시스템 제어 요청 |
| executor | Spring |
| planner | Agent |
| input payload ref | `robotTaskPayload`, `systemControlPayload` |
| executionMode | 로봇 작업은 `ASYNC` 권장, 긴급 정지는 `SYNC` 권장 |
| timeout | 로봇 작업 접수 3~5초, 긴급 정지 1000ms |
| retry policy | 로봇 작업 접수 실패 시 1회, 긴급 정지는 retryable=false |
| idempotency | 반드시 필요 |
| audit log | 필요 |
| failure handling | 접수 실패 시 mission 상태 FAILED 또는 PENDING_RETRY, 사용자에게 실패/대기 안내 |

### input json schema: robotTaskPayload

```json
{
  "taskType": "ROBOT_ACTION",
  "intent": "DELIVER_OBJECT | RETURN_HOME",
  "targetObject": "string|null",
  "targetLocationHint": "string|null",
  "handoverTargetLocation": "string|null",
  "urgency": "NORMAL | HIGH | EMERGENCY",
  "patientId": "number",
  "sessionId": "number",
  "requestId": "number",
  "missionId": "number|null",
  "metadata": {
    "bedStationId": "number|null",
    "roomCode": "string|null",
    "bedNumber": "string|null",
    "deviceId": "string|null"
  }
}
```

### input json schema: systemControlPayload

```json
{
  "taskType": "SYSTEM_CONTROL",
  "intent": "EMERGENCY_STOP",
  "controlType": "EMERGENCY_STOP",
  "reason": "string",
  "urgency": "EMERGENCY",
  "originalUtterance": "string",
  "patientId": "number",
  "sessionId": "number",
  "requestId": "number",
  "metadata": {
    "bedStationId": "number|null",
    "roomCode": "string|null",
    "bedNumber": "string|null",
    "deviceId": "string|null"
  }
}
```

### output json schema

```json
{
  "success": true,
  "controlTaskId": "string",
  "acceptedAt": "datetime",
  "initialStatus": "QUEUED | ACCEPTED",
  "error": null
}
```

### Control PC mapping

Spring은 Agent DTO를 Control PC DTO로 직접 재사용하지 않는다.

| Agent payload | Agent 값 | Control PC task_type 또는 command |
| --- | --- | --- |
| `robotTaskPayload` | `taskType=ROBOT_ACTION`, `intent=DELIVER_OBJECT` | `PICK_AND_DELIVER` |
| `robotTaskPayload` | `taskType=ROBOT_ACTION`, `intent=RETURN_HOME` | `RETURN_HOME` |
| `systemControlPayload` | `taskType=SYSTEM_CONTROL`, `intent=EMERGENCY_STOP`, `controlType=EMERGENCY_STOP` | `EmergencyStopCommand` |

`robotTaskPayload.taskType`은 항상 `ROBOT_ACTION`이다. `DELIVER_OBJECT`, `RETURN_HOME`은 `robotTaskPayload.intent`에 들어온다. Agent가 `taskType=DELIVER_OBJECT` 또는 `taskType=RETURN_HOME`을 보내면 최신 계약 불일치로 본다.

### timeout 기준

`DELIVER_OBJECT` / `RETURN_HOME`

- `executionMode`: `ASYNC` 권장
- 요청 접수 timeout: 3~5초
- 실제 로봇 수행 timeout은 Control Workflow에서 관리

`EMERGENCY_STOP`

- `executionMode`: `SYNC` 권장
- timeout: 1000ms
- `retryPolicy.retryable=false`
- `retryPolicy.maxRetry=0`

## 3-3. SAVE_STAFF_MESSAGE

| 항목 | 내용 |
| --- | --- |
| action name | `SAVE_STAFF_MESSAGE` |
| category | `SAVE` |
| purpose | 환자의 질문/불편/증상 보고를 의료진 확인용으로 저장 |
| executor | Spring |
| planner | Agent |
| input payload ref | `staffPayload` |
| executionMode | `SYNC` 권장 |
| timeout | 3초 |
| retry policy | DB 일시 실패 시 1회 |
| idempotency | 필요 |
| audit log | 필요 |
| failure handling | 저장 실패 시 사용자에게 기록 실패 안내 |

## 3-4. TRIGGER_NURSE_CALL

| 항목 | 내용 |
| --- | --- |
| action name | `TRIGGER_NURSE_CALL` |
| category | `EVENT` |
| purpose | 간호사 호출 이벤트 발생 |
| executor | Spring |
| planner | Agent |
| input payload ref | `nurseCallPayload` |
| executionMode | `SYNC` 또는 `ASYNC` 가능 |
| timeout | 3초 |
| retry policy | 호출 시스템 일시 실패 시 1회 |
| idempotency | 매우 중요 |
| audit log | 필요 |
| failure handling | 호출 실패 시 FE/디바이스에 실패 상태 표시, 필요 시 관리자 알림 |
