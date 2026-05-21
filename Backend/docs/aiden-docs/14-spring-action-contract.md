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

### Mission 정의

본 문서에서 Mission은 로봇 작업만 의미하지 않는다.

- Mission은 Agent가 사용자 요청을 해석하여 Spring이 추적하는 요청 처리 단위다.
- 단순 LLM 대화와 정보 요청은 별도 실행 action이 없으므로 Mission을 만들지 않을 수 있다.
- 간호사 호출, 의료진 문의, 로봇 작업처럼 하위 도메인 기록 또는 제어 실행이 필요한 요청은 Mission으로 추적한다.
- 로봇 제어가 필요한 Mission만 Control PC 작업과 연결한다.
- `SAVE_REQUEST_MISSION`은 후속 action이 참조할 수 있는 `missionId`를 생성하는 기준 action이다.

### Action 실행 결과 전달 원칙

Spring은 actionPlan을 순서대로 실행하며, 각 action 실행 결과를 `ActionExecutionContext`에 저장한다.

- `SAVE_REQUEST_MISSION` 실행 결과의 `resultRefId`는 생성된 `missionId`다.
- 후속 action executor는 Agent payload의 `missionId`를 기대하지 않는다.
- 후속 action executor는 `ActionExecutionContext`에 저장된 `SAVE_REQUEST_MISSION` 성공 결과에서 `missionId`를 조회한다.
- `DELIVER_OBJECT`, `RETURN_HOME`, `CALL_NURSE`, `SAVE_STAFF_MESSAGE` 흐름은 모두 이 방식으로 `missionId`를 전달받는다.
- `EMERGENCY_STOP`은 새 Mission을 만들지 않고 현재 active missionId를 조회한다.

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
| `payloadRef` | enum | Y | payload 데이터 참조 key |
| `required` | boolean | Y | 필수 실행 여부 |
| `timeoutMs` | number | Y | Spring 실행 timeout |
| `retryPolicy.retryable` | boolean | Y | 재시도 가능 여부 |
| `retryPolicy.maxRetry` | number | Y | 최대 재시도 횟수 |
| `idempotencyKey` | string | Y | 중복 실행 방지 key |
| `auditLogRequired` | boolean | Y | 감사 로그 필요 여부 |

### JSON 필드 표기 기준

Agent HTTP 응답의 `actionPlan` 필드는 Spring DTO 역직렬화 기준에 맞춰 camelCase로 내려온다.

공식 필드명은 다음과 같다.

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

raw snake_case field는 Spring 공식 HTTP 계약이 아니다.

비공식 Agent 내부 Python 객체에서는 snake_case를 사용할 수 있으나, `/internal/api/v1/agent/plan` HTTP 응답 계약은 camelCase다.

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
| `TRIGGER_NURSE_CALL` | EVENT | 간호사 호출 이벤트 실행 | Agent | Spring | O (DB, Redis, WS) | O | O |

## 3-0. 요청 유형별 actionPlan 기준

`SAVE_REQUEST_MISSION`은 로봇 액션 전용 action이 아니다.

Spring이 `nurse_calls`, `patient_inquiries`, `robot_action_logs`처럼 `mission_id`를 필요로 하는 하위 도메인 기록을 생성하려면 먼저 Mission이 생성되어야 한다.

따라서 아래 실행성 요청은 반드시 `SAVE_REQUEST_MISSION`을 선행 action으로 포함해야 한다.

| 요청 유형 | taskType | intent | actionPlan | payloadRef |
| --- | --- | --- | --- | --- |
| 물품 전달 | `ROBOT_ACTION` | `DELIVER_OBJECT` | `SAVE_REQUEST_MISSION` → `INVOKE_CONTROL_PC` | `requestRecordPayload`, `robotTaskPayload` |
| 로봇 복귀 | `ROBOT_ACTION` | `RETURN_HOME` | `SAVE_REQUEST_MISSION` → `INVOKE_CONTROL_PC` | `requestRecordPayload`, `robotTaskPayload` |
| 간호사 호출 | `NURSE_CALL` | `CALL_NURSE` | `SAVE_REQUEST_MISSION` → `TRIGGER_NURSE_CALL` | `requestRecordPayload`, `nurseCallPayload` |
| 의료진 전달 | `STAFF_MESSAGE` | `SAVE_STAFF_MESSAGE` | `SAVE_REQUEST_MISSION` → `SAVE_STAFF_MESSAGE` | `requestRecordPayload`, `staffPayload` |
| 긴급 정지 | `SYSTEM_CONTROL` | `EMERGENCY_STOP` | `INVOKE_CONTROL_PC` | `systemControlPayload` |
| 정보 요청 | `INFO_REQUEST` | `INFO_REQUEST` | 빈 배열 | 전체 null |
| 일반 대화 | `SMALL_TALK` | `SMALL_TALK` | 빈 배열 | 전체 null |
| Fallback | `FALLBACK` | `UNKNOWN` | 빈 배열 | 전체 null |
| 정책 차단 | `FALLBACK` | `UNKNOWN` | 빈 배열 | 전체 null |

### 하위 action 단독 실행 금지

아래 action은 `mission_id`가 필요한 하위 도메인 기록 또는 제어 요청을 생성하므로 단독 실행하면 안 된다.

| 단독 실행 금지 action | 이유 |
| --- | --- |
| `TRIGGER_NURSE_CALL` | `nurse_calls.mission_id`가 필요함 |
| `SAVE_STAFF_MESSAGE` | `patient_inquiries.mission_id`가 필요함 |
| `INVOKE_CONTROL_PC` | 제어 요청과 로봇 로그가 `missionId` 기준으로 연결됨 |

예외는 `SYSTEM_CONTROL / EMERGENCY_STOP`이다. 긴급 정지는 새 Mission을 만들지 않고 현재 active mission을 조회해 중단한다.

잘못된 actionPlan 예시:

```text
NURSE_CALL
→ TRIGGER_NURSE_CALL
```

올바른 actionPlan 예시:

```text
NURSE_CALL
→ SAVE_REQUEST_MISSION
→ TRIGGER_NURSE_CALL
```

잘못된 actionPlan 예시:

```text
STAFF_MESSAGE
→ SAVE_STAFF_MESSAGE
```

올바른 actionPlan 예시:

```text
STAFF_MESSAGE
→ SAVE_REQUEST_MISSION
→ SAVE_STAFF_MESSAGE
```

잘못된 actionPlan 예시:

```text
ROBOT_ACTION / RETURN_HOME
→ INVOKE_CONTROL_PC
```

올바른 actionPlan 예시:

```text
ROBOT_ACTION / RETURN_HOME
→ SAVE_REQUEST_MISSION
→ INVOKE_CONTROL_PC
```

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
| failure handling | 저장 실패 시 후속 action 실행을 중단하거나 Spring 정책에 따라 degraded 처리 |

### 실행 정책

- `SAVE_REQUEST_MISSION`은 환자 요청을 Mission으로 저장한다.
- `SAVE_REQUEST_MISSION`은 로봇 액션 전용이 아니라, `mission_id`를 필요로 하는 실행성 요청의 선행 action이다.
- 저장 성공 시 실행 결과의 `resultRefId`에 생성된 `missionId`를 저장한다.
- 후속 action executor는 이 `resultRefId`를 `missionId`로 사용한다.
- `missionType=DELIVER_OBJECT`를 저장하기 전에 `activeDeliveryMission` 존재 여부를 확인한다.
- `activeDeliveryMission`은 `missionType=DELIVER_OBJECT`이고 활성 상태인 Mission이다.
- `RETURN_HOME` 저장은 `activeDeliveryMission` 때문에 과하게 차단하지 않는다.
- Mission 상태만으로 로봇 작업 가능 여부를 판단하지 않고, 실제 실행 가능 여부는 `INVOKE_CONTROL_PC`에서 Redis `robot_status:{robotId}`와 Control PC Health를 함께 확인한다.

### input json schema

```json
{
  "taskType": "ROBOT_ACTION | NURSE_CALL | STAFF_MESSAGE",
  "intent": "DELIVER_OBJECT | RETURN_HOME | CALL_NURSE | SAVE_STAFF_MESSAGE",
  "missionType": "DELIVER_OBJECT | RETURN_HOME | CALL_NURSE | SAVE_STAFF_MESSAGE",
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

### ActionExecutionContext 저장 기준

Spring은 `SAVE_REQUEST_MISSION` 성공 시 아래 정보를 action execution context에 저장한다.

| key | 값 |
| --- | --- |
| `actionType` | `SAVE_REQUEST_MISSION` |
| `resultRefId` | 생성된 `missionId` |
| `success` | `true` |
| `payloadRef` | `requestRecordPayload` |

후속 action은 `payload.missionId`가 아니라 `SAVE_REQUEST_MISSION.resultRefId`를 사용한다.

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

### 실행 정책

#### DELIVER_OBJECT

- 신규 전달 작업이다.
- actionPlan은 반드시 `SAVE_REQUEST_MISSION` → `INVOKE_CONTROL_PC` 순서여야 한다.
- `activeDeliveryMission`이 있으면 차단한다.
- Redis `robot_status:{robotId}`가 `IDLE`일 때만 허용한다.
- `robot_status:{robotId}`가 없거나 TTL 만료로 확인되지 않으면 차단한다.
- Control PC Health 비정상이면 `CONTROL_PC_UNAVAILABLE`로 차단한다.

#### RETURN_HOME

- 복귀/복구 명령이지만 추적을 위해 새 Mission을 생성한다.
- actionPlan은 반드시 `SAVE_REQUEST_MISSION` → `INVOKE_CONTROL_PC` 순서여야 한다.
- `CANCELED` mission 이후에도 실행할 수 있다.
- `IDLE`, `STOPPED`, `ERROR`, `UNKNOWN` 상태에서 허용한다.
- `RETURNING_HOME`, `EXECUTING`, `OFFLINE`이면 차단한다.
- `EXECUTING`에서는 정상 완료 후 내부 상태 전이 `EXECUTING -> RETURNING_HOME`은 허용하지만, 외부 `RETURN_HOME` 명령을 새로 접수하는 것은 `ROBOT_BUSY`로 차단한다.
- Control PC Health 비정상이면 `CONTROL_PC_UNAVAILABLE`로 차단한다.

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
  "metadata": {
    "bedStationId": "number|null",
    "roomCode": "string|null",
    "bedNumber": "string|null",
    "deviceId": "string|null"
  }
}
```

`robotTaskPayload`에는 `missionId`를 넣지 않는다. Spring은 `DELIVER_OBJECT`, `RETURN_HOME` 실행 시 앞선 `SAVE_REQUEST_MISSION` 성공 결과의 `resultRefId`를 missionId로 사용한다.

TODO:
후속 action이 `SAVE_REQUEST_MISSION` 결과의 `resultRefId`를 missionId로 참조한다.
여러 action이 연속 실행될 때 `resultRefId`가 action execution context 안에서 안전하게 관리되는지 점검한다.

검증 기준:

- `taskType=ROBOT_ACTION`, `intent=DELIVER_OBJECT`이면 `targetObject`, `handoverTargetLocation`, `requestId`, `sessionId`, `patientId`가 필수
- `taskType=ROBOT_ACTION`, `intent=RETURN_HOME`이면 `requestId`, `sessionId`, `patientId`가 필수, `targetObject`, `handoverTargetLocation`은 없어야 한다.
- `taskType=DELIVER_OBJECT`, `taskType=RETURN_HOME`처럼 intent 값을 taskType에 넣은 legacy payload는 계약 불일치로 실패 처리한다.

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

`systemControlPayload`에는 `missionId`를 넣지 않는다. Spring은 `EMERGENCY_STOP` 실행 시 Mission을 만들지 않고 현재 로봇이 수행 중인 active missionId를 조회해 사용한다.

현재 구현 상태:

- `RobotControlActionExecutor.payloadRef()`는 기본 payloadRef로 `robotTaskPayload`를 반환한다.
- 실제 `execute()`는 action의 `payloadRef`를 확인해 `robotTaskPayload`와 `systemControlPayload`를 모두 처리한다.
- 현재 라우터는 `actionType=INVOKE_CONTROL_PC` 기준이므로 즉시 충돌은 없다.
- 다만 향후 공통 payload 검증 로직이 `payloadRef()` 반환값을 신뢰하면 `systemControlPayload` 기반 Emergency Stop action을 잘못 거절할 수 있다.

TODO:
현재 `RobotControlActionExecutor.payloadRef()`는 기본 payloadRef로 `robotTaskPayload`를 반환하지만 실제 실행은 `robotTaskPayload`와 `systemControlPayload`를 모두 처리한다.
향후 executor contract를 단일 `payloadRef()` 반환 방식이 아니라 `supportedPayloadRefs()` 또는 `supports(action)` 방식으로 리팩토링할지 검토한다.

검증 기준:

- `taskType=SYSTEM_CONTROL`
- `intent=EMERGENCY_STOP`
- `controlType=EMERGENCY_STOP`
- `urgency=EMERGENCY`
- `requestId`, `sessionId`, `patientId` 필수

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

Spring은 Agent DTO를 Control PC DTO로 직접 복사해 사용하지 않는다.

| Agent payload | Agent 값 | Control PC task_type 또는 command |
| --- | --- | --- |
| `robotTaskPayload` | `taskType=ROBOT_ACTION`, `intent=DELIVER_OBJECT` | `PICK_AND_DELIVER` |
| `robotTaskPayload` | `taskType=ROBOT_ACTION`, `intent=RETURN_HOME` | `RETURN_HOME` |
| `systemControlPayload` | `taskType=SYSTEM_CONTROL`, `intent=EMERGENCY_STOP`, `controlType=EMERGENCY_STOP` | `EmergencyStopCommand` |

`robotTaskPayload.taskType`은 항상 `ROBOT_ACTION`이다. `DELIVER_OBJECT`, `RETURN_HOME`은 `robotTaskPayload.intent`에 들어온다. Agent가 `taskType=DELIVER_OBJECT` 또는 `taskType=RETURN_HOME`을 보내면 최신 계약 불일치로 본다.

### missionId 획득 기준

| intent | missionId 기준 | actionPlan |
| --- | --- | --- |
| `DELIVER_OBJECT` | 새 Mission 생성 결과 | `SAVE_REQUEST_MISSION` → `INVOKE_CONTROL_PC` |
| `RETURN_HOME` | 새 Mission 생성 결과 | `SAVE_REQUEST_MISSION` → `INVOKE_CONTROL_PC` |
| `EMERGENCY_STOP` | 현재 active mission 조회 | `INVOKE_CONTROL_PC` |

`DELIVER_OBJECT`, `RETURN_HOME`은 새 로봇 작업이므로 `SAVE_REQUEST_MISSION`으로 Mission을 만들고 그 결과 `resultRefId`를 Control PC command의 missionId로 사용한다.

`EMERGENCY_STOP`은 새 작업이 아니라 현재 작업 중단 명령이다. Spring은 다음 순서로 active missionId를 찾는다.

1. Redis `robot_status:{robot_id}` 또는 `tablet_runtime:{tablet_id}`의 active mission 정보
2. DB `missions`에서 현재 실행 중인 `IN_PROGRESS` mission
3. 없으면 `ACTIVE_MISSION_NOT_FOUND` 실패 처리

### EMERGENCY_STOP 실행 정책

`EMERGENCY_STOP`은 새 Mission을 생성하지 않는다.

1. 태블릿 기준 현재 연결 로봇을 찾는다.
2. Redis `robot_status:{robot_id}.current_mission_id` 또는 `tablet_runtime:{tablet_id}.mission_id`를 조회한다.
3. Redis에 active mission이 없으면 DB `missions`에서 현재 `IN_PROGRESS` mission을 조회한다.
4. active mission이 없으면 Control PC 호출 없이 실패 처리한다.
5. active missionId로 `EmergencyStopCommand`를 만들고 Control PC에 전송한다.
6. 긴급정지 접수 성공 시 기존 Mission을 `CANCELED`로 변경한다.
7. 기존 Mission의 `failReason`은 `EMERGENCY_STOP_REQUESTED`로 저장한다.
8. Redis robot runtime 상태를 `STOPPED`로 변경한다.
9. `robot_action_logs`에 `action_type=EMERGENCY_STOP`과 Control PC 결과를 기록한다.
10. 긴급정지 이후 `DELIVER_OBJECT`는 계속 차단한다. 복귀/복구 목적의 `RETURN_HOME`은 `STOPPED`, `ERROR`, `UNKNOWN`에서만 허용할 수 있다.

### 완료 판단 기준

`SubmitTask` 또는 `EmergencyStop` 응답의 `success=true`는 명령 접수 성공만 의미한다. 로봇 작업 완료는 `StreamTaskEvents`의 terminal task status로 판단한다.

Control PC 완료 이벤트 처리 기준:

- `task_status=COMPLETED`: `missions.mission_status=COMPLETED`, runtime robot status `IDLE`
- `task_status=FAILED`, `HW_ERROR`: `missions.mission_status=FAILED`, runtime robot status `ERROR` 또는 `STOPPED`
- `task_status=CANCELED`: `missions.mission_status=CANCELED`, runtime robot status `STOPPED`
- `task_status=SAFETY_STOP`: `missions.mission_status=CANCELED`, `missions.fail_reason=EMERGENCY_STOP_REQUESTED`, runtime robot status `STOPPED`
- 완료 또는 일반 실패 시 `robot_status:{robot_id}.current_mission_id`를 비운다.
- `SAFETY_STOP`은 중단된 active mission 표시와 복구 제어를 위해 `current_mission_id`를 유지할 수 있다.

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

### 실행 정책

- `SAVE_STAFF_MESSAGE`는 단독 실행하지 않는다.
- actionPlan은 반드시 `SAVE_REQUEST_MISSION` → `SAVE_STAFF_MESSAGE` 순서여야 한다.
- Spring은 앞선 `SAVE_REQUEST_MISSION` 성공 결과의 `resultRefId`를 `missionId`로 사용한다.
- `staffPayload`에는 `missionId`를 넣지 않는다.
- 저장 대상은 `patient_inquiries`다.
- `patient_inquiries.mission_id`에는 `SAVE_REQUEST_MISSION.resultRefId`를 저장한다.

### input json schema: staffPayload

```json
{
  "taskType": "STAFF_MESSAGE",
  "intent": "SAVE_STAFF_MESSAGE",
  "messageType": "PATIENT_QUESTION | DISCOMFORT_REPORT | SYMPTOM_REPORT | CARE_REQUEST | OTHER",
  "category": "string",
  "rawText": "string",
  "content": "string",
  "bodyPart": "string|null",
  "urgency": "NORMAL | HIGH | EMERGENCY",
  "originalUtterance": "string",
  "targetRole": "NURSE | DOCTOR | CAREGIVER | STAFF",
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

검증 기준:

- `taskType=STAFF_MESSAGE`
- `intent=SAVE_STAFF_MESSAGE`
- `messageType`, `rawText`, `content`, `urgency`, `patientId`, `sessionId`, `requestId` 필수
- `missionId`는 payload에서 받지 않는다.
- 앞선 `SAVE_REQUEST_MISSION` 결과가 없으면 `ACTION_CONTEXT_MISSION_NOT_FOUND`로 실패 처리한다.

### output json schema

```json
{
  "success": true,
  "patientInquiryId": "string",
  "savedAt": "datetime",
  "error": null
}
```

### Side Effects

1. `patient_inquiries` 테이블에 환자 문의/불편/증상 기록을 저장한다.
2. 저장 레코드의 `mission_id`는 `SAVE_REQUEST_MISSION.resultRefId`를 사용한다.
3. 필요 시 Redis 문의 런타임 상태를 갱신한다.
4. 의료진 문의 채널에 WebSocket 이벤트를 발행한다.
5. 전체 태블릿 런타임 상태는 action 단독이 아니라 상위 Facade에서 일괄 정리할 수 있다.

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

### 실행 정책

- `TRIGGER_NURSE_CALL`은 단독 실행하지 않는다.
- 대화 기반 호출의 actionPlan은 반드시 `SAVE_REQUEST_MISSION` → `TRIGGER_NURSE_CALL` 순서여야 한다.
- Spring은 앞선 `SAVE_REQUEST_MISSION` 성공 결과의 `resultRefId`를 `missionId`로 사용한다.
- `nurseCallPayload`에는 `missionId`를 넣지 않는다.
- 직접 버튼 호출과 대화 기반 호출 모두 최종 저장 대상은 `nurse_calls`다.
- 일반 간호사 호출은 중복을 허용한다.
- `active emergency nurse call`이 있을 때만 신규 긴급 호출을 차단한다.
- `active emergency nurse call` 기준은 `priority = EMERGENCY`이고 `nurse_call_status in (PENDING, IN_PROGRESS)`다.

### input json schema: nurseCallPayload

```json
{
  "taskType": "NURSE_CALL",
  "intent": "CALL_NURSE",
  "callType": "NURSE_CALL",
  "reason": "string",
  "urgency": "NORMAL | HIGH | EMERGENCY",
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

검증 기준:

- `taskType=NURSE_CALL`
- `intent=CALL_NURSE`
- `callType`, `reason`, `urgency`, `patientId`, `sessionId`, `requestId` 필수
- `missionId`는 payload에서 받지 않는다.
- 앞선 `SAVE_REQUEST_MISSION` 결과가 없으면 `ACTION_CONTEXT_MISSION_NOT_FOUND`로 실패 처리한다.

### output json schema

```json
{
  "success": true,
  "nurseCallId": "string",
  "createdAt": "datetime",
  "error": null
}
```

### Side Effects

1. `nurse_calls` 테이블에 새로운 호출 레코드를 생성한다.
2. 저장 레코드의 `mission_id`는 `SAVE_REQUEST_MISSION.resultRefId`를 사용한다.
3. `NurseCallRuntimeStateStore`를 통해 해당 `nurseCallId`의 상태를 Redis에 저장/갱신한다.
4. `RealtimePublisher`를 통해 의료진용 대시보드 채널에 `NURSE_CALL_CREATED` WebSocket 이벤트를 발행한다.
5. `TRIGGER_NURSE_CALL` 단독으로는 `TabletRuntimeStateStore`를 직접 갱신하지 않는다. 전체 태블릿 상태는 모든 action이 완료된 후 상위 Facade에서 일괄 갱신한다.

## Monitoring MVP 기준

- 현재 monitoring MVP의 로봇 작업 진행 monitoring은 `OpenControlChannel`에서 수신하는 `ControlTaskEvent`를 기준으로 한다.
- 현재 구현 기준에서 `StreamTaskEvents`는 monitoring 기준이 아니다.
- `Control PC last_seen`은 마지막 `ControlTaskEvent` 수신 시각 또는 마지막 stream 연결 갱신 시각이다.
- FE-Spring WebSocket liveness uses STOMP heartbeat on `/ws` with 10000 ms outgoing/incoming intervals.
- WebSocket session registry and connection metrics remain follow-up scope.
